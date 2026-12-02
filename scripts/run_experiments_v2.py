"""
Measurements of the redesigned ALIP (semester-aware workflow). Everything runs the product's real code
(backend/services/*, the FastAPI app through TestClient) on a temporary database; nothing here models the code.

    venv\\Scripts\\python.exe scripts\\run_experiments_v2.py      # writes experiments/results_v2.json

Experiments
  1. syllabus parser      8 hand-labelled syllabi (scripts/syllabus_fixtures.py) vs the v1 heading detector
  2. timetable parser     6 generated timetables with known answers (DOCX grid with merged lab + legend, text with
                          pipes, days-as-columns, 12-hour PDF table, PNG image via OCR, DOCX with period header row)
  3. scoped retrieval     the 72-question notes corpus loaded as 6 subjects x 6 topics; questions asked from the
                          semester (no scope), the subject page and the topic page
  4. tutor (offline)      answer-key recall in scope, and refusals on 12 off-topic questions
  5. lessons/resources    36 topics x 6 levels: grounding fidelity (every lesson sentence copied from the notes),
                          sections produced, build time cold vs cached
  6. planner invariants   400 random learning states x budgets: time budget, max tasks, per-subject cap, priority order
  7. API latency          main endpoints, populated account, 30 calls each
"""
import io
import json
import os
import random
import re
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

_TMP = tempfile.mkdtemp(prefix="alip_exp_")
from config import Config  # noqa: E402

Config.DATABASE = os.path.join(_TMP, "exp.db")
Config.UPLOAD_FOLDER = os.path.join(_TMP, "uploads")
Config.ANTHROPIC_API_KEY = ""

from fastapi.testclient import TestClient  # noqa: E402

from backend.database import connect  # noqa: E402
from backend.main import app  # noqa: E402
from backend.services import learning, planner, retrieval, syllabus_parser, timetable_parser  # noqa: E402
from eval_questions import CORPUS, QUESTIONS, norm, subject_file  # noqa: E402
from run_experiments import OFF_TOPIC  # noqa: E402
from syllabus_fixtures import FIXTURES  # noqa: E402
from utils.text_extraction import SUBJECT_HINT_PATTERNS  # noqa: E402

OUT = os.path.join(ROOT, "experiments", "results_v2.json")
random.seed(7)


def ms(xs):
    xs = sorted(xs)
    return {"median": round(statistics.median(xs), 1), "p95": round(xs[min(len(xs) - 1, int(0.95 * len(xs)))], 1)}


def n(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def prf(pred, gold):
    pred, gold = set(pred), set(gold)
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 4), round(r, 4), round(f, 4), tp, len(pred), len(gold)


# ===================================================================== 1. syllabus

def docx_bytes(text):
    import docx
    d = docx.Document()
    for line in text.splitlines():
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def exp_syllabus():
    from backend.services import extraction
    rows, tot = [], {"units_gold": 0, "units_found": 0, "unit_title_ok": 0, "items": [0, 0, 0], "pairs": [0, 0, 0], "v1_units": 0}
    for fx in FIXTURES:
        text = fx["text"]
        if fx["format"] == "docx":
            text = "\n".join(p["text"] for p in extraction.extract_pages(docx_bytes(fx["text"]), "docx")[0])
        t0 = time.perf_counter()
        res = syllabus_parser.heuristic_parse(text, fx["subject"])
        dt = (time.perf_counter() - t0) * 1000
        units = res["units"]
        gold = fx["expected"]
        pred_items = {n(t["title"]) for u in units for t in u["topics"]} | {n(s) for u in units for t in u["topics"] for s in t["subtopics"]}
        gold_items = {n(t) for _, ts in gold for t, _ in ts} | {n(s) for _, ts in gold for _, ss in ts for s in ss}
        pred_pairs = {(n(t["title"]), n(s)) for u in units for t in u["topics"] for s in t["subtopics"]}
        gold_pairs = {(n(t), n(s)) for _, ts in gold for t, ss in ts for s in ss}
        title_ok = sum(1 for (gt, _), u in zip(gold, units) if n(gt) == n(u["title"]))
        ip, ir, if1, itp, ipn, ign = prf(pred_items, gold_items)
        pp = prf(pred_pairs, gold_pairs)
        # v1 detector: how many of the gold units does it recognise as headings?
        v1_units = min(len(gold), sum(len(re.findall(p_, fx["text"])) for p_ in SUBJECT_HINT_PATTERNS[2:]))
        rows.append({"fixture": fx["name"], "format": fx["format"], "units_gold": len(gold), "units_found": len(units),
                     "unit_titles_correct": title_ok, "item_precision": ip, "item_recall": ir, "item_f1": if1,
                     "hierarchy_pairs": {"precision": pp[0], "recall": pp[1], "f1": pp[2], "gold": pp[5]},
                     "warnings": res["warnings"], "parse_ms": round(dt, 2), "v1_unit_headings_recognised": v1_units,
                     "missed": sorted(gold_items - pred_items)[:8], "extra": sorted(pred_items - gold_items)[:8]})
        tot["units_gold"] += len(gold)
        tot["units_found"] += min(len(units), len(gold)) if len(units) == len(gold) else 0
        tot["unit_title_ok"] += title_ok
        tot["items"][0] += itp
        tot["items"][1] += ipn
        tot["items"][2] += ign
        tot["pairs"][0] += pp[3]
        tot["pairs"][1] += pp[4]
        tot["pairs"][2] += pp[5]
        tot["v1_units"] += v1_units
    ip = tot["items"][0] / tot["items"][1]
    ir = tot["items"][0] / tot["items"][2]
    pp_ = tot["pairs"][0] / tot["pairs"][1] if tot["pairs"][1] else 0
    pr_ = tot["pairs"][0] / tot["pairs"][2]
    return {
        "fixtures": rows,
        "summary": {
            "fixtures": len(FIXTURES), "units_gold": tot["units_gold"],
            "fixtures_with_exact_unit_count": sum(1 for r in rows if r["units_found"] == r["units_gold"]),
            "unit_titles_correct": tot["unit_title_ok"],
            "items_micro": {"precision": round(ip, 4), "recall": round(ir, 4), "f1": round(2 * ip * ir / (ip + ir), 4),
                            "gold": tot["items"][2], "predicted": tot["items"][1]},
            "hierarchy_micro": {"precision": round(pp_, 4), "recall": round(pr_, 4),
                                "f1": round(2 * pp_ * pr_ / (pp_ + pr_), 4) if pp_ + pr_ else 0, "gold_pairs": tot["pairs"][2]},
            "v1_unit_headings_recognised": tot["v1_units"],
            "median_parse_ms": round(statistics.median(r["parse_ms"] for r in rows), 2),
        },
    }


# ==================================================================== 2. timetable

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
SLOTS = [("09:00", "09:50"), ("09:50", "10:40"), ("10:40", "11:00"), ("11:00", "11:50"), ("11:50", "12:40"), ("13:30", "16:00")]
SUBJ = {"CS301": "Data Structures", "CS302": "Operating Systems", "MA303": "Probability and Statistics", "CS304": "Computer Networks",
        "HS305": "Professional Ethics"}
LAB = {"CS351": "Data Structures Lab", "CS352": "Networks Lab"}


def make_week(seed):
    rng = random.Random(seed)
    week = []
    for d in range(5):
        codes = rng.sample(list(SUBJ), 4)
        row = [codes[0], codes[1], "BREAK", codes[2], codes[3], rng.choice(list(LAB))]
        week.append(row)
    return week


def gold_entries(week, slots=SLOTS, days=5):
    out = set()
    for d, row in enumerate(week[:days]):
        for (s, e), cell in zip(slots, row):
            if cell == "BREAK":
                out.add((d, s, e, "break"))
            else:
                out.add((d, s, e, cell))
    return out


def pred_entries(res):
    out = set()
    for e in res["entries"]:
        label = "break" if e["kind"] == "break" else (e.get("code") or e["label"]).replace(" ", "")
        out.add((e["day"], e["start_time"], e["end_time"], label))
    return out


def tt_docx(week):
    import docx
    d = docx.Document()
    d.add_paragraph("II B.Tech II Semester Timetable 2026-27")
    t = d.add_table(rows=6, cols=7)
    head = ["Day"] + [f"{int(s[:2]) if int(s[:2]) <= 12 else int(s[:2]) - 12}:{s[3:]}-{int(e[:2]) if int(e[:2]) <= 12 else int(e[:2]) - 12}:{e[3:]}" for s, e in SLOTS]
    for i, h in enumerate(head):
        t.cell(0, i).text = h
    for r, row in enumerate(week, start=1):
        t.cell(r, 0).text = DAYS[r - 1]
        for c, v in enumerate(row, start=1):
            t.cell(r, c).text = v
    leg = d.add_table(rows=1 + len(SUBJ) + len(LAB), cols=3)
    for c, h in enumerate(["Code", "Subject Name", "Faculty"]):
        leg.cell(0, c).text = h
    for r, (code, name) in enumerate(list(SUBJ.items()) + list(LAB.items()), start=1):
        leg.cell(r, 0).text, leg.cell(r, 1).text, leg.cell(r, 2).text = code, name, f"Faculty {r}"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def tt_docx_period_row(week):
    """Two header rows: roman periods, then times (24-hour); lab spans two merged columns."""
    import docx
    slots = [("09:00", "10:00"), ("10:00", "11:00"), ("11:00", "12:00"), ("12:00", "13:00"), ("14:00", "15:00"), ("15:00", "16:00")]
    d = docx.Document()
    t = d.add_table(rows=7, cols=7)
    for i, h in enumerate(["Day", "I", "II", "III", "IV", "V", "VI"]):
        t.cell(0, i).text = h
    for i, (s, e) in enumerate(slots, start=1):
        t.cell(1, i).text = f"{s}-{e}"
    gold = set()
    for r, row in enumerate(week, start=2):
        t.cell(r, 0).text = DAYS[r - 2]
        cells = [row[0], row[1], row[3], "LUNCH", row[5], row[5]]
        for c, v in enumerate(cells, start=1):
            t.cell(r, c).text = v
        d_ = r - 2
        gold |= {(d_, "09:00", "10:00", row[0]), (d_, "10:00", "11:00", row[1]), (d_, "11:00", "12:00", row[3]),
                 (d_, "12:00", "13:00", "break"), (d_, "14:00", "16:00", row[5])}
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue(), gold


def tt_text(week):
    lines = ["Day | " + " | ".join(f"{s}-{e}" for s, e in SLOTS)]
    for d, row in enumerate(week):
        lines.append(DAYS[d] + " | " + " | ".join(row))
    return "\n".join(lines).encode()


def tt_text_columns(week):
    lines = ["Time | " + " | ".join(DAYS[:5])]
    for i, (s, e) in enumerate(SLOTS):
        lines.append(f"{s}-{e} | " + " | ".join(week[d][i] for d in range(5)))
    return "\n".join(lines).encode()


def tt_pdf(week):
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page(width=842, height=595)
    x0, y0, cw, rh = 30, 60, 110, 40
    head = ["Day"] + [f"{s} - {e}" for s, e in SLOTS]
    rows = [head] + [[DAYS[d]] + week[d] for d in range(5)]
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            rect = pymupdf.Rect(x0 + c * cw, y0 + r * rh, x0 + (c + 1) * cw, y0 + (r + 1) * rh)
            page.draw_rect(rect, color=(0, 0, 0), width=0.8)
            page.insert_textbox(rect + (4, 12, -2, -2), v, fontsize=9)
    return doc.tobytes()


def tt_png(week):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1500, 520), "white")
    dr = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    head = ["Day"] + [f"{s}-{e}" for s, e in SLOTS]
    rows = [head] + [[DAYS[d]] + week[d] for d in range(5)]
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            dr.text((20 + c * 205, 30 + r * 80), v, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def exp_timetable():
    cases = []
    w1, w2, w3, w4, w5, w6 = (make_week(s) for s in range(1, 7))
    cases.append(("docx_grid_legend", "docx", tt_docx(w1), gold_entries(w1)))
    cases.append(("text_pipes", "txt", tt_text(w2), gold_entries(w2)))
    cases.append(("text_days_as_columns", "txt", tt_text_columns(w3), gold_entries(w3)))
    cases.append(("pdf_ruled_table", "pdf", tt_pdf(w4), gold_entries(w4)))
    cases.append(("png_image_ocr", "png", tt_png(w5), gold_entries(w5)))
    data, gold6 = tt_docx_period_row(w6)
    cases.append(("docx_period_and_time_rows_merged_lab", "docx", data, gold6))
    rows, tp, pn, gn = [], 0, 0, 0
    for name, ext, data, gold in cases:
        t0 = time.perf_counter()
        res = timetable_parser.parse_timetable(data, ext)
        dt = (time.perf_counter() - t0) * 1000
        pred = pred_entries(res)
        p, r, f, t, pc, gc = prf(pred, gold)
        tp, pn, gn = tp + t, pn + pc, gn + gc
        subj_names = {s["name"] for s in res["subjects"]}
        rows.append({"case": name, "format": ext, "method": res["method"], "gold_entries": gc, "predicted": pc,
                     "precision": p, "recall": r, "f1": f, "subjects_found": len(subj_names),
                     "legend_names_resolved": sorted(subj_names & set(SUBJ.values()) | subj_names & set(LAB.values())),
                     "semester_detected": res["semester"], "warnings": res["warnings"], "parse_ms": round(dt, 1),
                     "missed": sorted(map(str, gold - pred))[:5], "extra": sorted(map(str, pred - gold))[:5]})
    P, R = tp / pn if pn else 0, tp / gn
    return {"cases": rows, "summary": {"cases": len(cases), "gold_entries": gn, "predicted": pn, "correct": tp,
                                        "precision": round(P, 4), "recall": round(R, 4), "f1": round(2 * P * R / (P + R), 4) if P + R else 0}}


# ============================================== 3-5. scoped retrieval, tutor, lessons

def unit_sections(path):
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"(?m)^Unit (\d+): (.+)$", text)
    subject = re.search(r"(?m)^Subject: (.+)$", text).group(1).strip()
    sections = []
    for i in range(1, len(parts), 3):
        sections.append((parts[i + 1].strip(), parts[i + 2].strip()))
    return subject, sections


def build_account(c):
    """6 subjects (corpus files) x 6 units with one topic each; each article uploaded as that topic's notes."""
    c.post("/api/auth/register", json={"username": "experiment", "password": "Exp#12345"})
    c.post("/api/auth/login", json={"username": "experiment", "password": "Exp#12345"})
    sem = c.post("/api/semesters", json={"name": "Evaluation semester", "number": 5}).json()
    layout, upload_ms = {}, []
    for name in sorted(os.listdir(CORPUS)):
        subject, sections = unit_sections(os.path.join(CORPUS, name))
        subj = c.post("/api/subjects", json={"semester_id": sem["id"], "name": subject}).json()
        units = [{"title": t, "description": "", "hours": None, "topics": [{"title": t, "subtopics": []}]} for t, _ in sections]
        det = c.post(f"/api/subjects/{subj['id']}/structure/apply", json={"units": units, "mode": "replace"}).json()
        topics = []
        for (title, body), unit in zip(sections, det["units"]):
            tid = unit["topics"][0]["id"]
            t0 = time.perf_counter()
            r = c.post("/api/materials", data={"topic_id": str(tid)},
                       files=[("files", (f"{title}.txt", body.encode(), "text/plain"))])
            upload_ms.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 201, r.text
            topics.append({"id": tid, "unit_id": unit["id"], "title": title, "text": body})
        layout[subject] = {"id": subj["id"], "topics": topics}
    return sem, layout, upload_ms


def gold_topic(layout, subject, evidence):
    for t in layout[subject]["topics"]:
        if norm(evidence) in norm(t["text"]):
            return t
    return None


def exp_scoped_retrieval(sem, layout):
    conn = connect()
    uid = conn.execute("SELECT id FROM users WHERE username='experiment'").fetchone()[0]
    scopes = {"semester": [], "subject": [], "topic": []}
    intact = 0
    for subject, qtype, q, ev, ans in QUESTIONS:
        t = gold_topic(layout, subject, ev)
        topic_row = dict(conn.execute("SELECT * FROM topics WHERE id = ?", (t["id"],)).fetchone())
        chunks = conn.execute("SELECT c.text FROM chunks c JOIN documents d ON d.id=c.document_id WHERE d.topic_id=?", (t["id"],)).fetchall()
        intact += any(norm(ev) in norm(c["text"]) for c in chunks)
        runs = {
            "semester": retrieval.retrieve(conn, uid, q, semester_id=sem["id"], k=10)[0],
            "subject": retrieval.retrieve(conn, uid, q, subject_id=layout[subject]["id"], semester_id=sem["id"], k=10, widen=False)[0],
            "topic": retrieval.retrieve(conn, uid, f"{q} {t['title']}", topic=topic_row, k=10, widen=False)[0],
        }
        for scope, res in runs.items():
            rank = next((i for i, r in enumerate(res, 1) if norm(ev) in norm(r["text"])), None)
            scopes[scope].append((qtype, rank))
    conn.close()

    def summ(rs):
        def hit(k):
            return round(sum(1 for _, r in rs if r and r <= k) / len(rs), 4)
        mrr = round(sum(1 / r for _, r in rs if r) / len(rs), 4)
        by = {}
        for typ in ("fact", "definition", "reasoning"):
            sub = [x for x in rs if x[0] == typ]
            by[typ] = {"hit1": round(sum(1 for _, r in sub if r == 1) / len(sub), 4), "hit4": round(sum(1 for _, r in sub if r and r <= 4) / len(sub), 4)}
        return {"hit1": hit(1), "hit3": hit(3), "hit4": hit(4), "hit10": hit(10), "mrr10": mrr, "by_type": by}

    return {"questions": len(QUESTIONS), "evidence_intact_in_topic_chunks": intact, **{k: summ(v) for k, v in scopes.items()}}


def exp_tutor(c, layout):
    in_scope, keys_topic, keys_subject, refused_in = [], 0, 0, 0
    for subject, qtype, q, ev, ans in QUESTIONS:
        t = gold_topic(layout, subject, ev)
        a = c.post("/api/tutor/ask", json={"message": q, "topic_id": t["id"]}).json()
        if a["grounding"] == "none":
            refused_in += 1
        keys_topic += any(k in a["content"].lower() for k in ans)
        b = c.post("/api/tutor/ask", json={"message": q, "subject_id": layout[subject]["id"]}).json()
        keys_subject += any(k in b["content"].lower() for k in ans)
    off_refused, off_rows = 0, []
    subjects = list(layout.values())
    for i, q in enumerate(OFF_TOPIC):
        s = subjects[i % len(subjects)]
        a = c.post("/api/tutor/ask", json={"message": q, "subject_id": s["id"]}).json()
        ok = a["grounding"] == "none"
        off_refused += ok
        t = s["topics"][i % len(s["topics"])]
        b = c.post("/api/tutor/ask", json={"message": q, "topic_id": t["id"]}).json()
        ok_topic = b["grounding"] == "none"
        off_rows.append({"question": q, "refused_subject_page": ok, "refused_topic_page": ok_topic, "widened": a.get("widened", False)})
    off_topic_page = sum(r["refused_topic_page"] for r in off_rows)
    nq = len(QUESTIONS)
    # threshold sweep on the subject page (top-1 cosine within the subject, before any widening)
    conn = connect()
    uid = conn.execute("SELECT id FROM users WHERE username='experiment'").fetchone()[0]
    ins = []
    for subject, _t, q, _ev, _ans in QUESTIONS:
        r, _ = retrieval.retrieve(conn, uid, q, subject_id=layout[subject]["id"], k=1, widen=False, min_sim=0.0)
        ins.append(r[0]["similarity"] if r else 0.0)
    off = []
    for i, q in enumerate(OFF_TOPIC):
        r, _ = retrieval.retrieve(conn, uid, q, subject_id=subjects[i % len(subjects)]["id"], k=1, widen=False, min_sim=0.0)
        off.append(r[0]["similarity"] if r else 0.0)
    conn.close()
    sweep = [{"tau": tau, "in_scope_answerable": round(sum(x >= tau for x in ins) / nq, 4),
              "off_topic_refused": sum(x < tau for x in off)} for tau in (0.04, 0.06, 0.08, 0.10, 0.12, 0.15)]
    return {"in_scope_questions": nq, "in_scope_refused": refused_in,
            "answer_key_in_answer_topic_page": round(keys_topic / nq, 4),
            "answer_key_in_answer_subject_page": round(keys_subject / nq, 4),
            "off_topic_questions": len(OFF_TOPIC), "off_topic_refused": off_refused, "off_topic_refused_topic_page": off_topic_page,
            "thresholds": {"default": retrieval.TUTOR_MIN_SIMILARITY, "own_topic_notes": retrieval.TUTOR_MIN_SIMILARITY_IN_TOPIC, "other_subjects": retrieval.TUTOR_MIN_SIMILARITY_WIDENED},
            "off_topic_detail": off_rows, "threshold_sweep_subject_page": sweep,
            "v1_off_topic_refused": 3}


def sentences_of(section):
    parts = [section.get("body", "")] + list(section.get("items", []))
    out = []
    for p in parts:
        p = re.sub(r"^\*\*.+?\*\* — ", "", p)
        p = p.rstrip("…")
        for s in re.split(r"(?<=[.!?])\s+", p):
            s = s.strip().rstrip("…").strip()
            if len(s) > 20:
                out.append(s)
    return out


def exp_lessons(c, layout):
    cold, warm, rows = [], [], []
    levels = ["standard", "simple", "beginner", "detailed", "exam", "examples"]
    total_sent, verbatim_sent, own_sent, sec_counts, empty = 0, 0, 0, {lv: [] for lv in levels}, 0
    for subject, info in layout.items():
        for t in info["topics"]:
            src = norm(t["text"])
            subject_src = " ".join(norm(x["text"]) for x in info["topics"])
            for lv in levels:
                t0 = time.perf_counter()
                L = c.get(f"/api/topics/{t['id']}/lesson", params={"level": lv}).json()
                cold.append((time.perf_counter() - t0) * 1000)
                t0 = time.perf_counter()
                L2 = c.get(f"/api/topics/{t['id']}/lesson", params={"level": lv}).json()
                warm.append((time.perf_counter() - t0) * 1000)
                assert L2["cached"]
                sec_counts[lv].append(len(L["sections"]))
                empty += not L["sections"]
                for s in L["sections"]:
                    if s["origin"] != "notes":
                        continue
                    for sent in sentences_of(s):
                        total_sent += 1
                        frag = norm(sent)[:60]
                        verbatim_sent += frag in subject_src
                        own_sent += frag in src
    res_rows = {}
    for kind in ("summary", "key_concepts", "flashcards", "mcq", "short_answer", "revision_notes"):
        counts, times = [], []
        for subject, info in layout.items():
            for t in info["topics"]:
                t0 = time.perf_counter()
                r = c.get(f"/api/topics/{t['id']}/resources/{kind}").json()
                times.append((time.perf_counter() - t0) * 1000)
                key = {"summary": "key_points", "key_concepts": "concepts", "flashcards": "cards", "mcq": "questions",
                       "short_answer": "questions", "revision_notes": None}[kind]
                counts.append(len(r.get(key, [])) if key else int(bool(r.get("notes"))))
        res_rows[kind] = {"mean_items": round(statistics.mean(counts), 2), "topics_with_none": sum(1 for x in counts if x == 0),
                          "build_ms": ms(times)}
    conn = connect()
    mcq_ok = mcq_n = 0
    for r in conn.execute("SELECT content FROM generated_resources WHERE kind='mcq'"):
        for q in json.loads(r["content"]).get("questions", []):
            mcq_n += 1
            mcq_ok += len(q["options"]) == 4 and len(set(q["options"])) == 4 and 0 <= q["answer_index"] < 4
    conn.close()
    return {"topics": sum(len(i["topics"]) for i in layout.values()), "levels": levels,
            "lessons_built": len(cold), "lessons_without_sections": empty,
            "note_sentences_checked": total_sent, "note_sentences_found_verbatim_in_subject_notes": verbatim_sent, "note_sentences_from_the_topic_own_notes": own_sent,
            "grounding_fidelity": round(verbatim_sent / total_sent, 4) if total_sent else None,
            "mean_sections_by_level": {lv: round(statistics.mean(v), 2) for lv, v in sec_counts.items()},
            "lesson_ms_cold": ms(cold), "lesson_ms_cached": ms(warm), "resources": res_rows,
            "mcq_structurally_valid": f"{mcq_ok}/{mcq_n}"}


# ===================================================================== 6. planner

def exp_planner(c, sem, layout):
    conn = connect()
    uid = conn.execute("SELECT id FROM users WHERE username='experiment'").fetchone()[0]
    topic_ids = [t["id"] for info in layout.values() for t in info["topics"]]
    subj_of = {t["id"]: info["id"] for info in layout.values() for t in info["topics"]}
    from datetime import date, timedelta
    today = date(2026, 12, 1)
    checks = {"plans": 0, "within_budget": 0, "within_max_tasks": 0, "per_subject_cap": 0, "confused_first": 0, "confused_cases": 0,
              "exam_subject_first": 0, "exam_cases": 0, "empty_when_budget_zero": 0, "zero_budget_cases": 0}
    gen_ms = []
    for trial in range(400):
        rng = random.Random(trial)
        conn.execute("DELETE FROM topic_progress WHERE user_id=?", (uid,))
        conn.execute("DELETE FROM revision_schedule WHERE user_id=?", (uid,))
        conn.execute("DELETE FROM study_tasks WHERE user_id=?", (uid,))
        conn.execute("DELETE FROM study_plans WHERE user_id=?", (uid,))
        conn.execute("DELETE FROM exams WHERE user_id=?", (uid,))
        for tid in topic_ids:
            st = rng.choices(planner.STATUSES, weights=[5, 2, 3, 1, 1])[0]
            conn.execute("INSERT INTO topic_progress (topic_id, user_id, status, updated_at) VALUES (?,?,?,?)", (tid, uid, st, "x"))
        exam_subject = None
        if rng.random() < 0.5:
            exam_subject = rng.choice(list(layout.values()))["id"]
            conn.execute("INSERT INTO exams (user_id, semester_id, subject_id, title, exam_date, created_at) VALUES (?,?,?,?,?,?)",
                         (uid, sem["id"], exam_subject, "Mid", (today + timedelta(days=rng.randint(1, 10))).isoformat(), "x"))
        budget = rng.choice([0, 30, 60, 90, 120, 180, 240])
        max_tasks = rng.choice([3, 5, 8])
        conn.execute("UPDATE study_preferences SET weekday_minutes=?, max_tasks=? WHERE user_id=?", (json.dumps([budget] * 7), max_tasks, uid))
        conn.commit()
        t0 = time.perf_counter()
        planner.generate_plan(conn, uid, today, today, regenerate=True)
        gen_ms.append((time.perf_counter() - t0) * 1000)
        tasks = planner.tasks_for(conn, uid, today)
        checks["plans"] += 1
        minutes = sum(t["est_minutes"] for t in tasks)
        checks["within_budget"] += minutes <= budget + 10 or len(tasks) <= 1 and budget > 0
        checks["within_max_tasks"] += len(tasks) <= max_tasks
        per = {}
        for t in tasks:
            per[t["subject_id"]] = per.get(t["subject_id"], 0) + 1
        checks["per_subject_cap"] += all(v <= 2 for v in per.values())
        if budget == 0:
            checks["zero_budget_cases"] += 1
            checks["empty_when_budget_zero"] += not tasks
            continue
        statuses = {r[0]: r[1] for r in conn.execute("SELECT topic_id, status FROM topic_progress WHERE user_id=?", (uid,))}
        if tasks and any(s == "confused" for s in statuses.values()) and not exam_subject:
            checks["confused_cases"] += 1
            checks["confused_first"] += statuses[tasks[0]["topic_id"]] == "confused"
        if tasks and exam_subject:
            checks["exam_cases"] += 1
            checks["exam_subject_first"] += subj_of[tasks[0]["topic_id"]] == exam_subject
    # spaced revision ladder
    ladder = []
    tid = topic_ids[0]
    d = today
    planner.set_status(conn, uid, tid, "understood", "manual", "x", d)
    for rating in ["good", "good", "easy", "hard", "again", "good"]:
        res = planner.review(conn, uid, tid, rating, d)
        ladder.append({"rating": rating, "reviewed_on": d.isoformat(), "next_due": res["due_date"], "interval_days": res["interval_days"]})
        d = planner.parse_date(res["due_date"])
    conn.commit()
    conn.close()
    rate = {k: checks[k] for k in checks}
    return {"checks": rate, "generate_ms": ms(gen_ms), "revision_ladder_example": ladder}


# ==================================================================== 7. latency

def exp_latency(c, layout):
    t = layout["Database Systems"]["topics"][0]
    s = layout["Database Systems"]["id"]
    calls = {
        "GET /api/dashboard": lambda: c.get("/api/dashboard"),
        "GET /api/planner": lambda: c.get("/api/planner"),
        "GET /api/subjects/{id}": lambda: c.get(f"/api/subjects/{s}"),
        "GET /api/topics/{id}": lambda: c.get(f"/api/topics/{t['id']}"),
        "GET /api/topics/{id}/lesson (cached)": lambda: c.get(f"/api/topics/{t['id']}/lesson"),
        "GET /api/topics/{id}/resources/flashcards (cached)": lambda: c.get(f"/api/topics/{t['id']}/resources/flashcards"),
        "POST /api/tutor/ask (topic)": lambda: c.post("/api/tutor/ask", json={"message": "What is normalization?", "topic_id": t["id"]}),
        "GET /api/revision": lambda: c.get("/api/revision"),
        "GET /api/progress": lambda: c.get("/api/progress"),
        "GET /api/materials?subject": lambda: c.get("/api/materials", params={"subject_id": s}),
    }
    out = {}
    for name, fn in calls.items():
        fn()
        xs = []
        for _ in range(30):
            t0 = time.perf_counter()
            r = fn()
            xs.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200, (name, r.status_code, r.text[:200])
        out[name] = ms(xs)
    return out


def code_stats():
    def count(paths, exts):
        files, lines = 0, 0
        for base in paths:
            for dp, dn, fn in os.walk(os.path.join(ROOT, base)):
                dn[:] = [x for x in dn if x not in ("node_modules", "dist", "__pycache__")]
                for f in fn:
                    if f.endswith(exts):
                        files += 1
                        lines += sum(1 for _ in open(os.path.join(dp, f), encoding="utf-8", errors="ignore"))
        return files, lines
    conn = connect()
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    conn.close()
    routes = [r for r in app.routes if getattr(r, "path", "").startswith("/api")]
    eps = sum(len(getattr(r, "methods", []) - {"HEAD", "OPTIONS"}) for r in routes)
    b = count(["backend"], (".py",))
    f = count(["frontend/src"], (".ts", ".tsx"))
    t = count(["tests"], (".py",))
    return {"backend_py_files": b[0], "backend_py_lines": b[1], "frontend_ts_files": f[0], "frontend_ts_lines": f[1],
            "test_files": t[0], "test_lines": t[1], "tables": len(tables), "table_names": tables, "api_endpoints": eps}


def main():
    t_all = time.time()
    results = {"measured_on": time.strftime("%Y-%m-%d"), "llm": "disabled (no API key): offline engines measured"}
    results["syllabus"] = exp_syllabus()
    print("syllabus", results["syllabus"]["summary"])
    results["timetable"] = exp_timetable()
    print("timetable", results["timetable"]["summary"])
    with TestClient(app) as c:
        sem, layout, up = build_account(c)
        results["ingestion"] = {"materials": len(up), "upload_and_process_ms": ms(up)}
        conn = connect()
        results["ingestion"]["chunks"] = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        results["ingestion"]["mean_chunk_words"] = round(conn.execute("SELECT AVG(LENGTH(text) - LENGTH(REPLACE(text, ' ', '')) + 1) FROM chunks").fetchone()[0], 1)
        conn.close()
        results["scoped_retrieval"] = exp_scoped_retrieval(sem, layout)
        print("retrieval", {k: v for k, v in results["scoped_retrieval"].items() if k in ("semester", "subject", "topic")})
        results["tutor"] = exp_tutor(c, layout)
        print("tutor", {k: v for k, v in results["tutor"].items() if k != "off_topic_detail"})
        results["lessons"] = exp_lessons(c, layout)
        print("lessons", {k: v for k, v in results["lessons"].items() if k != "resources"})
        results["planner"] = exp_planner(c, sem, layout)
        print("planner", results["planner"]["checks"])
        results["latency"] = exp_latency(c, layout)
        print("latency", results["latency"])
    results["code"] = code_stats()
    results["runtime_s"] = round(time.time() - t_all, 1)
    json.dump(results, open(OUT, "w", encoding="utf-8"), indent=1)
    print("wrote", OUT, results["runtime_s"], "s")


if __name__ == "__main__":
    main()
