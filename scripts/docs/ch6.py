"""Chapter 6: Methodology and Software Implementation (ALIP v2).
methodology_blocks() feeds document 9, application_blocks() feeds document 12."""

from . import facts as F
from .blocks import B, CODE, EQ, FIG, H1, H2, H3, N, P, TAB

TH = F.TUTOR["thresholds"]


def _pct(x):
    return f"{x * 100:.1f} %"


API_GROUPS = [
    ["Auth and settings", "POST /auth/register, /auth/login, /auth/logout, /auth/password; GET /auth/me; PATCH /auth/profile; GET, PUT /preferences", "8"],
    ["Setup and semesters", "GET /setup/status; GET, POST /semesters; GET /semesters/current; GET, PATCH, DELETE /semesters/{id}; POST /semesters/{id}/activate, /archive", "9"],
    ["Exams", "GET /semesters/{id}/exams; POST /exams; PATCH, DELETE /exams/{id}", "4"],
    ["Timetable", "POST /timetable/parse; GET /semesters/{id}/timetable; POST /semesters/{id}/timetable/import; POST /timetable/entries; PATCH, DELETE /timetable/entries/{id}", "6"],
    ["Subjects and syllabus", "GET /semesters/{id}/subjects; POST /semesters/{id}/subjects/reorder; POST /subjects; GET, PATCH, DELETE /subjects/{id}; POST /subjects/{id}/syllabus, /syllabus/text, /structure/apply", "9"],
    ["Units and topics", "POST /subjects/{id}/units, /units/reorder; GET, PATCH, DELETE /units/{id}; POST /units/{id}/topics, /topics/reorder; PATCH, DELETE /topics/{id}", "9"],
    ["Materials", "GET, POST /materials; GET, PATCH, DELETE /materials/{id}; GET, PUT /materials/{id}/file; POST /materials/{id}/reprocess", "8"],
    ["Topic learning", "GET /topics/{id}; POST /topics/{id}/open, /status, /events; GET /topics/{id}/lesson, /resources/{kind}; POST /topics/{id}/practice/submit; GET, POST /topics/{id}/saved", "9"],
    ["Saved notes and sessions", "GET /saved; DELETE /saved/{id}; POST /sessions/start, /sessions/{id}/end; GET /sessions", "5"],
    ["Tutor", "POST /tutor/ask; GET, DELETE /tutor/history", "3"],
    ["Planner", "GET /planner, /planner/week, /planner/suggestions; POST /planner/regenerate, /planner/tasks; PATCH, DELETE /planner/tasks/{id}", "7"],
    ["Revision, progress, dashboard, health", "GET /revision; POST /revision/{topic_id}/review; GET /progress; GET /dashboard; GET /health", "5"],
]


def _examples():
    """Real parser output on small inputs, computed from the project code when the document is built."""
    import json
    import os
    import sys
    root = os.path.dirname(F.DOCS)
    if root not in sys.path:
        sys.path.insert(0, root)
    from backend.services import syllabus_parser, timetable_parser

    tt_text = ("III B.Tech I Semester (2026-27)\n"
               "Day | 9:00-9:50 | 9:50-10:40 | 10:40-11:00 | 1:00-3:30\n"
               "Monday | CS3101 DBMS (R-204) | Operating Systems | Break | DBMS Lab\n"
               "Tuesday | Operating Systems | CS3101 DBMS | Break | Library\n")
    tt = timetable_parser.parse_timetable(tt_text.encode(), "txt")
    syl_text = ("UNIT - II\nRelational Model\nStructure of relational databases, Keys, Relational algebra.\n"
                "UNIT - IV\nNormalization: Functional dependencies, 1NF, 2NF, 3NF, BCNF; Lossless decomposition.\nText Books:\n1. Silberschatz")
    syl = syllabus_parser.heuristic_parse(syl_text, "DBMS")
    keep = ("day", "start_time", "end_time", "label", "code", "kind", "room", "subject_name")
    tt_lines = ['{"method": "%s", "semester": %s, "entries": [' % (tt["method"], json.dumps(tt["semester"]))]
    tt_lines += ["  " + json.dumps({k: e.get(k) for k in keep}) + "," for e in tt["entries"]]
    tt_lines += ["]}"]
    syl_lines = ['{"method": "%s", "units": [' % syl["method"]]
    for u in syl["units"]:
        syl_lines.append('  {"title": %s, "topics": [' % json.dumps(u["title"]))
        syl_lines += ["    " + json.dumps(t) + "," for t in u["topics"]]
        syl_lines.append("  ]},")
    syl_lines.append("]}")
    return tt_text, "\n".join(tt_lines), syl_text, "\n".join(syl_lines)


SYL_LAYOUTS = [
    ["jntu_unit_roman_colon_lists", "\"UNIT - I\" headings, \"Heading: a, b, c.\" topic lists, L T P C line, text books", "5"],
    ["unit_title_next_line_hours", "\"UNIT I\" with the title on the next line and \"(9 Hours)\"", "5"],
    ["module_numbering_semicolons", "\"Module 1: Title\", topics separated by semicolons, course outcomes", "4"],
    ["chapter_bullets", "\"Chapter 1 - Title\" with bulleted topics, references", "3"],
    ["unit_arabic_dash_inline", "\"Unit 1 - Title: a, b, c.\" on one line", "5"],
    ["multi_course_file", "two courses in one file; the parser must pick the requested one", "3"],
    ["no_unit_headings", "a title and one comma-separated list, no unit headings", "1"],
    ["docx_unit_roman", "the first layout saved as a Word file", "5"],
]

TT_CASES = [
    ["docx_grid_legend", "Word table, days in rows, 12-hour times (1.30-4.00), breaks, labs, legend with code, name and faculty", "30"],
    ["text_pipes", "plain text, cells separated by |", "30"],
    ["text_days_as_columns", "plain text with days across the header and times down the first column", "30"],
    ["pdf_ruled_table", "PDF with a ruled table found by PyMuPDF", "30"],
    ["png_image_ocr", "PNG image read by RapidOCR and laid out as a grid", "30"],
    ["docx_period_and_time_rows_merged_lab", "Word table with a Roman period row, a time row, lunch and a lab merged over two periods", "25"],
]


def methodology_blocks():
    s = F.SYL
    t = F.TT
    sr = F.SRET
    b = []
    b += [H2("6.1 Overall methodology"),
          P("The work was carried out in two iterations. The first version of the platform followed the retrieve-then-generate idea of retrieval-augmented generation: a student uploaded "
            "documents, asked questions answered from them, took generated quizzes and saw a roadmap of weak quiz keywords. Its own evaluation exposed the gaps that the change request then asked to "
            "close: topics were keywords instead of syllabus topics, many syllabus heading styles were not recognised, scanned pages and Word tables were lost, most off-topic questions were answered, "
            "progress meant quiz accuracy and nothing else, and there was no notion of semester, timetable, examinations or revision. The second iteration, described in this chapter, keeps the "
            "retrieval core and the extraction utilities and rebuilds the product around the academic structure of a semester. Its method has seven stages:"),
          N("**Organise.** Create the semester; extract the timetable from a PDF, image, Word or text file into a draft of days, times, subjects, labs and breaks; let the student correct it; store it as structured entries and subjects.",
            "**Structure.** Parse each subject's syllabus into units, topics and subtopics; let the student edit the outline; store it as ordered units and topics.",
            "**Ingest.** Accept notes into a subject, unit or topic; validate, store and process them in the background (text extraction with OCR where needed, cleaning, sentence-aware chunking, indexing).",
            "**Retrieve in context.** Score passages by TF-IDF cosine similarity and boost those that share the current topic, unit or subject; widen to the rest of the semester only when the subject has nothing relevant.",
            "**Teach.** Build a lesson for a topic at the chosen level, learning resources and tutor answers from the retrieved passages; label the origin of every piece; cache results by a hash of their sources.",
            "**Track.** Record the topic's state and signals (visits, visible study time, explanations, doubts, practice, revisions) without ever inferring mastery automatically.",
            "**Plan and revise.** Schedule revisions on a configurable spaced ladder and build a daily plan from states, revision dates, practice scores, exam proximity and the student's available minutes, with a stored reason for every task."),
          P("From the base paper [1] the work adopts the idea that retrieval should adapt to the question rather than be one fixed procedure. SAC-RAG adapts by question type with learned components; "
            "ALIP adapts by academic scope (topic, unit, subject, semester), which the platform knows exactly because every passage is attached to the structure, and it does so with no model at all. "
            "Every claim about the method is checked by a measurement protocol (Section 6.2) that produced the numbers of Chapters 7 and 8.")]

    b += [H2("6.2 Data used for development and evaluation"),
          P("ALIP has no trained model, so it needs evaluation data rather than training data. Three sets were used, all reproducible from scripts in the repository."),
          TAB("Evaluation data", ["Set", "Content", "Used to measure"], [
              ["Notes corpus", f"6 subjects x 6 Wikipedia articles (CC BY-SA 4.0, pinned revisions), {F.CORPUS['words']:,} words; in version 2 each article is the notes of its own topic (36 topics, {F.INGEST['chunks']} chunks, mean {F.INGEST['mean_chunk_words']:.0f} words)", "Scoped retrieval, tutor, lessons, resources, planner, latency"],
              ["Evaluation questions", f"{F.CORPUS['questions']} hand-written questions (24 fact, 24 definition, 24 reasoning) with a gold evidence string and answer keys, plus 12 off-topic questions", "Hit@k, MRR, answer-key recall, refusals"],
              ["Syllabus fixtures", f"{s['fixtures']} syllabi in common B.Tech layouts, hand-labelled: {s['units_gold']} units, {s['items_micro']['gold']} topic and subtopic items, {s['hierarchy_micro']['gold_pairs']} topic-subtopic pairs", "Syllabus parser"],
              ["Timetable fixtures", f"{t['cases']} generated timetables (DOCX grid with legend, text, days as columns, ruled PDF, PNG image, DOCX with period and time rows), {t['gold_entries']} slots", "Timetable parser"],
          ], widths=[1.3, 3.6, 1.8], align=["l", "l", "l"], size=8.5),
          TAB("Layouts of the hand-labelled syllabus fixtures", ["Fixture", "Layout", "Units"], SYL_LAYOUTS, widths=[2.2, 3.9, 0.6], align=["l", "l", "c"], size=8),
          TAB("Generated timetable fixtures", ["Case", "Layout", "Slots"], TT_CASES, widths=[2.4, 3.7, 0.6], align=["l", "l", "c"], size=8),
          P("Two caveats apply and are repeated in Chapter 8. The syllabus fixtures were written by the same team that wrote the parser, and the timetables were generated by a script; real college files "
            "are messier, so the parser results are an upper bound. The thresholds of the tutor were chosen with the same questions on which they are reported.")]

    b += [H2("6.3 Preprocessing"),
          H3("6.3.1 Validation and storage"),
          P("An upload is accepted only if its extension is one of PDF, DOCX, TXT, MD, PNG, JPG, JPEG or WEBP and its first bytes match that type: `%PDF` for PDF, a ZIP header for DOCX, the PNG, JPEG and "
            "WEBP signatures for images, and no NUL byte and valid UTF-8 or Latin-1 for text. A renamed executable is therefore rejected even with a `.txt` name. Old `.doc` files receive a message to save "
            "them as DOCX or PDF. The limits are 20 MB per file (configurable) and ten files per request; all files of a request are validated before any is stored. The original is written as "
            "`uploads/<user id>/<12 random hex>_<secured name>`, so two files with the same name never collide."),
          H3("6.3.2 Text extraction and OCR"),
          P("PDF pages are read with PyMuPDF. A page with fewer than 40 characters of text is treated as a scan: it is rendered at 200 dpi and read by RapidOCR, an ONNX OCR model that runs on the CPU; if "
            "that yields nothing and a language model is configured, the image is transcribed by the model. Word files contribute their paragraphs and their tables (cells joined with \" | \", merged cells "
            "de-duplicated), which version 1 lost. Images are read by OCR directly. OCR boxes are grouped into lines by their vertical centres with a tolerance of 0.6 times the median box height."),
          H3("6.3.3 Cleaning and chunking"),
          P("Cleaning joins words hyphenated across a line break, removes lines that contain only a page number, normalises bullet characters and collapses runs of spaces and blank lines. The text of each "
            "page is then split at sentence ends and at every line break, so a heading line is never glued onto the next sentence, and the units are packed into chunks of about 170 words. Consecutive chunks "
            "overlap by whole trailing sentences of at most 35 words, never by a cut-off fragment, and a chunk never crosses a page boundary, so every passage can be cited by page. A unit longer than 255 "
            f"words is split hard. On the notes corpus this gives {F.INGEST['chunks']} chunks with a mean of {F.INGEST['mean_chunk_words']:.0f} words; all {sr['questions']} gold evidence strings remain intact inside a chunk "
            f"({sr['evidence_intact_in_topic_chunks']}/{sr['questions']})."),
          H3("6.3.4 Timetable and syllabus parsing"),
          P("Timetables are converted to grids from three sources: Word tables (cells read with merged-cell repetition kept), PDF tables found by PyMuPDF, and OCR boxes laid out against the columns of the "
            "row with the most boxes; plain text is split on `|`, tabs or runs of two spaces. The parser finds whether days run down the first column or across the header, reads time ranges (afternoon "
            "times written as 1:00-4:00 are mapped to 13:00-16:00) or period numbers in Arabic or Roman form, merges identical neighbouring cells into one lab slot, recognises breaks, labs and free "
            "periods, extracts course codes and rooms, and resolves abbreviations through a legend table of codes, names and faculty. Syllabi are parsed by locating unit headings (`UNIT`, `Module`, "
            "`Chapter`, `Part` or `Block` with a Roman or Arabic number, title inline or on the next line, hours in brackets), cutting each unit's body at sentence ends and semicolons outside brackets, "
            "turning \"Heading: a, b, c\" into a topic with subtopics, stopping at text books, references and course outcomes, and choosing the matching block when a file contains several courses.")]

    b += [H2("6.4 Choice of algorithms"),
          TAB("Algorithm choices and their justification", ["Component", "Choice", "Why", "Alternative not chosen"], [
              ["Retrieval", "TF-IDF (1-2 grams, sublinear tf) with scope boosts", "No model download or GPU; index of a subject builds in milliseconds; the scope signal is exact because passages are attached to topics", "Dense embeddings with BM25 (best in the version 1 experiment, but needs a model download and more memory)"],
              ["Relevance", f"Cosine thresholds {TH['default']:.2f} / {TH['own_topic_notes']:.2f} / {TH['other_subjects']:.2f}", "Simple, explainable, refuses most clearly unrelated questions", "LLM relevance judge (needs a key and a network)"],
              ["Lessons offline", "Extractive: rank and arrange sentences of the notes by role", "Cannot invent facts; works without a key", "Abstractive generation (only with a key)"],
              ["Caching", "SHA-1 of sources + topic + level + engine", "Repeated requests cost no generation; the cache invalidates itself when notes change", "Time-based expiry (would serve stale lessons or regenerate needlessly)"],
              ["Planner", "Weighted rules with stored reasons", "Transparent; needs no training data, which a new student does not have", "Knowledge tracing (needs long interaction histories)"],
              ["Revision", "Fixed ladder with again/hard/good/easy", "Easy to understand and configure; follows the spacing idea used by flashcard systems", "Per-item fitted forgetting curves"],
          ], widths=[0.95, 1.55, 2.3, 1.9], align=["l", "l", "l", "l"], size=8),
          P("The common thread is that every component must work offline on a student's laptop and be explainable to the student. Where a learned model would clearly help (semantic retrieval, abstractive "
            "explanations) the design leaves a hook: the language-model client already produces lessons, resources, tutor answers and parser output when a key is set.")]

    b += [H2("6.5 Mathematical formulation"),
          H3("6.5.1 Retrieval score"),
          P("Let q be the TF-IDF vector of the question and c_i that of passage i, both built with the vectoriser fitted on the candidate passages of the current subject. The similarity is the cosine"),
          EQ("sim(q, c_i) = (q · c_i) / (‖q‖ ‖c_i‖)"),
          P("and the ranking score multiplies it by a boost that depends on the academic scope s(i) of the passage relative to the page on which the question was asked:"),
          EQ("score_i = sim(q, c_i) × (1 + β_s(i)),  β_topic = 0.6, β_subtopic = 0.5, β_unit = 0.25, β_subject = 0.08, β_other = 0"),
          P(f"A passage is returned only if sim(q, c_i) ≥ τ_s(i). For lesson building τ = 0.04; for the tutor τ = {TH['default']:.2f}, lowered to {TH['own_topic_notes']:.2f} for the current topic's own notes and "
            f"raised to {TH['other_subjects']:.2f} for passages of other subjects reached by widening."),
          H3("6.5.2 Planner score"),
          P("For a topic of a subject whose next examination is d days away, the urgency is"),
          EQ("u = clamp((45 − d) / 45, 0, 1)   (u = 0 when no exam is set)"),
          P("and the priority score is the sum of a base term for the topic's state and adjustments:"),
          EQ("P = base(state, u) + 1.5·[accuracy < 0.6 ∧ attempts ≥ 3] − 1.0·[skipped in the last 2 days]"),
          P("with base = 3.0 + 2u for confused, 2.5 + 2u for needs revision or a due revision, 2.0 + 2u for learning, 1.0 + 3u + max(0, 0.6 − 0.05r) for a not-started topic at syllabus rank r within its "
            "subject, and 0.8 + u for an understood topic only when d ≤ 7. Topics are taken in decreasing P while Σ minutes ≤ budget(weekday), the number of tasks ≤ max_tasks and at most two tasks come "
            "from one subject."),
          H3("6.5.3 Revision interval"),
          P("With the student's increasing intervals I = (I_0, …, I_m) (default 1, 3, 7, 14, 30 days) and the current step k, a review rated r gives the new step k′ and the next interval Δ:"),
          EQ("again: k′ = 0, Δ = 1;  hard: k′ = k, Δ = max(1, ⌊I_k / 2⌋);  good: k′ = min(k + 1, m), Δ = I_k′;  easy: k′ = min(k + 2, m), Δ = I_k′"),
          P("and the next due date is the review date plus Δ. A measured example (Chapter 8) starting from understood: good 3 days, good 7, easy 30, hard 15, again 1, good 3."),
          H3("6.5.4 Evaluation metrics"),
          P("Retrieval is measured by Hit@k, the share of questions whose gold evidence string lies inside one of the first k passages, and by the mean reciprocal rank over the first ten. Parsers are "
            "measured by micro-averaged precision, recall and F1 over normalised items (lower case, punctuation removed): P = TP / predicted, R = TP / gold, F1 = 2PR / (P + R). Lesson grounding is the "
            "share of lesson sentences whose first 60 normalised characters occur in the student's notes of that subject.")]

    b += [H2("6.6 Learning engine"),
          P("For a topic, the context is the set of chunks of its own notes (all of them) plus the best-scoring chunks of the subject for the query formed by the topic title, its subtopics and its "
            "description. The offline lesson builder splits the context into sentences, discards fragments (shorter than 25 or longer than 420 characters, or starting in lower case, which marks an "
            "overlap fragment) and ranks the rest by TF-IDF similarity to the topic, with a bonus for the topic's own notes. Sections are then filled by role: an introduction (the best definition sentence "
            "that names the topic), important concepts (one defining sentence per subtopic and per strong term), steps (sentences beginning with step n, first, then, finally), examples (for example, e.g., such "
            "as), real-world applications (used in, applications), advantages and limitations, key points, a summary, and for the exam level question patterns built from the syllabus subtopics. Each level "
            "selects a different subset; the simple level also shortens sentences."),
          TAB("Sections per lesson level (offline engine)", ["Level", "Sections", f"Mean measured on {F.LESSON['topics']} topics"], [
              ["Standard", "introduction, explanation, concepts, steps, examples, applications, key points, summary", f"{F.LESSON['mean_sections_by_level']['standard']:.2f}"],
              ["Simple", "introduction, key points, summary (shortened sentences)", f"{F.LESSON['mean_sections_by_level']['simple']:.2f}"],
              ["Beginner", "introduction, concepts, examples, key points, summary", f"{F.LESSON['mean_sections_by_level']['beginner']:.2f}"],
              ["Detailed", "standard + advantages and limitations", f"{F.LESSON['mean_sections_by_level']['detailed']:.2f}"],
              ["Exam-oriented", "introduction, key points, concepts, advantages, likely exam questions, summary", f"{F.LESSON['mean_sections_by_level']['exam']:.2f}"],
              ["Example-based", "introduction, examples, applications, steps, summary", f"{F.LESSON['mean_sections_by_level']['examples']:.2f}"],
          ], widths=[1.1, 4.0, 1.6], align=["l", "l", "c"], size=8.5),
          P(f"The same sentence pool produces the learning resources: a summary with key points, key concepts, flashcards built from definition sentences (\"What is X?\"), six multiple-choice cloze questions on "
            f"the topic's TF-IDF terms whose answer key never leaves the server, short-answer questions and Markdown revision notes. Because nothing is generated, {_pct(F.LESSON['grounding_fidelity'])} of the lesson "
            "sentences were found verbatim in the student's notes; the remainder are shortened key points. With a language-model key, the lesson is written by the model from numbered excerpts and returned as "
            "structured JSON with an origin per section; anything not supported by the excerpts must be marked supplementary and is shown under \"Beyond your notes\"."),
          H3("6.6.1 Tutor"),
          P("The tutor receives the student's message, an intent (ask, simplify, example, steps, summary, exam answer, important questions, compare, revise) and the page's context. The question alone "
            "is used for retrieval, without the topic title appended: an early version appended the title, which made unrelated questions asked on a topic page look relevant (0 of 12 off-topic questions "
            "were refused in that configuration during development). The topic scope still ranks the topic's own notes first through the boost. Offline, a plain question is answered by quoting the most "
            "relevant sentences (those within 40 % of the best similarity, at most four), and the other intents reuse the lesson builder on the retrieved passages and return the matching sections, for "
            "example the examples and applications for \"Give me an example\" with a note when the notes contain no example. Each answer stores its sources (file and page) and grounding label."),
          H3("6.6.2 Progress signals and the no-false-mastery rule"),
          TAB("How each learning signal is recorded and what it may change", ["Signal", "Recorded by", "Effect on the topic state"], [
              ["Topic opened", "POST /topics/{id}/open (once per page visit)", "not started -> learning; never understood"],
              ["Study time", "Visible-tab seconds sent when the page closes; capped by wall-clock time on the server", "None; shown as time studied and used in analytics"],
              ["Explanation viewed", "Each lesson request; section actions", "None"],
              ["Doubt asked", "Each tutor question on a topic", "None"],
              ["Marked understood / confusing", "The student (interaction bar or status menu)", "Sets the state; understood schedules the first revision"],
              ["Practice score", "Graded MCQ submission", "Below 50 %: learning/understood -> needs revision, with the score as the reason"],
              ["Revision rating", "Self-review on the revision page", "again -> needs revision; hard, good, easy -> understood; moves the ladder"],
              ["Revision date reached", "Checked whenever plans, topics, subjects or progress are loaded", "understood -> needs revision, \"Scheduled revision was due on <date>\""],
              ["Plan task completed", "Done on the dashboard or planner", "not started -> learning"],
          ], widths=[1.5, 2.7, 2.5], align=["l", "l", "l"], size=8),
          P("The rule that no signal alone declares mastery is enforced in one place, `planner.set_status`, which is the only function that writes a state; every caller passes the source (auto, manual, "
            "assessment, revision) and a reason, and the interface shows the reason under the topic title.")]
    return b


def application_blocks():
    b = []
    b += [H2("6.7 Application architecture"),
          P("Each request gets its own SQLite connection from the dependency `get_conn` (foreign keys on, a 15-second busy timeout) and the signed-in user from `current_user`. Background processing opens its "
            "own connection. The front end uses TanStack Query for all server state: every screen reads through typed helpers in `lib/api.ts`, query keys are centralised in `lib/queries.ts`, and after any "
            "change of learning state the helper `invalidateLearning` refreshes the dashboard, plan, revision, progress, subject, unit and topic queries, so all screens show the same truth. A study session "
            "is started when a topic page opens and ended with the number of seconds the tab was visible, sent with a keep-alive request even when the tab is closed."),
          H3("6.7.1 Technology stack"),
          TAB("Technology stack (versions on the build machine)", ["Layer", "Technology"], [
              ["Backend", f"Python {F.ENV['python']}, FastAPI {F.ENV['fastapi']}, Uvicorn {F.ENV['uvicorn']}, Pydantic, Starlette sessions, Werkzeug password hashing"],
              ["Retrieval and analysis", f"scikit-learn {F.ENV['sklearn']} (TF-IDF, cosine), NumPy {F.ENV['numpy']}"],
              ["Documents and OCR", f"PyMuPDF {F.ENV['pymupdf']}, python-docx {F.ENV['python-docx']}, pypdf {F.ENV['pypdf']} (fallback), RapidOCR {F.ENV['rapidocr']}, Pillow"],
              ["Database", "SQLite with versioned migrations (PRAGMA user_version)"],
              ["Optional AI", "Anthropic Python SDK; default model claude-opus-5-5 (environment variable ANTHROPIC_MODEL)"],
              ["Frontend", f"React {F.ENV['react']}, TypeScript {F.ENV['typescript']}, Vite {F.ENV['vite']}, Tailwind CSS {F.ENV['tailwind']}, TanStack Query, Radix UI, Recharts, sonner"],
              ["Testing and tooling", "pytest with FastAPI TestClient, Playwright (screen capture and console check), matplotlib (diagrams and figures)"],
          ], widths=[1.6, 5.1], align=["l", "l"], size=8.5)]

    b += [H2("6.8 API design"),
          P(f"The {F.API_ENDPOINTS} endpoints are grouped below. All paths start with `/api`; identifiers in braces belong to the signed-in user or the server answers 404."),
          TAB("Endpoints by group", ["Group", "Endpoints", "Count"], API_GROUPS, widths=[1.45, 4.75, 0.5], align=["l", "l", "c"], size=8),
          P("Three conventions recur. Parsing endpoints (`/timetable/parse`, `/subjects/{id}/syllabus`, `/syllabus/text`) return a draft and store nothing except the uploaded syllabus file; the matching "
            "import endpoint stores the reviewed draft. Generation endpoints (`/lesson`, `/resources/{kind}`) are GET requests that return the cached copy when its source hash still matches and accept "
            "`refresh=true` to force regeneration. Endpoints whose result depends on the calendar take the browser's local date, so the dashboard of a student in India is not computed for the server's UTC day.")]

    b += [H2("6.9 Implementation of the main flows"),
          H3("6.9.1 Timetable and syllabus import"),
          P(f"`POST /timetable/parse` reads the file into memory after validation and returns semester information, subjects, entries, warnings and the method used (table, text, ocr or llm). On the six "
            f"generated timetables the parser recovered {F.TT['correct']} of {F.TT['gold_entries']} slots. The review component lets the student edit every cell, add or remove rows and subjects and choose whether to replace "
            "the existing timetable; `POST /semesters/{id}/timetable/import` then creates or links subjects by name (case-insensitive) and stores the entries. The syllabus flow is the same: the draft "
            "outline is edited in a structure editor (rename, add, delete, reorder and move units and topics, edit subtopics) and `POST /subjects/{id}/structure/apply` stores it in replace or append mode, "
            "together with the detected course code, credits and objectives."),
          H3("6.9.2 Material processing"),
          P("`process_document` runs in a background task: it records a job, sets the status to processing, extracts the pages, chunks them, replaces the document's chunks, and sets the final status "
            "(`ready` with \"n passages indexed from m pages\", `needs_ocr` for a scan or photo without readable text, or `failed` with the reason). Any exception is caught, so a document can never stay "
            "in processing; at start-up the migration marks documents left in queued or processing by a crash as failed so that the student sees a Reprocess button."),
          H3("6.9.3 Topic page, tutor and practice"),
          P("Opening a topic posts `/open`, which increments the visit count and moves a not-started topic to learning. The lesson endpoint computes the context, the probe hash and the cache lookup in a few "
            f"milliseconds (median {F.LESSON['lesson_ms_cached']['median']:.1f} ms when cached, {F.LESSON['lesson_ms_cold']['median']:.1f} ms when built offline). The tutor endpoint keeps one conversation per context (topic, unit, subject or semester), "
            "passes the last six messages to the model when one is used, and records a doubt on the topic. Practice submissions are graded against the stored answer key; a score below 50 percent moves an "
            "understood or learning topic to needs revision with the reason \"Practice score n % on <date>\"."),
          H3("6.9.4 Planner and revision"),
          P(f"`GET /planner` creates the plan of a day on first request and returns it with the budget, the planned, completed and studied minutes and a message for empty days (no study time, no semester, "
            f"no syllabus, nothing due). Generation took a median of {F.PLAN['generate_ms']['median']:.1f} ms. Task actions are PATCH requests (status, minutes, date); moving a task records its original date, and "
            "completing a task on a not-started topic moves it to learning. `POST /revision/{topic_id}/review` applies the ladder of Section 6.5.3 and completes the day's revise task for that topic.")]

    b += [H2("6.10 Front-end implementation"),
          P("The front end is organised by responsibility rather than by page. `lib/api.ts` defines the TypeScript types of every response (for example `TopicDetail`, `Lesson`, `DayPlan`, "
            "`RevisionOverview`, `ProgressData`) and thin `get`, `post`, `patch`, `put` and `del` helpers over an axios instance that sends the session cookie. `lib/queries.ts` holds the query keys and the "
            "list of keys that depend on learning state. `lib/hooks.ts` holds `invalidateLearning`, the study-session hook and formatting helpers. Shared learning components live in `components/study`: "
            "a safe Markdown renderer that turns lesson and tutor text into React elements without injecting HTML, the state badge and state menu, the grounding note, the tutor panel and the material "
            "uploader and list (which polls while files are processing). Page-specific components live under `components/semester`, `components/subjects`, `components/learning` and `components/planning`."),
          TAB("Front-end structure", ["Folder", "Contents"], [
              ["pages/", "One lazily loaded module per route (18 pages including Not Found)"],
              ["components/ui/", "Design-system components: Button, Card, Badge, Field, Select, Tabs, Segmented, Modal, ConfirmModal, Drawer, Menu, Table, Toast, Feedback (skeletons, empty and error states), AppShell"],
              ["components/study/", "Markdown, Status (badges, menu, grounding), TutorPanel, Materials, UnassignedMaterials"],
              ["components/semester/, subjects/, learning/, planning/", "Timetable review and week grid; structure editor and topic list; lesson view, practice panel, saved list; task list and status counts"],
              ["lib/", "API client and types, query keys, hooks, authentication context, theme, utilities"],
          ], widths=[2.4, 4.3], align=["l", "l"], size=8.5),
          P("Two implementation details keep the interface honest. Dates that are calendar days (exam dates, revision dates) are parsed as local dates, so a student west of UTC does not see the previous "
            "day; and the browser sends its own local date to the planner and dashboard endpoints. The production build runs the TypeScript type check before Vite bundles the application; every page is a "
            "separate chunk loaded on first visit.")]

    b += [H2("6.11 Security and error handling"),
          B("**Authentication.** Passwords hashed with Werkzeug (scrypt or PBKDF2); registration requires a username of 3-32 letters, digits, `_`, `.` or `-` and a password of at least eight characters with a letter and a digit; eight failed logins for a username and address within ten minutes give 429; logging in clears the previous session.",
            "**Isolation.** Every query filters by `user_id`; identifiers are resolved through `owned()`, which answers 404 for another user's row; files are downloaded only through an owner-checked route that also checks the resolved path lies inside the user's folder.",
            "**Uploads.** Extension list, file signature check, size and count limits, secured names with a random prefix, and downloads served with `X-Content-Type-Options: nosniff` and a sandboxing Content-Security-Policy.",
            "**Transport and headers.** CORS for the front-end origin only; X-Frame-Options DENY; Referrer-Policy same-origin; a warning in the log when SECRET_KEY still has its default value.",
            "**Errors.** Validation errors become one sentence; integrity errors become 409 (duplicate name) or 422 (invalid dates); unexpected errors are logged with the stack trace and the client receives a generic message; the language-model client converts every failure into one exception that the callers handle by falling back.",
            "**Configuration.** All settings and secrets come from environment variables or `.env` (port numbers, SECRET_KEY, COOKIE_SECURE, MAX_UPLOAD_MB, ANTHROPIC_API_KEY, ANTHROPIC_MODEL, database and upload paths, LOG_LEVEL); none is hard-coded.")]

    b += [H2("6.12 Installation and execution"),
          P("The project needs Python 3.11 or newer and Node.js 20 or newer. On Windows, `run.bat` creates the virtual environment, installs the backend packages when a required one is missing, installs the "
            "front-end packages on first run and opens the backend and the frontend in two windows; the manual and production steps and the configuration keys are given in Appendix B."),
          P(f"Checks: `python -m pytest -q` ({F.TESTS['tests']} tests), `python scripts/smoke_test.py` against a running server ({F.SMOKE_TOTAL} API calls), `npm run build` (type check and build). The "
            "experiments are reproduced by `scripts/run_experiments.py` (version 1 baseline) and `scripts/run_experiments_v2.py`; `scripts/serve_scratch.py` runs the backend on a throw-away database for "
            "measurements and screen captures. The database is created and migrated automatically at start-up; a version 1 database is upgraded in place.")]
    return b


def blocks():
    return [H1("CHAPTER 6: METHODOLOGY AND SOFTWARE IMPLEMENTATION")] + methodology_blocks() + application_blocks()
