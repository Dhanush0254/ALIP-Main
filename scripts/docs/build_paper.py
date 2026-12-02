"""Builds 19.IEEE_Paper.docx (two-column, 6 pages) for ALIP version 2 from facts.py (experiments/results_v2.json and the
v1 baseline in experiments/*.json, the same numbers as docs/REPORT_FACTS.md), the diagrams and the screenshots.

    python -m scripts.docs.build_paper            # from 8.ProjectCode, system python
"""

import os

from PIL import Image

from . import facts as F
from . import refs as REFMOD
from .paper import Paper

pct, f2, f3 = F.pct, F.f2, F.f3


def c(*nums):
    """Citation marker resolved by Paper.expand (global reference numbers in refs.py)."""
    return "{r:%s}" % ",".join(str(n) for n in nums)


# --------------------------------------------------------------------------- figures
def _box(ax, x, y, w, h, text, fc="#F2F5FA", ec="#1F4E79", fs=10, bold=False):
    from matplotlib.patches import FancyBboxPatch

    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fc, ec=ec, lw=1.5))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else "normal", linespacing=1.15)


def _arrow(ax, p, q, color="#475569", ls="-", lw=1.5):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, ls=ls, shrinkA=0, shrinkB=0))


def make_figures():
    """Compact figures for the paper (large type so they read at column width), written to docs/figures/paper_*.png."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 11})
    out = {}
    BLUE, TEAL, AMBER, PURPLE, GREY = "#2f5bd3", "#0f8a7e", "#b26a00", "#6b52d6", "#64748b"

    # ---- Fig. 1 architecture
    fig, ax = plt.subplots(figsize=(6.8, 4.3))
    ax.set_xlim(0, 100); ax.set_ylim(0, 64); ax.axis("off")
    _box(ax, 1, 46, 30, 16, "Browser: React 19\nsemester, subject, unit,\ntopic, planner, revision,\nprogress pages", "#E8EEFC", BLUE, 9.5, True)
    _box(ax, 37, 46, 30, 16, f"FastAPI service\n{F.API_ENDPOINTS} JSON endpoints\nsigned session cookie\nowner check on every id", "#E3F4F1", TEAL, 9.5, True)
    _box(ax, 74, 46, 25, 16, "Anthropic API\n(optional: lessons,\ntutor, parsing, OCR)", "#F1F5F9", GREY, 9.5)
    svc = [("Extraction + OCR\nPyMuPDF, DOCX,\nRapidOCR", 1), ("Timetable and\nsyllabus parsers", 21), ("Scoped TF-IDF\nretrieval +\nthresholds", 41),
           ("Lessons, resources,\ntutor (cached)", 61), ("Planner +\nspaced revision", 81)]
    for t, x in svc:
        _box(ax, x, 22, 18, 16, t, "#EFE9FB", PURPLE, 8.6)
    _box(ax, 1, 2, 48, 12, f"SQLite: {F.CODE['tables']} tables, versioned migrations,\nevery row owned by a user", "#FFF6E5", AMBER, 9)
    _box(ax, 53, 2, 46, 12, "uploads/<user>/ originals;\nbackground processing jobs", "#FFF6E5", AMBER, 9)
    _arrow(ax, (31, 56), (37, 56), BLUE); _arrow(ax, (37, 51), (31, 51), BLUE)
    _arrow(ax, (67, 54), (74, 54), GREY, "--")
    for x in (10, 30, 50, 70, 90):
        _arrow(ax, (52, 46), (x, 38), TEAL, lw=1.0)
    _arrow(ax, (25, 22), (25, 14), AMBER); _arrow(ax, (75, 22), (75, 14), AMBER)
    out["arch"] = os.path.join(F.FIGS, "paper_architecture.png")
    fig.savefig(out["arch"], dpi=150, bbox_inches="tight"); plt.close(fig)

    # ---- Fig. 2 workflow and learning loop
    fig, ax = plt.subplots(figsize=(6.8, 4.2))
    ax.set_xlim(0, 100); ax.set_ylim(0, 64); ax.axis("off")
    ax.text(1, 61, "Set-up (once per semester): parse, review, save", fontsize=10, color=BLUE, fontweight="bold")
    steps = ["Timetable\nupload", "Semester +\nsubjects", "Syllabus\nparse", "Units and\ntopics", "Notes per\ntopic"]
    xs = [1, 21, 41, 61, 81]
    for i, (x, t) in enumerate(zip(xs, steps)):
        _box(ax, x, 44, 18, 13, t, "#E8EEFC", BLUE, 9.5)
        if i:
            _arrow(ax, (xs[i - 1] + 18, 50.5), (x, 50.5), BLUE)
    ax.text(1, 37, "Learning loop (every day)", fontsize=10, color=TEAL, fontweight="bold")
    loop = [("Daily plan\nwith reasons", 1, 18), ("Topic page:\nlesson, practice", 26, 18), ("Tutor: scoped\nretrieval", 51, 18), ("Progress\nsignals", 76, 18)]
    for t, x, y in loop:
        _box(ax, x, y, 22, 13, t, "#E3F4F1", TEAL, 9.5)
    for a_, b_ in ((23, 26), (48, 51), (73, 76)):
        _arrow(ax, (a_, 24.5), (b_, 24.5), TEAL)
    _box(ax, 38, 1, 30, 11, "Spaced revision\n1-3-7-14-30 days", "#FFF6E5", AMBER, 9.5)
    _arrow(ax, (87, 18), (68, 8), AMBER); _arrow(ax, (38, 6), (12, 18), AMBER)
    _arrow(ax, (90, 44), (90, 31), BLUE, "--")
    out["flow"] = os.path.join(F.FIGS, "paper_flow.png")
    fig.savefig(out["flow"], dpi=150, bbox_inches="tight"); plt.close(fig)

    # ---- Fig. 3 results
    fig, (a, b) = plt.subplots(2, 1, figsize=(6.8, 5.6), gridspec_kw={"hspace": 0.8})
    groups = [("v1 retriever", {"hit1": F.hit(F.SHIPPED, 1), "hit4": F.hit(F.SHIPPED, 4), "hit10": F.hit(F.SHIPPED, 10), "mrr10": F.RET[F.SHIPPED]["mrr10"]})]
    groups += [("v2 semester", F.SRET["semester"]), ("v2 subject page", F.SRET["subject"]), ("v2 topic page", F.SRET["topic"])]
    x = range(len(groups))
    for off, lab, col, key in ((-0.3, "Hit@1", BLUE, "hit1"), (-0.1, "Hit@4", TEAL, "hit4"), (0.1, "Hit@10", PURPLE, "hit10"), (0.3, "MRR@10", AMBER, "mrr10")):
        a.bar([i + off for i in x], [g[1][key] for g in groups], 0.19, color=col, label=lab)
    a.set_xticks(list(x)); a.set_xticklabels([g[0] for g in groups], fontsize=10)
    a.set_ylim(0, 1.12); a.set_ylabel("72 questions")
    a.legend(ncol=4, frameon=False, loc="upper left", fontsize=9.5)
    a.set_title("(a) Retrieval by where the question is asked", fontsize=11.5)
    a.spines[["top", "right"]].set_visible(False)
    labels = ["Off-topic refused\n(v1)", "Off-topic refused\n(subject page)", "Off-topic refused\n(topic page)", "In-scope\nanswered", "Lesson sentences\nverbatim in notes"]
    vals = [F.ABS["off_topic_refused_by_shipped"] / F.ABS["n_off_topic"], F.TUTOR["off_topic_refused"] / F.TUTOR["off_topic_questions"],
            F.TUTOR["off_topic_refused_topic_page"] / F.TUTOR["off_topic_questions"],
            (F.TUTOR["in_scope_questions"] - F.TUTOR["in_scope_refused"]) / F.TUTOR["in_scope_questions"], F.LESSON["grounding_fidelity"]]
    bars = b.bar(range(5), vals, color=[GREY, BLUE, BLUE, TEAL, PURPLE])
    for r, v in zip(bars, vals):
        b.text(r.get_x() + r.get_width() / 2, v + 0.02, f"{v:.2f}", ha="center", fontsize=9.5)
    b.set_xticks(range(5)); b.set_xticklabels(labels, fontsize=8.8); b.set_ylim(0, 1.15)
    b.set_title("(b) Tutor abstention and lesson grounding (offline engine)", fontsize=11.5)
    b.spines[["top", "right"]].set_visible(False)
    out["results"] = os.path.join(F.FIGS, "paper_results.png")
    fig.savefig(out["results"], dpi=150, bbox_inches="tight"); plt.close(fig)

    # ---- Fig. 4 / 5: real screenshots, cropped to the application area (sidebar removed)
    for name, src, box in (("topic", "14_topic_learning.png", (240, 56, 1440, 900)), ("dashboard", "07_dashboard.png", (240, 56, 1440, 900))):
        p = os.path.join(F.FIGS, f"paper_{name}.png")
        Image.open(F.shot(src)).convert("RGB").crop(box).save(p)
        out[name] = p
    for old in ("paper_ask.png", "paper_roadmap.png"):
        try:
            os.remove(os.path.join(F.FIGS, old))
        except OSError:
            pass
    return out


# --------------------------------------------------------------------------- text
def build(path):
    figs = make_figures()
    env = F.ENV
    S, T, L, PL = F.SRET, F.TUTOR, F.LESSON, F.PLAN["checks"]
    sub, sem, top = S["subject"], S["semester"], S["topic"]
    syl, tt = F.SYL, F.TT
    P = Paper()
    authors = [[n, "Dept. of Computer Science and Engineering", "TKR College of Engineering & Technology", "[CITY]", "Roll No. " + r, "[email address]"] for n, r in F.STUDENTS]
    authors.append([F.GUIDE, f"{F.GUIDE_DESIGNATION}, Project Guide", "Dept. of Computer Science and Engineering", "TKR College of Engineering & Technology", "[CITY]", "[email address]"])
    P.title_block("ALIP: A Semester-Aware Learning Platform that Teaches from a Student's Own Syllabus and Notes", authors)
    P.begin_two_columns()

    P.abstract(
        "Engineering students receive a timetable, a syllabus and notes for six to eight subjects each semester, yet learning tools treat these as unrelated files and general chatbots answer "
        "without the syllabus in view. We present ALIP, a web platform that turns these documents into a structured semester and a daily study plan. A timetable parser and a syllabus parser "
        "propose the semester's subjects and a unit-topic-subtopic outline that the student reviews; notes are attached to topics; each topic gets a lesson assembled from the notes, practice "
        "material and a tutor whose retrieval is scoped to the current subject or topic; progress states, spaced revision and an explainable planner close the loop. Measured offline on "
        f"hand-labelled syllabi and generated timetables, the parsers recover {syl['items_micro']['f1']:.3f} F1 of syllabus items and {tt['correct']}/{tt['gold_entries']} timetable slots. "
        f"On a 72-question notes corpus, subject scoping raises Hit@4 from {sem['hit4']:.3f} to {sub['hit4']:.3f}; {pct(L['grounding_fidelity'])} of lesson sentences are verbatim from the notes; "
        f"off-topic refusals rise from {F.ABS['off_topic_refused_by_shipped']}/12 to {T['off_topic_refused']}/12. LLM mode was not measured.",
        ["document analysis", "educational technology", "learning analytics", "personalised study planning", "retrieval-augmented generation", "spaced repetition"])

    # ------------------------------------------------------------------ I
    P.heading("I", "Introduction")
    P.para("A B.Tech student starts each semester with a timetable, a syllabus per subject divided into units, and a growing pile of lecture notes, slides and scanned pages. "
           "What the student needs each evening is an answer to a practical question: what should I study today, and how do I learn it from the material my course actually prescribes? "
           f"Learning portals store the files without reading them; large language models explain well but may answer from public text rather than the prescribed source, which retrieval-augmented generation (RAG) addresses by answering from retrieved passages {c(4)}.")
    P.para(f"Our first version of the platform followed the common pattern of a document chatbot: upload files, ask questions, take a quiz, see weak keywords. Its own evaluation showed why that is not enough: "
           f"topics were TF-IDF keywords, the syllabus formats used by our university (\"UNIT - I\", modules) were not recognised, {F.ABS['off_topic_answered_by_shipped']} of {F.ABS['n_off_topic']} off-topic questions "
           "were answered from unrelated notes, and progress meant quiz accuracy only, with no semester, no exams and no revision schedule. The base paper, SAC-RAG "
           f"{c(1)}, adapts retrieval to the question type and compresses context with an LLM; educational systems personalise tutoring with knowledge tracing {c(2, 17)} or assess essays {c(3)}. "
           "None of them organises a student's own semester.")
    P.para("The cost of the status quo is concrete. Before an internal examination a student must work out which units are prescribed, which notes cover them, which topics were already "
           "understood and which are due for another look, and then fit that into the hours left after classes. A chatbot answers questions but cannot do this bookkeeping, because it does not know the "
           "syllabus, the timetable, the examination dates or what the student has already learned. We therefore treat the semester itself as the primary object and place question answering inside it.")
    P.para("This paper makes four contributions: (1) parsers that turn a timetable and a syllabus into an editable academic structure, with a human review step instead of blind trust; "
           "(2) retrieval scoped by academic context (topic, unit, subject, semester) with relevance thresholds so the tutor declines what the notes do not cover; (3) topic lessons and practice built "
           "only from the student's notes, cached by a hash of their sources, with every section labelled by origin; and (4) a transparent progress model, spaced revision and a daily planner whose "
           f"every task carries its reason, all measured offline with {F.TESTS['tests']} automated tests. Section II reviews related work, III gives the method, IV the results and V concludes.")
    P.sub("A", "System Hardware")
    P.para(f"All measurements ran on one desktop: {env['cpu']}, {env['ram']} RAM, {env['gpu']}, {env['os']}. Building a topic lesson takes a median of {L['lesson_ms_cold']['median']:.0f} ms ({L['lesson_ms_cached']['median']:.0f} ms from the cache) and a tutor answer "
           f"{F.LAT2['POST /api/tutor/ask (topic)']['median']:.0f} ms on this machine.")
    P.sub("B", "Software Requirements")
    P.para(f"Python {env['python']} with FastAPI {env['fastapi']}, scikit-learn {env['sklearn']} {c(16)}, PyMuPDF {env['pymupdf']}, python-docx {env['python-docx']} and RapidOCR {env['rapidocr']} (PP-OCR models {c(38)}); "
           f"SQLite for storage; React {env['react']}, TypeScript {env['typescript']}, Vite {env['vite']} and Tailwind CSS {env['tailwind']} on Node {env['node']} for the interface. The Anthropic SDK is optional.")

    # ------------------------------------------------------------------ II
    P.heading("II", "Literature Survey")
    P.para(f"**Base paper.** SAC-RAG {c(1)} argues that one retrieval strategy for every question wastes context. An LLM labels each question Fact, Definition or Reasoning (92.0 % agreement with manual labels "
           "on 300 questions); fact questions use BM25 plus dense retrieval with a cross-encoder reranker, definitions dense retrieval only, reasoning questions are decomposed into sub-questions; an LLM "
           "then compresses the evidence. On HotpotQA, 2WikiMultiHopQA and MuSiQue (1,000 questions each, gpt-5-mini) adaptive retrieval raises HotpotQA exact match from 0.560 to 0.611 and Recall@10 from "
           "0.787 to 0.880, and compression cuts tokens by 38-58 % for 1-2 points of exact match, at about 27.8 s per question against 9.6 s for naive RAG. ALIP keeps the core idea, adapting retrieval to "
           "context, but the context is academic scope rather than question type, and compression is extractive.")
    P.para(f"**Retrieval and RAG.** RAG was introduced by Lewis et al. {c(4)}; dense embedding retrievers map text into vectors, while lexical TF-IDF {c(7)} and "
           f"BM25 {c(6)} stay strong baselines that need no model download. Adaptive-RAG {c(11)} routes questions by complexity, choosing between no retrieval, single-step and multi-step retrieval, "
           "but like most adaptive schemes it adapts to the question, not to the learner's curriculum.")
    P.para(f"**Learning science.** The forgetting curve {c(31)} underlies spaced repetition; the Leitner box system {c(33)} and SuperMemo's SM-2 {c(34)} schedule items by recall quality, which is the model "
           f"for ALIP's again/hard/good/easy ladder. Knowledge tracing estimates learner state from answers {c(17)}, and intelligent tutoring systems approach human tutoring in effectiveness {c(36)}.")
    P.para(f"**Educational RAG.** TutorLLM {c(2)} combines knowledge tracing with RAG and reports about 10 % higher user satisfaction and 5 % higher quiz scores than a general LLM. An assessment RAG {c(3)} grades "
           "essays with 94-99 % agreement with human evaluators on 701 essays. A medical-content RAG generates spaced-repetition material " + c(19) + ", and RAG teaching platforms have been built for vision-language "
           "lectures " + c(20) + " and financial education " + c(21) + ".")
    P.table("Selected related work", ["Work", "Approach", "Data", "Reported result", "Limitation for students"], [
        [f"SAC-RAG {c(1)}", "Question typing, type-specific retrieval, LLM compression", "HotpotQA, 2Wiki, MuSiQue; 1,000 each", "EM 0.560 to 0.611; tokens -38 to -58 %", "No curriculum; 27.8 s per query"],
        [f"TutorLLM {c(2)}", "Knowledge tracing + RAG", "Learner study", "+10 % satisfaction, +5 % quiz", "Needs interaction history"],
        [f"Assessment RAG {c(3)}", "Retrieves rubrics, exemplars", "701 essays", "94-99 % human agreement", "Grading only"],
        [f"Adaptive-RAG {c(11)}", "Routes by complexity", "(see " + c(1) + ")", "Not read in full", "No compression " + c(1)],
        [f"SM-2 {c(34)}", "Interval scheduling by recall grade", "Flashcards", "Widely used scheduler", "No document grounding"],
        [f"Knowledge tracing {c(17)}", "Bayesian learner model", "Tutor logs", "Predicts mastery", "Needs many responses"],
    ], widths=[0.6, 0.84, 0.6, 0.72, 0.64], size=6.5, align=["l", "l", "l", "l", "l"])
    P.para("**Research gap.** The surveyed systems optimise retrieval for general questions, personalise tutoring from interaction logs, or schedule flashcards. None starts from the documents a "
           "student is actually given (timetable, syllabus, notes), builds the semester's structure from them, and connects grounded topic learning, revision and daily planning in one place.")

    # ------------------------------------------------------------------ III
    P.heading("III", "Methodology")
    P.para("**Architecture.** Fig. 1 shows the layers: a React single-page application, a FastAPI service whose routers only validate and orchestrate, services that hold all parsing, retrieval, "
           f"generation and planning logic, and SQLite with {F.CODE['tables']} tables in which every row is owned by a user; a request for another user's identifier returns 404. Fig. 2 shows the workflow: "
           "the semester is set up once from documents, then a daily loop runs over the topics.")
    P.figure(figs["arch"], "System architecture of ALIP: interface, API, services, storage and the optional LLM.")
    P.para("**Ingestion.** Uploads are checked by extension, file signature and size (20 MB, ten files per request), stored under a random name in the user's folder, and processed in a background task "
           "whose status (queued, processing, ready, needs OCR, failed) is shown to the student. PDF text comes from PyMuPDF; pages with fewer than 40 characters are rendered at 200 dpi and passed to OCR; "
           "DOCX paragraphs and tables are both read; photos of notes are OCR'd. Text is cut into sentence- and line-aware chunks of about 170 words that overlap by whole sentences and never cross pages.")
    P.para("**Timetable parser.** Tables are read from DOCX, from PyMuPDF table detection, from OCR boxes laid out into a grid, or from text lines. The parser finds days in rows or columns, time ranges "
           "(afternoon times written as 1:30 become 13:30), period numbers in Arabic or Roman numerals, merged cells (a lab spanning periods becomes one slot), breaks, labs, rooms and course codes, and resolves "
           "abbreviations through a legend table of codes, names and faculty. **Syllabus parser.** Unit headings (Unit, Module, Chapter, Part with a Roman or Arabic number, title inline or on the next line, "
           "hours in brackets) split the text; \"Heading: a, b, c\" becomes a topic with subtopics, other segments become topics; text books, references and outcomes are excluded; a file with several courses "
           "uses the block that names the subject. Both parsers return a draft that the student edits before anything is saved.")
    P.para("**Scoped retrieval.** For a question asked from subject s, candidates are the ready chunks of s; each chunk c and the question q are TF-IDF vectors (1-2 grams, sublinear tf) and")
    P.eq("score(q, c) = cos(q, c) · (1 + β(scope(c))),")
    P.para(indent=0, text="with β = 0.6 for the current topic's notes, 0.5 for its subtopics, 0.25 for the unit and 0.08 for the subject. If nothing in s is relevant the search widens to other subjects and "
           "the answer says so. The offline tutor answers only when the best cosine reaches 0.10 (0.05 for the current topic's own notes, 0.15 after widening); otherwise it states that the notes do not cover the question.")
    P.figure(figs["flow"], "Semester set-up from documents and the daily learning loop.")
    P.para("**Lessons and practice.** Sentences of the topic's context are ranked by similarity to the topic and its subtopics and placed into sections by pattern: a definition (\"is\", \"refers to\", "
           "\"is defined as\"), steps, examples, applications, advantages, key points and a summary. Six levels (standard, simple, beginner, detailed, exam-oriented, example-based) select different sections; "
           "objectives come from the syllabus subtopics. Flashcards, multiple-choice questions (answer key kept on the server), short answers, key concepts and revision notes are built the same way. Every "
           "output is stored with a SHA-1 hash of its source chunks and regenerated only when the notes change. With an API key the same pipeline asks Claude for structured JSON and must label any "
           "knowledge beyond the notes; that mode was not measured.")
    P.para("**Interface.** The React application is organised the way a student thinks about the semester: dashboard, my semester (timetable and examinations), my subjects, a workspace per subject and "
           "per unit, a learning page per topic, the planner, revision, progress and settings. The timetable and syllabus imports end in review screens where every parsed row can be corrected, added or "
           "deleted before saving. The topic page shows objectives, real learning signals and the lesson with a level selector, with the tutor beside it on wide screens and in a drawer on phones; "
           "every section carries a label saying whether it came from the notes, from the syllabus or from beyond the notes.")
    P.para("**Progress, revision and planning.** A topic is not started, learning, understood, confused or needing revision. Opening a topic only moves it to learning; understood is set by the student; "
           "a practice score below 50 % or a due revision date moves it to needing revision, with the reason stored. Revision follows a ladder of intervals I = (1, 3, 7, 14, 30) days: again resets to step 0, "
           "hard halves the current interval, good advances one step and easy two. The planner scores each topic,")
    P.eq("score = w(state) + k·u + b,  u = clamp((45 - d)/45, 0, 1),")
    P.para(indent=0, text="where w is 3.0 for confused, 2.5 for revision due, 2.0 for learning and 1.0 for not started, k is 2 (3 for unstarted topics), d is the number of days to the subject's next exam, "
           "and b adds 1.5 for a practice accuracy below 60 % and subtracts 1.0 for a recent skip. Tasks are added in score order until the student's minutes for that weekday are used, with at most two per subject, "
           "and each task keeps the reasons that produced its score.")
    P.para(f"**Data model and API.** The schema links users to semesters, subjects, units and topics (a topic may have a parent topic, which makes it a subtopic); documents carry an optional subject, unit and "
           "topic, so the same table holds subject-wide notes, unit notes and topic notes, and chunks keep their page number. Progress, revision schedule, study sessions, activity events, plans and tasks, "
           f"cached resources, saved explanations and tutor messages hang off the topic. The service exposes {F.API_ENDPOINTS} endpoints; every route that takes an identifier first loads the row with the "
           "caller's user id and answers 404 otherwise, so one student cannot even learn that another student's item exists. Migrations are versioned, and a version-1 database is upgraded in place, "
           "its old uploads appearing as unsorted materials that the student files into the new structure.")
    P.para("**Security and reliability.** Passwords are salted hashes with a minimum length and a letter and a digit; repeated failed logins are throttled; the session cookie is signed, HttpOnly and "
           "SameSite=Lax. Uploads are accepted only when the leading bytes match the extension, so a renamed executable is refused; file names are sanitised and stored under random prefixes, and files are "
           "served only through an owner-checked route with a sandboxing content-security policy. Background jobs that were interrupted are marked failed at start-up so that the student sees a reprocess "
           "button rather than an endless spinner, and every processing run is logged.")
    P.para("**Evaluation protocol.** Syllabus items are compared after lower-casing and removing punctuation; precision and recall are micro-averaged over all files, and topic-subtopic pairs are scored "
           "separately to test the hierarchy. A timetable slot is correct only when day, start time, end time and subject code (or break) all match. A retrieved chunk is a hit when it contains the gold "
           "evidence sentence of the question, and")
    P.eq("Hit@k = (1/|Q|) Σ 1[evidence in top-k],  MRR = (1/|Q|) Σ 1/rank.")
    P.para(indent=0, text="An answer contains the key when it contains one of the question's accepted short answers. A lesson sentence is grounded when its first 60 normalised characters occur in the "
           "student's notes of that subject. The planner is checked on 400 random assignments of the five states to the 36 topics, with random daily budgets, task caps and exam dates.")

    # ------------------------------------------------------------------ IV
    P.heading("IV", "Results")
    P.para(f"**Test conditions.** Everything was measured offline (no API key) on the machine of Section I-A. Syllabus parsing used {syl['fixtures']} syllabi written by the team in common university layouts "
           f"and labelled by hand ({syl['units_gold']} units, {syl['items_micro']['gold']} topic and subtopic items); timetable parsing used {tt['cases']} generated timetables with known answers ({tt['gold_entries']} slots). "
           f"Retrieval, tutor and lessons used the v1 corpus of 36 English Wikipedia articles {c(18)} in six subjects with {F.CORPUS['questions']} hand-written questions (24 each of fact, definition and reasoning, the "
           f"base paper's taxonomy) and {F.CORPUS['off_topic_questions']} off-topic questions; each article became the notes of one topic ({F.INGEST['chunks']} chunks). Table II summarises the results.")
    P.table("Measured results (offline engine)", ["Component", "Measure", "Result"], [
        ["Syllabus parser", "items F1 / hierarchy F1", f"{syl['items_micro']['f1']:.3f} / {syl['hierarchy_micro']['f1']:.3f}"],
        ["", "units found (v1 rules)", f"{syl['units_gold']}/{syl['units_gold']} ({syl['v1_unit_headings_recognised']}/{syl['units_gold']})"],
        ["Timetable parser", "slots correct", f"{tt['correct']}/{tt['gold_entries']}"],
        ["Retrieval, semester", "Hit@1 / Hit@4 / MRR", f"{sem['hit1']:.3f} / {sem['hit4']:.3f} / {sem['mrr10']:.3f}"],
        ["Retrieval, subject page", "Hit@1 / Hit@4 / MRR", f"{sub['hit1']:.3f} / {sub['hit4']:.3f} / {sub['mrr10']:.3f}"],
        ["Retrieval, topic page", "Hit@1 / Hit@4 / MRR", f"{top['hit1']:.3f} / {top['hit4']:.3f} / {top['mrr10']:.3f}"],
        ["Tutor", "off-topic refused (v1)", f"{T['off_topic_refused']}/12 ({F.ABS['off_topic_refused_by_shipped']}/12)"],
        ["", "in-scope answered; key in answer", f"{T['in_scope_questions'] - T['in_scope_refused']}/72; {T['answer_key_in_answer_subject_page']:.3f}"],
        ["Lessons", "sentences verbatim in notes", f"{L['note_sentences_found_verbatim_in_subject_notes']:,}/{L['note_sentences_checked']:,}"],
        ["Planner", "budget, task cap, 2/subject", f"{PL['within_budget']}/{PL['plans']} each"],
        ["Tests", "pytest", f"{F.TESTS['tests']} passed, {F.TESTS['failures']} failed"],
    ], widths=[0.95, 1.2, 1.15], size=7, align=["l", "l", "c"])
    P.para(f"**Structure extraction.** The syllabus parser found the right number of units in all {syl['fixtures']} files and all {syl['unit_titles_correct']} unit titles, with item F1 {syl['items_micro']['f1']:.3f} "
           f"and every topic-subtopic pair correct; the v1 heading rules found only {syl['v1_unit_headings_recognised']} of {syl['units_gold']} units, since they missed \"UNIT - I\", next-line titles and modules. The only error "
           "merged a course-title line into the first topic of the file without unit headings. The timetable parser recovered every slot in all six layouts, including a ruled PDF table "
           f"({F.TT_ROWS[3]['parse_ms']:.0f} ms) and a PNG read by OCR ({F.TT_ROWS[4]['parse_ms'] / 1000:.1f} s). Both sets were made by the team that wrote the parsers, so these are upper bounds: real timetables "
           "with merged headers, photographs at an angle or handwriting were not measured.")
    P.figure(figs["results"], "(a) Hit@k by where the question is asked, against the v1 retriever; (b) tutor abstention and lesson grounding.")
    P.para(f"**Scoped retrieval (Fig. 3a).** Asking from the subject page restricts candidates to that subject and raises Hit@1 from {sem['hit1']:.3f} to {sub['hit1']:.3f} and Hit@4 from {sem['hit4']:.3f} to "
           f"{sub['hit4']:.3f} (v1: {F.hit(F.SHIPPED, 4):.3f}). The topic boost raises Hit@10 to {top['hit10']:.3f} but not Hit@1 ({top['hit1']:.3f}), because for some questions another passage of the same topic outranked "
           f"the gold one. Definition questions stay hardest (subject page Hit@1 {sub['by_type']['definition']['hit1']:.3f} against {sub['by_type']['fact']['hit1']:.3f} for fact questions), as in the v1 study where a "
           f"BM25-plus-dense hybrid reached Hit@4 {F.hit('hybrid_bm25_dense', 4):.3f}; dense retrieval is not part of the product.")
    P.para(f"**Tutor (Fig. 3b).** All {T['in_scope_questions']} in-scope questions were answered and the answer contained the key for {pct(T['answer_key_in_answer_subject_page'])} of them on the subject page. "
           f"With the thresholds, {T['off_topic_refused']} of 12 off-topic questions were refused on the subject page and {T['off_topic_refused_topic_page']} on the topic page, against "
           f"{F.ABS['off_topic_refused_by_shipped']} in v1. The rest are lexical coincidences: \"What is the capital city of Australia?\" matched \"capital in period t\" in the machine-learning notes. The thresholds "
           "were chosen on these same questions, so the refusal rate on new questions may be lower.")
    P.para(f"**Lessons and planning.** All {L['lessons_built']} lessons (36 topics, six levels) had content; {pct(L['grounding_fidelity'])} of their sentences occur verbatim in the student's notes, "
           f"{L['note_sentences_from_the_topic_own_notes']:,} of them in the topic's own notes; the rest are truncated key points. A cold lesson took a median of {L['lesson_ms_cold']['median']:.0f} ms and a cached one "
           f"{L['lesson_ms_cached']['median']:.0f} ms. Short-answer questions were the weakest resource, absent for {L['resources']['short_answer']['topics_with_none']} of 36 topics. Over 400 random learning states the planner "
           f"stayed within the time budget, the task cap and the two-per-subject cap every time, put a confused topic first in {PL['confused_first']}/{PL['confused_cases']} cases and the subject with the nearest exam first in "
           f"{PL['exam_subject_first']}/{PL['exam_cases']}, in a median of {F.PLAN['generate_ms']['median']:.1f} ms. These are rule checks, not evidence of learning gains.")
    P.figure(figs["topic"], "Output screen: topic page with syllabus objectives, real progress signals, a lesson labelled \"Taken directly from your notes\" and the scoped tutor.")
    sw = {x["tau"]: x for x in T["threshold_sweep_subject_page"]}
    P.para(f"**Threshold sweep.** Measured on the subject page as the top-1 cosine within the subject before any widening, a threshold of 0.08 refused {sw[0.08]['off_topic_refused']} of 12 off-topic "
           f"questions with {pct(sw[0.08]['in_scope_answerable'])} of in-scope questions still answerable; 0.10 refused {sw[0.10]['off_topic_refused']} with {pct(sw[0.10]['in_scope_answerable'])} answerable; "
           f"0.12 refused {sw[0.12]['off_topic_refused']} but left {pct(sw[0.12]['in_scope_answerable'])} answerable, and 0.15 only {pct(sw[0.15]['in_scope_answerable'])}. We chose 0.10 and a stricter 0.15 after "
           "widening, because a refused in-scope question costs the student more than a weak answer that is clearly labelled with its source. Widening explains why the end-to-end refusal count "
           f"({T['off_topic_refused']}) is below the sweep's {sw[0.10]['off_topic_refused']}: questions with no match in their subject were searched in the other subjects, where some found a coincidental "
           "match above 0.15.")
    P.para(f"**Response times.** In process, with six subjects, 36 topics and {F.INGEST['chunks']} chunks, the dashboard answered in a median of {F.LAT2['GET /api/dashboard']['median']:.0f} ms, the planner in "
           f"{F.LAT2['GET /api/planner']['median']:.0f} ms, a topic page in {F.LAT2['GET /api/topics/{id}']['median']:.0f} ms, a cached lesson in {F.LAT2['GET /api/topics/{id}/lesson (cached)']['median']:.0f} ms, "
           f"a tutor answer in {F.LAT2['POST /api/tutor/ask (topic)']['median']:.0f} ms and the progress page in {F.LAT2['GET /api/progress']['median']:.0f} ms; uploading and processing a 2,700-word text note took "
           f"{F.INGEST['upload_and_process_ms']['median']:.0f} ms. OCR is the slow path: a full timetable photo took {F.TT_ROWS[4]['parse_ms'] / 1000:.1f} s on the CPU, which is why processing runs in the background "
           "and the interface shows its status.")
    P.para(f"**System behaviour.** The {F.TESTS['tests']} automated tests cover parsing, uploads, scoped retrieval, lessons and caching, progress rules, planning, revision, security and the isolation of every "
           f"id-addressed route between users. A scripted browser walk through {len(F.SCREENS)} screens found no console errors and no horizontal overflow at 390 and 820 px. The main endpoints answer in "
           f"{F.LAT2['GET /api/planner']['median']:.0f}-{F.LAT2['POST /api/tutor/ask (topic)']['median']:.0f} ms (median).")
    P.figure(figs["dashboard"], "Output screen: the dashboard answers \"what should I study today\", each task with its reason.")
    P.para(f"**By question type.** On the subject page Hit@4 is {sub['by_type']['fact']['hit4']:.3f} for fact, {sub['by_type']['definition']['hit4']:.3f} for definition and {sub['by_type']['reasoning']['hit4']:.3f} "
           f"for reasoning questions; without context the same figures are {sem['by_type']['fact']['hit4']:.3f}, {sem['by_type']['definition']['hit4']:.3f} and {sem['by_type']['reasoning']['hit4']:.3f}. Scope helps the "
           "fact and reasoning questions most, whose wording overlaps other subjects' notes. This mirrors the base paper's observation that question types behave differently, but we did not build a "
           "type router to exploit it.")
    P.para("**Failure cases.** Three failures recur. First, lexical coincidences let an off-topic question through when one of its words appears in some note. Second, the offline tutor quotes the "
           "closest sentences rather than writing an answer: asked for the difference between 2NF and 3NF it returns relevant sentences from the normalization notes, but not a comparison. Third, the "
           "quality of a lesson is bounded by the notes: a definition section exists only if the notes contain a defining sentence, and short-answer questions need the subtopic names to appear in the "
           "text. The parsers fail when a syllabus has no headings and starts with a course title, and they were not tested on photographed timetables.")
    P.para("**Comparison with the base paper.** SAC-RAG is evaluated on multi-hop benchmarks with an LLM and reports exact match and tokens; we evaluate a 72-question notes corpus offline and report hit rates, "
           "so the numbers are not comparable. The shared lesson is that retrieval should adapt to context: SAC-RAG adapts to question type with LLM calls and 27.8 s per query, ALIP adapts to academic scope "
           "with no model call in about 20 ms, but it does not reach the base paper's semantic retrieval, and its compression is extractive. **Threats to validity.** Fixtures and questions were written by the "
           "team; Wikipedia prose is cleaner than student notes; the study history in the screens was simulated; and no study with students was run.")

    # ------------------------------------------------------------------ V
    P.heading("V", "Conclusion")
    P.para(f"ALIP reorganises a document chatbot into a semester-aware learning platform: documents become an editable academic structure, each topic becomes a study page grounded in the student's notes, "
           "and progress, spaced revision and a daily plan with explicit reasons decide what to study next. Measured offline, the parsers recovered nearly all units, topics and timetable slots on our "
           f"fixtures; scoping retrieval to the subject raised Hit@4 from {sem['hit4']:.3f} to {sub['hit4']:.3f}; lessons stayed {pct(L['grounding_fidelity'])} verbatim to the notes; and off-topic refusals rose from "
           f"{F.ABS['off_topic_refused_by_shipped']} to {T['off_topic_refused']} of 12. Semantic embeddings and LLM compression remain unmet objectives, abstention is still weak for lexical coincidences, and real "
           "college files were not measured. Future work: a dense or hybrid retriever with a learned relevance check, measurement of the LLM mode, evaluation on real timetables, syllabi and handwritten notes, "
           "knowledge tracing in place of rule-based states, and a semester-long study with students.")
    P.para("Against the six objectives of the project, ingestion that extracts subjects, units and topics is met for syllabi and timetables; answering from the student's material with its source is met in "
           "offline mode; personalised plans with revision schedules and a dashboard of coverage, study time and engagement are met; context compression is only partly met by extractive selection; and "
           "retrieval with learned embeddings is not met. The practical lesson of the redesign is that the structure of the semester, more than a stronger answer generator, is what turns a document "
           "assistant into a study tool: once notes belong to topics, retrieval, lessons, revision and planning all become simpler and easier to explain to the student.")

    P.references()
    P.save(path)
    return P


def main():
    path = os.path.join(F.BATCH, "19.IEEE_Paper.docx")
    P = build(path)
    print("wrote", path)
    print("references cited:", len(P.order), "global numbers:", P.order)
    nv = getattr(REFMOD, "N_VERIFIED", None)
    if nv:
        print("unverified cited:", [g for g in P.order if g > nv])


if __name__ == "__main__":
    main()
