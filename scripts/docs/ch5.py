"""Chapter 5: System Design (ALIP v2). Also holds DIAGRAMS, the list used by 11. BLOCK DIAGRAMS ALL.docx."""

from . import facts as F
from .blocks import B, FIG, H1, H2, H3, N, P, PAIR, TAB

TH = F.TUTOR["thresholds"]

# (key, title, file, caption, explanatory paragraph)
DIAGRAMS = [
    ("arch", "System architecture", "01_system_architecture.png",
     "System architecture of ALIP version 2: React client, FastAPI service with five routers and nine services, SQLite and the file store.",
     "The architecture has three tiers. The browser runs the React 19 single-page application (seventeen pages, among them the setup wizard, My Semester, My Subjects, the subject, unit and topic "
     "workspaces, the planner, revision, progress, tutor and settings). During development the Vite server on port 5301 forwards every `/api` request to the FastAPI service on port 8301; in production the "
     "same service also serves the built files from `frontend/dist`, so the browser always talks to one origin. Inside the service, middleware adds the signed session cookie `alip_session`, a CORS rule "
     "that admits only the front-end origin, and security headers (X-Content-Type-Options, X-Frame-Options, Referrer-Policy). Five routers (`auth`, `academic`, `materials`, `learning`, `study`) "
     f"expose {F.API_ENDPOINTS} endpoints and call nine service modules: extraction with OCR, the background processing pipeline, the timetable and syllabus parsers, scope-aware retrieval, the lesson, "
     "resource and tutor engine, the planner with the spaced-revision rules, the progress roll-ups and the optional language-model client. Data live in the SQLite file `instance/app.db` "
     f"({F.CODE['tables']} tables, schema version kept in `PRAGMA user_version`) and the uploaded originals under `uploads/<user id>/`. The Anthropic API is drawn dashed because it is used only when "
     "`ANTHROPIC_API_KEY` is set; every call falls back to the offline engine on failure. The original Flask application of version 1 still runs on port 5000 against the same database."),
    ("wf", "High-level workflow", "02_high_level_workflow.png",
     "High-level workflow: Timetable, Semester, Subjects, Syllabus, Units, Topics, Notes, Learning, Tutor, Progress, Revision and the daily plan.",
     "The workflow is the product requirement itself: the platform is organised around the student's semester, not around documents. A timetable upload creates the structured week and the list of "
     "subjects; the semester record carries the dates and the examinations; each subject receives its syllabus, which the parser turns into an editable outline of units, topics and subtopics; notes are "
     "uploaded into a subject, a unit or a topic, so every passage knows its academic context; the topic page turns these notes into a lesson at the level the student chooses, with a tutor that already knows "
     "the topic; every interaction updates the topic's progress state and signals; understood topics enter the spaced-revision ladder; and the planner combines exam dates, states, revision dates, practice "
     "scores and the student's available minutes into the plan shown on the dashboard. The arrows back from Progress and Revision to the plan show the feedback loop: completing, skipping or rescheduling "
     "a task, marking a topic, or a weak practice score changes the next plan."),
    ("dfd0", "Data flow diagram, level 0", "03_dfd_level0.png",
     "Level 0 data flow diagram (context diagram) of ALIP.",
     "At level 0 ALIP is one process with two external entities. The student sends account details, the timetable, semester and examination dates, syllabi, study materials, study preferences, questions, "
     "status changes, practice answers and revision ratings; the student receives the reviewed timetable and outline, lessons, learning resources, tutor answers with sources, the daily plan with its "
     "reasons, the revision list and the progress analytics. The optional language-model provider receives an instruction with numbered note excerpts (or an image for OCR) and returns structured JSON or "
     "text; the dashed line marks that this flow exists only when an API key is configured."),
    ("dfd1", "Data flow diagram, level 1", "04_dfd_level1.png",
     "Level 1 data flow diagram: six processes and the main data stores.",
     "Level 1 splits ALIP into six processes. 1.0 Manage account authenticates the student against the users store and keeps study preferences. 2.0 Organise semester stores semesters, exams and timetable "
     "entries and creates subjects from the reviewed timetable. 3.0 Build academic structure turns a syllabus into units and topics. 4.0 Ingest materials stores documents, writes processing records and "
     "chunks, and links each document to its subject, unit or topic. 5.0 Learn and ask reads chunks through scoped retrieval, writes generated resources, saved notes, tutor messages, assessment attempts, "
     "learning sessions and activity events, and updates topic progress. 6.0 Plan and revise reads the progress, revision schedule, exams and preferences and writes study plans, study tasks and revision "
     "dates; it also produces the dashboard and progress analytics."),
    ("dfd2i", "Data flow diagram, level 2: ingestion and structure extraction", "05_dfd_level2_ingestion.png",
     "Level 2 data flow diagram of processes 2.0 to 4.0: from uploaded files to a reviewed structure and indexed passages.",
     "The upper chain handles study materials: 4.1 validates each file (allowed extension, file signature, at most 20 MB, at most ten files per request, an academic context is required); 4.2 stores the "
     "original under a random prefix and inserts a document row with status `queued`; 4.3 runs in a background task and extracts the text page by page, rendering and OCR-reading pages that have almost no "
     "text layer; 4.4 cleans and chunks the text along sentence and line boundaries; 4.5 writes the chunks with their page numbers and sets the status to `ready`, `needs_ocr` or `failed`, recording the run "
     "in `processing_jobs`. The lower chain handles structure: a timetable or syllabus is parsed into a draft (2.1, 3.1) that is returned to the student instead of being saved; only the reviewed draft is "
     "imported (2.2, 3.2), which creates subjects, timetable entries, units and topics. Keeping a human review between parsing and storing is the main design decision of this process."),
    ("dfd2l", "Data flow diagram, level 2: topic learning", "06_dfd_level2_learning.png",
     "Level 2 data flow diagram of process 5.0, learning a topic.",
     "Opening a topic (5.1) records the visit and moves the state from not started to learning. 5.2 gathers the topic's context: the chunks of the topic's own notes plus the best matches among the subject's "
     "other notes, ranked by scope-boosted TF-IDF similarity. 5.3 computes a SHA-1 hash of these chunks, the topic, its subtopics, the level and the engine, and looks it up in `generated_resources`; on a "
     "hit the stored lesson or resource is returned without regeneration, on a miss it is built (offline extractive engine, or the language model when configured) and stored. 5.4 answers tutor "
     "questions with the same retrieval, refusing below the relevance thresholds. 5.5 records signals (explanations viewed, doubts asked, time studied, practice scores) and the status changes the student "
     "makes, and passes understood topics to the revision schedule of process 6.0."),
    ("class", "UML class diagram", "07_uml_class_diagram.png",
     "UML class diagram of the main backend modules and the core domain entities.",
     "The diagram shows the service modules as classes with their key operations and the domain entities they manipulate. `Retrieval` offers `retrieve(query, topic, unit, subject, semester, k, widen, "
     "min_sim)` and `topic_material_chunks(topic)`; `Learning` offers `build_lesson`, `build_resource` and `tutor_answer`; `Planner` offers `set_status`, `sync_due_revisions`, `review`, `candidates` and "
     "`generate_plan`; `SyllabusParser` offers `parse_syllabus` and `heuristic_parse`; `TimetableParser` offers `parse_timetable` and `grid_to_entries`; `Extraction` offers `extract_pages`, "
     "`chunk_pages` and the OCR helpers; `LLM` offers `available`, `complete` and `complete_json`. The entities form the academic hierarchy User - Semester - Subject - Unit - Topic (with subtopics through "
     "`parent_id`), and Document - Chunk, with TopicProgress and RevisionSchedule attached one-to-one to a topic and StudyTask attached to a topic and a day."),
    ("sequp", "Sequence diagram: material upload and processing", "08_sequence_material_upload.png",
     "Sequence diagram of uploading notes to a topic and processing them in the background.",
     "The student drops one or more files on the topic page. The browser posts them as multipart data with the `topic_id` to `/api/materials`. The service checks the session, resolves the topic (which "
     "fills in the unit and subject and returns 404 for a topic of another user), validates every file before storing any, writes each file under a random name, inserts one document row per file with "
     "status `queued`, schedules a background task per document and answers 201 immediately. The browser polls the list every 1.5 seconds while any file is queued or processing. The background task "
     "extracts, chunks and indexes the text and sets the final status; when the polling sees that nothing is busy any more, the page refreshes the lesson and progress queries, and the next lesson request "
     "finds a different source hash and is rebuilt from the new notes."),
    ("seqlearn", "Sequence diagram: learning a topic", "09_sequence_topic_learning.png",
     "Sequence diagram of a study session on the topic page.",
     "When the topic page opens, the browser fetches the topic detail, posts `/open` (not started becomes learning) and starts a study session. It requests the lesson at the chosen level: the service "
     "computes the source hash and either returns the cached copy or builds and stores a new one. A question typed into the tutor is posted with the topic id; the service retrieves scoped passages, "
     "applies the relevance thresholds and answers with sources, increasing the topic's doubt count. When the student presses \"I understand this\", the status becomes understood and the revision "
     "schedule receives its first due date (one day later with the default ladder), which the page shows in a toast. Leaving the page ends the session with the number of seconds the tab was visible, "
     "which the server caps by the wall-clock time."),
    ("uc", "Use-case diagram", "10_use_case_diagram.png",
     "Use-case diagram: the student actor and the optional language-model service.",
     "The student is the only human actor. The use cases follow the navigation of the application: register and sign in; set up the semester; import and edit the timetable; manage examinations; "
     "manage subjects; import a syllabus and edit units and topics; upload, rename, move, replace, reprocess and delete materials; learn a topic at a chosen level; ask the tutor; practise with "
     "flashcards, quizzes and short answers; save explanations; mark topic states; follow, complete, skip and reschedule the daily plan; revise due topics; view progress; and change study preferences. "
     "\"Learn a topic\" and \"Ask the tutor\" are extended by \"Generate with the language model\", which involves the optional LLM service; \"Import timetable\" and \"Import syllabus\" include \"Review "
     "the extracted draft\"."),
    ("er", "Entity-relationship diagram", "11_er_diagram.png",
     "Entity-relationship diagram of the version 2 SQLite database.",
     f"The database has {F.CODE['tables']} tables. Every table carries `user_id`, which is how data isolation is enforced. The academic core is the chain users 1-N semesters 1-N subjects 1-N units 1-N topics, "
     "with `topics.parent_id` giving subtopics; exams and timetable entries belong to a semester and optionally to a subject. Documents (materials and syllabi) belong to a user and optionally to a subject, "
     "unit and topic; chunks and processing_jobs belong to a document. A topic has at most one topic_progress row and one revision_schedule row (both keyed by `topic_id`), and many generated_resources, "
     "saved_notes, tutor_messages, assessment_attempts, study_tasks, learning_sessions and activity_events. study_preferences is one row per user; study_plans group a user's study_tasks by day. Foreign keys "
     "cascade on delete, except where losing the parent should not delete history (a session or a timetable entry keeps its row with the reference set to null). The legacy tables `queries` and `quiz_results` "
     "of version 1 are kept so the original Flask app still works."),
    ("tutor", "Flowchart: tutor answer with relevance thresholds", "12_flowchart_tutor_answer.png",
     "Flowchart of the tutor's answer, including the relevance thresholds and widening to other subjects.",
     "The tutor resolves the context of the question (topic, unit, subject, semester) and retrieves up to six passages from the current subject's notes. A passage is kept only if its cosine similarity "
     f"reaches {TH['default']:.2f}, or {TH['own_topic_notes']:.2f} when it comes from the current topic's own notes. If nothing is kept, the other subjects of the semester are searched and a passage from "
     f"another subject must reach {TH['other_subjects']:.2f}; such an answer is labelled \"from your other notes\". If still nothing is kept, the offline tutor says that the notes do not cover the question "
     "instead of answering. With a passage set, the offline engine either quotes the most relevant sentences or, for intents such as simplify, example, steps or exam answer, assembles the matching "
     "lesson sections; the language-model path receives the numbered passages and must label anything beyond them. Every answer is stored with its sources and grounding label."),
    ("plan", "Flowchart: daily plan generation", "13_flowchart_daily_plan.png",
     "Flowchart of the daily plan: scoring, then filling the day within the student's limits.",
     "The planner first marks topics whose revision date has arrived as needing revision. It then scores every top-level topic of the current semester: confused topics, topics needing revision or with a "
     "due revision, unfinished topics and not-started topics in syllabus order receive decreasing base scores, all raised by the urgency of the subject's next exam and by a weak practice score, and lowered "
     "if the topic was skipped in the last two days; understood topics enter only when the exam is at most a week away. Tasks are taken in score order and added while the day's minutes last, up to the "
     "maximum number of tasks and at most two per subject; each task keeps the reasons that gave it its score. Re-planning a day keeps tasks that are done, skipped, added by hand or moved from another day."),
    ("rev", "Flowchart: spaced revision", "14_flowchart_spaced_revision.png",
     "Flowchart of the spaced-revision ladder.",
     "Marking a topic understood schedules its first revision after the first interval of the student's ladder (default 1, 3, 7, 14 and 30 days). When the date arrives the topic is shown as needing "
     "revision with the reason. After revising, the student rates the recall: \"again\" returns to the first step, schedules the topic for tomorrow and keeps it in needs-revision; \"hard\" stays on the same "
     "step with half the interval; \"good\" moves one step up; \"easy\" moves two steps up. Any rating other than again restores the understood state. Marking a topic confused or needing revision brings "
     "its due date forward to today."),
    ("state", "State diagram: topic progress", "15_state_topic_progress.png",
     "State diagram of the five topic progress states and the events that change them.",
     "A topic starts in not started. Opening it, or completing a plan task on it, moves it to learning; no automatic event ever moves a topic to understood, which only the student sets (or a successful "
     "revision restores). From any state the student may choose another state manually. A practice score below 50 percent moves a learning or understood topic to needs revision; the arrival of the revision "
     "date moves an understood topic to needs revision; a revision rated again keeps it there, and any other rating returns it to understood. Confused is entered only by the student and is cleared by "
     "marking the topic understood or learning. Every change stores its source (auto, manual, assessment, revision) and a reason that the interface displays."),
]


def _dg(key):
    for k, t, f, c, x in DIAGRAMS:
        if k == key:
            return t, f, c, x
    raise KeyError(key)


def _short(text, n):
    """First n sentences of a diagram explanation (the full text is in document 11, Block Diagrams)."""
    import re
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z`])", text)
    return " ".join(parts[:n])


def _fig(key, width, sentences=3):
    t, f, c, x = _dg(key)
    # 82 % of the full width keeps the report near its page budget; full-size copies and the full explanation
    # of every diagram are in document 11 (Block Diagrams)
    return [FIG(F.diag(f), c, round(width * 0.82, 2)), P(_short(x, sentences) if sentences else x)]


DB_COLS = [
    ["users", "id, username (unique, case-insensitive check), password_hash, display_name, interests, created_at", "Account; password stored as a Werkzeug scrypt/pbkdf2 hash"],
    ["semesters", "id, user_id, name, number, academic_year, start_date, end_date, is_current, archived", "CHECK end_date >= start_date; one current semester per user"],
    ["subjects", "id, user_id, semester_id, name (NOCASE), code, credits, faculty, kind, objectives, color, position", "UNIQUE (semester_id, name); kind in theory / lab / other"],
    ["exams", "id, user_id, semester_id, subject_id (nullable), title, kind, exam_date, notes", "NULL subject = exam for the whole semester"],
    ["timetable_entries", "id, user_id, semester_id, subject_id, day 0-6, start_time, end_time, label, kind, room, period", "CHECK end_time > start_time; kind class / lab / break / other"],
    ["units", "id, user_id, subject_id, title, description, hours, position", "Ordered by position"],
    ["topics", "id, user_id, subject_id, unit_id, parent_id, title, description, position, est_minutes, is_important", "parent_id gives subtopics (one level)"],
    ["documents", "id, user_id, filename, filepath, subject_id, unit_id, topic_id, kind, status, status_detail, display_name, mime, size_bytes, page_count, char_count, ocr_used", "kind material / syllabus; status queued / processing / ready / needs_ocr / failed"],
    ["chunks", "id, document_id, chunk_index, text, page", "Indexed passages; cascade with the document"],
    ["processing_jobs", "id, user_id, document_id, status, message, ocr_used, started_at, finished_at", "One row per processing run"],
    ["topic_progress", "topic_id (PK), status, status_source, status_reason, open_count, time_spent_sec, explanations_viewed, doubts_asked, revisions_done, assessment_correct, assessment_total, timestamps", "CHECK status in the five states"],
    ["revision_schedule", "topic_id (PK), step, interval_days, due_date, last_reviewed_at, review_count, lapses, last_rating, reason", "Spaced-revision state of a topic"],
    ["learning_sessions", "id, topic_id, subject_id, task_id, kind, started_at, ended_at, duration_sec", "Visible-tab time, capped by wall-clock time"],
    ["activity_events", "id, topic_id, subject_id, kind, detail, created_at", "Learning history (opened, explanation viewed, marked understood, ...)"],
    ["study_preferences", "user_id (PK), weekday_minutes (7 values), preferred_time, session_minutes, max_tasks, revision_intervals, goal", "Inputs of the planner and the revision ladder"],
    ["study_plans / study_tasks", "plan: plan_date, minutes_budget; task: topic_id, kind, title, reason, est_minutes, status, scheduled_date, original_date, manual", "UNIQUE (user, plan_date); task status pending / in_progress / done / skipped"],
    ["generated_resources", "id, topic_id, kind, variant, content (JSON), source_hash, generator", "UNIQUE (topic_id, kind, variant): the cache of lessons and resources"],
    ["saved_notes, tutor_messages, assessment_attempts", "topic-linked notes; thread, role, content, sources, grounding; score, total, details", "Saved explanations, tutor conversation per context, practice results"],
    ["queries, quiz_results", "version 1 tables (question history, per-keyword quiz results)", "Kept for the original Flask app"],
]

MODULES = [
    ["backend/main.py", "App setup, middleware (session, CORS, security headers), error handlers, routers, health, static frontend in production"],
    ["backend/database.py", "Schema, migration 1 (new tables, new columns on v1 tables, indexes), recovery of interrupted jobs"],
    ["backend/deps.py", "Connection per request, current user, `owned()` ownership check (404), date parsing, upload validation and storage"],
    ["routers/auth.py", "Register, login with throttle, logout, me, profile, password change, study preferences"],
    ["routers/academic.py", "Setup status, semesters, exams, timetable parse/import/edit, subjects, syllabus upload/paste/apply, units, topics, reorder"],
    ["routers/materials.py", "Upload (multi-file), list by scope, detail with preview and jobs, rename/move, replace, reprocess, download, delete"],
    ["routers/learning.py", "Topic detail, open, status, events, lessons, resources, practice, saved notes, sessions, tutor"],
    ["routers/study.py", "Planner (day, week, re-plan, tasks, suggestions), revision overview and review, progress analytics, dashboard"],
    ["services/extraction.py", "File signatures, PDF/DOCX/TXT/image extraction, OCR (RapidOCR, Claude fallback), cleaning, chunking"],
    ["services/processing.py", "Background pipeline with status lifecycle and job records"],
    ["services/timetable_parser.py", "Grids from DOCX/PDF/OCR/text, days and times, merged labs, legend, semester detection"],
    ["services/syllabus_parser.py", "Unit headings, topic and subtopic extraction, multi-course files, objectives, LLM path"],
    ["services/retrieval.py", "Scope-aware TF-IDF retrieval, boosts, thresholds, widening, index cache, source hash"],
    ["services/learning.py", "Lessons at six levels, six resource kinds, tutor answers, grounding labels"],
    ["services/planner.py", "Progress states, spaced revision, candidate scoring, plan generation"],
    ["services/summary.py, llm.py", "Progress roll-ups; optional Anthropic client with structured output"],
]

PAGES = [
    ["Landing, Login, Register", "/, /login, /register", "Product workflow; sign in; account with display name and password rule"],
    ["Dashboard", "/app", "Today's plan with reasons, priority recommendations, exams, classes today, overview, continue where you left off"],
    ["Setup", "/app/setup", "Four-step wizard: semester, timetable, subjects, next steps; resumes from the setup status"],
    ["My Semester, Import timetable", "/app/semester, /app/semester/timetable/import", "Weekly grid, exams, all semesters; upload and review screen"],
    ["My Subjects, Subject workspace", "/app/subjects, /app/subjects/:id", "Subject cards; units and topics editor, syllabus, materials, exams, classes, subject tutor"],
    ["Syllabus import", "/app/subjects/:id/syllabus", "Upload or paste, parser warnings, structure review editor, replace or append"],
    ["Unit workspace", "/app/units/:id", "Topics with states, unit materials, unit tutor, previous/next unit"],
    ["Topic learning", "/app/topics/:id", "Objectives, signals, lesson levels, notes, practice, saved explanations, tutor, interaction bar"],
    ["Planner, Revision, Progress", "/app/planner, /app/revision, /app/progress", "Day/week plan and task actions; due topics and self-review; coverage, activity chart, history"],
    ["Ask Tutor, Settings", "/app/tutor, /app/settings", "Tutor with context picker; profile, password, study preferences, revision intervals, theme, AI status"],
]


def blocks():
    b = [H1("CHAPTER 5: SYSTEM DESIGN")]
    b += [H2("5.1 Design goals"),
          P("The design follows from the requirements of Chapter 4 and from the change request that turned the first version of the platform, a document-upload question-answering tool, into a "
            "semester-aware learning platform. Five goals shaped every decision:"),
          B("**The academic structure is the backbone.** Every stored object is attached to the student's semester, subject, unit or topic. Notes are not a single undifferentiated pile; a passage always knows which topic it belongs to, which is what makes topic-level retrieval, lessons and progress possible.",
            "**Parsers propose, the student decides.** Timetables and syllabi vary too much to be trusted blindly, so the parsers produce a draft that is shown on a review screen; nothing is saved until the student confirms or corrects it.",
            "**Honest AI.** Every lesson, resource and tutor answer carries the engine that produced it (offline extractive or language model) and its grounding (notes, partial, supplementary, none). The offline engine only rearranges sentences from the notes; when the notes do not cover a question the tutor says so.",
            "**Transparent personalisation.** The plan and the revision schedule follow written rules whose reasons are stored with every task, so the student can see why a topic was chosen. No signal may declare mastery on its own.",
            "**Runs on one ordinary PC.** No GPU, no database server, no external service is required; SQLite, TF-IDF and an ONNX OCR model run on the CPU, and the language model is an optional enhancement.")]
    b += [H2("5.2 System architecture")] + _fig("arch", 5.6, 0)
    b += [P(f"Requests are synchronous except material processing, which runs in a FastAPI background task so that an upload returns at once; on the measured machine an upload of a 2,700-word note plus its processing took a median of {F.INGEST['upload_and_process_ms']['median']:.1f} ms. "
            "There is no message queue or vector database: the TF-IDF index of a subject is rebuilt on demand and cached in memory (least recently used, 32 indexes, keyed by the chunk ids), so it can never be stale.")]
    b += [H2("5.3 High-level workflow")] + _fig("wf", 5.6, 0)
    b += [H2("5.4 Data flow diagrams"), H3("5.4.1 Level 0")] + _fig("dfd0", 4.6)
    b += [H3("5.4.2 Level 1")] + _fig("dfd1", 5.6)
    b += [H3("5.4.3 Level 2: ingestion and structure extraction")] + _fig("dfd2i", 5.6)
    b += [H3("5.4.4 Level 2: topic learning")] + _fig("dfd2l", 5.6)
    b += [H2("5.5 UML diagrams"), H3("5.5.1 Class diagram")] + _fig("class", 5.8)
    b += [H3("5.5.2 Sequence diagrams")] + _fig("sequp", 5.4) + _fig("seqlearn", 5.4)
    b += [H3("5.5.3 Use-case diagram")] + _fig("uc", 5.0)
    b += [H3("5.5.4 State diagram of topic progress")] + _fig("state", 5.0)
    b += [H2("5.6 Database design"),
          P(f"The data model has {F.CODE['tables']} tables in `instance/app.db`. `backend/database.py` creates the five tables of version 1, then applies migration 1 when `PRAGMA user_version` is below 1: it "
            "creates eighteen new tables, adds columns to the version 1 tables (for example `subject_id`, `unit_id`, `topic_id`, `kind` and `status` on documents, `page` on chunks, `display_name` on users) "
            "and creates 29 indexes on the columns used for ownership and look-ups. The migration is idempotent and was tested on a copy of a version 1 database: old uploads become unassigned materials "
            "and `PRAGMA foreign_key_check` reports no violation. Foreign-key checking is switched on for every connection."),
          TAB("Tables and key columns of the version 2 database", ["Table", "Key columns", "Constraint / meaning"], DB_COLS, widths=[1.35, 3.35, 2.0], align=["l", "l", "l"], size=8),
         ] + _fig("er", 5.8)
    b += [P("Three schema decisions matter for the rest of the report. First, every table has `user_id`, and every API route reads rows through the helper `owned(table, id, user)`, which returns 404 "
            "for a row of another user, so another student's identifiers are indistinguishable from identifiers that do not exist. Second, progress and the revision schedule are separate one-to-one "
            "tables keyed by `topic_id`, so a topic without any activity needs no row and the planner treats a missing row as not started. Third, generated lessons and resources are stored with the "
            "hash of their sources, which turns the expensive generation step into a cache that invalidates itself when the notes change.")]
    b += [H2("5.7 Module design"),
          P(f"The backend is {F.CODE['backend_py_lines']:,} lines of Python in {F.CODE['backend_py_files']} files, the frontend {F.CODE['frontend_ts_lines']:,} lines of TypeScript in "
            f"{F.CODE['frontend_ts_files']} files. Routers contain request validation and orchestration only; all parsing, retrieval, generation and planning logic lives in services that receive a database "
            "connection and plain dictionaries, which is why most of it is tested without HTTP."),
          TAB("Backend modules", ["Module", "Responsibility"], MODULES, widths=[1.9, 4.8], align=["l", "l"], size=8.5),
          P("Dependencies point one way: routers import services, services import `extraction`, `retrieval` and `llm`, and nothing imports the routers. The language-model client is the only module "
            "that talks to the network; it raises one exception type on any failure, and every caller catches it and falls back to the offline path.")]
    b += [H2("5.8 Algorithm design"),
          H3("5.8.1 Tutor answer")] + _fig("tutor", 4.8)
    b += [P(f"The thresholds were introduced in version 2 because the version 1 engine answered 9 of 12 off-topic questions. On the evaluation questions the tutor now refuses {F.TUTOR['off_topic_refused']} of 12 "
            f"off-topic questions on the subject page and {F.TUTOR['off_topic_refused_topic_page']} of 12 on the topic page, while still answering all {F.TUTOR['in_scope_questions']} in-scope questions (Chapter 8).")]
    b += [H3("5.8.2 Daily plan")] + _fig("plan", 4.8)
    b += [H3("5.8.3 Spaced revision")] + _fig("rev", 4.6)
    b += [H2("5.9 API design"),
          P(f"The service exposes {F.API_ENDPOINTS} endpoints under `/api` (plus the generated documentation at `/api/docs`). Request bodies are Pydantic models with field limits (for example a title of at most 200 characters, a date matching "
            "YYYY-MM-DD, a time matching HH:MM, a day between 0 and 6, revision intervals strictly increasing between 1 and 180 days), and a single exception handler turns validation errors into one readable "
            "sentence. Every route except health, register, login, logout and `me` depends on `current_user` and answers 401 without a session. Endpoints that depend on the student's calendar accept the "
            "browser's local date (`?today=` or `?date=`), so \"today\" is the student's day, not the server's. Section 6.8 lists the endpoints by group.")]
    b += [H2("5.10 User interface design"),
          P("The interface uses a calm \"study desk\" design system defined once as CSS variables: solid white (or dark) surfaces with a one-pixel border, one blue accent, and status colours used only where "
            "they carry meaning (green understood, blue learning, red confused, amber needs revision, grey not started). There are no glass effects, gradients or decorative animations. The left sidebar "
            "becomes a bottom bar with the five main sections on phones; light and dark themes share the tokens."),
          TAB("Pages of the React application", ["Page", "Route", "Content"], PAGES, widths=[1.6, 1.9, 3.2], align=["l", "l", "l"], size=8.5),
          B("**States and feedback.** Every data view has loading skeletons, an empty state that says what to do next, and an error state with the server's message and a retry button. Destructive actions ask for confirmation; outcomes are confirmed with toasts.",
            "**The topic page is a study environment.** Objectives and real progress signals sit above the lesson; the lesson has a level selector; each section has Simpler, Example and Save actions; the tutor sits beside the lesson on wide screens and in a drawer on narrow ones; a sticky bar offers \"I understand this\" and \"This is confusing\".",
            "**Responsive and accessible.** The screens were captured at 1440, 820 and 390 pixels with no horizontal overflow and no console error; controls carry accessible labels, and state is conveyed by text as well as colour."),
          P("The implemented screens are shown in Chapter 8 (Section 8.2) and Appendix C.")]
    return b
