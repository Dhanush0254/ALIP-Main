# REPORT FACTS - Adaptive Learning Intelligence Platform (CSE-A-A1), version 2 (semester-aware redesign)

Single source of truth for every document in this documentation run. Every number comes from a file in this repository:
`experiments/results_v2.json` (redesign, `scripts/run_experiments_v2.py`), `experiments/results.json`, `experiments/api_latency.json`,
`experiments/quiz_audit.json` (version 1 baseline, `scripts/run_experiments.py`), `experiments/pytest_report.xml`, the scripts in
`scripts/` and the code. Nothing is estimated. Where something was not measured it says so.

Measured on 2026-12-01 (v2) and 2026-10-25 (v1). Machine: 12th Gen Intel Core i5-12500 (6 cores / 12 threads), 15.7 GB RAM,
Windows 11 Pro, CPU only. Python 3.11.9, scikit-learn 1.5.1, NumPy 2.4.6, FastAPI 0.115.0, PyMuPDF 2.2, RapidOCR (ONNX) 1.4.4,
python-docx 1.1.2, Node 24.19, React 19, Vite 8, TypeScript 7. The machine was shared with other jobs; timings are medians.
**LLM mode was not measured** (no API key on the machine): every result below is the offline engine.

---

## 0. What changed and why (the story the documents tell)

Version 1 (Oct 2026) was a document-upload chatbot: upload PDF/DOCX/TXT -> TF-IDF retrieval -> extractive answer, cloze quiz,
and a roadmap of weak quiz keywords. Its own evaluation (sections 6-7 below) showed the gaps: topics were TF-IDF keywords,
"UNIT-I"/"Module" headings were not recognised (0/5), DOCX tables and scans were lost, 9 of 12 off-topic questions were answered,
progress = quiz accuracy only, no revision schedule, no notion of semester, timetable, exams or syllabus structure.

Version 2 (this redesign, driven by the change request `Changes/` / `CSE-Changes.md`) rebuilds the product around the student's
academic journey: **Timetable -> Semester -> Subjects -> Syllabus -> Units -> Topics -> Notes -> Learning -> AI tutor -> Progress ->
Revision -> Personalised daily plan.** The TF-IDF retrieval core and the extraction utilities were kept and improved; the
document-centric endpoints and pages were replaced. Review and gap analysis: `docs/ALIP_REDESIGN.md`.

## 1. Project identity

| Item | Value |
|---|---|
| Title | Adaptive Learning Intelligence Platform Using Educational Document Analysis and Personalized Learning Analytics |
| Product name | ALIP - Adaptive Learning Intelligence Platform (UI brand "ALIP · Adaptive Learning") |
| Batch | CSE-A, Batch 01 (CSE-A-A1) |
| Domain | AI in education, learning analytics, retrieval-augmented learning, document understanding |
| Students | A DHANUSH (23K91A0501), ALE VIJAYALAXMI (23K91A0508), BURRI MALLIKARJUN (23K91A0549), ATRAGADA NAGATRIMURTHULU (23K91A0517) |
| Guide | RAGHAVENDRA (designation not given: keep placeholder) |
| College, HOD, principal, academic year | not given: keep square-bracket placeholders |
| Base paper | D. Zhang, H. Yu, J. Huo, M. Su, "SAC-RAG: Semantic Adaptive Context Compression for Retrieval-Augmented Generation," IEEE Access, vol. 14, pp. 117406-117418, 2026, DOI 10.1109/ACCESS.2026.3718025 |
| Supporting papers | An LLM-Powered Assessment RAG for Higher Education (arXiv 2601.06141, 2026); TutorLLM: Customizing Learning Recommendations with Knowledge Tracing and RAG (arXiv 2502.15709, 2025) |
| Ports | backend 8301 (also serves the built frontend in production), frontend dev server 5301; original Flask app 5000 |

### Batch literature survey (`5.LITERATURE SURVEY.docx`)
1. SAC-RAG (base paper), IEEE Access 2026. 2. Optimizing RAG of Medical Content for Spaced Repetition Learning, CSEDU 2025.
3. Automatic Teaching Platform on Vision Language RAG, IEEE ISEC 2025. 4. Democratizing Financial Education: An API-Driven Platform
Powered by RAG, ICETC 2025. 5. Student-designed educational resources for Lean: exploring ChatGPT and RAG, ZDM Mathematics Education 2026.
(Items 2-5: only titles, venues and years are known - no authors, DOIs or results; cite them as given and mark "details not verified".)

### Batch objectives and status in version 2
| # | Objective | v1 status | v2 status (measured / read from code) |
|---|---|---|---|
| 1 | Ingest syllabi, notes, question banks; extract subjects, units, topics | PARTLY | MET for syllabi and timetables: syllabus parser recognises UNIT-I/Unit 1/Module/Chapter/next-line titles/hours/multi-course files; on 8 hand-labelled syllabi: 31/31 units, 31/31 unit titles, topic+subtopic items F1 0.993 (149 gold), hierarchy pairs F1 1.000 (v1 heading detector: 8/31 units). Timetable parser: 175/175 slots on 6 generated timetables (DOCX, text, PDF, PNG/OCR). Notes: PDF (PyMuPDF), DOCX incl. tables, TXT/MD, images and scans via OCR. Question banks: not specially handled (uploaded as ordinary notes). |
| 2 | Vector embeddings for semantic search | NOT MET | NOT MET (unchanged): retrieval is still sparse TF-IDF (now scope-aware). Dense retrieval remains future work. |
| 3 | RAG QA strictly from the uploaded material, citing sources | MET (extractive) with weak abstention | MET (offline): tutor answers cite file + page; relevance thresholds added: off-topic refused 7/12 on the subject page and 6/12 on the topic page (v1: 3/12); all 72 in-scope questions answered. LLM mode with "Beyond your notes" labelling exists in code, NOT measured. |
| 4 | Semantic context compression | PARTLY | PARTLY (unchanged): extractive sentence selection only; no LLM compression. Topic-scoped retrieval narrows context to the current topic/subject. |
| 5 | Personalised study roadmaps and revision schedules | PARTLY | MET: daily planner with reasons per task, spaced revision (configurable 1-3-7-14-30 day ladder with again/hard/good/easy), invariants verified on 400 random learning states. No learned knowledge-tracing model. |
| 6 | Dashboard: coverage, velocity, engagement | PARTLY | MET: syllabus coverage per semester/subject/unit, topic states, minutes studied per day (30 days), doubts, revisions, practice accuracy, learning-history timeline. |

---

## 2. Architecture (version 2, from the code)

* **Frontend** (`frontend/src`, 75 TS/TSX files, 11,950 lines): React 19, TypeScript, Vite 8, Tailwind CSS 4, TanStack Query, Radix UI,
  Recharts, sonner toasts. Pages: Landing, Login, Register, Dashboard, Setup (4-step wizard), Semester (timetable grid / exams /
  all semesters), TimetableImport (review screen), Subjects, SubjectWorkspace, SyllabusImport (structure review editor), UnitWorkspace,
  TopicLearning, Planner, Revision, Progress, Tutor, Settings, NotFound. Shared study components: Markdown (safe renderer),
  Status (topic-state badges and menu, grounding labels), TutorPanel (context-aware tutor), Materials (upload/list/rename/replace/
  reprocess/delete), UnassignedMaterials (files from v1). "Study desk" design system: solid surfaces, one accent, light/dark.
  `npm run build` (type check + production build) succeeds; largest chunks: index 376.8 kB (117.4 kB gzip), charts 368.0 kB (106.8),
  motion 139.9 kB (46.4), api 129.3 kB (45.9); TopicLearning 26.5 kB.
* **Backend** (`backend/`, 20 Python files, 4,983 lines): FastAPI app `main.py` (session cookie, CORS, security headers, readable
  validation errors, serves `frontend/dist` in production); `database.py` (schema + versioned migrations via `PRAGMA user_version`);
  `deps.py` (current user, ownership check returning 404 for foreign ids, upload validation, file storage); routers `auth.py`,
  `academic.py`, `materials.py`, `learning.py`, `study.py`; services `extraction.py`, `processing.py`, `timetable_parser.py`,
  `syllabus_parser.py`, `retrieval.py`, `learning.py`, `planner.py`, `summary.py`, `llm.py`.
* **82 API endpoints** (+ /api/docs and /api/openapi.json): auth and settings, setup status, semesters, exams, timetable, subjects, syllabus, units, topics, materials, topic learning (detail, open, status, events, lesson, resources, practice, saved explanations), study sessions, tutor, planner, revision, progress, dashboard, health. Full list: `GET /api/docs`.
* **Database**: SQLite, **23 tables** (5 from v1 kept and extended + 18 new), every row owned by a user, FKs with ON DELETE
  CASCADE/SET NULL, CHECK constraints (status enums, dates/times ordered, score <= total), 29 indexes, migration 1 upgrades a v1
  database in place (tested; the real `instance/app.db` was upgraded with no FK violations; v1 uploads appear as "unsorted materials").
  Tables: users, semesters, subjects, exams, timetable_entries, units, topics (parent_id -> subtopics), documents (materials and
  syllabi; subject/unit/topic link, status), chunks (page), processing_jobs, topic_progress, revision_schedule, learning_sessions,
  activity_events, study_preferences, study_plans, study_tasks, generated_resources, saved_notes, tutor_messages,
  assessment_attempts; legacy queries, quiz_results.
* **Optional LLM** (`services/llm.py`): Anthropic SDK, default model `claude-opus-5-5` (env `ANTHROPIC_MODEL`), structured JSON output
  for lessons/resources/parsers, image input for OCR fallback. Any failure falls back to the offline engine. NOT measured.

### Main algorithms (exact parameters)
* **Upload pipeline**: validate extension + file signature (PDF `%PDF`, DOCX zip, PNG/JPEG/WEBP magic, text without NUL), size <= 20 MB,
  <= 10 files per request, stored as `uploads/<user>/<random12>_<secure name>`; background task: extract -> clean -> chunk -> index;
  status queued -> processing -> ready | needs_ocr | failed; every run logged in processing_jobs; stuck jobs marked failed at start-up.
* **Extraction**: PyMuPDF text per page; pages with < 40 characters are rendered at 200 dpi and OCR'd (RapidOCR, then Claude vision if
  configured); DOCX paragraphs + tables (cells joined with " | "); images OCR'd. Cleaning: hyphenated line breaks joined, page-number
  lines removed, bullets normalised.
* **Chunking**: sentence/line-aware, ~170 words per chunk, overlap = whole trailing sentences up to 35 words, never across pages;
  chunk text keeps line breaks. On the evaluation corpus: 753 chunks, mean 145 words.
* **Timetable parser**: tables from DOCX / PyMuPDF `find_tables` / OCR boxes laid out as a grid / text lines split on `|`, tabs or 2+
  spaces; detects days in rows or columns, time ranges (12-hour afternoon times mapped to 13:00+), period numbers (arabic/roman),
  merged cells (labs spanning periods = one slot), breaks/lunch, labs, free periods, room in brackets, course codes; legend tables
  (code / abbreviation / subject name / faculty) resolve abbreviations; semester number and academic year from the text. Claude
  fallback when < 4 slots found or for OCR input (if configured). Output is a draft for the review screen.
* **Syllabus parser**: unit headings `UNIT|Module|Chapter|Part|Block` + roman/arabic number, title inline or on the next line, hours
  `(10 Hours)` extracted; unit body -> segments (bullets, or ". " / "; " outside brackets); "Heading: a, b, c" -> topic + subtopics,
  otherwise comma-separated topics; stops at Text Books / References / Course Outcomes; objectives captured; several courses in one
  file -> the block whose preceding text names the subject; no headings -> one "Syllabus" unit with a warning; course code and
  credits (incl. "L T P C 3 0 0 3"). Draft is edited before saving.
* **Scoped retrieval**: TF-IDF (1-2 grams, sublinear tf, English stop words) over the student's ready material chunks of the current
  subject; final score = cosine x (1 + boost) with boost topic 0.6, subtopic 0.5, unit 0.25, subject 0.08; minimum cosine 0.04;
  if the subject has nothing relevant, other subjects of the semester are searched and the result is flagged "widened". Index cached
  (LRU 32, keyed by chunk ids).
* **Tutor relevance thresholds (offline)**: answer only if cosine >= 0.10 (>= 0.05 for chunks of the current topic's own notes;
  >= 0.15 when widened to other subjects); otherwise "I couldn't find anything about this in your uploaded notes ..." Thresholds were
  chosen on the evaluation questions themselves (see 4.4) - a limitation.
* **Lessons (offline)**: sentences of the topic's context ranked by TF-IDF similarity to topic + subtopics; sections picked by pattern:
  definition (is/are/refers to/defined as), steps (step n / first / then / finally), examples (for example / e.g. / such as),
  applications (used in / applications), advantages/limitations; 6 levels select different sections (standard 8, simple 3, beginner 5,
  detailed 9, exam 6 incl. question patterns from the syllabus, examples 5). Objectives from syllabus subtopics; time estimate
  20 + 8 x subtopics + notes length, 15-90 min. Every section labelled origin notes / syllabus / supplementary.
* **Caching**: lessons and the six resources stored in `generated_resources` keyed (topic, kind, level) with a SHA-1 of the source
  chunks + topic + subtopics + engine; regenerated only when the notes change or the student presses Regenerate.
* **Resources (offline)**: summary (6 key points), key concepts (8), flashcards (definition sentences -> "What is X?", ~12), MCQ
  (cloze on TF-IDF terms of the topic context, 6, answer key kept server-side), short-answer (sentences mentioning each subtopic),
  revision notes (Markdown).
* **Progress states**: not_started, learning, understood, confused, needs_revision. Opening a topic only moves not_started -> learning.
  understood is set by the student or restored after a successful revision. Practice score < 50 % moves understood/learning ->
  needs_revision. A due revision date moves understood -> needs_revision with the reason. Signals stored: opens, time (visible-tab
  seconds, capped by wall-clock on the server), explanations viewed, doubts asked, revisions done, practice correct/total.
* **Spaced revision**: intervals default [1, 3, 7, 14, 30] days (configurable, increasing, 1-180); first revision intervals[0] days after
  "understood"; again -> step 0, due tomorrow, needs_revision; hard -> same step, half interval (>= 1); good -> next step; easy -> two
  steps. Example ladder measured: good 3 d, good 7 d, easy 30 d, hard 15 d, again 1 d, good 3 d.
* **Planner score** per top-level topic: confused 3.0 + 2u; needs revision / due 2.5 + 2u; learning 2.0 + 2u; not started 1.0 + 3u +
  syllabus-order bonus (0.6 - 0.05 x rank, >= 0); understood only if exam <= 7 days (0.8 + u); + 1.5 if practice accuracy < 60 % over
  >= 3 questions; - 1.0 if skipped in the last 2 days; u = clamp((45 - days to exam)/45, 0, 1). Tasks added in score order until the
  day's minutes are used (learn = topic estimate or 40, continue 30, revise 20, clarify 25), at most `max_tasks`, at most 2 per subject;
  each task stores its reasons. Re-plan keeps done/skipped/manual/rescheduled tasks.

---

## 3. Datasets and fixtures

* **Notes corpus** (unchanged from v1): 6 subjects x 6 Wikipedia articles (CC BY-SA 4.0, pinned revisions, `scripts/fetch_corpus.py`),
  100,444 words; **72 hand-written questions** (24 fact / 24 definition / 24 reasoning, `scripts/eval_questions.py`) + 12 off-topic
  questions. In v2 each article is uploaded as the notes of its own topic (36 topics, one per unit).
* **Syllabus fixtures** (`scripts/syllabus_fixtures.py`): 8 syllabi written by the team in common Indian B.Tech layouts (UNIT - I with
  "Heading: list", titles on the next line with hours, Module numbering with semicolons, Chapter with bullets, "Unit n - Title:" inline,
  a two-course file, no headings, a DOCX file); expected outlines labelled by hand: 31 units, 149 topic/subtopic items, 58 topic->subtopic pairs.
  **Caveat: written by the same team that wrote the parser; not real university files.**
* **Timetable fixtures** (generated in `run_experiments_v2.py`): 6 timetables with known answers (175 slots): DOCX grid + legend
  (12-hour times), text with pipes, days as columns, ruled PDF table, PNG image (OCR), DOCX with period row + time row + merged lab.
  **Caveat: generated layouts; real college timetables are messier (merged headers, handwriting, photos at an angle) - not measured.**

---

## 4. Version 2 results (`experiments/results_v2.json`)

### 4.1 Syllabus -> structure (8 fixtures)
| Measure | Result |
|---|---|
| Fixtures with the exact number of units | 8 / 8 (31 / 31 units) |
| Unit titles correct | 31 / 31 |
| Topic + subtopic items (micro) | precision 0.993, recall 0.993, F1 0.993 (149 gold, 149 predicted) |
| Topic -> subtopic pairs | precision 1.000, recall 1.000 (58 pairs) |
| v1 heading detector on the same files | 8 / 31 unit headings ("Unit n -" and "Chapter n -" only) |
| Parse time | median 0.34 ms per syllabus |
The only error: in the file with no unit headings, the course-title line "Python Programming" was merged into the first topic
("Python Programming Data types"). The multi-course file correctly used the Machine Learning block and warned about two courses.

### 4.2 Timetable extraction (6 generated timetables)
| Case | Method | Slots | Precision / Recall | Parse time |
|---|---|---|---|---|
| DOCX grid + legend, 12-hour times | table | 30 | 1.00 / 1.00 | 27 ms |
| Text with pipes | text | 30 | 1.00 / 1.00 | 0.3 ms |
| Days as columns | text | 30 | 1.00 / 1.00 | 0.2 ms |
| Ruled PDF table | table (PyMuPDF) | 30 | 1.00 / 1.00 | 1,161 ms |
| PNG image | OCR (RapidOCR) | 30 | 1.00 / 1.00 | 2,687 ms |
| DOCX period row + time row + merged lab | table | 25 | 1.00 / 1.00 | 23 ms |
| **Total** | | **175** | **175 / 175 correct** | |
Legend resolution: all 7 subjects found in each case; semester "2" and academic year "2026-27" detected from the DOCX heading.

### 4.3 Topic-scoped retrieval (72 questions, 753 chunks, 36 topic notes)
Hit@k = the gold evidence is inside one of the top-k chunks.
| Where the question is asked | Hit@1 | Hit@3 | Hit@4 | Hit@10 | MRR@10 |
|---|---|---|---|---|---|
| Whole semester (no context, like v1) | 0.431 | 0.764 | 0.792 | 0.944 | 0.600 |
| **Subject page** (candidates = subject's notes) | **0.486** | **0.819** | **0.847** | 0.944 | **0.645** |
| Topic page (subject + boost for the topic's own notes) | 0.417 | 0.736 | 0.819 | **0.958** | 0.597 |
v1 shipped retriever on the same questions (180-word windows, whole corpus): Hit@1 0.403, Hit@4 0.792, Hit@10 0.931, MRR 0.588.
By type, subject page (Hit@1 / Hit@4): fact 0.708 / 0.917, definition 0.250 / 0.833, reasoning 0.500 / 0.792.
Evidence intact in topic chunks: 72 / 72. Finding: knowing the subject helps (+0.055 Hit@1, +0.055 Hit@4 over no context); the extra
topic boost did not improve Hit@1 on this corpus (it raises Hit@10) because several gold passages for a topic's question were
ranked below other passages of the same topic. Definition questions remain the weakest.

### 4.4 Tutor (offline engine)
| Measure | Result |
|---|---|
| In-scope questions answered (not refused) | 72 / 72 |
| Answer contains the answer key - asked on the topic page | 0.708 |
| Answer contains the answer key - asked on the subject page | 0.736 |
| Off-topic questions refused - subject page | **7 / 12** (v1: 3 / 12) |
| Off-topic questions refused - topic page | 6 / 12 |
Thresholds: 0.10 cosine (0.05 for the current topic's own notes, 0.15 when widened to other subjects), chosen with a sweep on these same questions (`threshold_sweep_subject_page`: top-1 cosine within the subject, before widening): 0.06 -> 4/12 off-topic refused, 100.0 % in-scope answerable; 0.08 -> 8/12 off-topic refused, 98.6 % in-scope answerable; 0.10 -> 10/12 off-topic refused, 98.6 % in-scope answerable; 0.12 -> 12/12 off-topic refused, 91.7 % in-scope answerable; 0.15 -> 12/12 off-topic refused, 73.6 % in-scope answerable. The end-to-end count (7/12) is lower than the sweep's 10/12 at 0.10 because questions with no match in their subject are then searched in other subjects, where some find a coincidental match >= 0.15. Remaining failures are lexical coincidences: "capital of Australia" matched "capital in period t" (ML notes,
0.198), "French Revolution begin" and "football World Cup" matched at 0.10-0.11. A lexical retriever cannot separate these; dense
embeddings or an LLM relevance check are future work. Every answer lists source file and page; "widened" answers are labelled
"from your other notes".

### 4.5 Lessons and learning resources (36 topics x 6 levels = 216 lessons)
| Measure | Result |
|---|---|
| Lessons with at least one section | 216 / 216 |
| Lesson sentences found verbatim in the student's notes of that subject (grounding fidelity) | **3,589 / 3,619 = 99.2 %** |
| ... of which from the topic's own notes | 3,455 (95.5 %); the rest from other notes of the same subject (allowed by design) |
| Mean sections per level | standard 7.28, simple 3.0, beginner 5.0, detailed 7.72, exam 5.44, examples 4.28 |
| Lesson build time (cold / cached, through the API) | median 22.5 / 10.0 ms, p95 28.9 / 12.9 ms |
| Resources per topic (mean) | summary 6 key points, key concepts 8, flashcards 11.97, MCQ 6, short answer 0.81 (7 topics none), revision notes 1 |
| MCQ structural validity | 216 / 216 (4 distinct options, valid answer index) |
The 30 non-verbatim sentences are shortened key points ("…" truncation) and simplified sentences of the "simple" level.
Short-answer generation is weak offline (needs subtopic names in the notes). Pedagogical quality was not rated by students.

### 4.6 Planner and revision (400 random learning states over 36 topics; budgets 0-240 min, max tasks 3/5/8)
| Invariant | Result |
|---|---|
| Planned minutes within the day's budget (+10 min tolerance) | 400 / 400 |
| Number of tasks <= max tasks | 400 / 400 |
| At most 2 tasks per subject | 400 / 400 |
| Days with 0 minutes produce no tasks | 52 / 52 |
| A confused topic is ranked first (no exam set) | 171 / 171 |
| With an exam in 1-10 days, the first task belongs to that subject | 164 / 164 |
| Plan generation time | median 10.9 ms, p95 13.8 ms |
These are rule checks of the planner, not evidence that the plans improve learning (no user study).

### 4.7 Performance (in-process TestClient, populated account: 6 subjects, 36 topics, 753 chunks; 30 calls each, median / p95 ms)
dashboard 5.2 / 6.2; planner 3.6 / 4.7; subject detail 5.8 / 7.6; topic detail 3.7 / 4.5; lesson (cached) 15.2 / 28.4; flashcards (cached) 17.7 / 26.2; tutor ask (topic page) 22.6 / 31.8; revision 3.6 / 6.1; progress 7.9 / 9.8; materials list 3.6 / 4.3.
Upload + background processing of one ~2,700-word text note: median 31.5 ms, p95 45.1 ms (36 files). Text-layer PDF timetable 1,161 ms, OCR of a 1500x520 PNG 2.7 s (RapidOCR, CPU). Timings vary by about 2x between runs on this shared machine; the values above are from the run that produced experiments/results_v2.json.

### 4.8 Testing
* `pytest` (`tests/`, 11 files, 1,240 lines): **109 tests, 109 passed, 0 failed** (`experiments/pytest_report.xml`). Files:
  test_auth_security 30, test_text_extraction 15 (v1 utils), test_academic 11, test_learning 11, test_planning 11, test_parsers 10,
  test_rag_engine 9 (v1), test_materials 7, test_quiz_generator 4 (v1), test_isolation 1 (21 cross-user requests in one test).
* Covered: registration/login/password policy (>= 8 chars, letter + digit), login throttle (8 failures -> 429), hashed passwords,
  11 protected routes -> 401, cookie HttpOnly + SameSite=Lax, tampered cookie rejected, CORS, security headers, upload validation
  (exe, double extension, .doc, fake PDF by signature, binary-as-txt, empty, > 20 MB, missing context), path traversal, same file name
  twice, semester CRUD/current/archive, exams, timetable parse + review + import + manual edits, subject CRUD, syllabus parse/paste/
  append/replace, unit/topic CRUD, reorder, move, subtopics, materials at topic/unit/subject level, DOCX/PDF/scan handling,
  rename/move/replace/reprocess/delete, scoped retrieval and widening, lessons per level, honest empty lessons, caching and cache
  invalidation, MCQ answers hidden, practice -> needs_revision, status changes, revision ladder, custom intervals, sessions capped by
  wall-clock, tutor context threads and offline refusal, activity log, planner budget/priority/exam urgency/skip/reschedule/manual
  tasks, dashboard and progress numbers, migration of a v1 database, **every id-addressed route returns 404 to another user**.
* `scripts/smoke_test.py` (live server, end to end): 31 API calls, all passed. `npm run build` passes. Browser walk-through
  (`scripts/capture_screens.py`): 30 screens, 0 console errors, 0 failed requests, no horizontal overflow at 390 px and 820 px.
* Not tested: LLM mode, real college timetables/syllabi, handwritten notes, concurrent users, multi-process deployment (index cache and
  login throttle are per process), accessibility audit, a user study with students.

### 4.9 Findings the report must state plainly
1. The redesign closes objectives 1, 5 and 6 and improves 3; objective 2 (semantic embeddings) is still not met; objective 4 only partly.
2. Parser accuracy is near perfect on the team's own fixtures; real-world files were not measured, so these numbers are an upper bound.
3. Context (subject) improves retrieval; the topic boost does not improve Hit@1. Definition questions remain hard for TF-IDF.
4. Abstention improved from 3/12 to 7/12 but is still weak; thresholds tuned on the test questions.
5. Offline lessons are faithful (99.2 % verbatim) but are rearranged notes, not explanations; quality depends on the notes. LLM lessons
   were not measured.
6. Planner and revision are rule-based and transparent; no knowledge-tracing model and no evidence of learning gains.
7. Datasets and conditions differ from the base paper (HotpotQA/2Wiki/MuSiQue, gpt-5-mini, EM/F1); numbers are not comparable.

---

## 5. Version 1 baseline results (kept; `experiments/results.json`, Oct 2026)
Retrieval on the 672-chunk corpus (Hit@1 / Hit@4 / Hit@10 / MRR@10): TF-IDF shipped 0.403 / 0.792 / 0.931 / 0.588; BM25 0.500 / 0.833 /
0.944 / 0.659; BM25 + dense BGE-small 0.556 / 0.889 / 0.958 / 0.709 (best; dense not shipped). Chunk size sweep: 300/50 gave Hit@1 0.556.
Extractive compression at k = 4: 87.5 % fewer words, answer-key recall 0.861 (in chunks) -> 0.667 (in answer); 100 % of answer words from
the chunks. Abstention v1: 3/12 off-topic refused. v1 heading formats: "UNIT-I", "Unit I:", "Module 1:", "1. Title" 0/5 each. v1 quiz:
900/900 structurally valid; manual review 17/30 acceptable. v1 tests: 84 passed. (Full detail: the v1 sections of the previous
REPORT_FACTS, reproduced by `scripts/run_experiments.py`.)

## 6. Base paper reference numbers (verified from the PDF)
SAC-RAG: LLM question classifier (Fact / Definition / Reasoning, 92.0 % on 300 labelled questions); type-specific retrieval (Fact: BM25 +
dense + BGE rerank, top 10; Definition: dense, top 8; Reasoning: LLM decomposition + parallel retrieval + rerank); unified LLM compression.
HotpotQA / 2WikiMultiHopQA / MuSiQue, 1,000 questions each, gpt-5-mini. Adaptive retrieval raises HotpotQA EM 0.560 -> 0.611 and
Recall@10 0.787 -> 0.880; compression cuts tokens 38-58 % for 1-2 EM points; F1 74.0 / 66.4 / 40.3; latency ~27.8 s vs 9.6 s per question.
Relation to ALIP v2: ALIP borrows the idea of adapting retrieval to the question's context - but adapts by academic scope (topic /
unit / subject) instead of question type, and compresses extractively instead of with an LLM.

---

## 7. Screenshot inventory (`docs/screenshots/`, 1440x900 unless noted)
Captured by `python scripts/capture_screens.py --db <scratch>` against a scratch backend (`scripts/serve_scratch.py`) and the Vite dev
server. Account "Demo Student": semester "III B.Tech I Semester"; timetable imported from a generated DOCX (30 slots, 7 subjects incl.
2 labs, legend with codes and faculty); 4 subjects with syllabi parsed by the app (Data Structures, Operating Systems, Database
Management Systems, Computer Networks; 9 units, 34 topics incl. subtopics) and the matching corpus article uploaded as each topic's notes
(25 documents, 490 chunks); 4 exams; status changes, 2 practice quizzes, 3 tutor questions and a saved explanation through the API.
**Simulated history (disclosed):** 14 days of past study sessions (13 sessions, 25-70 min) and their activity events were inserted
directly into the scratch database so the progress chart has data; everything else was created through the application.

| File | Screen |
|---|---|
| 01_landing | Landing page: workflow, how it works |
| 02_login, 03_register | Sign in; registration with display name and password rule |
| 04_dashboard_first_run | Dashboard for a new account: set up your semester |
| 05_setup_semester | Setup wizard step 1 (semester details) |
| 06_timetable_review | Timetable review after uploading the DOCX: 7 subjects with codes and faculty, 30 slots, breaks and labs (full page) |
| 07_dashboard | "What should I study today": plan with reasons, upcoming exams, today's classes, revision count, study minutes |
| 08_semester_timetable, 09_semester_exams | My Semester: weekly grid; exams tab |
| 10_subjects | Subject cards: progress by state, units, materials, next exam |
| 11_subject_workspace, 12_subject_materials | DBMS workspace: units and topics with states; materials tab |
| 13_unit_workspace | Unit 1 of DBMS: topics, unit materials, unit tutor |
| 14_topic_learning | Topic page (Database normalization): objectives, signals, lesson sections with origin labels, tutor |
| 15_topic_exam_level | Same topic, exam-oriented level |
| 16_topic_tutor_answer | Tutor answering "difference between 2NF and 3NF" from the notes with source file and page |
| 17_practice_flashcards, 18_practice_quiz | Practice tab: flashcards; MCQ quiz |
| 19_planner | Study planner: week strip, plan, how the plan is built |
| 20_revision, 21_revision_session | Revision: due list with reasons; revision session with again/hard/good/easy |
| 22_progress, 23_progress_subject_detail | My Progress: coverage, 30-day study chart, totals; subject -> unit -> topic table and history (full page) |
| 24_settings | Settings: profile, study minutes per weekday, revision intervals, AI status |
| 25_tutor | Ask Tutor page with subject context |
| 26_syllabus_review | Syllabus import review editor (Computer Networks fixture, 5 units with hours) |
| 27_dashboard_dark | Dashboard, dark theme |
| 28_mobile_dashboard (390x844), 29_mobile_topic (390x844), 30_tablet_subject (820x1180) | Responsive layouts |

## 8. Diagrams (`docs/diagrams/`) and figures (`docs/figures/`) - regenerated for v2
Diagrams: 01_system_architecture, 02_high_level_workflow, 03_dfd_level0, 04_dfd_level1, 05_dfd_level2_ingestion,
06_dfd_level2_learning, 07_uml_class_diagram, 08_sequence_material_upload, 09_sequence_topic_learning, 10_use_case_diagram,
11_er_diagram, 12_flowchart_tutor_answer, 13_flowchart_daily_plan, 14_flowchart_spaced_revision, 15_state_topic_progress.
Figures: fig_v2_syllabus, fig_v2_timetable, fig_v2_scoped_retrieval, fig_v2_by_type, fig_v2_abstention, fig_v2_grounding,
fig_v2_lesson_sections, fig_v2_planner_checks, fig_v2_latency, fig_v1_v2_objectives (plus the v1 figures kept: fig_retrieval_methods,
fig_hit_at_k, fig_compression, fig_chunk_size, fig_heading_formats, fig_scaling).

## 9. Reproduce
```
python scripts/fetch_corpus.py ; python scripts/eval_questions.py
venv\Scripts\python scripts\run_experiments.py         # v1 baseline -> experiments/results.json
venv\Scripts\python scripts\run_experiments_v2.py      # v2 -> experiments/results_v2.json (~35 s)
venv\Scripts\python -m pytest -q --junitxml=experiments/pytest_report.xml
venv\Scripts\python scripts\serve_scratch.py --data <dir> --port 8301 ; (cd frontend; npm run dev)
python scripts/capture_screens.py --db <dir>\scratch.db
python scripts/make_figures.py ; python scripts/make_diagrams.py
```
