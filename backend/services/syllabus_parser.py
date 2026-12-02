"""
Syllabus -> editable academic structure (Subject -> Unit -> Topic -> Subtopic).

Handles the common shapes of university syllabi:
  * "UNIT - I  Introduction: a, b, c. Relational Model: d, e."   (heading + comma lists)
  * "UNIT I" on its own line with the title on the next line
  * Module / Chapter / Part numbering, roman or arabic, with or without hours "(10 Hours)"
  * Several courses in one file (unit numbering restarts) - the block that names this subject is used
  * Text books / references / outcomes sections are kept out of the topic list
It never assumes the document is clean; the result is always a draft that the student edits before saving.
"""
import re

from backend.services import llm

UNIT_HEAD = re.compile(
    r"^\s*(?:[-*•]\s*)?(unit|module|chapter|part|block)\s*[-–—:.]?\s*([ivxl]{1,5}|\d{1,2})\b\s*[-–—:.)]*\s*(.*)$",
    re.I,
)
STOP_HEAD = re.compile(
    r"^\s*(text\s*books?|reference\s*books?|references|suggested\s*readings?|web\s*(?:references|resources|links)|"
    r"e[-\s]?resources|course\s*outcomes?|cos?\b|course\s*objectives?|objectives|outcomes|mapping|"
    r"list\s*of\s*(?:experiments|programs)|assessment|evaluation|question\s*paper)\b",
    re.I,
)
OBJ_HEAD = re.compile(r"^\s*(course\s*objectives?|objectives|course\s*outcomes?|outcomes)\b", re.I)
HOURS = re.compile(r"[\(\[]?\s*(\d{1,2})\s*(?:hours|hrs|hr|periods|lectures|l)\b\.?\s*[\)\]]?", re.I)
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}


def _num(token):
    t = token.lower()
    return ROMAN.get(t) or (int(t) if t.isdigit() else None)


def _strip_hours(text):
    hours = None
    m = HOURS.search(text)
    if m:
        hours = float(m.group(1))
        text = (text[: m.start()] + text[m.end():]).strip()
    return text, hours


def _split_top_level(text, seps):
    """Split on separators that are not inside parentheses/brackets."""
    out, depth, buf = [], 0, []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        matched = None
        if depth == 0:
            for sep in seps:
                if text.startswith(sep, i):
                    matched = sep
                    break
        if matched:
            out.append("".join(buf))
            buf = []
            i += len(matched)
            continue
        buf.append(ch)
        i += 1
    out.append("".join(buf))
    return [s.strip() for s in out if s.strip()]


def _clean_title(t):
    t = re.sub(r"^\s*(?:[-*•▪◦●]|\d{1,2}[.)]|[a-z][.)])\s+", "", t)
    t = re.sub(r"\s+", " ", t).strip(" .;:,-–—")
    if t and t[0].islower():
        t = t[0].upper() + t[1:]
    return t


def _valid_topic(t):
    return 2 < len(t) <= 160 and re.search(r"[A-Za-z]{2}", t) and not re.fullmatch(r"(?i)(and|or|etc|the)", t)


def parse_unit_body(body):
    """Body text of one unit -> topics [{title, subtopics:[...]}]."""
    body = re.sub(r"\s*\n\s*", "\n", body).strip()
    topics = []
    # Bullet/numbered lines are explicit topics; otherwise treat the body as running text.
    lines = [line for line in body.split("\n") if line.strip()]
    bulleted = sum(1 for line in lines if re.match(r"^\s*(?:[-*•▪◦●]|\d{1,2}[.)])\s+", line))
    if bulleted >= max(2, len(lines) // 2):
        segments = lines
    else:
        running = " ".join(lines)
        segments = _split_top_level(running, [". ", "; ", ".\n"])
    for seg in segments:
        seg = seg.strip().rstrip(".")
        if not seg:
            continue
        head, rest = None, None
        m = re.match(r"^([^:–—]{3,80}?)\s*(?::|–|—|\s-\s)\s*(.+)$", seg)
        if m and "," in m.group(2) or (m and len(m.group(2)) > 3 and len(m.group(1).split()) <= 8):
            head, rest = m.group(1), m.group(2)
        if head:
            subs = [_clean_title(s) for s in _split_top_level(rest, [",", ";"]) if s]
            subs = [s for s in subs if _valid_topic(s)]
            title = _clean_title(head)
            if _valid_topic(title):
                topics.append({"title": title, "subtopics": subs})
            continue
        parts = [_clean_title(s) for s in _split_top_level(seg, [",", ";"])]
        for p in parts:
            if _valid_topic(p):
                topics.append({"title": p, "subtopics": []})
    # merge duplicates, keep order
    seen, out = set(), []
    for t in topics:
        key = t["title"].lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out[:40]


def _find_units(lines):
    """Return list of (line_index, number, inline_title)."""
    found = []
    for i, line in enumerate(lines):
        m = UNIT_HEAD.match(line)
        if not m:
            continue
        n = _num(m.group(2))
        if n is None or n > 12:
            continue
        found.append((i, n, m.group(3).strip()))
    return found


def _blocks_by_restart(units):
    """Split unit headings into blocks whenever numbering restarts at 1 (several courses in one file)."""
    blocks, cur = [], []
    for u in units:
        if cur and u[1] <= cur[-1][1] and u[1] == 1:
            blocks.append(cur)
            cur = []
        cur.append(u)
    if cur:
        blocks.append(cur)
    return blocks


def detect_subject_details(text):
    info = {}
    m = re.search(r"(?im)^\s*(?:course|subject|paper)\s*(?:title|name)?\s*[:\-–]\s*(.+)$", text)
    if m:
        info["name"] = m.group(1).strip()[:120]
    m = re.search(r"(?i)\b(?:course|subject|paper)\s*code\s*[:\-–]?\s*([A-Z0-9]{2,6}\s?-?\d{2,4}[A-Z]?)", text)
    if m:
        info["code"] = m.group(1).replace(" ", "")
    m = re.search(r"(?i)\bcredits?\s*[:\-–]?\s*(\d(?:\.\d)?)\b", text)
    if m:
        info["credits"] = float(m.group(1))
    else:
        m = re.search(r"(?i)\bL\s*T\s*P\s*C\b[^\d]{0,20}(\d)\s+(\d)\s+(\d)\s+(\d(?:\.\d)?)", text)
        if m:
            info["credits"] = float(m.group(4))
    return info


def _objectives(lines):
    out, capture = [], False
    for line in lines:
        if OBJ_HEAD.match(line):
            capture = True
            continue
        if capture:
            if UNIT_HEAD.match(line) or (STOP_HEAD.match(line) and not OBJ_HEAD.match(line)):
                capture = False
                continue
            t = _clean_title(line)
            if len(t) > 8:
                out.append(t)
        if len(out) >= 8:
            break
    return out


def _concepts(topics, limit=10):
    terms = []
    for u in topics:
        for t in u["topics"]:
            terms.append(t["title"])
    terms.sort(key=lambda s: (-len(s.split()) if len(s.split()) <= 4 else 0, s))
    return [t for t in terms if 1 <= len(t.split()) <= 5][:limit]


def heuristic_parse(text, subject_name="", subject_code=""):
    lines = [ln.rstrip() for ln in text.replace("\r", "").split("\n")]
    warnings = []
    units = _find_units(lines)
    blocks = _blocks_by_restart(units) if units else []
    chosen = blocks[0] if blocks else []
    if len(blocks) > 1:
        needles = [n.lower() for n in (subject_name, subject_code) if n]
        for block in blocks:
            start = block[0][0]
            context = "\n".join(lines[max(0, start - 40): start]).lower()
            if any(n in context for n in needles):
                chosen = block
                break
        warnings.append(
            f"This file seems to contain {len(blocks)} courses. The section that matches this subject was used"
            + ("" if chosen is not blocks[0] or not subject_name else " (no name match - the first course was used)")
            + "."
        )
    result_units = []
    if chosen:
        block_end_limit = len(lines)
        next_block = blocks[blocks.index(chosen) + 1] if blocks.index(chosen) + 1 < len(blocks) else None
        if next_block:
            block_end_limit = max(chosen[-1][0] + 1, next_block[0][0] - 1)
        for idx, (li, n, inline) in enumerate(chosen):
            end = chosen[idx + 1][0] if idx + 1 < len(chosen) else block_end_limit
            body_lines = []
            for line in lines[li + 1: end]:
                if STOP_HEAD.match(line):
                    break
                body_lines.append(line)
            title, hours = _strip_hours(inline)
            body = "\n".join(body_lines)
            if not title or len(title) < 3:
                # title on the next non-empty short line
                for j, bl in enumerate(body_lines):
                    if bl.strip():
                        cand, h2 = _strip_hours(bl.strip())
                        if len(cand) <= 80 and not re.search(r"[,;]", cand):
                            title, hours = cand, hours or h2
                            body = "\n".join(body_lines[j + 1:])
                        break
            elif ":" in title and len(title) > 60:
                head, _, tail = title.partition(":")
                title, body = head, tail + "\n" + body
            body, h3 = _strip_hours(body)
            hours = hours or h3
            title = _clean_title(title) or f"Unit {n}"
            topics = parse_unit_body(body)
            if not topics and title and len(title) > 60:
                topics = parse_unit_body(title)
                title = f"Unit {n}"
            if re.fullmatch(r"Unit \d+", title) and topics:
                title = ", ".join(t["title"] for t in topics[:2])[:80]
            result_units.append({
                "number": n, "title": title, "description": re.sub(r"\s+", " ", body).strip()[:1200],
                "hours": hours, "topics": topics,
            })
    else:
        warnings.append("No 'Unit' or 'Module' headings were found, so all topics were placed in one unit. "
                        "Split them into units on the review screen.")
        body_lines = []
        for line in lines:
            if STOP_HEAD.match(line) and body_lines:
                break
            body_lines.append(line)
        topics = parse_unit_body("\n".join(body_lines))
        if topics:
            result_units.append({"number": 1, "title": "Syllabus", "description": "", "hours": None, "topics": topics})
    empty = [u["title"] for u in result_units if not u["topics"]]
    if empty:
        warnings.append(f"No topics were recognised in: {', '.join(empty[:5])}. Add them manually.")
    return {
        "subject": detect_subject_details(text),
        "objectives": _objectives(lines),
        "units": result_units,
        "concepts": _concepts(result_units),
        "warnings": warnings,
        "method": "heuristic",
    }


LLM_SCHEMA = llm.obj({
    "subject_name": llm.STR,
    "subject_code": llm.STR,
    "credits": {"type": ["number", "null"]},
    "objectives": llm.arr(llm.STR),
    "units": llm.arr(llm.obj({
        "title": llm.STR,
        "description": llm.STR,
        "hours": {"type": ["number", "null"]},
        "topics": llm.arr(llm.obj({"title": llm.STR, "subtopics": llm.arr(llm.STR)})),
    })),
    "important_concepts": llm.arr(llm.STR),
})


def llm_parse(text, subject_name="", subject_code=""):
    data = llm.complete_json(
        "You turn university syllabi into a clean Unit -> Topic -> Subtopic outline. Use only content present in "
        "the syllabus; never add topics that are not listed. Exclude textbooks, references and course outcomes.",
        (f"The student's subject is '{subject_name}' {('(' + subject_code + ')') if subject_code else ''}. "
         "If the document has several courses, use only that course.\n\nSyllabus:\n" + text[:60000]),
        LLM_SCHEMA,
        max_tokens=12000,
    )
    units = []
    for i, u in enumerate(data.get("units", []), start=1):
        topics = [{"title": _clean_title(t["title"]), "subtopics": [_clean_title(s) for s in t.get("subtopics", []) if s.strip()]}
                  for t in u.get("topics", []) if t.get("title", "").strip()]
        units.append({"number": i, "title": _clean_title(u.get("title", "")) or f"Unit {i}",
                      "description": u.get("description", "")[:1200], "hours": u.get("hours"), "topics": topics})
    subject = {k: v for k, v in {"name": data.get("subject_name"), "code": data.get("subject_code"),
                                 "credits": data.get("credits")}.items() if v}
    return {"subject": subject, "objectives": data.get("objectives", [])[:8], "units": units,
            "concepts": data.get("important_concepts", [])[:12], "warnings": [], "method": "llm"}


def parse_syllabus(text, subject_name="", subject_code=""):
    text = text or ""
    result = heuristic_parse(text, subject_name, subject_code)
    if llm.available():
        try:
            ai = llm_parse(text, subject_name, subject_code)
            if sum(len(u["topics"]) for u in ai["units"]) >= sum(len(u["topics"]) for u in result["units"]) * 0.6 and ai["units"]:
                ai["warnings"] = [w for w in result["warnings"] if "courses" in w]
                return ai
        except llm.LLMError:
            result["warnings"].append("The AI parser was unavailable, so the built-in parser was used.")
    if not result["units"]:
        result["warnings"].append("No structure could be extracted from this file. Add units and topics manually.")
    return result
