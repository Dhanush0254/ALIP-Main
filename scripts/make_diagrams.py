"""
Design diagrams of ALIP v2 (semester-aware redesign), drawn from what the code does:
backend/main.py, backend/database.py, backend/routers/*.py, backend/services/*.py, frontend/src/App.tsx.

    python scripts\\make_diagrams.py        # system Python with matplotlib; writes docs/diagrams/*.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagram_kit import *  # noqa: E402,F401,F403

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "diagrams")
os.makedirs(OUT, exist_ok=True)

OLD = ["05_dfd_level2_documents.png", "06_dfd_level2_rag.png", "08_sequence_upload.png", "09_sequence_ask.png",
       "12_flowchart_rag.png", "13_flowchart_quiz_roadmap.png"]


def out(name):
    return os.path.join(OUT, name)


# ------------------------------------------------------------ 01 architecture
def d01():
    fig, ax = canvas(11, 8.2, xlim=(0, 110), ylim=(0, 82))
    title(ax, "ALIP v2 - system architecture", y=81.5)
    # browser
    box(ax, 1, 36, 27, 42, "", theme="violet")
    label(ax, 14.5, 75.8, "Browser (React 19, TS)", fs=8.6, color=VIOLET, bold=True)
    pages = ["Dashboard  |  Setup wizard", "My Semester  |  Timetable import", "Subjects  |  Syllabus import",
             "Subject / Unit workspace", "Topic learning page", "Planner  |  Revision", "Progress  |  Tutor  |  Settings"]
    for i, t in enumerate(pages):
        box(ax, 3, 70 - i * 4.2, 23, 3.4, t, theme="white", fs=7.2)
    box(ax, 3, 37.5, 23, 6.5, "TanStack Query cache\nTutorPanel, Materials,\nMarkdown, Status", theme="white", fs=6.8)
    # backend
    box(ax, 36, 12, 44, 66, "", theme="cyan")
    label(ax, 58, 75.8, "FastAPI backend (port 8301)", fs=8.8, color=CYAN, bold=True)
    box(ax, 38, 67, 40, 6.5, "Middleware: session cookie (HttpOnly, SameSite=Lax), CORS,\nsecurity headers, readable validation errors", theme="white", fs=6.8)
    box(ax, 38, 57, 40, 8.5, "Routers (82 endpoints)\nauth  |  academic  |  materials\nlearning  |  study", theme="white", fs=7.4)
    box(ax, 38, 52, 40, 3.6, "deps: current user, owned() -> 404, upload validation", theme="white", fs=6.8)
    svc = [("extraction\n(PyMuPDF, docx,\nRapidOCR)", 38, 40), ("processing\n(background\npipeline)", 51.7, 40), ("timetable_\nparser", 65.4, 40),
           ("syllabus_\nparser", 38, 28), ("retrieval\n(scoped TF-IDF)", 51.7, 28), ("learning\n(lessons, tutor)", 65.4, 28),
           ("planner\n(plan, revision)", 38, 16), ("summary\n(roll-ups)", 51.7, 16), ("llm\n(optional)", 65.4, 16)]
    label(ax, 58, 50.3, "services", fs=7.6, color=CYAN, bold=True)
    for t, x, y in svc:
        box(ax, x, y, 12.6, 9, t, theme="green" if "llm" not in t else "grey", fs=6.9, ls="-" if "llm" not in t else "--")
    # storage
    cylinder(ax, 88, 50, 20, 22, "SQLite app.db\n23 tables\nmigrations via\nPRAGMA user_version", theme="amber", fs=7.4)
    box(ax, 88, 33, 20, 11, "uploads/<user id>/\n<random>_<name>\n(owner-checked\ndownload only)", theme="amber", fs=7)
    box(ax, 88, 14, 20, 12, "Anthropic API\n(only if\nANTHROPIC_API_KEY;\nfalls back offline)", theme="grey", fs=7, ls="--")
    box(ax, 1, 14, 27, 14, "Production: backend also\nserves frontend/dist\n\nOriginal Flask app (port 5000)\nkept, reads the same DB", theme="grey", fs=7, ls="--")
    arrow(ax, (28, 62), (36, 62), theme="violet", lw=1.8)
    arrow(ax, (36, 58), (28, 58), theme="violet", lw=1.8)
    label(ax, 32, 54.5, "JSON /api\n(Vite proxy\n5301 -> 8301)", fs=6.6, va="top")
    arrow(ax, (80, 61), (88, 61), "SQL", theme="amber", fs=7.5)
    arrow(ax, (80, 38), (88, 38), "files", theme="amber", fs=7.5)
    arrow(ax, (80, 20), (88, 20), "HTTPS", theme="grey", ls="--", fs=7.5)
    ax.text(55, 6, "Solid: main path. Dashed: optional or legacy. Every query filters by the signed-in user's id.", ha="center", fontsize=7.8, color=MUTED)
    save(fig, out("01_system_architecture.png"))


# ------------------------------------------------------------ 02 workflow
def d02():
    fig, ax = canvas(11, 6.6, xlim=(0, 110), ylim=(0, 66))
    title(ax, "High-level workflow: the student's semester", y=65.5)
    steps = [("Timetable\nupload + review", "violet"), ("Semester\n(dates, exams)", "violet"), ("Subjects\n(code, faculty)", "violet"),
             ("Syllabus\nimport + review", "violet"), ("Units", "cyan"), ("Topics /\nsubtopics", "cyan"),
             ("Notes per\nsubject/unit/topic", "cyan"), ("Topic learning\n(lesson, 6 levels)", "green"), ("Context-aware\ntutor", "green"),
             ("Progress\n(5 states, signals)", "amber"), ("Spaced\nrevision", "amber"), ("Personalised\ndaily plan", "amber")]
    pos = []
    for i, (t, th) in enumerate(steps):
        row, col = divmod(i, 4)
        x = 4 + col * 27 if row != 1 else 4 + (3 - col) * 27
        y = 46 - row * 18
        box(ax, x, y, 21, 10, t, theme=th, fs=8)
        pos.append((x, y))
    for i in range(len(pos) - 1):
        (x0, y0), (x1, y1) = pos[i], pos[i + 1]
        if y0 == y1:
            if x1 > x0:
                arrow(ax, (x0 + 21, y0 + 5), (x1, y1 + 5), theme="grey", lw=1.6)
            else:
                arrow(ax, (x0, y0 + 5), (x1 + 21, y1 + 5), theme="grey", lw=1.6)
        else:
            arrow(ax, (x0 + 10.5, y0), (x1 + 10.5, y1 + 10), theme="grey", lw=1.6)
    poly_arrow(ax, [(14.5, 10), (14.5, 4), (95.5, 4), (95.5, 10)], theme="amber", ls="--", lw=1.2)
    label(ax, 55, 6.2, "plan tasks open topic pages; completing, skipping and reviewing feed back into the next plan", fs=7.4, color=AMBER, bg=WHITE)
    label(ax, 4, 60, "Academic setup", fs=8.5, color=VIOLET, bold=True, ha="left")
    label(ax, 4, 42, "Structure + materials", fs=8.5, color=CYAN, bold=True, ha="left")
    label(ax, 4, 24, "Learning loop", fs=8.5, color=GREEN, bold=True, ha="left")
    save(fig, out("02_high_level_workflow.png"))


# ------------------------------------------------------------ 03 DFD0
def d03():
    fig, ax = canvas(10, 5.0, xlim=(0, 100), ylim=(0, 50))
    title(ax, "Data flow diagram, level 0 (context)", y=49.5)
    box(ax, 2, 19, 18, 12, "Student", theme="violet", fs=11, bold=True)
    circle_process(ax, 50, 25, 14.5, "ALIP\nAdaptive Learning\nIntelligence Platform", theme="cyan", fs=9, num="0")
    box(ax, 79, 30, 19, 11, "LLM provider\n(Anthropic API,\noptional)", theme="grey", fs=8)
    arrow(ax, (20, 29), (35.8, 29), "timetable, syllabus, notes,\nstatus marks, doubts,\npractice answers, reviews,\npreferences", theme="violet", fs=7.2, toff=(0, 6.5))
    arrow(ax, (35.8, 21), (20, 21), "structured semester, lessons,\ncited tutor answers, resources,\ndaily plan with reasons,\nrevision list, progress", theme="cyan", fs=7.2, toff=(0, -7))
    arrow(ax, (64, 29), (79, 34), "notes excerpts +\nprompt (JSON schema)", theme="grey", fs=7, ls="--", toff=(0, 5))
    arrow(ax, (79, 31), (64.2, 25.5), theme="grey", ls="--")
    label(ax, 74, 22.5, "structured output", fs=7, color=MUTED)
    save(fig, out("03_dfd_level0.png"))


# ------------------------------------------------------------ 04 DFD1
def d04():
    fig, ax = canvas(11, 10.6, xlim=(0, 110), ylim=(0, 106))
    title(ax, "Data flow diagram, level 1", y=105.5)
    box(ax, 1, 46, 13, 14, "Student", theme="violet", fs=11, bold=True)
    P = [("1.0", 94, "Authenticate,\npreferences"), ("2.0", 77, "Academic setup\n(semester, timetable,\nsubjects, exams)"),
         ("3.0", 60, "Build structure\n(syllabus -> units,\ntopics)"), ("4.0", 43, "Ingest materials\n(extract, OCR,\nchunk, index)"),
         ("5.0", 26, "Learn a topic\n(lesson, resources,\ntutor, practice)"), ("6.0", 9, "Plan, revise,\nreport progress")]
    for n, cy, t in P:
        circle_process(ax, 42, cy, 7.4, t, theme="cyan", fs=6.6, num=n)
    S = ["D1  users, study_preferences", "D2  semesters, exams,\n       timetable_entries", "D3  subjects, units, topics",
         "D4  documents, chunks,\n       processing_jobs", "D5  generated_resources, saved_notes,\n       tutor_messages, assessment_attempts",
         "D6  topic_progress, revision_schedule,\n       learning_sessions, activity_events,\n       study_plans, study_tasks"]
    for (n, cy, _), t in zip(P, S):
        store(ax, 74, cy - 4.5, 34, 9, t, "amber", fs=6.5)
        arrow(ax, (49.4, cy + 1), (74, cy + 1), theme="amber")
        arrow(ax, (74, cy - 1.5), (49.4, cy - 1.5), theme="amber")
    flows_in = [(94, "credentials"), (77, "timetable file,\ncorrections"), (60, "syllabus file / text,\nedits"),
                (43, "notes, scans,\nphotos"), (26, "doubts, status,\npractice answers"), (9, "task actions,\nself-review")]
    for cy, t in flows_in:
        arrow(ax, (14, 53), (34.6, cy), t, theme="violet", fs=6.3, tpos=0.6, bg=WHITE)
    poly_arrow(ax, [(49, 39.5), (60, 37), (60, 31), (49, 29)], theme="green")
    label(ax, 64, 34, "chunks", fs=6.6, color=GREEN)
    poly_arrow(ax, [(49, 56.5), (66, 52), (66, 15), (49, 12)], theme="green", ls="--")
    label(ax, 69.5, 18, "topics,\nexams", fs=6.6, color=GREEN)
    poly_arrow(ax, [(34.6, 7), (4, 7), (4, 46)], "plan with reasons, revision list, progress", theme="cyan", fs=6.4, tidx=0, toff=(2, -2.2))
    save(fig, out("04_dfd_level1.png"))


# ------------------------------------------------------------ 05 DFD2 ingestion
def d05():
    fig, ax = canvas(11, 8.0, xlim=(0, 110), ylim=(-4, 76))
    title(ax, "DFD level 2 - process 2.0-4.0: getting documents into the academic structure", y=75.5)
    label(ax, 2, 69, "A. Study materials (background pipeline, status visible in the UI)", fs=8.4, color=VIOLET, bold=True, ha="left")
    steps = [("4.1 Validate\next., signature,\n<= 20 MB, <= 10 files", 2), ("4.2 Store\nuploads/<user>/\nrandom name", 20),
             ("4.3 Extract\nPDF text / DOCX\n+ tables / TXT", 38), ("4.4 OCR\npage < 40 chars\nor image", 56),
             ("4.5 Clean +\nchunk ~170 words,\nsentence overlap", 74), ("4.6 Index\nchunks + page,\nstatus ready", 92)]
    for t, x in steps:
        box(ax, x, 52, 16, 13, t, theme="violet", fs=6.8)
    for a, b in zip(steps[:-1], steps[1:]):
        arrow(ax, (a[1] + 16, 58.5), (b[1], 58.5), theme="violet")
    store(ax, 66, 40, 22, 6.5, "D4 documents, chunks", "amber", fs=7)
    store(ax, 90, 40, 18, 6.5, "processing_jobs", "amber", fs=7)
    arrow(ax, (100, 52), (100, 46.5), theme="amber")
    arrow(ax, (82, 52), (77, 46.5), theme="amber")
    label(ax, 56, 47, "no text -> needs_ocr;\nerror -> failed (Reprocess)", fs=6.8, color=ROSE)
    label(ax, 2, 34, "B. Syllabus and timetable (drafts the student reviews before anything is saved)", fs=8.4, color=CYAN, bold=True, ha="left")
    box(ax, 2, 14, 17, 14, "Syllabus file\nor pasted text", theme="cyan", fs=7.4)
    box(ax, 24, 14, 22, 14, "3.1 Syllabus parser\nunit headings (UNIT-I,\nModule, Chapter),\nheading: topic lists,\nhours, outcomes skipped", theme="cyan", fs=6.6)
    box(ax, 2, -1, 17, 12, "Timetable\nDOCX/PDF/PNG/TXT", theme="cyan", fs=7.4)
    box(ax, 24, -1, 22, 12, "2.1 Timetable parser\ngrid, times, merged labs,\nbreaks, legend, OCR grid", theme="cyan", fs=6.6)
    box(ax, 52, 6, 20, 14, "Review screen\n(student edits\nunits/topics or\nclasses/subjects)", theme="white", fs=7)
    box(ax, 78, 6, 15, 14, "Save\n(apply /\nimport)", theme="green", fs=7.4)
    store(ax, 96, 14, 13, 6.5, "D3 units,\ntopics", "amber", fs=6.4)
    store(ax, 96, 3, 13, 6.5, "D2 timetable,\nsubjects", "amber", fs=6.4)
    arrow(ax, (19, 21), (24, 21), theme="cyan")
    arrow(ax, (19, 5), (24, 5), theme="cyan")
    arrow(ax, (46, 21), (52, 16), "draft", theme="cyan", fs=6.8)
    arrow(ax, (46, 5), (52, 10), "draft", theme="cyan", fs=6.8)
    arrow(ax, (72, 13), (78, 13), theme="green")
    arrow(ax, (93, 16), (96, 17), theme="amber")
    arrow(ax, (93, 10), (96, 6.5), theme="amber")
    label(ax, 35, 31, "Claude used only if configured and the heuristics found little", fs=6.6, color=MUTED)
    save(fig, out("05_dfd_level2_ingestion.png"))


# ------------------------------------------------------------ 06 DFD2 learning
def d06():
    fig, ax = canvas(11, 8.0, xlim=(0, 110), ylim=(0, 80))
    title(ax, "DFD level 2 - process 5.0: learning a topic", y=79.5)
    box(ax, 1, 6, 15, 66, "", theme="violet")
    label(ax, 8.5, 39, "Student\n(topic\npage)", fs=9.5, bold=True, color=INK)
    P = {"5.1": (48, 66, "Scoped\nretrieval"), "5.2": (48, 47, "Build lesson /\nresource"),
         "5.3": (48, 28, "Tutor\nanswer"), "5.4": (48, 10, "Record\nprogress")}
    for n, (cx, cy, t) in P.items():
        circle_process(ax, cx, cy, 7.0, t, theme="cyan", fs=7, num=n)
    store(ax, 78, 63, 30, 7, "D4 chunks (topic > unit > subject)", "amber", fs=6.8)
    store(ax, 78, 44, 30, 7, "D5 generated_resources (cache)", "amber", fs=6.8)
    store(ax, 78, 25, 30, 7, "D5 tutor_messages, saved_notes", "amber", fs=6.8)
    store(ax, 78, 5, 30, 9, "D6 topic_progress, revision_\nschedule, sessions, events", "amber", fs=6.8)
    # lesson path
    arrow(ax, (16, 67), (41, 67), "open topic, level", theme="violet", fs=6.8, toff=(0, 1.8))
    arrow(ax, (78, 66.5), (55, 66.5), "ready chunks", theme="amber", fs=6.8, toff=(0, 1.8))
    arrow(ax, (48, 59), (48, 54), "ranked context", theme="cyan", fs=6.6, toff=(8, 0))
    arrow(ax, (55, 48.5), (78, 48.5), "store with source hash", theme="amber", fs=6.6, toff=(0, 1.8))
    arrow(ax, (78, 45.5), (55, 45.5), "cache hit (same hash)", theme="amber", fs=6.6, toff=(0, -1.8))
    arrow(ax, (41, 47), (16, 47), "lesson: sections, origin\nlabels, sources", theme="cyan", fs=6.6, toff=(0, 3))
    # tutor path
    arrow(ax, (16, 30), (41, 30), "doubt", theme="violet", fs=6.8, toff=(0, 1.8))
    arrow(ax, (41, 26), (16, 26), "cited answer or\n'not in your notes'", theme="cyan", fs=6.6, toff=(0, -3))
    poly_arrow(ax, [(80, 63), (68, 37), (55, 30.5)], "chunks >= 0.10\n(0.05 own topic,\n0.15 other subjects)", theme="amber", fs=6.3, tidx=1, toff=(9, -1))
    arrow(ax, (55, 27.5), (78, 28.5), "thread", theme="amber", fs=6.6, toff=(0, -1.8))
    arrow(ax, (48, 21), (48, 17), "doubt asked", theme="cyan", fs=6.6, toff=(7, 0))
    # progress
    arrow(ax, (16, 10), (41, 10), "understood / confused,\npractice, session time", theme="violet", fs=6.6, toff=(0, 3))
    arrow(ax, (55, 9.5), (78, 9.5), "state + reason,\nrevision date", theme="amber", fs=6.6, toff=(0, 3))
    save(fig, out("06_dfd_level2_learning.png"))


# ------------------------------------------------------------ 07 UML class
def cls(ax, x, y, w, name, attrs, ops, theme="cyan", fs=6.6):
    h_name, line = 3.6, 2.35
    h = h_name + line * (len(attrs) + len(ops)) + 1.6
    ec, fc = THEMES[theme]
    from matplotlib.patches import Rectangle
    ax.add_patch(Rectangle((x, y - h), w, h, fc=WHITE, ec=ec, lw=1.3, zorder=2))
    ax.add_patch(Rectangle((x, y - h_name), w, h_name, fc=fc, ec=ec, lw=1.3, zorder=3))
    ax.text(x + w / 2, y - h_name / 2, name, ha="center", va="center", fontsize=fs + 0.8, fontweight="bold", color=INK, zorder=4)
    yy = y - h_name - 1.6
    for a in attrs:
        ax.text(x + 0.8, yy, a, fontsize=fs, color=INK, va="center", zorder=4)
        yy -= line
    sep = yy + line / 2
    ax.plot([x, x + w], [sep + 0.3, sep + 0.3], color=ec, lw=0.9, zorder=4)
    for o in ops:
        ax.text(x + 0.8, yy, o, fontsize=fs, color=INK, va="center", zorder=4)
        yy -= line
    return (x, y - h, w, h)


def d07():
    fig, ax = canvas(12, 10.6, xlim=(0, 120), ylim=(-8, 98))
    title(ax, "UML class diagram - backend modules and services (v2)", y=97.5)
    R = {}
    R["ac"] = cls(ax, 2, 92, 34, "routers.academic", ["semesters, exams, timetable,", "subjects, syllabus, units, topics"],
                  ["create_semester(), activate(), archive()", "parse_timetable(), import_timetable()", "upload_syllabus(), apply_structure()",
                   "create_topic(), reorder_topics()"], theme="violet")
    R["le"] = cls(ax, 43, 92, 34, "routers.learning", ["topic page, lessons, resources,", "practice, saved notes, sessions, tutor"],
                  ["topic_detail(), open_topic()", "set_topic_status()", "get_lesson(level, refresh)", "get_resource(kind)", "submit_practice()", "tutor_ask()"], theme="violet")
    R["st"] = cls(ax, 84, 92, 34, "routers.study / materials / auth", ["dashboard, planner, revision,", "progress, uploads, users"],
                  ["dashboard(), get_plan(), update_task()", "revision_overview(), review_topic()", "progress()", "upload_materials(), reprocess()", "register(), login(), preferences"], theme="violet")
    R["tp"] = cls(ax, 2, 56, 26, "TimetableParser", ["DAY_WORDS, TIME_RANGE", "CODE_RE, BREAK_RE, LAB_RE"],
                  ["parse_timetable(data, ext)", "grid_to_entries(grid)", "legend_from_grids()", "ocr_boxes_to_grid()", "detect_semester()"])
    R["sp"] = cls(ax, 31, 56, 26, "SyllabusParser", ["UNIT_HEAD, STOP_HEAD, HOURS"],
                  ["parse_syllabus(text, subject)", "heuristic_parse()", "parse_unit_body()", "llm_parse() [optional]", "detect_subject_details()"])
    R["re"] = cls(ax, 60, 56, 28, "Retrieval", ["BOOST topic .6 unit .25 subject .08", "TUTOR_MIN_SIMILARITY = 0.10", "_index_cache (LRU 32)"],
                  ["retrieve(query, topic, unit, subject)", "topic_material_chunks(topic)", "source_hash(chunks)", "top_terms(texts)"])
    R["ln"] = cls(ax, 91, 56, 27, "Learning", ["LEVELS (6), RESOURCE_KINDS (6)", "SUPP_MARK"],
                  ["build_lesson(topic, level, ctx)", "build_resource(topic, kind)", "tutor_answer(msg, intent, ctx)", "_extractive_lesson()", "_llm_lesson() [optional]"])
    R["ex"] = cls(ax, 2, 22, 28, "Extraction + Processing", ["IMAGE_EXTS, MIN_PAGE_CHARS = 40"],
                  ["sniff_ok(ext, data)", "extract_pages(data, ext)", "ocr_image_text(png)", "chunk_pages(pages)", "process_document(doc_id)"])
    R["pl"] = cls(ax, 34, 22, 30, "Planner", ["STATUSES (5)", "DEFAULT_INTERVALS 1,3,7,14,30"],
                  ["candidates(user, today)", "generate_plan(day, regenerate)", "set_status(topic, status)", "review(topic, rating)", "sync_due_revisions()"])
    R["ll"] = cls(ax, 68, 22, 22, "LLM (optional)", ["model claude-opus-5-5"], ["available()", "complete()", "complete_json(schema)"], theme="grey")
    R["db"] = cls(ax, 94, 22, 24, "Database", ["23 tables, user_version 1"], ["connect()", "migrate()", "owned(table, id, user)"], theme="amber")

    def b(k, f=0.5):
        x, y, w, h = R[k]
        return (x + w * f, y)

    def t(k, f=0.5):
        x, y, w, h = R[k]
        return (x + w * f, y + h)

    uses = [(b("ac", 0.2), t("tp")), (b("ac", 0.5), t("sp")), (b("le", 0.6), t("re", 0.5)),
            (b("le", 0.85), t("ln", 0.3)), (b("le", 0.3), t("pl", 0.6)), (b("ln", 0.2), t("re", 0.85)), (b("ln", 0.4), t("ll", 0.6)), (b("sp", 0.7), t("ll", 0.2)), (b("re", 0.9), t("db", 0.3))]
    for p, q in uses:
        arrow(ax, p, q, theme="grey", lw=0.9, ls="--")
    label(ax, 60, -5, "Dashed arrows: 'uses'. Routers own HTTP + ownership checks; services hold the logic; every call is per user. "
                     "Not drawn (to avoid crossings): "
                     "academic and materials routers -> Extraction + Processing; study router -> Planner; Extraction -> LLM (OCR fallback); all modules -> Database.", fs=7.2)
    save(fig, out("07_uml_class_diagram.png"))


# ------------------------------------------------------------ 08 sequence upload
def seq_msg(ax, x0, x1, y, text, theme="grey", ret=False, fs=6.9):
    arrow(ax, (x0, y), (x1, y), theme=theme, ls="--" if ret else "-", lw=1.1)
    if text:
        ax.text((x0 + x1) / 2, y + 0.9, text, ha="center", va="bottom", fontsize=fs, color=INK, zorder=7,
                bbox=dict(fc=WHITE, ec="none", pad=0.6))


def d08():
    fig, ax = canvas(11, 7.8, xlim=(0, 110), ylim=(0, 78))
    title(ax, "Sequence - uploading notes to a topic", y=77.5)
    L = {"st": 8, "ui": 26, "api": 46, "bg": 66, "ex": 84, "db": 102}
    names = {"st": "Student", "ui": "React\n(Materials)", "api": "materials\nrouter", "bg": "Background\ntask", "ex": "extraction", "db": "SQLite"}
    for k, x in L.items():
        lifeline(ax, x, 68, 3, names[k], theme="violet" if k in ("st", "ui") else "cyan" if k != "db" else "amber", w=15, h=6)
    seq_msg(ax, L["st"], L["ui"], 62, "drop files on topic")
    seq_msg(ax, L["ui"], L["api"], 58, "POST /api/materials (files, topic_id)")
    label(ax, L["api"] + 9.5, 54.5, "validate type, signature,\nsize; resolve unit + subject", fs=6.4, ha="left")
    seq_msg(ax, L["api"], L["db"], 50, "INSERT documents (status queued)", theme="amber")
    seq_msg(ax, L["api"], L["ui"], 46, "201 materials (queued)", ret=True)
    seq_msg(ax, L["api"], L["bg"], 42, "process_document(id)")
    seq_msg(ax, L["bg"], L["db"], 38, "status = processing", theme="amber")
    seq_msg(ax, L["bg"], L["ex"], 34, "extract_pages()  (OCR if needed)")
    seq_msg(ax, L["ex"], L["bg"], 30, "pages, ocr_used", ret=True)
    label(ax, L["bg"] - 1, 26, "chunk_pages()", fs=6.6, ha="right")
    seq_msg(ax, L["bg"], L["db"], 22, "INSERT chunks; status ready / needs_ocr", theme="amber")
    seq_msg(ax, L["ui"], L["api"], 16, "GET /api/materials (poll every 1.5 s)")
    seq_msg(ax, L["api"], L["ui"], 12, "status ready, passages", ret=True)
    seq_msg(ax, L["ui"], L["st"], 8, "'Ready' + lessons refresh")
    save(fig, out("08_sequence_material_upload.png"))


# ------------------------------------------------------------ 09 sequence learning
def d09():
    fig, ax = canvas(11, 8.4, xlim=(0, 110), ylim=(0, 84))
    title(ax, "Sequence - learning a topic", y=83.5)
    L = {"st": 7, "ui": 24, "api": 44, "lr": 64, "rt": 83, "db": 102}
    names = {"st": "Student", "ui": "Topic page", "api": "learning\nrouter", "lr": "learning\nservice", "rt": "retrieval", "db": "SQLite"}
    for k, x in L.items():
        lifeline(ax, x, 74, 2, names[k], theme="violet" if k in ("st", "ui") else "cyan" if k != "db" else "amber", w=15, h=6)
    seq_msg(ax, L["st"], L["ui"], 69, "open topic")
    seq_msg(ax, L["ui"], L["api"], 66, "POST /topics/{id}/open")
    seq_msg(ax, L["api"], L["db"], 63, "not_started -> learning; event", theme="amber")
    seq_msg(ax, L["ui"], L["api"], 59.5, "GET /topics/{id}/lesson?level")
    seq_msg(ax, L["api"], L["rt"], 56.5, "topic_material_chunks() -> source hash")
    seq_msg(ax, L["api"], L["db"], 53.5, "cached lesson with same hash?", theme="amber")
    label(ax, 72, 50, "hit: return stored lesson   |   miss:", fs=6.6, color=MUTED)
    seq_msg(ax, L["api"], L["lr"], 47, "build_lesson(topic, level)")
    seq_msg(ax, L["lr"], L["api"], 44, "sections + origins + sources", ret=True)
    seq_msg(ax, L["api"], L["db"], 41, "store generated_resources", theme="amber")
    seq_msg(ax, L["api"], L["ui"], 38, "lesson", ret=True)
    seq_msg(ax, L["st"], L["ui"], 34, "ask a doubt")
    seq_msg(ax, L["ui"], L["api"], 31, "POST /tutor/ask {message, topic_id}")
    seq_msg(ax, L["api"], L["lr"], 28, "tutor_answer()")
    seq_msg(ax, L["lr"], L["rt"], 25, "retrieve(min_sim 0.10 / 0.05)")
    seq_msg(ax, L["lr"], L["api"], 22, "answer + sources | 'not in notes'", ret=True)
    seq_msg(ax, L["api"], L["db"], 19, "tutor_messages; doubts_asked + 1", theme="amber")
    seq_msg(ax, L["st"], L["ui"], 14, "'I understand this'")
    seq_msg(ax, L["ui"], L["api"], 11, "POST /topics/{id}/status understood")
    seq_msg(ax, L["api"], L["db"], 8, "state; revision due today + 1 day; task done", theme="amber")
    seq_msg(ax, L["ui"], L["st"], 4.5, "toast: first revision date")
    save(fig, out("09_sequence_topic_learning.png"))


# ------------------------------------------------------------ 10 use case
def d10():
    from matplotlib.patches import Ellipse, Rectangle
    cases = ["Register / sign in", "Set up semester", "Import timetable (review)", "Manage subjects and exams",
             "Import syllabus (review)", "Edit units and topics", "Upload notes to a subject, unit or topic",
             "Learn a topic (6 explanation levels)", "Ask the context-aware tutor", "Practise (flashcards, MCQ, short answers)",
             "Mark understood / confusing", "Follow the daily study plan", "Revise (again / hard / good / easy)",
             "View progress and history", "Set study preferences"]
    llm = {"Import timetable (review)", "Import syllabus (review)", "Learn a topic (6 explanation levels)",
           "Ask the context-aware tutor", "Practise (flashcards, MCQ, short answers)", "Upload notes to a subject, unit or topic"}
    n = len(cases)
    H = 20 + n * 6.2
    fig, ax = canvas(9, H / 10, xlim=(0, 90), ylim=(0, H))
    title(ax, "Use-case diagram", y=H - 0.5)
    ax.add_patch(Rectangle((24, 4), 42, H - 10, fc="none", ec=GREY, lw=1.2))
    label(ax, 45, H - 7.8, "ALIP", fs=9, bold=True, color=INK)
    sy = H / 2 - 6
    actor(ax, 8, sy, "Student", s=1.4)
    actor(ax, 82, sy, "LLM service\n(optional)", theme="grey", s=1.2)
    for i, c in enumerate(cases):
        cy = H - 13 - i * 6.2
        ax.add_patch(Ellipse((45, cy), 36, 5.0, fc=CYAN_BG, ec=CYAN, lw=1.2, zorder=2))
        ax.text(45, cy, c, ha="center", va="center", fontsize=7, zorder=3)
        ax.plot([11.5, 27], [sy + 5, cy], color=GREY, lw=0.6, zorder=1)
        if c in llm:
            ax.plot([63, 78.5], [cy, sy + 5], color=GREY, lw=0.6, ls="--", zorder=1)
    label(ax, 45, 0.6, "Dashed: steps where Claude is used if an API key is configured (OCR fallback, parsing, lessons, tutor, resources).", fs=6.6)
    save(fig, out("10_use_case_diagram.png"))


# ------------------------------------------------------------ 11 ER
def ent(ax, x, y, w, name, cols, theme="cyan"):
    return cls(ax, x, y, w, name, cols, [], theme=theme, fs=6.1)


def d11():
    fig, ax = canvas(13, 10.4, xlim=(0, 130), ylim=(0, 104))
    title(ax, "Entity-relationship diagram (v2 schema, SQLite)", y=103.5)
    E = {}
    E["users"] = ent(ax, 2, 98, 20, "users", ["PK id", "username UNIQUE", "password_hash", "display_name"], "violet")
    E["prefs"] = ent(ax, 2, 80, 20, "study_preferences", ["PK,FK user_id", "weekday_minutes[7]", "max_tasks", "revision_intervals"], "violet")
    E["sem"] = ent(ax, 27, 98, 20, "semesters", ["PK id", "FK user_id", "name, number", "start/end_date", "is_current, archived"])
    E["exams"] = ent(ax, 27, 74, 20, "exams", ["PK id", "FK semester_id", "FK subject_id (null)", "kind, exam_date"])
    E["tt"] = ent(ax, 27, 52, 20, "timetable_entries", ["PK id", "FK semester_id", "FK subject_id (null)", "day, start, end", "kind, room"])
    E["subj"] = ent(ax, 52, 98, 20, "subjects", ["PK id", "FK semester_id", "name (unique/sem)", "code, credits", "faculty, kind"])
    E["units"] = ent(ax, 77, 98, 18, "units", ["PK id", "FK subject_id", "title, hours", "position"])
    E["topics"] = ent(ax, 100, 98, 28, "topics", ["PK id", "FK unit_id, subject_id", "FK parent_id (subtopic)", "title, position", "est_minutes"])
    E["docs"] = ent(ax, 52, 70, 22, "documents", ["PK id", "FK subject/unit/topic", "kind material|syllabus", "status, ocr_used", "display_name"])
    E["chunks"] = ent(ax, 52, 44, 22, "chunks", ["PK id", "FK document_id", "chunk_index, page", "text"])
    E["jobs"] = ent(ax, 52, 26, 22, "processing_jobs", ["PK id", "FK document_id", "status, message"])
    E["prog"] = ent(ax, 79, 70, 24, "topic_progress", ["PK,FK topic_id", "status (5 values)", "status_source/reason", "time, doubts, revisions", "assessment c/t"], "green")
    E["rev"] = ent(ax, 106, 70, 22, "revision_schedule", ["PK,FK topic_id", "step, interval_days", "due_date", "lapses, last_rating"], "green")
    E["res"] = ent(ax, 79, 44, 24, "generated_resources", ["PK id", "FK topic_id", "kind, variant UNIQUE", "content JSON", "source_hash"], "green")
    E["tasks"] = ent(ax, 106, 44, 22, "study_tasks", ["PK id", "FK plan_id, topic_id", "kind, status", "reason, est_minutes", "scheduled_date"], "amber")
    E["plans"] = ent(ax, 106, 18, 22, "study_plans", ["PK id", "FK user_id", "plan_date UNIQUE"], "amber")
    E["other"] = ent(ax, 79, 20, 24, "per-topic logs", ["learning_sessions", "activity_events", "tutor_messages", "saved_notes", "assessment_attempts"], "green")
    E["legacy"] = ent(ax, 2, 50, 20, "legacy (v1)", ["queries", "quiz_results (+topic_id)"], "grey")
    def top(k, dx=0.5):
        x, y, w, h = E[k]
        return (x + w * dx, y + h)

    def bot(k, dx=0.5):
        x, y, w, h = E[k]
        return (x + w * dx, y)

    def side(k, right=True, dy=1.8):
        x, y, w, h = E[k]
        return (x + (w if right else 0), y + h - dy)

    def rel(pts, t):
        if len(pts) == 2:
            arrow(ax, pts[0], pts[1], t, theme="grey", style="-", fs=6, lw=0.9)
        else:
            poly_arrow(ax, pts, t, theme="grey", fs=6, lw=0.9, tidx=1)
    rel([side("users"), side("sem", False)], "1:N")
    rel([bot("users"), top("prefs")], "1:1")
    rel([side("sem"), side("subj", False)], "1:N")
    rel([side("subj"), side("units", False)], "1:N")
    rel([side("units"), side("topics", False)], "1:N")
    rel([bot("sem"), top("exams")], "1:N")
    sx, sy = side("sem", False, dy=6)
    tx, ty = side("tt", False, dy=6)
    rel([(sx, sy), (25, sy), (25, ty), (tx, ty)], "1:N")
    rel([bot("subj"), top("docs")], "1:N")
    rel([bot("docs"), top("chunks")], "1:N")
    dx_, dy_ = side("docs", False, dy=12)
    jx, jy = side("jobs", False, dy=1.8)
    rel([(dx_, dy_), (50, dy_), (50, jy), (jx, jy)], "1:N")
    rel([bot("topics", 0.15), top("prog", 0.6)], "1:1")
    rel([bot("topics", 0.6), top("rev")], "1:1")
    tb = bot("topics", 0.12)
    rel([tb, (104.5, tb[1] - 3), (104.5, side("res")[1]), side("res")], "1:N")
    rel([(104.5, side("res")[1]), (104.5, side("other")[1]), side("other")], "1:N")
    tr = bot("topics", 0.97)
    rel([tr, (129.2, tr[1] - 2), (129.2, side("tasks")[1]), side("tasks")], "1:N")
    rel([bot("tasks"), top("plans")], "N:1")
    label(ax, 65, 2, "Every table carries user_id (FK users, ON DELETE CASCADE) for isolation - omitted from most boxes for space. "
                     "CHECK constraints on statuses, day 0-6, end > start, score <= total.", fs=7)
    save(fig, out("11_er_diagram.png"))


# ------------------------------------------------------------ 12 flowchart tutor
def d12():
    fig, ax = canvas(10, 10, xlim=(0, 100), ylim=(0, 100))
    title(ax, "Flowchart - how the tutor answers a doubt", y=99.5)
    terminator(ax, 50, 93, 42, 5, "Doubt + context (topic/unit/subject)", fs=8.4)
    box(ax, 30, 80, 40, 7, "Resolve context; candidates = notes of the\nsubject (ready materials only)", theme="cyan", fs=7.4)
    box(ax, 30, 68, 40, 8, "TF-IDF cosine of the question alone;\nscore x (1 + boost: topic .6, unit .25, subject .08)", theme="cyan", fs=7.2)
    diamond(ax, 50, 56, 44, 10, "any chunk >= 0.10\n(>= 0.05 if from this topic's notes)?", fs=7.2)
    box(ax, 72, 41, 26, 9, "search other subjects\nof the semester (widened)", theme="cyan", fs=7.2)
    diamond(ax, 85, 28, 26, 9, "chunk >= 0.15?", fs=7.4)
    diamond(ax, 34, 38, 30, 9, "LLM configured?", fs=7.4)
    box(ax, 2, 18, 30, 12, "Claude: answer from numbered\nexcerpts [S1].. ; extra knowledge\nafter 'Beyond your notes:'", theme="grey", fs=7, ls="--")
    box(ax, 36, 18, 30, 12, "Offline: rank sentences of the\nchunks (or lesson sections for\nsimplify / example / steps intents)", theme="green", fs=7)
    box(ax, 72, 8, 26, 10, "'I couldn't find anything about\nthis in your uploaded notes ...'\n(grounding = none)", theme="rose", fs=6.8)
    terminator(ax, 36, 4, 62, 5, "Answer + sources (file, page) + grounding label; saved to thread", fs=7.4)
    arrow(ax, (50, 90.5), (50, 87), theme="grey")
    arrow(ax, (50, 80), (50, 76), theme="grey")
    arrow(ax, (50, 68), (50, 61), theme="grey")
    poly_arrow(ax, [(72, 56), (85, 56), (85, 50)], "no", theme="grey", tidx=0, fs=7.4)
    arrow(ax, (85, 41), (85, 32.5), theme="grey")
    arrow(ax, (85, 23.5), (85, 18), "no", theme="rose", fs=7.4)
    poly_arrow(ax, [(72, 28), (60, 28), (49, 38)], "yes", theme="grey", tidx=0, fs=7.4)
    poly_arrow(ax, [(50, 51), (50, 46), (40, 42)], "yes", theme="grey", tidx=0, fs=7.4)
    poly_arrow(ax, [(19, 38), (17, 38), (17, 30)], "yes", theme="grey", tidx=0, fs=7.4)
    poly_arrow(ax, [(49, 38), (51, 30)], "no", theme="grey", tidx=0, fs=7.4)
    arrow(ax, (17, 18), (25, 6.5), theme="grey")
    arrow(ax, (51, 18), (40, 6.5), theme="grey")
    arrow(ax, (85, 8), (67, 4.5), theme="rose")
    save(fig, out("12_flowchart_tutor_answer.png"))


# ------------------------------------------------------------ 13 flowchart plan
def d13():
    fig, ax = canvas(10, 10.4, xlim=(0, 100), ylim=(0, 104))
    title(ax, "Flowchart - building the daily study plan", y=103.5)
    terminator(ax, 50, 97, 54, 5, "Plan for date d (budget = minutes of that weekday)", fs=8.4)
    diamond(ax, 50, 86, 30, 8, "budget = 0 ?", fs=7.6)
    box(ax, 76, 82.5, 22, 7, "no tasks: 'rest day'", theme="rose", fs=7.4)
    box(ax, 20, 70, 60, 9, "Keep done / skipped / manual / rescheduled tasks; mark revisions whose\ndate arrived as needs_revision; u = clamp((45 - days to exam) / 45, 0, 1)", theme="cyan", fs=7)
    box(ax, 6, 44, 88, 22, "", theme="white")
    label(ax, 50, 63.5, "Score every top-level topic of the current semester", fs=7.8, bold=True, color=INK)
    rules = [("confused", "3.0 + 2u", "clarify, 25 min"), ("needs revision / due", "2.5 + 2u", "revise, 20 min"),
             ("learning", "2.0 + 2u", "continue, 30 min"), ("not started", "1.0 + 3u + order bonus", "learn, estimate or 40 min"),
             ("understood", "0.8 + u", "revise, only if exam <= 7 days")]
    for i, (a, b, c) in enumerate(rules):
        y = 60 - i * 2.6
        ax.text(10, y, a, fontsize=7.2, color=INK)
        ax.text(35, y, b, fontsize=7.2, color=INK, family="DejaVu Sans Mono")
        ax.text(62, y, "-> " + c, fontsize=7.2, color=INK)
    ax.text(10, 60 - 5 * 2.6, "+1.5 if practice < 60 % over >= 3 questions;  -1.0 if skipped in the last 2 days", fontsize=7.2, color=INK)
    box(ax, 25, 33, 50, 7, "sort by score (highest first); attach reasons\n(why + 'exam in n days')", theme="cyan", fs=7.2)
    diamond(ax, 50, 22, 50, 10, "next topic: fits budget, tasks < max_tasks\nand its subject has < 2 tasks ?", fs=7)
    box(ax, 78, 17, 20, 10, "add task\n(fit to remaining\nminutes)", theme="green", fs=7.2)
    terminator(ax, 50, 6, 46, 5, "Save plan; each task shows its reasons")
    arrow(ax, (50, 94.5), (50, 90), theme="grey")
    arrow(ax, (65, 86), (76, 86), "yes", theme="rose", fs=7.2)
    arrow(ax, (50, 82), (50, 79), "no", theme="grey", fs=7.2)
    arrow(ax, (50, 70), (50, 66), theme="grey")
    arrow(ax, (50, 44), (50, 40), theme="grey")
    arrow(ax, (50, 33), (50, 27), theme="grey")
    arrow(ax, (75, 22), (78, 22), "yes", theme="green", fs=7.2)
    poly_arrow(ax, [(88, 27), (88, 36.5), (75, 36.5)], "next topic", theme="green", tidx=1, fs=7)
    poly_arrow(ax, [(25, 22), (12, 22), (12, 36.5), (25, 36.5)], "subject full:\nskip topic", theme="grey", tidx=1, fs=6.8)
    arrow(ax, (50, 17), (50, 8.5), "budget / max tasks reached, or no topics left", theme="grey", fs=7.2)
    save(fig, out("13_flowchart_daily_plan.png"))


# ------------------------------------------------------------ 14 spaced revision
def d14():
    fig, ax = canvas(10, 7.4, xlim=(0, 100), ylim=(0, 74))
    title(ax, "Flowchart - spaced revision (intervals configurable, default 1-3-7-14-30 days)", y=73.5)
    terminator(ax, 50, 67, 46, 5, "Topic marked 'understood' on day t")
    box(ax, 26, 55, 48, 7, "schedule step 0: due = t + intervals[0]  (default +1 day)", theme="cyan", fs=7.4)
    box(ax, 26, 44, 48, 7, "on the due date: status -> needs_revision (reason shown);\ntopic appears in Revision and in the daily plan", theme="amber", fs=7.2)
    diamond(ax, 50, 33, 40, 8, "student revises and rates recall", fs=7.4)
    opts = [("Again", "step -> 0, due +1 day,\nlapses + 1, needs_revision", "rose", 2), ("Hard", "same step,\ninterval / 2 (>= 1)", "amber", 27),
            ("Good", "next step\n(1 -> 3 -> 7 -> 14 -> 30)", "green", 52), ("Easy", "skip one step\n(e.g. 3 -> 14)", "cyan", 77)]
    for name, txt, th, x in opts:
        box(ax, x, 12, 21, 11, f"{name}\n{txt}", theme=th, fs=6.8)
        arrow(ax, (50, 29), (x + 10.5, 23), theme="grey", lw=1)
    terminator(ax, 50, 4, 54, 5, "revisions_done + 1; status understood (except Again); next due date stored")
    for x in (12.5, 37.5, 62.5, 87.5):
        arrow(ax, (x, 12), (50, 6.5), theme="grey", lw=0.9)
    arrow(ax, (50, 64.5), (50, 62), theme="grey")
    arrow(ax, (50, 55), (50, 51), theme="grey")
    arrow(ax, (50, 44), (50, 37), theme="grey")
    save(fig, out("14_flowchart_spaced_revision.png"))


# ------------------------------------------------------------ 15 state diagram
def d15():
    fig, ax = canvas(10, 5.6, xlim=(0, 100), ylim=(0, 56))
    title(ax, "State diagram - topic progress (no automatic 'understood')", y=55.5)
    S = {"ns": (12, 40, "Not started", "grey"), "le": (40, 40, "Learning", "violet"), "un": (75, 40, "Understood", "green"),
         "co": (40, 12, "Confused", "rose"), "nr": (75, 12, "Needs revision", "amber")}
    for k, (cx, cy, t, th) in S.items():
        terminator(ax, cx, cy, 20, 7, t, theme=th, fs=8.2)
    ax.plot([2], [50], "o", color=INK, ms=7)
    arrow(ax, (2.6, 49.4), (6, 43.5), theme="grey")
    arrow(ax, (22, 41), (30, 41), "opens topic /\ncompletes a task", theme="grey", fs=6.8, toff=(0, 4))
    arrow(ax, (50, 41), (65, 41), "student: 'I understand'", theme="green", fs=6.8, toff=(0, 2.4))
    arrow(ax, (40, 36.5), (40, 15.5), "student:\n'confusing'", theme="rose", fs=6.8, toff=(-6, 0))
    arrow(ax, (72, 36.5), (72, 15.5), theme="amber")
    label(ax, 71, 26, "revision date arrives /\npractice < 50 % /\nself-review 'again'", fs=6.6, color=INK, ha="right", bg=WHITE)
    arrow(ax, (79, 15.5), (79, 36.5), theme="green")
    label(ax, 80.5, 26, "self-review\ngood / hard / easy", fs=6.6, color=GREEN, ha="left", bg=WHITE)
    arrow(ax, (47, 15.5), (67, 36.5), "'I understand'", theme="green", fs=6.6, tpos=0.3, toff=(-5, 0))
    arrow(ax, (45, 36.5), (67, 15.5), "practice < 50 %", theme="amber", fs=6.6, tpos=0.3, toff=(5, 0))
    label(ax, 50, 2.5, "The student can set any state manually from the status menu; every change stores its source (auto / manual /\n"
                      "assessment / revision) and a reason shown on the topic page.", fs=7)
    save(fig, out("15_state_topic_progress.png"))


if __name__ == "__main__":
    for f in OLD:
        p = out(f)
        if os.path.exists(p):
            os.remove(p)
            print("removed", f)
    for fn in (d01, d02, d03, d04, d05, d06, d07, d08, d09, d10, d11, d12, d13, d14, d15):
        fn()
