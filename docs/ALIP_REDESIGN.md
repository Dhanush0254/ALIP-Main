# ALIP redesign: review, gap analysis and revised architecture

This document records the review of the earlier implementation against the ALIP product requirements
(`CSE-Changes.md`), what was kept, what was replaced, and how the redesigned system is put together.

## 1. What existed before

| Layer | Implementation | Shape of the product |
|---|---|---|
| Backend | `app.py` (Flask, server-rendered) and `backend/main.py` (FastAPI JSON API for React) | Upload a document -> ask questions -> take a cloze quiz -> roadmap of weak quiz topics |
| Data | SQLite: `users`, `documents`, `chunks`, `queries`, `quiz_results` | One undifferentiated pile of documents per user, labelled with a free-text "subject" |
| Retrieval | TF-IDF + cosine over every chunk the user owns (`utils/rag_engine.py`) | No academic scope |
| Generation | Optional Claude call, else extractive sentences | Single prompt, no grounding labels |
| Topics | TF-IDF keywords of each document (`extract_topics`) | Keywords, not syllabus topics |
| Progress | Quiz accuracy per keyword | Progress = quiz score only |
| Frontend | React + Vite, "Aurora Glass" theme (glass, gradients, aurora animation) | Upload, Documents, Ask, Quiz, Roadmap, Dashboard |

## 2. Requirements mapped to the old implementation

| Requirement (section) | Before | Now |
|---|---|---|
| Timetable upload & review (2) | Missing | `POST /api/timetable/parse` (DOCX/PDF tables, OCR grid for images, text lines, Claude when configured) -> editable review -> `timetable/import`; manual CRUD |
| Semester management (3) | Missing | `semesters` (multiple, current, archive), `exams` |
| Subject management (4) | Free-text label | `subjects` table with code, credits, faculty, kind, colour, order, exams |
| Syllabus -> units -> topics (5) | Keywords only | `syllabus_parser` (unit/module headings, heading:comma topic lists, subtopics, hours, multi-course files, stop sections) -> editable draft -> `structure/apply`; full unit/topic CRUD + reorder + move |
| Materials by subject/unit/topic (6) | Flat uploads | `documents.subject_id/unit_id/topic_id`, multi-file upload, rename, move, replace, reprocess, processing status + job log, OCR |
| Topic learning page (7) | Missing | `GET /topics/{id}` + lessons at 6 levels, objectives, estimate, sections with origin labels, save explanations, mark understood/confusing |
| Context-aware tutor (8) | Global Q&A | Tutor threads per topic/unit/subject/semester; scoped retrieval; "Beyond your notes" labelling |
| Topic progress (9) | Quiz accuracy | `topic_progress` states + signals (opens, time, explanations, doubts, revisions, assessments); opening never marks understood |
| Dashboard "what to study today" (10) | Counters + chart | Today's plan with reasons, priority recommendations, exams, classes today, overview |
| Daily planner (11) | Missing | `study_preferences`, `study_plans`, `study_tasks`; generate, complete, skip, reschedule, add, re-plan |
| Revision (12) | Missing | Spaced ladder (configurable intervals), self-review again/hard/good/easy, due list with reasons |
| AI resources (13) | Cloze quiz | Summary, key concepts, flashcards, MCQ (answers kept server-side), short answer, revision notes; cached by source hash |
| Navigation (14) | 6 flat pages | Dashboard, My Semester, My Subjects -> Subject -> Unit -> Topic, Planner, Revision, Progress, Tutor, Settings |
| UI redesign (15) | Glass/gradient theme | Solid "study desk" design system, real loading/empty/error states, confirmations, toasts |
| Data model (16) | 5 tables | 20 tables with FKs, CHECK constraints, indexes, per-user ownership, versioned migrations |
| Retrieval architecture (17) | Unscoped | Upload -> validate -> extract -> OCR -> clean -> sentence-aware chunk (with page) -> context association -> TF-IDF index (cached) -> scoped retrieval with boosts and honest widening |
| Security (18) | Basic | Password policy, login throttle, signature-checked uploads, size limits, random stored names, owner-checked downloads, 404 for foreign ids, security headers, env config |

## 3. Reused, improved, replaced

* **Kept as is:** Flask app and its templates (still runnable), `utils/*` (used by the Flask app and covered by tests),
  SQLite, werkzeug password hashing, the session-cookie auth model, React Query + Radix UI kit, Vite build.
* **Improved:** auth (validation, throttling, profile, password change), text extraction (PyMuPDF, DOCX tables,
  OCR, cleaning, sentence-aware chunking with pages), TF-IDF retrieval (scope boosts, widening, index cache),
  quiz generation (topic-scoped, answer key never leaves the server), UI components (restyled tokens).
* **Replaced:** the document-centric FastAPI endpoints (`/api/documents`, `/api/ask`, `/api/quiz`, `/api/roadmap`) and
  their pages, by the academic workflow below. Legacy uploads are migrated as unassigned materials.

## 4. Revised architecture

```
frontend (React, Vite)                       backend (FastAPI)                         storage
---------------------------------------      ----------------------------------------  -----------------------
Setup wizard, Semester, Subjects,       ->   routers/auth.py      users, preferences    SQLite (instance/app.db)
Subject / Unit workspaces, Topic             routers/academic.py  semesters, exams,     PRAGMA user_version
learning, Planner, Revision, Progress,       timetable, subjects, syllabus, units,     migrations in
Tutor, Settings                              topics                                    backend/database.py
                                             routers/materials.py uploads + pipeline   uploads/<user_id>/
                                             routers/learning.py  topic page, lessons,
                                             resources, practice, saved, sessions, tutor
                                             routers/study.py     dashboard, planner,
                                             revision, progress
                                                  |
                                             services/: extraction (OCR), processing,
                                             timetable_parser, syllabus_parser, retrieval,
                                             learning (lessons/resources/tutor), planner,
                                             summary, llm (optional Claude)
```

### Data model (main relations)

```
users 1─* semesters 1─* subjects 1─* units 1─* topics (parent_id -> subtopics)
             │            │                     └─ topic_progress 1─1, revision_schedule 1─1,
             │            │                        generated_resources, saved_notes, tutor_messages,
             │            │                        assessment_attempts, study_tasks, activity_events
             │            └─* documents (kind material|syllabus; subject/unit/topic) 1─* chunks
             ├─* exams (semester-wide or per subject)
             └─* timetable_entries (optional subject link)
users 1─1 study_preferences, 1─* study_plans 1─* study_tasks, 1─* learning_sessions
documents 1─* processing_jobs
```

### Honest AI

Every lesson, resource and tutor answer carries `generator` (`llm` | `extractive`) and `grounding`
(`notes` | `partial` | `supplementary` | `none`). Offline mode only rearranges sentences from the student's notes and
says so when the notes don't cover something. With an API key, the model must cite note excerpts and put anything
else under "Beyond your notes".

### Avoiding unnecessary AI calls

Lessons and resources are stored in `generated_resources`, keyed by topic + kind + level, with a hash of the source
chunks. Repeated requests return the stored copy; uploading, replacing or deleting a related material changes the
hash and the next request regenerates it. "Regenerate" forces a refresh.

### Progress rules (no false mastery)

* Opening a topic or studying for a long time moves it only from *not started* to *learning*.
* *Understood* is set by the student (or restored after a successful revision).
* A practice score below 50% moves an understood/learning topic to *needs revision* (with the reason).
* A topic whose revision date arrives becomes *needs revision* with "Scheduled revision was due on …".
* Session time is counted only while the tab is visible and capped by wall-clock time on the server.

## 5. Testing

`pytest` covers authentication and security, timetable parsing (DOCX merged labs + legend, days-as-columns, OCR
image, text), syllabus parsing (headings on next line, hours, multi-course files, no headings), structure editing
and reordering, uploads and the processing pipeline (TXT/MD/DOCX/PDF/scan), topic-scoped retrieval and widening,
lessons/caching/resources/practice, tutor context and threads, progress signals, sessions, planning, spaced
revision, dashboard/progress analytics, migrations of a legacy database and cross-user isolation on every
id-addressed route.
