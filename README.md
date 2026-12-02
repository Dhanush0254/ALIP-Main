# ALIP - Adaptive Learning Intelligence Platform

A semester-aware learning platform for B.Tech students. ALIP organises a student's semester and helps them learn it
topic by topic:

**Timetable → Semester → Subjects → Syllabus → Units → Topics → Notes → Learning → AI tutor → Progress → Revision →
Personalised daily plan**

## What it does

- **Academic setup** - upload the college timetable (PDF, image, DOCX or text). ALIP extracts days, timings,
  periods, labs, breaks, subjects, codes and faculty into a review screen where the student corrects and confirms
  it. Everything can also be entered by hand.
- **Semesters, subjects and exams** - several semesters (current / archived), subjects with code, credits,
  faculty and exam dates.
- **Syllabus → structure** - upload or paste a syllabus; ALIP builds an editable Subject → Unit → Topic → Subtopic
  outline (handles "UNIT - I", modules, chapters, hours, several courses in one file). Units and topics can be
  added, renamed, deleted, reordered and moved.
- **Study materials in context** - upload notes (PDF, Word, text, photos or scans of handwritten notes) directly
  to a subject, unit or topic. Processing (text extraction, OCR, cleaning, chunking, indexing) runs in the
  background with visible status; files can be renamed, moved, replaced and reprocessed.
- **Topic learning page** - objectives, estimated time, and a structured lesson (introduction, explanation,
  concepts, steps, examples, applications, key points, summary) at six levels (standard, simple, beginner,
  detailed, exam-oriented, example-based), built from the student's own notes. Mark topics understood or
  confusing, save explanations, practise with flashcards, MCQs and short-answer questions.
- **Context-aware AI tutor** - knows the current subject/unit/topic, searches the student's notes for that scope
  first and labels anything that does not come from the notes.
- **Progress, revision and planning** - five topic states, learning signals (time, explanations, doubts,
  revisions, practice), spaced revision with configurable intervals, and a daily plan that explains why each topic
  was chosen (confusion, due revision, weak practice score, unfinished topics, exam proximity, available time).

AI is optional. Without an `ANTHROPIC_API_KEY` every feature runs offline: lessons and tutor answers are assembled
only from sentences in the student's notes (and say so), parsers are rule-based, OCR uses RapidOCR. With a key,
Claude writes lessons and answers grounded in the notes, and helps parse difficult timetables and syllabi.

## Tech stack

- Backend: Python 3.11, FastAPI, SQLite (versioned migrations), scikit-learn TF-IDF retrieval, PyMuPDF,
  python-docx, RapidOCR (ONNX), optional Anthropic SDK
- Frontend: React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, Radix UI, Recharts
- Original Flask version of the project still runs with `python app.py` (port 5000)

## Run

See [`docs/03_HOW_TO_RUN.md`](docs/03_HOW_TO_RUN.md). Short version on Windows: `run.bat`, then open
http://localhost:5301.

Try it with the samples in `sample_data/`: register, create a semester, add a subject, import
`sample_syllabus_dbms.txt` as its syllabus, upload `sample_notes_data_structures.txt` (or your own notes) to a
topic, and open the topic.

## Project structure

```
backend/
  main.py              app, middleware, routers, static frontend in production
  database.py          schema + migrations (PRAGMA user_version)
  deps.py              auth dependency, ownership checks, upload validation
  routers/             auth, academic, materials, learning, study
  services/            extraction (OCR), processing pipeline, timetable_parser, syllabus_parser,
                       retrieval, learning (lessons/resources/tutor), planner, summary, llm
frontend/src/
  pages/               Dashboard, Setup, Semester, TimetableImport, Subjects, SubjectWorkspace,
                       SyllabusImport, UnitWorkspace, TopicLearning, Planner, Revision, Progress, Tutor, Settings
  components/study/    Markdown, Status, TutorPanel, Materials (shared learning components)
  components/ui/       design-system components
tests/                 pytest suite (API, parsers, isolation, security)
docs/ALIP_REDESIGN.md  review of the earlier version, gap analysis and the new architecture
app.py, templates/     original Flask app (kept)
```

## Tests

```bat
venv\Scripts\python -m pytest -q
cd frontend && npm run build
```

### Login details (demo account)

| Field | Value |
|---|---|
| URL | http://localhost:5301 (React) or http://127.0.0.1:5000 (Flask) |
| Username | `demo` |
| Password | `Demo@1234` |

The app has no built-in admin; accounts are created on the Register page. The `demo` account exists in this
project's local database (`instance/app.db`). If you start from a fresh database, register it again with the
same username and password, or register any account of your own.
