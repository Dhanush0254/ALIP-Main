"""Appendices A (important code), B (installation and user guide) and C (additional screens) - ALIP v2."""

import os
import re

from . import facts as F
from .blocks import B, CODE, FIG, H1, H2, N, P, TAB

# project root (8.ProjectCode); facts.CODE is the code-statistics dict in version 2, so derive the path from facts.DOCS
ROOT = os.path.dirname(F.DOCS)


def src(rel, start=None, end=None):
    """Lines start..end (1-based, inclusive) of a project file, read from disk so the listing is always the real code."""
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").rstrip("\n").split("\n")
    a = (start or 1) - 1
    b = end or len(lines)
    return "\n".join(lines[a:b])


def func(rel, name, max_lines=60):
    """Source of a top-level function `name` (decorators included), read from disk; returns (code, first, last line)."""
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    start = next(i for i, l in enumerate(lines) if re.match(rf"(async )?def {re.escape(name)}\(", l))
    while start > 0 and lines[start - 1].startswith("@"):
        start -= 1
    end = start + 1
    while end < len(lines) and (lines[end].strip() == "" or lines[end].startswith((" ", "\t", ")"))):
        end += 1
    while lines[end - 1].strip() == "":
        end -= 1
    end = min(end, start + max_lines)
    return "\n".join(lines[start:end]), start + 1, end


def code_blocks():
    out = [H1("APPENDIX A: IMPORTANT CODE"),
           P("The listings are read from the repository (`8.ProjectCode`) when this document is built, so they are always the code that produced the results of this report. Five functions that carry "
             "the main ideas are shown, each limited to about 30 lines; line numbers refer to the files at build time.")]
    items = [
        ("backend/deps.py", "owned", "Every row is fetched through this helper: a row of another user is reported as not found, which is how data isolation is enforced on all id-addressed routes."),
        ("backend/services/extraction.py", "chunk_pages", "Sentence- and line-aware chunking with whole-sentence overlap that never crosses a page."),
        ("backend/services/retrieval.py", "retrieve", "Retrieval in the current subject with the topic and unit boosts, widened to the semester only when the subject has nothing relevant."),
        ("backend/services/learning.py", "tutor_answer", "The tutor's retrieval with the relevance thresholds, the stricter threshold for other subjects, and the LLM / offline paths."),
        ("backend/services/planner.py", "generate_plan", "Filling a day with the highest-scoring topics within the time budget, the task limit and two tasks per subject."),
    ]
    for i, (rel, name, why) in enumerate(items, 1):
        code, a, b = func(rel, name, 22)
        full, _, b_full = func(rel, name, 400)
        note = "" if b == b_full else f" The first {b - a + 1} of {b_full - a + 1} lines are shown."
        out += [H2(f"A.{i} `{name}` ({rel}, lines {a}-{b_full})"), P(why + note), CODE(code, 7.2)]
    return out


def guide_blocks():
    return [
        H1("APPENDIX B: INSTALLATION AND USER GUIDE"),
        H2("B.1 Requirements"),
        B(f"A Windows, Linux or macOS computer (built and measured on an {F.ENV['cpu']} with {F.ENV['ram']} RAM and no GPU; these are not stated minimums).",
          f"Python 3.11 or newer (built with {F.ENV['python']}) and Node.js 20 or newer (built with {F.ENV['node']}); a current browser.",
          "Optional: an Anthropic API key for AI-written lessons and tutor answers. Without it every feature works offline."),
        H2("B.2 Installation"),
        N("Open a terminal in `8.ProjectCode`.",
          "Copy `.env.example` to `.env` and set `SECRET_KEY` to a long random value (`python -c \"import secrets; print(secrets.token_urlsafe(48))\"`). Optionally set `ANTHROPIC_API_KEY`.",
          "On Windows run `run.bat`. It creates `venv`, installs `backend/requirements.txt` when a package is missing, installs the front-end packages on first run and opens the backend (port 8301) and the frontend (port 5301) in two windows.",
          "Without `run.bat`: `python -m venv venv`, `venv\\Scripts\\python -m pip install -r backend\\requirements.txt`, `venv\\Scripts\\python -m uvicorn backend.main:app --port 8301`, then in `frontend/`: `npm install` and `npm run dev`.",
          "Open http://localhost:5301. The database `instance/app.db` is created (or upgraded from version 1) automatically.",
          "Production: `cd frontend && npm run build`, then start only the backend; it serves the built front end on port 8301. Put it behind HTTPS and set `COOKIE_SECURE=1`."),
        TAB("Configuration in `.env`", ["Key", "Meaning", "Default"], [
            ["BACKEND_PORT / FRONTEND_PORT", "Ports of the API and the development front end", "8301 / 5301"],
            ["SECRET_KEY", "Signs the session cookie; must be changed for any real deployment", "change-me (a warning is logged)"],
            ["COOKIE_SECURE", "1 marks the cookie Secure (HTTPS only)", "0"],
            ["MAX_UPLOAD_MB", "Size limit per uploaded file", "20"],
            ["ANTHROPIC_API_KEY / ANTHROPIC_MODEL", "Enable the language model / choose the model", "unset / claude-opus-5-5"],
            ["ALIP_DATABASE / ALIP_UPLOAD_FOLDER", "Database file and upload folder", "instance/app.db / uploads"],
            ["LOG_LEVEL", "Logging level", "INFO"],
        ], widths=[2.2, 3.0, 1.5], align=["l", "l", "l"], size=8.5),
        H2("B.3 First use: setting up the semester"),
        N("**Register** with a username, display name and password (at least eight characters with a letter and a number). A new account lands on the setup wizard.",
          "**Semester.** Enter the semester name, number, academic year and dates.",
          "**Timetable.** Upload the college timetable (PDF, photo, Word or text). Check the extracted subjects (codes, faculty, theory or lab) and the class slots (day, start, end, subject, type, room); correct or delete rows, add missing ones, then save. \"Enter it manually\" skips the upload.",
          "**Subjects.** Confirm the list, add missing subjects and their exam dates.",
          "**Syllabus.** For each subject open \"Add syllabus\", upload the syllabus or paste its text, review the units and topics in the editor (rename, add, delete, reorder, move topics, edit subtopics) and save."),
        H2("B.4 Daily use"),
        B("**Dashboard.** Shows today's plan with the reason for each task, priority recommendations, upcoming exams, today's classes and how many topics need revision. Start opens the topic page; Done, Skip and the menu (reschedule, change minutes) update the plan.",
          "**Notes.** Upload notes on the subject, unit or topic page where they belong (several files at once, photos of handwritten pages are read by OCR). The list shows the processing status; use Rename, Replace file, Reprocess or Delete from the row menu.",
          "**Learning a topic.** Choose a level (Standard, Simple, Beginner, Detailed, Exam-oriented, Examples). Each section says whether it comes from your notes. Use Simpler or Example to ask the tutor about a section, Save to keep it, and the bar at the bottom to mark the topic understood or confusing.",
          "**Tutor.** Ask in the panel on the topic, unit or subject page; the tutor already knows the context. Answers list the source file and page. If the notes do not cover the question, the offline tutor says so.",
          "**Practice.** Flashcards, a multiple-choice quiz (graded on the server; a score below 50 % marks the topic for revision), short-answer questions, key concepts, summary and revision notes.",
          "**Revision.** The Revision page lists topics that are due and why. Revise, then rate your recall: Again, Hard, Good or Easy; the next date is shown before you choose.",
          "**Planner and settings.** The planner shows any day and the week, lets you re-plan a day and add topics by hand. Set your study minutes per weekday, the maximum tasks per day and the revision intervals in Settings."),
        H2("B.5 Troubleshooting"),
        TAB("Common problems", ["Symptom", "Cause and remedy"], [
            ["\"Can't reach the server\"", "The backend is not running on port 8301; start it (run.bat or uvicorn)."],
            ["A file shows \"Couldn't read text\"", "A scan or photo that OCR could not read; upload a clearer, well-lit scan or a typed copy, then Reprocess."],
            ["Lesson: no material linked", "Upload notes to the topic (or its unit or subject); the lesson is rebuilt automatically."],
            ["The plan is empty", "No study time is set for that weekday, no syllabus has been imported, or nothing needs attention."],
            ["Old uploads are missing from topics", "Files from version 1 appear under \"Unsorted materials\" on My Subjects; move each one to its subject, unit or topic."],
        ], widths=[2.1, 4.6], align=["l", "l"], size=8.5),
    ]


def screens_blocks():
    s = F.shot

    def one(name, cap, base=5.4, h=3.4):
        return FIG(s(name), cap, F.shot_w(s(name), base, h))

    def pr(a, ca, b, cb, w=3.1):
        return ("pair", [(s(a), ca), (s(b), cb)], w)

    return [
        H1("APPENDIX C: ADDITIONAL SCREENS"),
        P("These captures complement Chapter 8; the landing, sign-in, registration and Ask Tutor pages are listed in docs/screenshots. Desktop screens are 1440 x 900 pixels; the responsive screens are 390 x 844 (phone) and 820 x 1180 (tablet). All were taken from the running "
          "application against a scratch database. The account was filled through the application itself, except fourteen days of past study sessions, which were inserted into the scratch "
          "database so that the activity chart has data (Section 8.2)."),
        pr("04_dashboard_first_run.png", "A new account's dashboard sends the student to setup.", "05_setup_semester.png", "Setup wizard, step 1: semester details.", 3.0),
        pr("08_semester_timetable.png", "My Semester: the saved weekly timetable, coloured by subject.", "09_semester_exams.png", "My Semester: examinations, each linked to a subject or the whole semester.", 3.0),
        pr("13_unit_workspace.png", "Unit workspace with unit materials and a unit tutor.", "24_settings.png", "Settings: study minutes per weekday, task limit, revision intervals, AI status.", 3.0),
        pr("27_dashboard_dark.png", "Dashboard in the dark theme.", "30_tablet_subject.png", "Subject workspace at 820 px (tablet).", 3.0),
        pr("28_mobile_dashboard.png", "Dashboard on a 390 px phone with the bottom navigation.", "29_mobile_topic.png", "Topic page on a phone; the tutor opens in a drawer.", 2.3),
    ]
