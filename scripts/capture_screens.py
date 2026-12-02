"""
Captures every screen of the redesigned ALIP with real data into docs/screenshots/ (1440x900, plus phone/tablet).

Needs a scratch backend and the frontend running (never point this at your real database):
    venv\\Scripts\\python scripts\\serve_scratch.py --data <empty dir> --port 8301
    cd frontend && npm run dev
    python scripts/capture_screens.py --db <empty dir>\\app.db

What it puts in the account (all through the real API unless noted):
  * semester "III B.Tech I Semester", timetable imported from a generated DOCX timetable (parsed by the app)
  * four subjects whose syllabi are imported through the syllabus parser; each topic gets its notes
    (the matching article of the evaluation corpus, experiments/corpus) uploaded to it
  * exams, study preferences, practice quizzes, tutor questions and status changes through the API
  * SIMULATED HISTORY (direct insert into the scratch database, see `simulate_history`): 14 days of past study
    sessions and the matching activity events, so the progress chart is not empty. This is disclosed in REPORT_FACTS.
Also reports console errors, page errors and failed requests.
"""
import json
import os
import re
import sqlite3
import sys
import tempfile
from datetime import date, datetime, timedelta

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
BASE = os.environ.get("APP_URL", "http://localhost:5301")
OUT = os.path.join(ROOT, "docs", "screenshots")
CORPUS = os.path.join(ROOT, "experiments", "corpus")
DB = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else None
TODAY = date.today()
problems = []

SUBJECTS = [
    ("Data Structures", "CS3101", "01_Data_Structures.txt", [
        ("Linear Data Structures", ["Stack (abstract data type)", "Queue (abstract data type)", "Linked list"]),
        ("Trees and Hashing", ["Binary search tree", "Hash table", "Heap (data structure)"])]),
    ("Operating Systems", "CS3102", "02_Operating_Systems.txt", [
        ("Process Management", ["Scheduling (computing)", "Thread (computing)", "Semaphore (programming)", "Deadlock (computer science)"]),
        ("Memory Management", ["Memory paging", "Virtual memory"])]),
    ("Database Management Systems", "CS3103", "03_Database_Systems.txt", [
        ("Relational Model and Design", ["Relational model", "Database normalization"]),
        ("Transactions", ["ACID", "Concurrency control"]),
        ("Storage and Indexing", ["B-tree", "Database index"])]),
    ("Computer Networks", "CS3104", "04_Computer_Networks.txt", [
        ("Network Models", ["OSI model", "Transmission Control Protocol"]),
        ("Network Services", ["Domain Name System", "Dynamic Host Configuration Protocol", "Routing", "Network congestion"])]),
]
SUBTOPICS = {
    "Stack (abstract data type)": ["Push and pop", "Array implementation", "Applications of stacks"],
    "Database normalization": ["First normal form", "Second normal form", "Third normal form", "BCNF"],
    "Deadlock (computer science)": ["Necessary conditions", "Deadlock prevention", "Deadlock avoidance"],
}


def sections(fname):
    text = open(os.path.join(CORPUS, fname), encoding="utf-8").read()
    parts = re.split(r"(?m)^Unit \d+: (.+)$", text)
    return {parts[i].strip(): parts[i + 1].strip() for i in range(1, len(parts), 2)}


def syllabus_text(name, code, units):
    lines = [f"Course Title: {name}", f"Course Code: {code}        L T P C 3 0 0 3", ""]
    roman = ["I", "II", "III", "IV", "V"]
    for i, (title, topics) in enumerate(units):
        lines.append(f"UNIT - {roman[i]}")
        lines.append(title)
        lines.append("; ".join(t if t not in SUBTOPICS else f"{t}: {', '.join(SUBTOPICS[t])}" for t in topics) + ".")
        lines.append("")
    lines += ["Text Books:", "1. Standard textbook for the course."]
    return "\n".join(lines)


# ------------------------------------------------------------------ helpers

def watch(page, label):
    page.on("console", lambda m: m.type == "error" and problems.append(f"[{label}] console: {m.text}"))
    page.on("pageerror", lambda e: problems.append(f"[{label}] page error: {e}"))
    page.on("response", lambda r: r.status >= 400 and r.status not in (401,) and problems.append(f"[{label}] HTTP {r.status} {r.request.method} {r.url}"))


def settle(page, ms=1200):
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(ms)


def shot(page, name, full=False):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f"{name}.png")
    page.screenshot(path=path, full_page=full)
    print("saved", name)


def api(ctx, method, path, **kw):
    r = getattr(ctx.request, method)(f"{BASE}/api{path}", **kw)
    if not r.ok:
        raise RuntimeError(f"{method} {path} -> {r.status}: {r.text()[:300]}")
    return r.json()


def tt_docx_bytes():
    from run_experiments_v2 import SLOTS, DAYS, make_week  # same generator as the evaluation
    import docx
    import io
    names = {"CS301": "DS", "CS302": "OS", "MA303": "PS", "CS304": "CN", "HS305": "PE", "CS351": "DS LAB", "CS352": "CN LAB"}
    week = make_week(11)
    d = docx.Document()
    d.add_paragraph("III B.Tech I Semester - Class Timetable (2026-27)")
    t = d.add_table(rows=6, cols=7)
    head = ["Day", "9.00-9.50", "9.50-10.40", "10.40-11.00", "11.00-11.50", "11.50-12.40", "1.30-4.00"]
    for i, h in enumerate(head):
        t.cell(0, i).text = h
    for r, row in enumerate(week, start=1):
        t.cell(r, 0).text = DAYS[r - 1]
        for c, v in enumerate(row, start=1):
            t.cell(r, c).text = names.get(v, v)
    legend = [("Code", "Abbreviation", "Subject Name", "Faculty"), ("CS3101", "DS", "Data Structures", "Dr. K. Rao"),
              ("CS3102", "OS", "Operating Systems", "Mrs. S. Latha"), ("MA3103", "PS", "Probability and Statistics", "Mr. P. Kumar"),
              ("CS3104", "CN", "Computer Networks", "Dr. M. Reddy"), ("HS3105", "PE", "Professional Ethics", "Ms. A. Devi"),
              ("CS3151", "DS LAB", "Data Structures Lab", "Dr. K. Rao"), ("CS3152", "CN LAB", "Computer Networks Lab", "Dr. M. Reddy")]
    lt = d.add_table(rows=len(legend), cols=4)
    for r, row in enumerate(legend):
        for c, v in enumerate(row):
            lt.cell(r, c).text = v
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


# --------------------------------------------------------------- seeding

def seed(ctx):
    api(ctx, "post", "/auth/register", data={"username": "demo_student", "password": "Student#2026", "display_name": "Demo Student"})
    api(ctx, "post", "/auth/login", data={"username": "demo_student", "password": "Student#2026"})
    sem = api(ctx, "post", "/semesters", data={"name": "III B.Tech I Semester", "number": 5, "academic_year": "2026-27",
                                                "start_date": (TODAY - timedelta(days=30)).isoformat(),
                                                "end_date": (TODAY + timedelta(days=130)).isoformat()})
    draft = api(ctx, "post", "/timetable/parse", multipart={"file": {"name": "timetable.docx", "mimeType": "application/octet-stream", "buffer": tt_docx_bytes()}})
    # the student renames the parsed subjects so they match the syllabus names
    rename = {"Database Management Systems": "Database Management Systems"}
    api(ctx, "post", f"/semesters/{sem['id']}/timetable/import", data={"subjects": draft["subjects"], "entries": draft["entries"]})
    subjects = {s["name"]: s for s in api(ctx, "get", f"/semesters/{sem['id']}/subjects")}
    out = {}
    for name, code, fname, units in SUBJECTS:
        subj = subjects.get(name) or api(ctx, "post", "/subjects", data={"semester_id": sem["id"], "name": name, "code": code, "credits": 3})
        d = api(ctx, "post", f"/subjects/{subj['id']}/syllabus/text", data={"text": syllabus_text(name, code, units)})
        det = api(ctx, "post", f"/subjects/{subj['id']}/structure/apply", data={"units": d["units"], "mode": "replace", "code": code, "credits": 3,
                                                                                 "objectives": [f"Understand the core concepts of {name}.", f"Apply {name} techniques to engineering problems."]})
        notes = sections(fname)
        topics = {}
        for u in det["units"]:
            for t in u["topics"]:
                body = notes.get(t["title"])
                if body:
                    api(ctx, "post", "/materials", multipart={"topic_id": str(t["id"]),
                                                               "files": {"name": f"{t['title']} - notes.txt", "mimeType": "text/plain", "buffer": body.encode()}})
                topics[t["title"]] = t
        out[name] = {"subject": det, "topics": topics}
    # the DBMS sample notes are also uploaded at subject level
    api(ctx, "post", "/materials", multipart={"subject_id": str(out["Database Management Systems"]["subject"]["id"]),
                                               "files": {"name": "DBMS unit summary.txt", "mimeType": "text/plain",
                                                         "buffer": open(os.path.join(ROOT, "sample_data", "sample_syllabus_dbms.txt"), "rb").read()}})
    for name, days, kind in [("Database Management Systems", 9, "mid"), ("Operating Systems", 11, "mid"), ("Data Structures", 16, "mid")]:
        api(ctx, "post", "/exams", data={"semester_id": sem["id"], "subject_id": out[name]["subject"]["id"], "title": f"{name.split()[0]} Mid-1",
                                         "kind": kind, "exam_date": (TODAY + timedelta(days=days)).isoformat()})
    api(ctx, "post", "/exams", data={"semester_id": sem["id"], "title": "Semester end examinations", "kind": "end",
                                     "exam_date": (TODAY + timedelta(days=120)).isoformat()})
    api(ctx, "put", "/preferences", data={"weekday_minutes": [120, 120, 90, 120, 90, 180, 60], "preferred_time": "evening", "session_minutes": 45,
                                          "max_tasks": 5, "revision_intervals": [1, 3, 7, 14, 30], "goal": "Finish Units 1-2 of every subject before the mid exams."})
    # learning state through the API (status changes on past dates move the revision schedule correctly)
    T = lambda s, t: out[s]["topics"][t]["id"]  # noqa: E731
    def status(tid, st, days_ago):
        api(ctx, "post", f"/topics/{tid}/open", params={"date": (TODAY - timedelta(days=days_ago)).isoformat()})
        api(ctx, "post", f"/topics/{tid}/status", data={"status": st}, params={"date": (TODAY - timedelta(days=days_ago)).isoformat()})
    status(T("Data Structures", "Stack (abstract data type)"), "understood", 9)
    status(T("Data Structures", "Queue (abstract data type)"), "understood", 6)
    status(T("Data Structures", "Linked list"), "understood", 2)
    status(T("Data Structures", "Binary search tree"), "learning", 1)
    status(T("Database Management Systems", "Relational model"), "understood", 4)
    status(T("Database Management Systems", "Database normalization"), "confused", 1)
    status(T("Operating Systems", "Scheduling (computing)"), "understood", 3)
    status(T("Operating Systems", "Thread (computing)"), "learning", 0)
    status(T("Computer Networks", "OSI model"), "understood", 5)
    api(ctx, "post", f"/revision/{T('Data Structures', 'Stack (abstract data type)')}/review", data={"rating": "good"},
        params={"today": (TODAY - timedelta(days=8)).isoformat()})
    for tid in (T("Data Structures", "Stack (abstract data type)"), T("Operating Systems", "Scheduling (computing)")):
        mcq = api(ctx, "get", f"/topics/{tid}/resources/mcq")
        n = len(mcq["questions"])
        api(ctx, "post", f"/topics/{tid}/practice/submit", data={"answers": [0] * n})
    for q, tid in [("What does LIFO mean?", T("Data Structures", "Stack (abstract data type)")),
                   ("Why do we need normal forms?", T("Database Management Systems", "Database normalization")),
                   ("What is a transitive dependency?", T("Database Management Systems", "Database normalization"))]:
        api(ctx, "post", "/tutor/ask", data={"message": q, "topic_id": tid})
    api(ctx, "post", f"/topics/{T('Data Structures', 'Stack (abstract data type)')}/saved",
        data={"title": "LIFO in one line", "content": "A stack removes the most recently added element first (last in, first out)."})
    return sem, out


def simulate_history(db, user="demo_student"):
    """Disclosed simulation: 14 days of past study sessions + activity events, written straight into the scratch DB."""
    con = sqlite3.connect(db)
    uid = con.execute("SELECT id FROM users WHERE username=?", (user,)).fetchone()[0]
    topics = con.execute("SELECT t.id, t.subject_id FROM topics t JOIN topic_progress p ON p.topic_id=t.id WHERE t.user_id=?", (uid,)).fetchall()
    minutes = [35, 0, 50, 42, 0, 65, 30, 48, 0, 55, 40, 70, 25, 45]
    for i, m in enumerate(minutes):
        if not m:
            continue
        tid, sid = topics[i % len(topics)]
        start = datetime.combine(TODAY - timedelta(days=13 - i), datetime.min.time()) + timedelta(hours=13)
        con.execute("INSERT INTO learning_sessions (user_id, topic_id, subject_id, kind, started_at, ended_at, duration_sec) VALUES (?,?,?,?,?,?,?)",
                    (uid, tid, sid, "learn", start.isoformat(timespec="seconds"), (start + timedelta(minutes=m)).isoformat(timespec="seconds"), m * 60))
        con.execute("UPDATE topic_progress SET time_spent_sec = time_spent_sec + ? WHERE topic_id = ?", (m * 60, tid))
        con.execute("INSERT INTO activity_events (user_id, topic_id, subject_id, kind, detail, created_at) VALUES (?,?,?,?,?,?)",
                    (uid, tid, sid, "session_started", "learn", start.isoformat(timespec="seconds")))
    con.commit()
    con.close()


# ---------------------------------------------------------------- capture

def main():
    tmp = tempfile.mkdtemp()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        # 1) public pages + first-run setup with a fresh account
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        watch(page, "public")
        page.goto(BASE + "/"); settle(page); shot(page, "01_landing")
        page.goto(BASE + "/login"); settle(page); shot(page, "02_login")
        page.goto(BASE + "/register"); settle(page)
        page.get_by_label("Display name").fill("Demo Student") if page.get_by_label("Display name").count() else None
        shot(page, "03_register")
        api(ctx, "post", "/auth/register", data={"username": "new_student", "password": "Student#2026", "display_name": "New Student"})
        api(ctx, "post", "/auth/login", data={"username": "new_student", "password": "Student#2026"})
        page.goto(BASE + "/app"); settle(page); shot(page, "04_dashboard_first_run")
        page.goto(BASE + "/app/setup"); settle(page); shot(page, "05_setup_semester")
        api(ctx, "post", "/semesters", data={"name": "III B.Tech I Semester", "number": 5, "academic_year": "2026-27"})
        page.goto(BASE + "/app/semester/timetable/import"); settle(page)
        path = os.path.join(tmp, "timetable.docx")
        open(path, "wb").write(tt_docx_bytes())
        page.locator("input[type=file]").first.set_input_files(path)
        settle(page, 2500); shot(page, "06_timetable_review", full=True)
        ctx.close()

        # 2) the main, populated account
        ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        page = ctx.new_page()
        watch(page, "main")
        sem, out = seed(ctx)
        if DB:
            simulate_history(DB)
        T = lambda s, t: out[s]["topics"][t]["id"]  # noqa: E731
        dbms = out["Database Management Systems"]["subject"]
        pages = [
            ("07_dashboard", "/app", False),
            ("08_semester_timetable", "/app/semester", False),
            ("10_subjects", "/app/subjects", False),
            ("11_subject_workspace", f"/app/subjects/{dbms['id']}", False),
            ("13_unit_workspace", f"/app/units/{dbms['units'][0]['id']}", False),
            ("14_topic_learning", f"/app/topics/{T('Database Management Systems', 'Database normalization')}", False),
            ("19_planner", "/app/planner", False),
            ("20_revision", "/app/revision", False),
            ("22_progress", "/app/progress", True),
            ("24_settings", "/app/settings", False),
            ("25_tutor", f"/app/tutor?subject={dbms['id']}", False),
        ]
        for name, url, full in pages:
            page.goto(BASE + url); settle(page, 1800); shot(page, name, full=full)

        page.goto(BASE + "/app/semester"); settle(page)
        page.get_by_role("tab", name=re.compile("Exams")).click(); settle(page); shot(page, "09_semester_exams")
        page.goto(BASE + f"/app/subjects/{dbms['id']}"); settle(page)
        page.get_by_role("tab", name=re.compile("Materials")).click(); settle(page); shot(page, "12_subject_materials")
        # syllabus review screen (paste flow)
        page.goto(BASE + f"/app/subjects/{out['Computer Networks']['subject']['id']}/syllabus"); settle(page)
        page.get_by_role("radio", name=re.compile("Paste", re.I)).click() if page.get_by_role("radio", name=re.compile("Paste", re.I)).count() else page.get_by_text("Paste text").click()
        from syllabus_fixtures import FIXTURES
        page.locator("textarea").first.fill(FIXTURES[1]["text"])
        page.get_by_role("button", name=re.compile("Read|Parse|Extract|Continue|Build", re.I)).last.click()
        settle(page, 1500); shot(page, "26_syllabus_review", full=True)

        topic = T("Database Management Systems", "Database normalization")
        page.goto(BASE + f"/app/topics/{topic}"); settle(page, 2000)
        page.get_by_role("radio", name="Exam-oriented").click(); settle(page, 1500); shot(page, "15_topic_exam_level")
        page.get_by_role("radio", name="Standard").click(); settle(page)
        box = page.get_by_label("Ask the tutor")
        box.fill("What is the difference between 2NF and 3NF?"); box.press("Enter"); settle(page, 2500)
        shot(page, "16_topic_tutor_answer")
        page.get_by_role("tab", name=re.compile("Practice")).click(); settle(page, 1500); shot(page, "17_practice_flashcards")
        stack = T("Data Structures", "Stack (abstract data type)")
        page.goto(BASE + f"/app/topics/{stack}"); settle(page, 1500)
        page.get_by_role("tab", name=re.compile("Practice")).click(); settle(page)
        page.get_by_role("button", name=re.compile("^Quiz|Multiple choice|MCQ", re.I)).first.click() if page.get_by_role("button", name=re.compile("^Quiz|Multiple choice|MCQ", re.I)).count() else None
        settle(page, 1200); shot(page, "18_practice_quiz", full=True)
        page.goto(BASE + "/app/revision"); settle(page)
        btn = page.get_by_role("button", name=re.compile("^(Revise|Start revision|Start)", re.I))
        if btn.count():
            btn.first.click(); settle(page, 1500); shot(page, "21_revision_session")
        page.goto(BASE + "/app/progress"); settle(page)
        exp = page.get_by_role("button", name=re.compile("Database Management Systems"))
        if exp.count():
            exp.first.click(); settle(page)
        shot(page, "23_progress_subject_detail", full=True)
        page.evaluate("localStorage.setItem('alip-theme','dark')"); page.goto(BASE + "/app"); settle(page); shot(page, "27_dashboard_dark")
        page.evaluate("localStorage.setItem('alip-theme','light')")

        # responsive
        for name, url, vp in [("28_mobile_dashboard", "/app", (390, 844)), ("29_mobile_topic", f"/app/topics/{topic}", (390, 844)),
                              ("30_tablet_subject", f"/app/subjects/{dbms['id']}", (820, 1180))]:
            m = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, storage_state=ctx.storage_state())
            mp = m.new_page()
            watch(mp, name)
            mp.goto(BASE + url); settle(mp, 1800)
            overflow = mp.evaluate("document.documentElement.scrollWidth - innerWidth")
            if overflow > 1:
                problems.append(f"[{name}] horizontal overflow {overflow}px")
            shot(mp, name)
            m.close()
        browser.close()
    print("\nproblems:", len(problems))
    for pr in problems:
        print(" ", pr)


if __name__ == "__main__":
    main()
