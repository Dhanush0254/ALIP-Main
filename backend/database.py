"""
Academic data model and versioned migrations (SQLite).

The legacy tables (users, documents, chunks, queries, quiz_results) created by db.py are kept so the original
Flask app keeps working. Migration 1 extends them and adds the semester-aware academic model:

    users ─┬─ semesters ─┬─ subjects ─┬─ units ── topics (topics.parent_id → subtopics)
           │             │            └─ documents (materials / syllabus) ── chunks
           │             ├─ exams
           │             └─ timetable_entries
           ├─ topic_progress, revision_schedule, learning_sessions, activity_events
           ├─ study_preferences, study_plans ── study_tasks
           └─ generated_resources, saved_notes, tutor_messages, assessment_attempts

Every row carries user_id so each query can be filtered by owner (data isolation is enforced in the API layer
with `owned()` and WHERE user_id = ? on every read and write).
"""
import os
import sqlite3
from datetime import datetime, timezone

from config import Config
from db import SCHEMA as LEGACY_SCHEMA


def connect():
    os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
    conn = sqlite3.connect(Config.DATABASE, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn


def now_iso():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


MIGRATION_1 = """
-- ---------------------------------------------------------------- semesters
CREATE TABLE IF NOT EXISTS semesters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    number INTEGER,
    academic_year TEXT DEFAULT '',
    start_date TEXT,
    end_date TEXT,
    is_current INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);
CREATE INDEX IF NOT EXISTS ix_semesters_user ON semesters(user_id);

-- ----------------------------------------------------------------- subjects
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE CASCADE,
    name TEXT NOT NULL COLLATE NOCASE,
    code TEXT DEFAULT '',
    credits REAL,
    faculty TEXT DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'theory' CHECK (kind IN ('theory','lab','other')),
    objectives TEXT DEFAULT '',
    color TEXT DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (semester_id, name)
);
CREATE INDEX IF NOT EXISTS ix_subjects_user ON subjects(user_id);
CREATE INDEX IF NOT EXISTS ix_subjects_semester ON subjects(semester_id);

-- -------------------------------------------------------------------- exams
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE CASCADE,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'end' CHECK (kind IN ('mid','end','internal','lab','assignment','other')),
    exam_date TEXT NOT NULL,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_exams_user_date ON exams(user_id, exam_date);
CREATE INDEX IF NOT EXISTS ix_exams_subject ON exams(subject_id);

-- -------------------------------------------------------- timetable entries
CREATE TABLE IF NOT EXISTS timetable_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    semester_id INTEGER NOT NULL REFERENCES semesters(id) ON DELETE CASCADE,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    day INTEGER NOT NULL CHECK (day BETWEEN 0 AND 6),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'class' CHECK (kind IN ('class','lab','break','other')),
    room TEXT DEFAULT '',
    period INTEGER,
    created_at TEXT NOT NULL,
    CHECK (end_time > start_time)
);
CREATE INDEX IF NOT EXISTS ix_tt_semester_day ON timetable_entries(semester_id, day, start_time);
CREATE INDEX IF NOT EXISTS ix_tt_user ON timetable_entries(user_id);

-- -------------------------------------------------------------- units/topics
CREATE TABLE IF NOT EXISTS units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    hours REAL,
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_units_subject ON units(subject_id, position);
CREATE INDEX IF NOT EXISTS ix_units_user ON units(user_id);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    unit_id INTEGER NOT NULL REFERENCES units(id) ON DELETE CASCADE,
    parent_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0,
    est_minutes INTEGER,
    is_important INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_topics_unit ON topics(unit_id, parent_id, position);
CREATE INDEX IF NOT EXISTS ix_topics_subject ON topics(subject_id);
CREATE INDEX IF NOT EXISTS ix_topics_user ON topics(user_id);

-- ------------------------------------------------------ processing records
CREATE TABLE IF NOT EXISTS processing_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    message TEXT DEFAULT '',
    ocr_used INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_jobs_document ON processing_jobs(document_id);

-- ------------------------------------------------------------ progress
CREATE TABLE IF NOT EXISTS topic_progress (
    topic_id INTEGER PRIMARY KEY REFERENCES topics(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'not_started'
        CHECK (status IN ('not_started','learning','understood','confused','needs_revision')),
    status_source TEXT NOT NULL DEFAULT 'auto' CHECK (status_source IN ('auto','manual','assessment','revision')),
    status_reason TEXT DEFAULT '',
    first_opened_at TEXT,
    last_opened_at TEXT,
    last_studied_at TEXT,
    understood_at TEXT,
    open_count INTEGER NOT NULL DEFAULT 0,
    time_spent_sec INTEGER NOT NULL DEFAULT 0,
    explanations_viewed INTEGER NOT NULL DEFAULT 0,
    doubts_asked INTEGER NOT NULL DEFAULT 0,
    revisions_done INTEGER NOT NULL DEFAULT 0,
    assessment_correct INTEGER NOT NULL DEFAULT 0,
    assessment_total INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_progress_user ON topic_progress(user_id, status);

CREATE TABLE IF NOT EXISTS revision_schedule (
    topic_id INTEGER PRIMARY KEY REFERENCES topics(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    step INTEGER NOT NULL DEFAULT 0,
    interval_days INTEGER NOT NULL DEFAULT 1,
    due_date TEXT NOT NULL,
    last_reviewed_at TEXT,
    review_count INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    last_rating TEXT,
    reason TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_revision_user_due ON revision_schedule(user_id, due_date);

CREATE TABLE IF NOT EXISTS learning_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES topics(id) ON DELETE SET NULL,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    task_id INTEGER REFERENCES study_tasks(id) ON DELETE SET NULL,
    kind TEXT NOT NULL DEFAULT 'learn' CHECK (kind IN ('learn','revise','practice','free')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_sec INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_sessions_user_start ON learning_sessions(user_id, started_at);

CREATE TABLE IF NOT EXISTS activity_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    detail TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_events_user_time ON activity_events(user_id, created_at);
CREATE INDEX IF NOT EXISTS ix_events_topic ON activity_events(topic_id);

-- ------------------------------------------------------------- planning
CREATE TABLE IF NOT EXISTS study_preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    weekday_minutes TEXT NOT NULL DEFAULT '[120,120,120,120,120,180,60]',
    preferred_time TEXT NOT NULL DEFAULT 'evening' CHECK (preferred_time IN ('morning','afternoon','evening','night')),
    session_minutes INTEGER NOT NULL DEFAULT 45,
    max_tasks INTEGER NOT NULL DEFAULT 5,
    revision_intervals TEXT NOT NULL DEFAULT '[1,3,7,14,30]',
    goal TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_date TEXT NOT NULL,
    minutes_budget INTEGER NOT NULL DEFAULT 0,
    generated_at TEXT NOT NULL,
    UNIQUE (user_id, plan_date)
);

CREATE TABLE IF NOT EXISTS study_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_id INTEGER REFERENCES study_plans(id) ON DELETE SET NULL,
    topic_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('learn','continue','revise','clarify','practice')),
    title TEXT NOT NULL,
    reason TEXT DEFAULT '',
    est_minutes INTEGER NOT NULL DEFAULT 30,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','in_progress','done','skipped')),
    position INTEGER NOT NULL DEFAULT 0,
    scheduled_date TEXT NOT NULL,
    original_date TEXT,
    manual INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tasks_user_date ON study_tasks(user_id, scheduled_date);
CREATE INDEX IF NOT EXISTS ix_tasks_topic ON study_tasks(topic_id);

-- ------------------------------------------------------- AI + learning data
CREATE TABLE IF NOT EXISTS generated_resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    variant TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    generator TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (topic_id, kind, variant)
);
CREATE INDEX IF NOT EXISTS ix_resources_user ON generated_resources(user_id);

CREATE TABLE IF NOT EXISTS saved_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_saved_topic ON saved_notes(user_id, topic_id);

CREATE TABLE IF NOT EXISTS tutor_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    thread TEXT NOT NULL,
    topic_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    unit_id INTEGER REFERENCES units(id) ON DELETE CASCADE,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user','assistant')),
    intent TEXT DEFAULT 'ask',
    content TEXT NOT NULL,
    sources TEXT DEFAULT '[]',
    grounding TEXT DEFAULT '',
    generator TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tutor_thread ON tutor_messages(user_id, thread, id);

CREATE TABLE IF NOT EXISTS assessment_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
    kind TEXT NOT NULL DEFAULT 'mcq',
    score INTEGER NOT NULL,
    total INTEGER NOT NULL,
    details TEXT DEFAULT '[]',
    created_at TEXT NOT NULL,
    CHECK (score >= 0 AND score <= total)
);
CREATE INDEX IF NOT EXISTS ix_attempts_topic ON assessment_attempts(user_id, topic_id);
"""

# Columns added to legacy tables (ALTER TABLE ADD COLUMN is idempotent-guarded below).
LEGACY_COLUMNS = {
    "users": [
        ("display_name", "TEXT DEFAULT ''"),
    ],
    "documents": [
        ("subject_id", "INTEGER REFERENCES subjects(id) ON DELETE CASCADE"),
        ("unit_id", "INTEGER REFERENCES units(id) ON DELETE SET NULL"),
        ("topic_id", "INTEGER REFERENCES topics(id) ON DELETE SET NULL"),
        ("kind", "TEXT DEFAULT 'material'"),
        ("status", "TEXT DEFAULT 'ready'"),
        ("status_detail", "TEXT DEFAULT ''"),
        ("display_name", "TEXT DEFAULT ''"),
        ("mime", "TEXT DEFAULT ''"),
        ("size_bytes", "INTEGER DEFAULT 0"),
        ("page_count", "INTEGER DEFAULT 0"),
        ("char_count", "INTEGER DEFAULT 0"),
        ("ocr_used", "INTEGER DEFAULT 0"),
        ("updated_at", "TEXT"),
    ],
    "chunks": [
        ("page", "INTEGER"),
    ],
    "quiz_results": [
        ("topic_id", "INTEGER REFERENCES topics(id) ON DELETE SET NULL"),
    ],
}

POST_COLUMN_INDEXES = """
CREATE INDEX IF NOT EXISTS ix_documents_user ON documents(user_id, kind);
CREATE INDEX IF NOT EXISTS ix_documents_subject ON documents(subject_id);
CREATE INDEX IF NOT EXISTS ix_documents_unit ON documents(unit_id);
CREATE INDEX IF NOT EXISTS ix_documents_topic ON documents(topic_id);
CREATE INDEX IF NOT EXISTS ix_chunks_document ON chunks(document_id, chunk_index);
"""


def _columns(conn, table):
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}


def _migration_1(conn):
    conn.executescript(MIGRATION_1)
    for table, cols in LEGACY_COLUMNS.items():
        existing = _columns(conn, table)
        for name, ddl in cols:
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
    conn.executescript(POST_COLUMN_INDEXES)
    # legacy uploads become unassigned, already-processed materials
    conn.execute("UPDATE documents SET display_name = filename WHERE display_name IS NULL OR display_name = ''")
    conn.execute("UPDATE documents SET updated_at = uploaded_at WHERE updated_at IS NULL")
    conn.execute(
        "UPDATE documents SET char_count = (SELECT COALESCE(SUM(LENGTH(text)),0) FROM chunks WHERE document_id = documents.id) "
        "WHERE char_count IS NULL OR char_count = 0"
    )


MIGRATIONS = [_migration_1]


def migrate():
    """Bring the database to the latest schema version (tracked in PRAGMA user_version)."""
    conn = connect()
    try:
        conn.executescript(LEGACY_SCHEMA)
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        for index, step in enumerate(MIGRATIONS, start=1):
            if version < index:
                step(conn)
                conn.execute(f"PRAGMA user_version = {index}")
                conn.commit()
        # documents left mid-processing by a crash/restart cannot finish: surface them as failed so the
        # student sees a Reprocess button instead of an endless spinner.
        conn.execute(
            "UPDATE documents SET status='failed', status_detail='Processing was interrupted. Use Reprocess to try again.' "
            "WHERE status IN ('queued','processing')"
        )
        conn.commit()
    finally:
        conn.close()
