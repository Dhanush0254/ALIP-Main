"""13.Review_2_PPT.pptx: 20 slides, design, methodology and progress. Built from E:\\TKR Projects\\abstracts\\Templates\\Review_2_PPT.pptx."""

import os
import re
import zipfile

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER

from . import facts as F
from . import pptkit as K

TEMPLATE = r"E:\TKR Projects\abstracts\Templates\Review_2_PPT.pptx"
LAYOUT_FOOTER_OLD = "The Hidden Risk of Social Media"

BANNED = ["social media", "fakeddit", "pheme", "snopes", "mcnn", "bank transaction", "hidden risk", "recommender system", "skincare",
          "dayananda", "sindhu", "[student name", "[roll no", "genimage", "resnet", "glove", "manipulat", "sign language", "churn", "fraud",
          "placement", "xgboost"]


def scan_deck(path):
    """Banned strings found anywhere in the saved package (slides, notes, layouts, masters, theme, properties)."""
    hits = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith((".xml", ".rels")):
                t = re.sub(r"<[^>]+>", " ", z.read(n).decode("utf-8", "ignore")).lower()
                for b in BANNED:
                    if b in t:
                        hits.append((n, b))
    return hits


def is_ph(sh, *types):
    return sh.is_placeholder and sh.placeholder_format.type in types


def prepare(prs, review_label):
    for lay in prs.slide_layouts:
        for sh in lay.shapes:
            if sh.has_text_frame and LAYOUT_FOOTER_OLD in sh.text_frame.text:
                K.replace_text(sh, f"{F.PRODUCT}  ·  {review_label}")
    cp = prs.core_properties
    cp.title = f"{F.TITLE}: {review_label}"
    cp.subject = f"Batch {F.BATCH_NO} ({F.SECTION})"
    cp.author = ", ".join(n for n, _ in F.STUDENTS)
    cp.keywords = "adaptive learning, retrieval-augmented generation, TF-IDF, learning analytics, educational document analysis"
    cp.comments = ""
    cp.last_modified_by = ""


def set_title(slide, text, size=None):
    for sh in slide.shapes:
        if is_ph(sh, PP_PLACEHOLDER.TITLE):
            K.replace_text(sh, text, size)
            return sh


def wipe(slide):
    K.clear(slide, lambda sh: sh.is_placeholder)


def agenda(slide, items, colors, cols=3):
    n = len(items)
    rows = (n + cols - 1) // cols
    gx, gy = 0.29, 0.3
    w = (12.13 - gx * (cols - 1)) / cols
    h = min(1.45, (5.3 - gy * (rows - 1)) / rows)
    x0, y0 = 0.6, 1.55
    for i, (n_, label) in enumerate(items):
        r, c = divmod(i, cols)
        x, y = x0 + c * (w + gx), y0 + r * (h + gy)
        K.box(slide, x, y, w, h)
        K.text(slide, x + 0.25, y + 0.14, 1.0, 0.5, n_, size=26, color=colors[i % len(colors)], bold=True, font="Cambria")
        K.text(slide, x + 0.25, y + 0.72, w - 0.5, 0.65, label, size=16, color=K.INK, bold=True)


def title_slide(s, subtitle, label):
    for sh in s.shapes:
        nm = sh.name
        if is_ph(sh, PP_PLACEHOLDER.CENTER_TITLE, PP_PLACEHOLDER.TITLE):
            K.replace_text(sh, F.TITLE, 30)
        elif is_ph(sh, PP_PLACEHOLDER.SUBTITLE, PP_PLACEHOLDER.BODY):
            K.replace_text(sh, subtitle, 20)
        elif nm == "review label":
            K.replace_text(sh, label)
        elif nm == "team":
            K.replace_text(sh, "\n".join(f"{n_}  {r_}" for n_, r_ in F.STUDENTS))
        elif nm == "Text 6":
            K.replace_text(sh, f"{F.GUIDE}, {F.GUIDE_DESIGNATION}")
        elif nm == "Text 7":
            K.replace_text(sh, f"{F.DEPT}\n{F.COLLEGE_SHORT}  ·  Batch {F.BATCH_NO} ({F.SECTION})  ·  {F.YEAR}")


def thank_you(s):
    for sh in s.shapes:
        if is_ph(sh, PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE):
            K.replace_text(sh, "Thank you")
        elif is_ph(sh, PP_PLACEHOLDER.BODY, PP_PLACEHOLDER.SUBTITLE):
            K.replace_text(sh, "Questions and suggestions are welcome.")


def build(out_path):
    prs = Presentation(TEMPLATE)
    prepare(prs, "Review 2")
    S = list(prs.slides)
    assert len(S) == 20, len(S)
    notes = {}
    SR, TU, LE, PL, TT, SY, LAT = F.SRET, F.TUTOR, F.LESSON, F.PLAN, F.TT, F.SYL, F.LAT2
    chk = PL["checks"]

    # ---- 1 title
    title_slide(S[0], "Design, methodology and progress: from timetable and syllabus to grounded topic learning and a daily plan",
                "REVIEW 2  ·  DESIGN, METHODOLOGY AND PROGRESS")
    notes[1] = "This review shows how ALIP is designed and built: the academic data model, the parsers, scoped retrieval, lessons, planner and revision, what is implemented and the first measured results."

    # ---- 2 contents
    s = S[1]
    set_title(s, "Contents")
    wipe(s)
    agenda(s, [("01", "Recap and architecture"), ("02", "Methodology and evaluation data"), ("03", "Ingestion and parsers"), ("04", "Algorithms and configuration"),
               ("05", "Decision logic, data flow, database"), ("06", "Technology stack"), ("07", "Implementation progress and results"),
               ("08", "Output screens and testing"), ("09", "Challenges and next steps")],
           [K.ORANGE, K.BLUE, K.GREEN, K.PURPLE, K.ORANGE, K.BLUE, K.GREEN, K.PURPLE, K.ORANGE])
    notes[2] = "Agenda for the design and progress review."

    # ---- 3 recap
    s = S[2]
    set_title(s, "Recap: problem and proposed system")
    wipe(s)
    W = 3.85
    for i, (t, b_, col, gl) in enumerate([
        ("Problem", "A student's semester lives in scattered files: timetable, syllabi, notes, exam dates. Portals store them, chatbots answer from the internet, and nothing says what to study today.", K.ORANGE, "!"),
        ("Proposed system", "Timetable -> semester -> subjects -> syllabus -> units -> topics -> notes -> learning -> tutor -> progress -> revision -> daily plan. Everything is grounded in the student's own material.", K.BLUE, "i"),
        ("Why a redesign", f"Our first version (upload and ask) was measured: keyword topics, 'UNIT-I' headings 0 of 5, {F.ABS['off_topic_answered_by_shipped']} of {F.ABS['n_off_topic']} off-topic questions answered, no plan or revision. Version 2 rebuilds the product around the semester.", K.GREEN, "B"),
    ]):
        K.card(s, 0.6 + i * (W + 0.29), 1.5, W, 4.7, t, b_, col, gl, body_size=18)
    notes[3] = "Recap of Review 1 and the reason for the redesign: the evaluation of version 1 showed it solved the wrong problem (finding an answer) instead of organising a semester."

    # ---- 4 architecture
    s = S[3]
    set_title(s, "System architecture")
    wipe(s)
    K.picture(s, F.diag("01_system_architecture.png"), 0.6, 1.3, 7.6, 5.5)
    K.text(s, 8.5, 1.5, 4.2, 5.2, [
        ("**Layers**", {"space_after": 8}),
        ("Presentation: React 19 app, 17 screens (setup, semester, subjects, unit, topic, planner, revision, progress, tutor, settings).", {"bullet": True}),
        (f"API: FastAPI, {F.API_ENDPOINTS} endpoints in 5 routers, signed session cookie, owner check on every id.", {"bullet": True}),
        ("Services: parsers, extraction + OCR, processing pipeline, scoped retrieval, lessons and tutor, planner.", {"bullet": True}),
        (f"Storage: SQLite, {F.CODE['tables']} tables with versioned migrations, and per-user upload folders. Claude is optional.", {"bullet": True}),
    ], size=15, color=K.INK)
    notes[4] = "Five routers (auth, academic, materials, learning, study) call shared services. The original Flask app and its utilities are kept."

    # ---- 5 methodology workflow
    s = S[4]
    set_title(s, "Methodology: the student's workflow")
    wipe(s)
    K.flow(s, 0.6, 1.5, 12.13, 1.2, [("Timetable", K.NAVY), ("Semester and exams", K.NAVY), ("Syllabus -> units -> topics", K.GREEN), ("Notes per topic", K.PURPLE),
                                      ("Topic learning + tutor", K.ORANGE), ("Progress and revision", K.BLUE), ("Daily plan", K.NAVY)], size=12, gap=0.22)
    for i, (t, b_) in enumerate([("Review before saving", "Timetables and syllabi are parsed into drafts; the student corrects them on a review screen. Automatic extraction never writes directly."),
                                 ("Grounded by construction", "Lessons and tutor answers come from the student's notes, with file and page; anything else is labelled 'beyond your notes'."),
                                 ("Honest progress", "Opening a topic never marks it understood; the student decides, practice scores and due revisions can move it back.")]):
        x = 0.6 + i * 4.14
        K.box(s, x, 3.1, 3.85, 3.4)
        K.text(s, x + 0.25, 3.25, 3.4, 0.5, t, size=20, color=K.INK, bold=True)
        K.text(s, x + 0.25, 3.9, 3.4, 2.5, b_, size=17, color=K.TXT)
    notes[5] = "The workflow is the product's navigation as well: Setup, My Semester, My Subjects, topic pages, Planner, Revision, Progress."

    # ---- 6 dataset
    s = S[5]
    set_title(s, "Evaluation data")
    wipe(s)
    for i, (v, l, c) in enumerate([(str(SY["fixtures"]), f"labelled syllabi ({SY['units_gold']} units, {SY['items_micro']['gold']} items)", K.BLUE),
                                   (str(TT["gold_entries"]), f"timetable slots in {TT['cases']} generated timetables", K.GREEN),
                                   (str(F.INGEST["chunks"]), "chunks: 36 topic notes (6 subjects)", K.ORANGE),
                                   (f"{F.CORPUS['questions']} + {F.CORPUS['off_topic_questions']}", "in-scope + off-topic questions", K.PURPLE)]):
        K.tile(s, 0.6 + i * 3.1, 1.45, 2.9, 1.25, v, l, c, vsize=28, lsize=12)
    K.text(s, 0.6, 3.0, 12.13, 3.9, [
        ("**Notes corpus:** 36 English Wikipedia articles (CC BY-SA 4.0, pinned revisions), 6 subjects x 6 topics; each article is uploaded as the notes of its own topic. No real student files were available.", {"bullet": True, "size": 16, "space_after": 8}),
        ("**72 hand-written questions:** 24 fact, 24 definition, 24 reasoning (the question types of [1]); the gold evidence is a sentence copied from the notes. 12 off-topic questions test refusal.", {"bullet": True, "size": 16, "space_after": 8}),
        ("**Syllabus fixtures:** 8 syllabi in common B.Tech layouts (UNIT - I, next-line titles with hours, Module, Chapter with bullets, two courses in one file, no headings, DOCX), outlines labelled by hand. Written by the team: an upper bound.", {"bullet": True, "size": 16, "space_after": 8}),
        ("**Timetable fixtures:** DOCX grid with legend, text, days as columns, ruled PDF, PNG image (OCR), DOCX with period row and merged lab.", {"bullet": True, "size": 16}),
    ], size=15, color=K.INK)
    notes[6] = "Be upfront: the parsers are measured on files the team wrote or generated, and the notes are Wikipedia text, not real student material."

    # ---- 7 preprocessing
    s = S[6]
    set_title(s, "Ingestion and parsing")
    wipe(s)
    for i, (t, b_, col, gl) in enumerate([
        ("Validate and extract", "Extension, file signature and size (<= 20 MB) checked. PDF via PyMuPDF; pages with under 40 characters are rendered and OCR'd (RapidOCR); DOCX paragraphs and tables; images OCR'd.", K.BLUE, "1"),
        ("Clean and chunk", f"Hyphen breaks joined, page numbers removed; sentence- and line-aware chunks of about 170 words with whole-sentence overlap, never across pages ({F.INGEST['chunks']} chunks, mean {F.INGEST['mean_chunk_words']:.0f} words).", K.GREEN, "2"),
        ("Timetable parser", "Tables, OCR boxes laid out as a grid, or text lines; days in rows or columns, time ranges, periods, merged labs, breaks, legend of codes and faculty.", K.ORANGE, "3"),
        ("Syllabus parser", "UNIT / Module / Chapter headings (roman or arabic), titles inline or on the next line, hours, 'Heading: a, b, c' -> topic + subtopics, stops at text books and outcomes.", K.PURPLE, "4")]):
        K.card(s, 0.6 + i * 3.1, 1.5, 2.9, 4.75, t, b_, col, gl, body_size=13)
    K.text(s, 0.6, 6.4, 12.13, 0.5, "Processing runs in the background with a visible status (queued, processing, ready, needs OCR, failed) and a processing log per file.", size=14, color=K.TXT, align="c", italic=True)
    notes[7] = "Parsers produce drafts; the review screens let the student fix anything before it is saved."

    # ---- 8 algorithms
    s = S[7]
    set_title(s, "Algorithms")
    wipe(s)
    rows = [["Component", "Algorithm and parameters"],
            ["Scoped retrieval", "TF-IDF 1-2 grams, sublinear tf, cosine over the subject's chunks; boost topic 0.6, subtopic 0.5, unit 0.25; widen to other subjects if nothing matches"],
            ["Tutor relevance", "answer only if cosine >= 0.10 (>= 0.05 for the topic's own notes, >= 0.15 from other subjects); otherwise say the notes do not cover it"],
            ["Lessons (offline)", "rank note sentences against topic + subtopics; pick definition, steps, examples, applications; 6 levels; cached by a hash of the source"],
            ["Planner", "score: confused 3.0, revision due 2.5, in progress 2.0, not started 1.0, + exam urgency; fill the day's minutes, max tasks, 2 per subject"],
            ["Spaced revision", "intervals 1, 3, 7, 14, 30 days (configurable); again -> tomorrow, hard -> same step, good -> next, easy -> skip one"]]
    K.table(s, 0.6, 1.4, [2.3, 6.6], rows, font_size=12, row_h=0.85, first_bold=True)
    K.tile(s, 9.9, 1.4, 2.83, 1.45, "0", "trained parameters", K.BLUE, vsize=28, lsize=11)
    K.tile(s, 9.9, 3.0, 2.83, 1.45, "6", "lesson levels", K.GREEN, vsize=28, lsize=11)
    K.tile(s, 9.9, 4.6, 2.83, 1.45, f"{PL['generate_ms']['median']:.1f} ms", "median plan generation", K.ORANGE, vsize=22, lsize=11)
    notes[8] = "SAC-RAG adapts retrieval by question type with LLMs [1]; we adapt by academic scope with TF-IDF, and compact the context by sentence selection. With an API key, Claude writes lessons and answers from the same retrieved notes."

    # ---- 9 configuration
    s = S[8]
    set_title(s, "Experiment configuration (nothing is trained)")
    wipe(s)
    rows = [["Setting", "Value"],
            ["Corpus", f"36 topic notes in 6 subjects, {F.INGEST['chunks']} chunks"],
            ["Questions", "72 in-scope (24 per type) + 12 off-topic"],
            ["Metrics", "Hit@k, MRR@10, answer key in answer, refusals, parser precision/recall/F1, verbatim grounding"],
            ["Scopes compared", "whole semester (no context), subject page, topic page"],
            ["Planner study", "400 random learning states, budgets 0-240 min, max tasks 3/5/8"],
            ["Hardware", f"{F.ENV['cpu']}, {F.ENV['ram']}, no GPU; Python {F.ENV['python']}, scikit-learn {F.ENV['sklearn']}"],
            ["LLM", "not measured (no API key); every number is the offline engine"]]
    K.table(s, 0.6, 1.4, [2.1, 10.03], rows, font_size=14, row_h=0.62, first_bold=True)
    notes[9] = "The product has no training stage. scripts/run_experiments_v2.py regenerates every number in about 35 seconds."

    # ---- 10 decision logic
    s = S[9]
    set_title(s, "Decision logic: the tutor's answer")
    wipe(s)
    K.picture(s, F.diag("12_flowchart_tutor_answer.png"), 0.6, 1.3, 5.6, 5.6)
    K.text(s, 6.5, 1.5, 6.2, 5.3, [
        ("**Context travels with the question.** On a topic page the tutor searches that topic's notes first, then the subject.", {"bullet": True, "space_after": 9}),
        ("**Relevance threshold.** Below cosine 0.10 the offline tutor says the notes do not cover the question instead of guessing.", {"bullet": True, "space_after": 9}),
        ("**Widening is labelled.** If the subject has nothing, other subjects are searched with a stricter 0.15 and the answer says 'from your other notes'.", {"bullet": True, "space_after": 9}),
        ("**LLM is optional.** With a key, Claude answers from the same excerpts and must mark anything else 'Beyond your notes'.", {"bullet": True}),
    ], size=16, color=K.INK)
    notes[10] = f"Measured effect: {TU['off_topic_refused']} of {TU['off_topic_questions']} off-topic questions refused on the subject page (version 1: 3 of 12), all {TU['in_scope_questions']} in-scope questions still answered."

    # ---- 11 data flow and modules
    s = S[10]
    set_title(s, "Data flow and modules")
    wipe(s)
    K.picture(s, F.diag("04_dfd_level1.png"), 0.6, 1.3, 6.2, 5.6)
    rows = [["Module", "Role"], ["routers/academic.py", "semesters, timetable, subjects, syllabus, units, topics"],
            ["routers/materials.py", "upload, status, rename, move, replace"], ["routers/learning.py", "topic page, lessons, practice, tutor"],
            ["routers/study.py", "dashboard, planner, revision, progress"], ["services/*_parser.py", "timetable and syllabus drafts"],
            ["services/retrieval.py", "scoped TF-IDF retrieval"], ["services/planner.py", "states, revision, daily plan"]]
    K.table(s, 7.1, 1.5, [2.6, 3.03], rows, font_size=11, row_h=0.6)
    notes[11] = "Level-1 data flow. Routers stay thin; the services hold the logic and are measured directly by the experiment script."

    # ---- 12 database and UML
    s = S[11]
    set_title(s, "Database design and UML")
    wipe(s)
    K.picture(s, F.diag("11_er_diagram.png"), 0.6, 1.35, 6.0, 5.1)
    K.picture(s, F.diag("07_uml_class_diagram.png"), 6.8, 1.35, 5.9, 5.1)
    K.text(s, 0.6, 6.55, 12.13, 0.4, f"SQLite, {F.CODE['tables']} tables: users -> semesters -> subjects -> units -> topics; documents and chunks per subject/unit/topic; progress, revision, sessions, plans, tasks, cached resources. Every row owned by a user.", size=12, color=K.TXT, align="c", italic=True)
    notes[12] = "Migration 1 upgrades a version-1 database in place; old uploads appear as unsorted materials the student can file."

    # ---- 13 technology stack
    s = S[12]
    set_title(s, "Technology stack")
    wipe(s)
    E = F.ENV
    rows = [["Layer", "Technology"], ["Retrieval and analysis", f"scikit-learn {E['sklearn']} (TF-IDF, cosine), NumPy {E['numpy']}, PyMuPDF {E['pymupdf']}, python-docx {E['python-docx']}"],
            ["OCR", f"RapidOCR {E['rapidocr']}; Claude vision as fallback when configured"],
            ["API", f"FastAPI {E['fastapi']}, Uvicorn {E['uvicorn']}, Pydantic, Starlette sessions"],
            ["Front end", f"React {E['react']}, TypeScript {E['typescript']}, Vite {E['vite']}, Tailwind {E['tailwind']}, TanStack Query, Radix UI, Recharts"],
            ["Storage", f"SQLite ({F.CODE['tables']} tables, versioned migrations) and per-user upload folders"],
            ["Optional generation", "Anthropic API (Claude), only when ANTHROPIC_API_KEY is set"],
            ["Testing", f"pytest ({F.TESTS['tests']} tests), API smoke test, Playwright walk-through"]]
    K.table(s, 0.6, 1.5, [3.0, 9.13], rows, font_size=15, row_h=0.62, first_bold=True)
    notes[13] = f"Python {E['python']} on Windows 11. run.bat installs packages and starts both servers; in production the backend also serves the built frontend."

    # ---- 14 implementation progress
    s = S[13]
    set_title(s, "Implementation progress")
    wipe(s)
    rows = [["Component", "Status", "Evidence"],
            ["Semester, timetable import with review, exams", "Done", f"{TT['correct']} / {TT['gold_entries']} slots"],
            ["Syllabus -> units -> topics with review editor", "Done", f"items F1 {SY['items_micro']['f1']:.3f}"],
            ["Materials per subject / unit / topic, OCR, status", "Done", f"{F.INGEST['materials']} files, {F.INGEST['chunks']} chunks"],
            ["Topic page: lessons, practice, saved notes, tutor", "Done", f"grounding {F.pct(LE['grounding_fidelity'])}"],
            ["Progress, spaced revision, daily planner, dashboard", "Done", f"{chk['within_budget']} / {chk['plans']} plans in budget"],
            ["Claude mode (lessons, tutor, parsers)", "Coded", "not measured, no API key"],
            ["Dense embeddings, LLM compression", "Not done", "objective 2 open"]]
    K.table(s, 0.6, 1.5, [5.6, 1.4, 5.13], rows, font_size=14, row_h=0.62)
    notes[14] = "State of the code base: the whole workflow is implemented; the gaps are semantic embeddings and the unmeasured LLM mode."

    # ---- 15 preliminary results
    s = S[14]
    set_title(s, "Preliminary results")
    wipe(s)
    for i, (v, l, c) in enumerate([(f"{SY['units_gold']}/{SY['units_gold']}", f"syllabus units found (v1: {SY['v1_unit_headings_recognised']})", K.BLUE),
                                   (f"{TT['correct']}/{TT['gold_entries']}", "timetable slots correct", K.GREEN),
                                   (f"{SR['subject']['hit4']:.3f}", "Hit@4 on the subject page", K.PURPLE),
                                   (f"{TU['off_topic_refused']}/{TU['off_topic_questions']}", "off-topic refused (v1: 3/12)", K.ORANGE)]):
        K.tile(s, 0.6 + i * 3.1, 1.45, 2.9, 1.25, v, l, c, vsize=28, lsize=12)
    K.picture(s, F.fig("fig_v2_scoped_retrieval.png"), 0.6, 2.95, 7.6, 3.9)
    K.card(s, 8.5, 2.95, 4.23, 3.9, "Reading",
           f"Knowing the subject raises Hit@1 from {SR['semester']['hit1']:.3f} to {SR['subject']['hit1']:.3f} and Hit@4 from {SR['semester']['hit4']:.3f} to {SR['subject']['hit4']:.3f}; "
           f"the extra topic boost raises Hit@10 ({SR['topic']['hit10']:.3f}) but not Hit@1. {F.pct(LE['grounding_fidelity'])} of lesson sentences are copied from the student's notes. "
           "Parser results are on the team's own fixtures: an upper bound.", K.BLUE, "i", body_size=13)
    notes[15] = "72 questions give wide intervals; only the larger differences matter. Datasets differ from the base paper, so no number is compared directly."

    # ---- 16 output screens
    s = S[15]
    set_title(s, "Output screens")
    wipe(s)
    K.picture(s, F.shot("14_topic_learning.png"), 0.6, 1.3, 7.4, 4.65, border=True)
    K.picture(s, F.shot("07_dashboard.png"), 8.3, 1.3, 4.43, 2.77, border=True)
    K.picture(s, F.shot("06_timetable_review.png"), 8.3, 4.2, 4.43, 2.77, border=True)
    K.text(s, 0.6, 6.05, 7.4, 0.9, "Topic page for 'Database normalization': objectives, real signals, lesson sections labelled 'from your notes', tutor in context. Right: the dashboard's plan with reasons, and the timetable review after uploading a DOCX.", size=12, color=K.TXT)
    notes[16] = "Real screenshots of the running application captured with Playwright. Fourteen days of past study sessions were simulated in the scratch database so the progress chart has data; everything else was created through the application."

    # ---- 17 testing
    s = S[16]
    set_title(s, "Initial testing and observations")
    wipe(s)
    for i, (v, l, c) in enumerate([(f"{F.TESTS['tests'] - F.TESTS['failures'] - F.TESTS['errors']} / {F.TESTS['tests']}", "pytest tests passed", K.GREEN),
                                   (f"{F.SMOKE_TOTAL} / {F.SMOKE_TOTAL}", "API smoke calls", K.BLUE),
                                   (f"{LAT['POST /api/tutor/ask (topic)']['median']:.0f} ms", "median tutor answer", K.ORANGE),
                                   (f"{LAT['GET /api/dashboard']['median']:.0f} ms", "median dashboard", K.PURPLE)]):
        K.tile(s, 0.6 + i * 3.1, 1.45, 2.9, 1.25, v, l, c, vsize=26, lsize=12)
    rows = [["Observation", "Action"],
            ["Heading lines were glued to the next sentence in chunks", "Line-aware chunking with whole-sentence overlap"],
            ["Appending the topic title made any question look relevant", "Judge relevance on the question alone"],
            ["Off-topic questions matched by coincidence ('capital')", "Thresholds 0.10 / 0.05 / 0.15; dense retrieval is future work"],
            ["Short-answer questions missing for 7 of 36 topics offline", "Reported; LLM mode or better patterns needed"]]
    K.table(s, 0.6, 3.05, [6.0, 6.13], rows, font_size=14, row_h=0.72)
    notes[17] = "Tests cover security, isolation between users (every id-addressed route returns 404 to another user), parsers, materials, learning and planning."

    # ---- 18 challenges
    s = S[17]
    set_title(s, "Challenges and corrective actions")
    wipe(s)
    rows = [["Challenge", "Corrective action"],
            ["Real timetables and syllabi vary widely", "Several parsing strategies plus a review screen; nothing is saved without the student's confirmation"],
            ["No real student data or ground truth", "Hand-labelled fixtures, a notes corpus with verifiable evidence; limits stated"],
            ["Scans and photos of notes", "RapidOCR offline, rendered PDF pages, 'needs OCR' status and Reprocess"],
            ["False mastery from page views or time", "Only the student or a successful revision sets 'understood'; time capped by wall clock"],
            ["Avoid repeated AI cost", "Lessons and resources cached by a hash of their source notes"]]
    K.table(s, 0.6, 1.5, [5.6, 6.53], rows, font_size=15, row_h=0.85)
    notes[18] = "Each challenge led to a design rule that the tests now check."

    # ---- 19 next steps
    s = S[18]
    set_title(s, "Next steps")
    wipe(s)
    for i, (t, b_, col, gl) in enumerate([
        ("Retrieve semantically", "Add dense embeddings with BM25 (Hit@4 0.889 in our version-1 test) to close objective 2 and reduce coincidental matches.", K.BLUE, "1"),
        ("Measure the LLM mode", "Run the same questions with Claude lessons and tutor answers; check the 'Beyond your notes' labelling.", K.GREEN, "2"),
        ("Real files", "Collect real college timetables and syllabi (with consent) to measure the parsers outside our fixtures.", K.ORANGE, "3"),
        ("Validate with students", "A small user study of the planner and revision schedule; knowledge tracing [2].", K.PURPLE, "4")]):
        K.card(s, 0.6 + i * 3.1, 1.6, 2.9, 4.6, t, b_, col, gl, body_size=17)
    notes[19] = "Plan to the final review and beyond; items 1 and 3 address the largest measured gaps."

    # ---- 20 thank you
    thank_you(S[19])
    notes[20] = "Likely questions: how a messy timetable is handled; why TF-IDF; how answers stay grounded; how the plan is chosen."

    for i, sl in enumerate(S, 1):
        K.set_notes(sl, notes[i])
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    prs.save(out_path)
    K.rename_theme(out_path, "Adaptive Learning")
    return out_path


if __name__ == "__main__":
    p = build(os.path.join(F.BATCH, "13.Review_2_PPT.pptx"))
    print(p, scan_deck(p))
