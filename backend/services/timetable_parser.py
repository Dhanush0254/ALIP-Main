"""
Timetable extraction.

Input: a PDF, DOCX, TXT or image of a college timetable.  Output: a *draft* for the review screen —

    {
      "semester": {"name": "...", "number": 5, "academic_year": "2025-26"} | None,
      "subjects": [{"name", "code", "faculty", "kind"}],
      "entries":  [{"day": 0-6, "start_time": "09:00", "end_time": "09:50", "label", "code", "kind", "room", "period"}],
      "warnings": [...], "method": "table" | "text" | "ocr" | "llm"
    }

Nothing is saved here. Timetables vary a lot, so the parser tries several strategies and the student confirms or
corrects the result. Strategy order: structured tables (DOCX / PDF table detection) -> OCR'd image laid out as
a grid -> plain-text lines -> Claude (when configured and the heuristics found little).
"""
import re

from backend.services import extraction, llm

DAY_WORDS = {
    "mon": 0, "monday": 0, "tue": 1, "tues": 1, "tuesday": 1, "wed": 2, "wednesday": 2,
    "thu": 3, "thur": 3, "thurs": 3, "thursday": 3, "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5, "sun": 6, "sunday": 6,
}
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

TIME_RANGE = re.compile(
    r"(\d{1,2})\s*[:.]\s*(\d{2})\s*(am|pm|a\.m\.|p\.m\.)?\s*(?:-|–|—|to|TO)\s*(\d{1,2})\s*[:.]\s*(\d{2})\s*(am|pm|a\.m\.|p\.m\.)?",
    re.I,
)
CODE_RE = re.compile(r"\b([A-Z]{2,5}\s?-?\s?\d{2,4}[A-Z]?)\b")
BREAK_RE = re.compile(r"\b(break|lunch|recess|tea|interval)\b", re.I)
LAB_RE = re.compile(r"\b(lab|laboratory|practical|workshop)\b", re.I)
FREE_RE = re.compile(r"^\s*(-+|—|free|nil|x|library|sports|games|mentoring|counselling|seminar)\s*$", re.I)
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}


# ---------------------------------------------------------------- helpers -

def day_of(cell):
    w = re.sub(r"[^a-z]", "", (cell or "").lower())
    return DAY_WORDS.get(w)


def _to_24h(h, m, ampm, ref_hour=None):
    h, m = int(h), int(m)
    ampm = (ampm or "").lower().replace(".", "")
    if ampm == "pm" and h < 12:
        h += 12
    elif ampm == "am" and h == 12:
        h = 0
    elif not ampm and 1 <= h <= 6:
        # college timetables usually write 1:00-4:00 for afternoon slots
        h += 12
    return f"{h:02d}:{m:02d}"


def parse_time_range(text):
    m = TIME_RANGE.search(text or "")
    if not m:
        return None
    start = _to_24h(m.group(1), m.group(2), m.group(3) or m.group(6))
    end = _to_24h(m.group(4), m.group(5), m.group(6) or m.group(3))
    if end <= start:
        return None
    return start, end


def _period_number(text):
    t = (text or "").strip().lower()
    t = re.sub(r"^(period|hour|slot|p)\s*[-.:]?\s*", "", t)
    if t.isdigit() and 0 < int(t) < 15:
        return int(t)
    if t in ROMAN:
        return ROMAN[t]
    return None


def _clean_label(text):
    text = re.sub(r"\s+", " ", text or "").strip(" -|,;")
    return text


def _split_cell(text):
    """'CS301 DBMS (R-204)' -> (label, code, room)."""
    raw = _clean_label(text)
    room = ""
    m = re.search(r"\(\s*(?:(?:room|rm)\s*[-:.]?\s*)?([A-Za-z]{0,3}-?\s?\d{2,4}[A-Za-z]?)\s*\)", raw, re.I)
    if m:
        room = m.group(1)
        raw = (raw[: m.start()] + raw[m.end():]).strip()
    code_m = CODE_RE.search(raw)
    code = code_m.group(1).replace(" ", "") if code_m else ""
    label = raw
    if code and len(raw.replace(code_m.group(1), "").strip(" -:/")) >= 2:
        label = raw.replace(code_m.group(1), "").strip(" -:/")
    return _clean_label(label) or code, code, room


def detect_semester(text):
    info = {}
    m = re.search(r"\b(?:semester|sem)\s*[-:.]?\s*([ivx]{1,4}|\d{1,2})\b", text, re.I) or re.search(
        r"\b([ivx]{1,4}|\d{1,2})(?:st|nd|rd|th)?\s*(?:semester|sem)\b", text, re.I
    )
    if m:
        v = m.group(1).lower()
        num = ROMAN.get(v) if v in ROMAN else (int(v) if v.isdigit() else None)
        if num and 1 <= num <= 10:
            info["number"] = num
    y = re.search(r"\b(20\d{2})\s*[-–/]\s*((?:20)?\d{2})\b", text)
    if y:
        info["academic_year"] = f"{y.group(1)}-{y.group(2)[-2:]}"
    yr = re.search(r"\b([ivx]{1,3}|[1-4])\s*(?:st|nd|rd|th)?\s*(?:year\s*)?b\.?\s*tech\b", text, re.I)
    if yr:
        info["year"] = yr.group(1).upper()
    if info.get("number"):
        info["name"] = f"Semester {info['number']}" + (f" ({info['academic_year']})" if info.get("academic_year") else "")
    return info or None


# ------------------------------------------------------------- grid logic --

def _is_day_column_grid(grid):
    """True when days run down the first column (most common layout)."""
    days_in_col0 = sum(1 for row in grid if row and day_of(row[0]) is not None)
    return days_in_col0 >= 2


def _transpose(grid):
    width = max(len(r) for r in grid)
    rows = [r + [""] * (width - len(r)) for r in grid]
    return [list(col) for col in zip(*rows)]


def _slot_headers(grid, day_rows):
    """For each column > 0, find (start, end, period) from header rows above the first day row."""
    width = max(len(r) for r in grid)
    first_day = min(day_rows)
    header_rows = grid[:first_day] or [grid[0]]
    slots = {}
    for col in range(1, width):
        start_end, period = None, None
        for row in header_rows:
            cell = row[col] if col < len(row) else ""
            start_end = start_end or parse_time_range(cell)
            period = period or _period_number(cell)
        if start_end or period:
            slots[col] = {"time": start_end, "period": period}
    return slots


def grid_to_entries(grid, warnings):
    grid = [[(c or "").replace("\n", " ").strip() for c in row] for row in grid if any((c or "").strip() for c in row)]
    if len(grid) < 2:
        return []
    if not _is_day_column_grid(grid):
        t = _transpose(grid)
        if _is_day_column_grid(t):
            grid = t
        else:
            return []
    day_rows = [i for i, row in enumerate(grid) if row and day_of(row[0]) is not None]
    slots = _slot_headers(grid, day_rows)
    if not slots:
        warnings.append("No class timings were found in the table header; default 1-hour slots from 09:00 were assumed.")
    entries = []
    width = max(len(r) for r in grid)
    for ri in day_rows:
        row = grid[ri] + [""] * (width - len(grid[ri]))
        day = day_of(row[0])
        col = 1
        while col < width:
            cell = row[col]
            if not cell or FREE_RE.match(cell):
                col += 1
                continue
            span_end = col
            while span_end + 1 < width and row[span_end + 1] == cell:  # merged cell (lab spanning periods)
                span_end += 1
            start_slot, end_slot = slots.get(col), slots.get(span_end)
            if start_slot and start_slot["time"] and end_slot and end_slot["time"]:
                start, end = start_slot["time"][0], end_slot["time"][1]
            else:
                start = f"{9 + col - 1:02d}:00"
                end = f"{9 + span_end:02d}:00"
            if end <= start:
                col = span_end + 1
                continue
            kind = "break" if BREAK_RE.search(cell) else "lab" if LAB_RE.search(cell) else "class"
            label, code, room = _split_cell(cell)
            entries.append({
                "day": day, "start_time": start, "end_time": end, "label": label, "code": code,
                "kind": kind, "room": room, "period": (start_slot or {}).get("period"),
            })
            col = span_end + 1
    return entries


def legend_from_grids(grids):
    """Subject legend tables: rows holding a course code and a longer name (plus optional faculty)."""
    subjects = []
    for grid in grids:
        if not grid or _is_day_column_grid(grid) or (len(grid) > 1 and _is_day_column_grid(_transpose(grid))):
            continue
        header = [(c or "").lower() for c in grid[0]]
        fac_col = next((i for i, h in enumerate(header) if re.search(r"faculty|teacher|staff|instructor|lecturer", h)), None)
        name_col = next((i for i, h in enumerate(header) if re.search(r"subject|course|title|name", h)), None)
        abbr_col = next((i for i, h in enumerate(header) if re.search(r"abbr|short|acronym", h)), None)
        for row in grid[1:]:
            if not any(row):
                continue
            code = ""
            for c in row:
                m = CODE_RE.search(c or "")
                if m:
                    code = m.group(1).replace(" ", "")
                    break
            name = ""
            if name_col is not None and name_col < len(row):
                name = row[name_col]
            else:
                texts = [c for c in row if c and not CODE_RE.fullmatch(c.strip()) and len(c) > 4 and not c.strip().isdigit()]
                name = max(texts, key=len) if texts else ""
            name = re.sub(r"\s+", " ", name).strip()
            if not name or day_of(name) is not None or (not code and abbr_col is None and name_col is None):
                continue
            faculty = row[fac_col].strip() if fac_col is not None and fac_col < len(row) else ""
            abbr = row[abbr_col].strip() if abbr_col is not None and abbr_col < len(row) else ""
            subjects.append({
                "name": name, "code": code, "faculty": faculty, "abbr": abbr,
                "kind": "lab" if LAB_RE.search(name) else "theory",
            })
    return subjects


def lines_to_grid(lines):
    """Text lines -> grid using '|' / tab / 2+ spaces as cell separators."""
    grid = []
    for line in lines:
        if "|" in line:
            cells = [c.strip() for c in line.split("|")]
        else:
            cells = [c.strip() for c in re.split(r"\t+|\s{2,}", line)]
        cells = [c for c in cells]
        if len([c for c in cells if c]) >= 2:
            grid.append(cells)
    return grid


def ocr_boxes_to_grid(boxes):
    """Lay OCR boxes out as a grid, using the row with the most cells as column anchors."""
    lines = extraction.boxes_to_lines(boxes)
    if not lines:
        return []
    anchor = max(lines, key=len)
    centers = [(b[0] + b[2]) / 2 for b in anchor]
    grid = []
    for line in lines:
        row = [""] * len(centers)
        for b in line:
            cx = (b[0] + b[2]) / 2
            col = min(range(len(centers)), key=lambda i: abs(centers[i] - cx))
            row[col] = (row[col] + " " + b[4]).strip()
        grid.append(row)
    return grid


# ------------------------------------------------------------ main entry --

def _finalize(entries, subjects, text, warnings, method):
    # Map timetable labels to legend subjects (by code, abbreviation or name containment).
    by_key = {}
    for s in subjects:
        for key in (s.get("code"), s.get("abbr"), s.get("name")):
            if key:
                by_key[key.lower()] = s
    for e in entries:
        if e["kind"] == "break":
            continue
        s = by_key.get((e.get("code") or "").lower()) or by_key.get(e["label"].lower())
        if s is None:
            for key, cand in by_key.items():
                if len(key) >= 3 and re.search(r"\b" + re.escape(key) + r"\b", e["label"].lower()):
                    s = cand
                    break
        if s:
            e["subject_name"] = s["name"]
            if not e.get("code"):
                e["code"] = s.get("code", "")
        else:
            e["subject_name"] = re.sub(r"\b(lab|laboratory|practical)\b", "", e["label"], flags=re.I).strip() or e["label"]
            if e["kind"] == "lab":
                e["subject_name"] = e["label"]
    # Subjects: legend first, then any timetable label not covered by it.
    seen = {s["name"].lower() for s in subjects}
    out_subjects = [dict(s) for s in subjects]
    for e in entries:
        if e["kind"] == "break":
            continue
        name = e["subject_name"]
        if name and name.lower() not in seen and len(name) >= 2:
            seen.add(name.lower())
            out_subjects.append({"name": name, "code": e.get("code", ""), "faculty": "",
                                 "kind": "lab" if e["kind"] == "lab" else "theory"})
    for s in out_subjects:
        s.pop("abbr", None)
    entries.sort(key=lambda e: (e["day"], e["start_time"]))
    if not entries:
        warnings.append("No class slots could be read automatically. Add them manually on the next screen.")
    return {
        "semester": detect_semester(text or ""),
        "subjects": out_subjects,
        "entries": entries,
        "warnings": warnings,
        "method": method,
    }


LLM_SCHEMA = llm.obj({
    "semester_number": {"type": ["integer", "null"]},
    "academic_year": llm.STR,
    "subjects": llm.arr(llm.obj({"name": llm.STR, "code": llm.STR, "faculty": llm.STR, "kind": {"type": "string", "enum": ["theory", "lab", "other"]}})),
    "entries": llm.arr(llm.obj({
        "day": {"type": "string", "enum": DAY_NAMES},
        "start_time": llm.STR, "end_time": llm.STR, "label": llm.STR, "code": llm.STR,
        "kind": {"type": "string", "enum": ["class", "lab", "break", "other"]}, "room": llm.STR,
    })),
})


def _llm_parse(text, image=None):
    prompt = (
        "Extract this college timetable. Times must be 24-hour HH:MM. One entry per class slot per day "
        "(a lab spanning several periods is ONE entry). Include breaks/lunch as kind=break. Use subject codes when "
        "printed. List every subject (with faculty when a legend gives it). Leave unknown strings empty.\n\n"
    )
    if text:
        prompt += "Timetable text:\n" + text[:20000]
    data = llm.complete_json(
        "You convert college timetables into structured data. Never invent classes that are not present.",
        prompt, LLM_SCHEMA, images=[image] if image else None,
    )
    entries = []
    for e in data.get("entries", []):
        day = DAY_NAMES.index(e["day"]) if e.get("day") in DAY_NAMES else None
        st, et = e.get("start_time", ""), e.get("end_time", "")
        if day is None or not re.fullmatch(r"\d{2}:\d{2}", st or "") or not re.fullmatch(r"\d{2}:\d{2}", et or "") or et <= st:
            continue
        entries.append({"day": day, "start_time": st, "end_time": et, "label": e.get("label", "").strip(),
                        "code": e.get("code", "").strip(), "kind": e.get("kind", "class"), "room": e.get("room", ""),
                        "period": None})
    subjects = [{"name": s["name"].strip(), "code": s.get("code", "").strip(), "faculty": s.get("faculty", "").strip(),
                 "kind": s.get("kind", "theory"), "abbr": ""} for s in data.get("subjects", []) if s.get("name", "").strip()]
    sem_text = ""
    if data.get("semester_number"):
        sem_text += f" semester {data['semester_number']} "
    if data.get("academic_year"):
        sem_text += f" {data['academic_year']} "
    return entries, subjects, sem_text


def parse_timetable(data, ext):
    warnings = []
    text, grids, method, image = "", [], "text", None
    if ext == "docx":
        grids = extraction.docx_tables(data)
        text = extraction.docx_text(data)
        method = "table"
    elif ext == "pdf":
        pages, ocr_used = extraction.extract_pages(data, "pdf")
        text = "\n".join(p["text"] for p in pages)
        grids = extraction.pdf_tables(data)
        method = "table" if grids else ("ocr" if ocr_used else "text")
        if not grids and ocr_used:
            try:
                import pymupdf

                doc = pymupdf.open(stream=data, filetype="pdf")
                png = doc[0].get_pixmap(dpi=200).tobytes("png")
                grids = [ocr_boxes_to_grid(extraction.ocr_boxes(png))]
                image = (png, "image/png")
            except Exception:
                pass
    elif ext in extraction.IMAGE_EXTS:
        boxes = extraction.ocr_boxes(data)
        grids = [ocr_boxes_to_grid(boxes)] if boxes else []
        text = "\n".join("  ".join(b[4] for b in line) for line in extraction.boxes_to_lines(boxes))
        method = "ocr"
        image = (data, extraction.MEDIA_TYPES[ext])
        if not boxes and not llm.available():
            warnings.append("Text could not be read from this image (no OCR engine available). Enter the timetable manually.")
    else:  # txt
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("latin-1", errors="ignore")
    if text and not grids:
        grids = [lines_to_grid(text.splitlines())]

    entries = []
    for grid in grids:
        if grid:
            entries.extend(grid_to_entries(grid, warnings))
    subjects = legend_from_grids(grids)

    # De-duplicate (a PDF table can be detected twice).
    uniq, seen = [], set()
    for e in entries:
        key = (e["day"], e["start_time"], e["label"].lower())
        if key not in seen:
            seen.add(key)
            uniq.append(e)
    entries = uniq

    if llm.available() and (len(entries) < 4 or method == "ocr"):
        try:
            l_entries, l_subjects, sem_text = _llm_parse(text, image)
            if len(l_entries) > len(entries):
                entries, subjects, method = l_entries, l_subjects or subjects, "llm"
                text = sem_text + "\n" + text
                warnings = [w for w in warnings if "default 1-hour" not in w]
        except llm.LLMError:
            warnings.append("The AI parser was unavailable, so only the built-in parser was used.")
    return _finalize(entries, subjects, text, list(dict.fromkeys(warnings)), method)
