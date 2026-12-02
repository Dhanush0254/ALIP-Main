"""Semesters, exams, timetable, subjects, syllabus import and the Unit -> Topic structure."""
import sqlite3
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field, model_validator

from backend.database import now_iso
from backend.deps import DATE_RE, TIME_RE, current_user, get_conn, owned, read_upload, store_file, today_from
from backend.services import extraction, planner, processing, summary, syllabus_parser, timetable_parser
from config import Config

router = APIRouter(prefix="/api", tags=["academic"])

COLORS = ["#2563eb", "#0d9488", "#b45309", "#7c3aed", "#be123c", "#15803d", "#0369a1", "#a16207", "#4f46e5", "#c2410c"]


def _integrity(exc: sqlite3.IntegrityError, what="item"):
    msg = str(exc)
    if "UNIQUE" in msg:
        raise HTTPException(status_code=409, detail=f"A {what} with that name already exists.")
    if "CHECK" in msg:
        raise HTTPException(status_code=422, detail=f"Some {what} details are invalid (check the dates/times).")
    raise HTTPException(status_code=422, detail=f"Could not save the {what}.")


# ================================================================ setup ===

@router.get("/setup/status")
def setup_status(user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    sem = planner.current_semester(conn, uid)
    if not sem:
        return {"has_semester": False, "semester_id": None, "timetable_entries": 0, "subjects": 0,
                "subjects_with_structure": 0, "materials": 0, "complete": False}
    q = lambda sql: conn.execute(sql, (uid, sem["id"])).fetchone()[0]  # noqa: E731
    tt = q("SELECT COUNT(*) FROM timetable_entries WHERE user_id=? AND semester_id=?")
    subjects = q("SELECT COUNT(*) FROM subjects WHERE user_id=? AND semester_id=?")
    structured = q("SELECT COUNT(DISTINCT u.subject_id) FROM units u JOIN subjects s ON s.id=u.subject_id "
                   "WHERE u.user_id=? AND s.semester_id=?")
    mats = q("SELECT COUNT(*) FROM documents d JOIN subjects s ON s.id=d.subject_id WHERE d.user_id=? AND s.semester_id=? "
             "AND d.kind='material'")
    return {"has_semester": True, "semester_id": sem["id"], "timetable_entries": tt, "subjects": subjects,
            "subjects_with_structure": structured, "materials": mats, "complete": subjects > 0 and structured > 0}


# ============================================================ semesters ===

class SemesterBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    number: int | None = Field(None, ge=1, le=12)
    academic_year: str = Field("", max_length=20)
    start_date: str | None = Field(None, pattern=DATE_RE)
    end_date: str | None = Field(None, pattern=DATE_RE)
    make_current: bool = True

    @model_validator(mode="after")
    def _dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("The semester end date must be after its start date.")
        return self


class SemesterPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=80)
    number: int | None = Field(None, ge=1, le=12)
    academic_year: str | None = Field(None, max_length=20)
    start_date: str | None = Field(None, pattern=DATE_RE)
    end_date: str | None = Field(None, pattern=DATE_RE)


def _semester_dict(conn, row, today=None):
    d = dict(row)
    d["subject_count"] = conn.execute("SELECT COUNT(*) FROM subjects WHERE semester_id = ?", (d["id"],)).fetchone()[0]
    rows = summary.topic_rows(conn, d["user_id"], "AND t.subject_id IN (SELECT id FROM subjects WHERE semester_id = ?)", (d["id"],))
    d["progress"] = summary.overall(rows)
    return d


@router.get("/semesters")
def list_semesters(user=Depends(current_user), conn=Depends(get_conn)):
    rows = conn.execute("SELECT * FROM semesters WHERE user_id = ? ORDER BY archived, is_current DESC, COALESCE(number, 0) DESC, id DESC",
                        (user["id"],)).fetchall()
    return [_semester_dict(conn, r) for r in rows]


@router.post("/semesters", status_code=201)
def create_semester(body: SemesterBody, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    if body.make_current:
        conn.execute("UPDATE semesters SET is_current = 0 WHERE user_id = ?", (uid,))
    has_current = conn.execute("SELECT 1 FROM semesters WHERE user_id=? AND is_current=1 AND archived=0", (uid,)).fetchone()
    sid = conn.execute(
        "INSERT INTO semesters (user_id, name, number, academic_year, start_date, end_date, is_current, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (uid, body.name.strip(), body.number, body.academic_year.strip(), body.start_date, body.end_date,
         1 if (body.make_current or not has_current) else 0, now_iso(), now_iso()),
    ).lastrowid
    planner.get_prefs(conn, uid)
    conn.commit()
    return _semester_dict(conn, conn.execute("SELECT * FROM semesters WHERE id = ?", (sid,)).fetchone())


@router.get("/semesters/current")
def current_semester_detail(user=Depends(current_user), conn=Depends(get_conn)):
    sem = planner.current_semester(conn, user["id"])
    if not sem:
        return None
    return semester_detail(sem["id"], user, conn)


@router.get("/semesters/{semester_id}")
def semester_detail(semester_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    sem = owned(conn, "semesters", semester_id, user["id"], "Semester")
    d = _semester_dict(conn, sem)
    d["subjects"] = list_subjects(semester_id, user, conn)
    d["exams"] = _exams(conn, user["id"], semester_id)
    d["timetable"] = _timetable(conn, user["id"], semester_id)
    return d


@router.patch("/semesters/{semester_id}")
def update_semester(semester_id: int, body: SemesterPatch, user=Depends(current_user), conn=Depends(get_conn)):
    sem = owned(conn, "semesters", semester_id, user["id"], "Semester")
    fields = body.model_dump(exclude_unset=True)
    merged = {**sem, **fields}
    if merged.get("start_date") and merged.get("end_date") and merged["end_date"] < merged["start_date"]:
        raise HTTPException(status_code=422, detail="The semester end date must be after its start date.")
    if fields:
        fields["updated_at"] = now_iso()
        conn.execute(f"UPDATE semesters SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), semester_id))
        conn.commit()
    return _semester_dict(conn, conn.execute("SELECT * FROM semesters WHERE id = ?", (semester_id,)).fetchone())


@router.post("/semesters/{semester_id}/activate")
def activate_semester(semester_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    conn.execute("UPDATE semesters SET is_current = 0 WHERE user_id = ?", (user["id"],))
    conn.execute("UPDATE semesters SET is_current = 1, archived = 0, updated_at = ? WHERE id = ?", (now_iso(), semester_id))
    conn.commit()
    return {"message": "This is now your current semester."}


@router.post("/semesters/{semester_id}/archive")
def archive_semester(semester_id: int, archived: bool = True, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    conn.execute("UPDATE semesters SET archived = ?, is_current = CASE WHEN ? THEN 0 ELSE is_current END, updated_at = ? WHERE id = ?",
                 (1 if archived else 0, 1 if archived else 0, now_iso(), semester_id))
    if archived:
        nxt = conn.execute("SELECT id FROM semesters WHERE user_id = ? AND archived = 0 ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()
        if nxt and not conn.execute("SELECT 1 FROM semesters WHERE user_id=? AND is_current=1", (user["id"],)).fetchone():
            conn.execute("UPDATE semesters SET is_current = 1 WHERE id = ?", (nxt["id"],))
    conn.commit()
    return {"message": "Semester archived." if archived else "Semester restored."}


@router.delete("/semesters/{semester_id}")
def delete_semester(semester_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    paths = [r["filepath"] for r in conn.execute(
        "SELECT d.filepath FROM documents d JOIN subjects s ON s.id = d.subject_id WHERE s.semester_id = ? AND d.user_id = ?",
        (semester_id, user["id"]))]
    conn.execute("DELETE FROM semesters WHERE id = ?", (semester_id,))
    conn.commit()
    for p in paths:
        processing.delete_file(p)
    return {"message": "Semester deleted."}


# ================================================================ exams ===

class ExamBody(BaseModel):
    semester_id: int
    subject_id: int | None = None
    title: str = Field(..., min_length=1, max_length=100)
    kind: Literal["mid", "end", "internal", "lab", "assignment", "other"] = "end"
    exam_date: str = Field(..., pattern=DATE_RE)
    notes: str = Field("", max_length=300)


class ExamPatch(BaseModel):
    subject_id: int | None = None
    title: str | None = Field(None, min_length=1, max_length=100)
    kind: Literal["mid", "end", "internal", "lab", "assignment", "other"] | None = None
    exam_date: str | None = Field(None, pattern=DATE_RE)
    notes: str | None = Field(None, max_length=300)


def _exams(conn, uid, semester_id):
    rows = conn.execute(
        "SELECT e.*, s.name AS subject_name FROM exams e LEFT JOIN subjects s ON s.id = e.subject_id "
        "WHERE e.user_id = ? AND e.semester_id = ? ORDER BY e.exam_date", (uid, semester_id)).fetchall()
    return [dict(r) for r in rows]


@router.get("/semesters/{semester_id}/exams")
def list_exams(semester_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    return _exams(conn, user["id"], semester_id)


@router.post("/exams", status_code=201)
def create_exam(body: ExamBody, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", body.semester_id, user["id"], "Semester")
    if body.subject_id:
        subj = owned(conn, "subjects", body.subject_id, user["id"], "Subject")
        if subj["semester_id"] != body.semester_id:
            raise HTTPException(status_code=422, detail="That subject belongs to a different semester.")
    eid = conn.execute(
        "INSERT INTO exams (user_id, semester_id, subject_id, title, kind, exam_date, notes, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (user["id"], body.semester_id, body.subject_id, body.title.strip(), body.kind, body.exam_date, body.notes, now_iso()),
    ).lastrowid
    conn.commit()
    return dict(conn.execute("SELECT * FROM exams WHERE id = ?", (eid,)).fetchone())


@router.patch("/exams/{exam_id}")
def update_exam(exam_id: int, body: ExamPatch, user=Depends(current_user), conn=Depends(get_conn)):
    exam = owned(conn, "exams", exam_id, user["id"], "Exam")
    fields = body.model_dump(exclude_unset=True)
    if fields.get("subject_id"):
        subj = owned(conn, "subjects", fields["subject_id"], user["id"], "Subject")
        if subj["semester_id"] != exam["semester_id"]:
            raise HTTPException(status_code=422, detail="That subject belongs to a different semester.")
    if fields:
        conn.execute(f"UPDATE exams SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), exam_id))
        conn.commit()
    return dict(conn.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone())


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "exams", exam_id, user["id"], "Exam")
    conn.execute("DELETE FROM exams WHERE id = ?", (exam_id,))
    conn.commit()
    return {"message": "Exam removed."}


# ============================================================ timetable ===

class EntryBody(BaseModel):
    semester_id: int
    subject_id: int | None = None
    day: int = Field(..., ge=0, le=6)
    start_time: str = Field(..., pattern=TIME_RE)
    end_time: str = Field(..., pattern=TIME_RE)
    label: str = Field("", max_length=120)
    kind: Literal["class", "lab", "break", "other"] = "class"
    room: str = Field("", max_length=40)
    period: int | None = Field(None, ge=1, le=20)

    @model_validator(mode="after")
    def _order(self):
        if self.end_time <= self.start_time:
            raise ValueError("The class must end after it starts.")
        return self


class EntryPatch(BaseModel):
    subject_id: int | None = None
    day: int | None = Field(None, ge=0, le=6)
    start_time: str | None = Field(None, pattern=TIME_RE)
    end_time: str | None = Field(None, pattern=TIME_RE)
    label: str | None = Field(None, max_length=120)
    kind: Literal["class", "lab", "break", "other"] | None = None
    room: str | None = Field(None, max_length=40)


class ImportSubject(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    code: str = Field("", max_length=20)
    faculty: str = Field("", max_length=80)
    kind: Literal["theory", "lab", "other"] = "theory"


class ImportEntry(BaseModel):
    day: int = Field(..., ge=0, le=6)
    start_time: str = Field(..., pattern=TIME_RE)
    end_time: str = Field(..., pattern=TIME_RE)
    label: str = Field("", max_length=120)
    subject_name: str = Field("", max_length=120)
    kind: Literal["class", "lab", "break", "other"] = "class"
    room: str = Field("", max_length=40)
    period: int | None = None


class ImportBody(BaseModel):
    subjects: list[ImportSubject] = Field(default_factory=list, max_length=40)
    entries: list[ImportEntry] = Field(default_factory=list, max_length=200)
    replace: bool = True


def _timetable(conn, uid, semester_id):
    rows = conn.execute(
        "SELECT e.*, s.name AS subject_name, s.color AS subject_color FROM timetable_entries e "
        "LEFT JOIN subjects s ON s.id = e.subject_id WHERE e.user_id = ? AND e.semester_id = ? ORDER BY e.day, e.start_time",
        (uid, semester_id)).fetchall()
    return [dict(r) for r in rows]


@router.get("/semesters/{semester_id}/timetable")
def get_timetable(semester_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    return _timetable(conn, user["id"], semester_id)


@router.post("/timetable/parse")
async def parse_timetable(file: UploadFile = File(...), user=Depends(current_user)):
    """Extract a draft timetable for the review screen. Nothing is saved."""
    data, ext, _ = await read_upload(file, Config.TIMETABLE_EXTENSIONS)
    try:
        return timetable_parser.parse_timetable(data, ext)
    except extraction.ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


def _get_or_create_subject(conn, uid, semester_id, name, code="", faculty="", kind="theory"):
    row = conn.execute("SELECT * FROM subjects WHERE semester_id = ? AND name = ? COLLATE NOCASE", (semester_id, name)).fetchone()
    if row:
        updates = {}
        if code and not row["code"]:
            updates["code"] = code
        if faculty and not row["faculty"]:
            updates["faculty"] = faculty
        if updates:
            conn.execute(f"UPDATE subjects SET {', '.join(k + ' = ?' for k in updates)} WHERE id = ?", (*updates.values(), row["id"]))
        return row["id"], False
    pos = conn.execute("SELECT COUNT(*) FROM subjects WHERE semester_id = ?", (semester_id,)).fetchone()[0]
    sid = conn.execute(
        "INSERT INTO subjects (user_id, semester_id, name, code, faculty, kind, color, position, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (uid, semester_id, name, code, faculty, kind, COLORS[pos % len(COLORS)], pos, now_iso(), now_iso()),
    ).lastrowid
    return sid, True


@router.post("/semesters/{semester_id}/timetable/import")
def import_timetable(semester_id: int, body: ImportBody, user=Depends(current_user), conn=Depends(get_conn)):
    """Save the reviewed timetable: creates/links subjects and stores structured entries."""
    uid = user["id"]
    owned(conn, "semesters", semester_id, uid, "Semester")
    created = 0
    name_to_id = {}
    for s in body.subjects:
        sid, new = _get_or_create_subject(conn, uid, semester_id, s.name.strip(), s.code.strip(), s.faculty.strip(), s.kind)
        name_to_id[s.name.strip().lower()] = sid
        created += new
    if body.replace:
        conn.execute("DELETE FROM timetable_entries WHERE user_id = ? AND semester_id = ?", (uid, semester_id))
    saved = 0
    for e in body.entries:
        if e.end_time <= e.start_time:
            continue
        sid = None
        if e.kind != "break" and e.subject_name.strip():
            sid = name_to_id.get(e.subject_name.strip().lower())
            if sid is None:
                sid, new = _get_or_create_subject(conn, uid, semester_id, e.subject_name.strip(),
                                                  kind="lab" if e.kind == "lab" else "theory")
                name_to_id[e.subject_name.strip().lower()] = sid
                created += new
        conn.execute(
            "INSERT INTO timetable_entries (user_id, semester_id, subject_id, day, start_time, end_time, label, kind, room, period, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (uid, semester_id, sid, e.day, e.start_time, e.end_time, (e.label or e.subject_name).strip(), e.kind, e.room,
             e.period, now_iso()),
        )
        saved += 1
    conn.commit()
    return {"entries_saved": saved, "subjects_created": created, "timetable": _timetable(conn, uid, semester_id)}


@router.post("/timetable/entries", status_code=201)
def add_entry(body: EntryBody, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", body.semester_id, user["id"], "Semester")
    if body.subject_id:
        owned(conn, "subjects", body.subject_id, user["id"], "Subject")
    eid = conn.execute(
        "INSERT INTO timetable_entries (user_id, semester_id, subject_id, day, start_time, end_time, label, kind, room, period, created_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (user["id"], body.semester_id, body.subject_id, body.day, body.start_time, body.end_time, body.label.strip(),
         body.kind, body.room, body.period, now_iso()),
    ).lastrowid
    conn.commit()
    return dict(conn.execute("SELECT * FROM timetable_entries WHERE id = ?", (eid,)).fetchone())


@router.patch("/timetable/entries/{entry_id}")
def update_entry(entry_id: int, body: EntryPatch, user=Depends(current_user), conn=Depends(get_conn)):
    entry = owned(conn, "timetable_entries", entry_id, user["id"], "Timetable entry")
    fields = body.model_dump(exclude_unset=True)
    if fields.get("subject_id"):
        owned(conn, "subjects", fields["subject_id"], user["id"], "Subject")
    merged = {**entry, **fields}
    if merged["end_time"] <= merged["start_time"]:
        raise HTTPException(status_code=422, detail="The class must end after it starts.")
    if fields:
        conn.execute(f"UPDATE timetable_entries SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?",
                     (*fields.values(), entry_id))
        conn.commit()
    return dict(conn.execute("SELECT * FROM timetable_entries WHERE id = ?", (entry_id,)).fetchone())


@router.delete("/timetable/entries/{entry_id}")
def delete_entry(entry_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "timetable_entries", entry_id, user["id"], "Timetable entry")
    conn.execute("DELETE FROM timetable_entries WHERE id = ?", (entry_id,))
    conn.commit()
    return {"message": "Entry removed."}


# ============================================================= subjects ===

class SubjectBody(BaseModel):
    semester_id: int
    name: str = Field(..., min_length=1, max_length=120)
    code: str = Field("", max_length=20)
    credits: float | None = Field(None, ge=0, le=20)
    faculty: str = Field("", max_length=80)
    kind: Literal["theory", "lab", "other"] = "theory"
    exam_date: str | None = Field(None, pattern=DATE_RE)


class SubjectPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    code: str | None = Field(None, max_length=20)
    credits: float | None = Field(None, ge=0, le=20)
    faculty: str | None = Field(None, max_length=80)
    kind: Literal["theory", "lab", "other"] | None = None
    objectives: str | None = Field(None, max_length=3000)
    color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")


def _next_exam(conn, subject, today):
    row = conn.execute(
        "SELECT id, title, exam_date, kind FROM exams WHERE user_id = ? AND semester_id = ? AND (subject_id = ? OR subject_id IS NULL) "
        "AND exam_date >= ? ORDER BY exam_date, subject_id IS NULL LIMIT 1",
        (subject["user_id"], subject["semester_id"], subject["id"], today.isoformat()),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["days_left"] = (planner.parse_date(d["exam_date"]) - today).days
    return d


def _subject_card(conn, row, prog, today):
    d = dict(row)
    d["progress"] = prog.get(d["id"], summary.rollup(summary.empty_counts()))
    d["unit_count"] = conn.execute("SELECT COUNT(*) FROM units WHERE subject_id = ?", (d["id"],)).fetchone()[0]
    d["material_count"] = conn.execute(
        "SELECT COUNT(*) FROM documents WHERE subject_id = ? AND kind = 'material'", (d["id"],)).fetchone()[0]
    d["has_syllabus"] = bool(conn.execute(
        "SELECT 1 FROM documents WHERE subject_id = ? AND kind = 'syllabus' LIMIT 1", (d["id"],)).fetchone()) or d["unit_count"] > 0
    d["next_exam"] = _next_exam(conn, d, today)
    d["revision_due"] = conn.execute(
        "SELECT COUNT(*) FROM revision_schedule r JOIN topics t ON t.id = r.topic_id WHERE t.subject_id = ? AND r.due_date <= ?",
        (d["id"], today.isoformat())).fetchone()[0]
    return d


@router.get("/semesters/{semester_id}/subjects")
def list_subjects(semester_id: int, user=Depends(current_user), conn=Depends(get_conn), date: str | None = None):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    today = today_from(date if isinstance(date, str) else None)
    rows = conn.execute("SELECT * FROM subjects WHERE user_id = ? AND semester_id = ? ORDER BY position, id",
                        (user["id"], semester_id)).fetchall()
    prog = summary.by_key(summary.topic_rows(conn, user["id"], "AND t.subject_id IN (SELECT id FROM subjects WHERE semester_id = ?)",
                                             (semester_id,)), "subject_id")
    return [_subject_card(conn, r, prog, today) for r in rows]


@router.post("/subjects", status_code=201)
def create_subject(body: SubjectBody, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", body.semester_id, user["id"], "Semester")
    try:
        sid, new = _get_or_create_subject(conn, user["id"], body.semester_id, body.name.strip(), body.code.strip(),
                                          body.faculty.strip(), body.kind)
        if not new:
            raise HTTPException(status_code=409, detail="A subject with that name already exists in this semester.")
        if body.credits is not None:
            conn.execute("UPDATE subjects SET credits = ? WHERE id = ?", (body.credits, sid))
        if body.exam_date:
            conn.execute("INSERT INTO exams (user_id, semester_id, subject_id, title, kind, exam_date, created_at) VALUES (?,?,?,?,?,?,?)",
                         (user["id"], body.semester_id, sid, f"{body.name.strip()} exam", "end", body.exam_date, now_iso()))
        conn.commit()
    except sqlite3.IntegrityError as exc:
        _integrity(exc, "subject")
    return subject_detail(sid, user, conn)


@router.get("/subjects/{subject_id}")
def subject_detail(subject_id: int, user=Depends(current_user), conn=Depends(get_conn), date: str | None = None):
    subj = owned(conn, "subjects", subject_id, user["id"], "Subject")
    today = today_from(date if isinstance(date, str) else None)
    planner.sync_due_revisions(conn, user["id"], today)
    rows = summary.topic_rows(conn, user["id"], "AND t.subject_id = ?", (subject_id,))
    d = _subject_card(conn, subj, {subject_id: summary.overall(rows)}, today)
    d["semester"] = dict(conn.execute("SELECT id, name, number FROM semesters WHERE id = ?", (subj["semester_id"],)).fetchone())
    d["units"] = _units_tree(conn, user["id"], subject_id, today)
    d["exams"] = [dict(r) for r in conn.execute(
        "SELECT * FROM exams WHERE user_id = ? AND (subject_id = ? OR (subject_id IS NULL AND semester_id = ?)) ORDER BY exam_date",
        (user["id"], subject_id, subj["semester_id"]))]
    d["syllabus_documents"] = [dict(r) for r in conn.execute(
        "SELECT id, COALESCE(NULLIF(display_name,''), filename) AS name, status, status_detail, uploaded_at FROM documents "
        "WHERE subject_id = ? AND kind = 'syllabus' ORDER BY id DESC", (subject_id,))]
    d["classes"] = [dict(r) for r in conn.execute(
        "SELECT day, start_time, end_time, kind, room FROM timetable_entries WHERE subject_id = ? ORDER BY day, start_time",
        (subject_id,))]
    return d


def _units_tree(conn, uid, subject_id, today):
    units = [dict(r) for r in conn.execute("SELECT * FROM units WHERE subject_id = ? AND user_id = ? ORDER BY position, id",
                                           (subject_id, uid))]
    topics = conn.execute(
        """SELECT t.*, COALESCE(p.status,'not_started') AS status, r.due_date AS revision_due_date,
                  (SELECT COUNT(*) FROM documents d WHERE d.topic_id = t.id AND d.kind='material') AS material_count
           FROM topics t LEFT JOIN topic_progress p ON p.topic_id = t.id LEFT JOIN revision_schedule r ON r.topic_id = t.id
           WHERE t.subject_id = ? AND t.user_id = ? ORDER BY t.position, t.id""", (subject_id, uid)).fetchall()
    by_parent, top = {}, {}
    for t in topics:
        d = dict(t)
        d["revision_due"] = bool(d["revision_due_date"] and d["revision_due_date"] <= today.isoformat())
        if d["parent_id"]:
            by_parent.setdefault(d["parent_id"], []).append({"id": d["id"], "title": d["title"], "position": d["position"]})
        else:
            top.setdefault(d["unit_id"], []).append(d)
    for u in units:
        u["topics"] = top.get(u["id"], [])
        for t in u["topics"]:
            t["subtopics"] = by_parent.get(t["id"], [])
        counts = summary.empty_counts()
        for t in u["topics"]:
            counts[t["status"]] += 1
        u["progress"] = summary.rollup(counts)
        u["material_count"] = conn.execute("SELECT COUNT(*) FROM documents WHERE unit_id = ? AND kind='material'", (u["id"],)).fetchone()[0]
    return units


@router.patch("/subjects/{subject_id}")
def update_subject(subject_id: int, body: SubjectPatch, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "subjects", subject_id, user["id"], "Subject")
    fields = body.model_dump(exclude_unset=True)
    if fields:
        fields["updated_at"] = now_iso()
        try:
            conn.execute(f"UPDATE subjects SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), subject_id))
            conn.commit()
        except sqlite3.IntegrityError as exc:
            _integrity(exc, "subject")
    return subject_detail(subject_id, user, conn)


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "subjects", subject_id, user["id"], "Subject")
    paths = [r["filepath"] for r in conn.execute("SELECT filepath FROM documents WHERE subject_id = ?", (subject_id,))]
    conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    conn.commit()
    for p in paths:
        processing.delete_file(p)
    return {"message": "Subject deleted."}


class ReorderBody(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=300)


@router.post("/semesters/{semester_id}/subjects/reorder")
def reorder_subjects(semester_id: int, body: ReorderBody, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "semesters", semester_id, user["id"], "Semester")
    _reorder(conn, "subjects", body.ids, "semester_id = ? AND user_id = ?", (semester_id, user["id"]))
    return {"message": "Order saved."}


def _reorder(conn, table, ids, where, params):
    valid = {r["id"] for r in conn.execute(f"SELECT id FROM {table} WHERE {where}", params)}
    if set(ids) - valid or len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail="The list contains items that don't belong here.")
    for pos, rid in enumerate(ids):
        conn.execute(f"UPDATE {table} SET position = ? WHERE id = ?", (pos, rid))
    conn.commit()


# ============================================================ syllabus ===

@router.post("/subjects/{subject_id}/syllabus")
async def upload_syllabus(subject_id: int, background: BackgroundTasks, file: UploadFile = File(...),
                          user=Depends(current_user), conn=Depends(get_conn)):
    """Store the syllabus file and return a draft Unit -> Topic structure for review (not yet applied)."""
    subj = owned(conn, "subjects", subject_id, user["id"], "Subject")
    data, ext, name = await read_upload(file, Config.SYLLABUS_EXTENSIONS)
    try:
        pages, _ = extraction.extract_pages(data, ext)
    except extraction.ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    text = "\n".join(p["text"] for p in pages)
    if len(text.strip()) < 20:
        raise HTTPException(status_code=422, detail="No readable text was found in this syllabus. Try a clearer scan, "
                                                    "paste the text instead, or add units manually.")
    path = store_file(user["id"], data, name)
    doc_id = conn.execute(
        "INSERT INTO documents (user_id, filename, filepath, subject, topics, uploaded_at, subject_id, kind, status, display_name, "
        "mime, size_bytes, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (user["id"], name, path, subj["name"], "[]", now_iso(), subject_id, "syllabus", "queued", file.filename or name,
         ext, len(data), now_iso()),
    ).lastrowid
    conn.commit()
    background.add_task(processing.process_document, doc_id)
    draft = syllabus_parser.parse_syllabus(text, subj["name"], subj["code"] or "")
    draft["document_id"] = doc_id
    return draft


class SyllabusText(BaseModel):
    text: str = Field(..., min_length=20, max_length=200_000)


@router.post("/subjects/{subject_id}/syllabus/text")
def parse_syllabus_text(subject_id: int, body: SyllabusText, user=Depends(current_user), conn=Depends(get_conn)):
    subj = owned(conn, "subjects", subject_id, user["id"], "Subject")
    return syllabus_parser.parse_syllabus(body.text, subj["name"], subj["code"] or "")


class DraftTopic(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    subtopics: list[str] = Field(default_factory=list, max_length=60)


class DraftUnit(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    hours: float | None = Field(None, ge=0, le=200)
    topics: list[DraftTopic] = Field(default_factory=list, max_length=80)


class ApplyStructure(BaseModel):
    units: list[DraftUnit] = Field(..., min_length=1, max_length=30)
    mode: Literal["replace", "append"] = "append"
    code: str | None = Field(None, max_length=20)
    credits: float | None = Field(None, ge=0, le=20)
    objectives: list[str] = Field(default_factory=list, max_length=20)


@router.post("/subjects/{subject_id}/structure/apply")
def apply_structure(subject_id: int, body: ApplyStructure, user=Depends(current_user), conn=Depends(get_conn)):
    uid = user["id"]
    subj = owned(conn, "subjects", subject_id, uid, "Subject")
    if body.mode == "replace":
        conn.execute("DELETE FROM units WHERE subject_id = ? AND user_id = ?", (subject_id, uid))
    start = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM units WHERE subject_id = ?", (subject_id,)).fetchone()[0]
    n_topics = 0
    for ui, u in enumerate(body.units):
        unit_id = conn.execute(
            "INSERT INTO units (user_id, subject_id, title, description, hours, position, created_at) VALUES (?,?,?,?,?,?,?)",
            (uid, subject_id, u.title.strip(), u.description.strip(), u.hours, start + ui, now_iso()),
        ).lastrowid
        for ti, t in enumerate(u.topics):
            tid = conn.execute(
                "INSERT INTO topics (user_id, subject_id, unit_id, title, position, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                (uid, subject_id, unit_id, t.title.strip(), ti, now_iso(), now_iso()),
            ).lastrowid
            n_topics += 1
            for si, s in enumerate([s for s in t.subtopics if s.strip()]):
                conn.execute(
                    "INSERT INTO topics (user_id, subject_id, unit_id, parent_id, title, position, created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?)", (uid, subject_id, unit_id, tid, s.strip()[:200], si, now_iso(), now_iso()))
    updates = {}
    if body.code and not subj["code"]:
        updates["code"] = body.code.strip()
    if body.credits is not None and subj["credits"] is None:
        updates["credits"] = body.credits
    if body.objectives:
        updates["objectives"] = "\n".join(o.strip() for o in body.objectives if o.strip())
    if updates:
        conn.execute(f"UPDATE subjects SET {', '.join(k + ' = ?' for k in updates)} WHERE id = ?", (*updates.values(), subject_id))
    planner.log_event(conn, uid, "structure_saved", subject_id=subject_id, detail=f"{len(body.units)} units, {n_topics} topics")
    conn.commit()
    return subject_detail(subject_id, user, conn)


# ================================================================ units ===

class UnitBody(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    hours: float | None = Field(None, ge=0, le=200)


class UnitPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    hours: float | None = Field(None, ge=0, le=200)


@router.post("/subjects/{subject_id}/units", status_code=201)
def create_unit(subject_id: int, body: UnitBody, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "subjects", subject_id, user["id"], "Subject")
    pos = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM units WHERE subject_id = ?", (subject_id,)).fetchone()[0]
    uid_ = conn.execute("INSERT INTO units (user_id, subject_id, title, description, hours, position, created_at) VALUES (?,?,?,?,?,?,?)",
                        (user["id"], subject_id, body.title.strip(), body.description.strip(), body.hours, pos, now_iso())).lastrowid
    conn.commit()
    return dict(conn.execute("SELECT * FROM units WHERE id = ?", (uid_,)).fetchone())


@router.get("/units/{unit_id}")
def unit_detail(unit_id: int, user=Depends(current_user), conn=Depends(get_conn), date: str | None = None):
    unit = owned(conn, "units", unit_id, user["id"], "Unit")
    today = today_from(date if isinstance(date, str) else None)
    planner.sync_due_revisions(conn, user["id"], today)
    tree = {u["id"]: u for u in _units_tree(conn, user["id"], unit["subject_id"], today)}
    d = tree[unit_id]
    subj = conn.execute("SELECT id, name, code, color, semester_id FROM subjects WHERE id = ?", (unit["subject_id"],)).fetchone()
    d["subject"] = dict(subj)
    ids = list(tree)
    idx = ids.index(unit_id)
    d["prev_unit"] = {"id": ids[idx - 1], "title": tree[ids[idx - 1]]["title"]} if idx > 0 else None
    d["next_unit"] = {"id": ids[idx + 1], "title": tree[ids[idx + 1]]["title"]} if idx + 1 < len(ids) else None
    d["number"] = idx + 1
    return d


@router.patch("/units/{unit_id}")
def update_unit(unit_id: int, body: UnitPatch, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "units", unit_id, user["id"], "Unit")
    fields = body.model_dump(exclude_unset=True)
    if fields:
        conn.execute(f"UPDATE units SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), unit_id))
        conn.commit()
    return dict(conn.execute("SELECT * FROM units WHERE id = ?", (unit_id,)).fetchone())


@router.delete("/units/{unit_id}")
def delete_unit(unit_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "units", unit_id, user["id"], "Unit")
    # unit-level materials stay with the subject (unit_id is ON DELETE SET NULL)
    conn.execute("DELETE FROM units WHERE id = ?", (unit_id,))
    conn.commit()
    return {"message": "Unit deleted."}


@router.post("/subjects/{subject_id}/units/reorder")
def reorder_units(subject_id: int, body: ReorderBody, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "subjects", subject_id, user["id"], "Subject")
    _reorder(conn, "units", body.ids, "subject_id = ? AND user_id = ?", (subject_id, user["id"]))
    return {"message": "Order saved."}


# =============================================================== topics ===

class TopicBody(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    parent_id: int | None = None
    est_minutes: int | None = Field(None, ge=5, le=600)


class TopicPatch(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)
    est_minutes: int | None = Field(None, ge=5, le=600)
    is_important: bool | None = None
    unit_id: int | None = None


@router.post("/units/{unit_id}/topics", status_code=201)
def create_topic(unit_id: int, body: TopicBody, user=Depends(current_user), conn=Depends(get_conn)):
    unit = owned(conn, "units", unit_id, user["id"], "Unit")
    if body.parent_id:
        parent = owned(conn, "topics", body.parent_id, user["id"], "Topic")
        if parent["unit_id"] != unit_id or parent["parent_id"]:
            raise HTTPException(status_code=422, detail="Subtopics can only be added under a topic of the same unit.")
    pos = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM topics WHERE unit_id = ? AND parent_id IS ?",
                       (unit_id, body.parent_id)).fetchone()[0]
    tid = conn.execute(
        "INSERT INTO topics (user_id, subject_id, unit_id, parent_id, title, description, position, est_minutes, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (user["id"], unit["subject_id"], unit_id, body.parent_id, body.title.strip(), body.description.strip(), pos,
         body.est_minutes, now_iso(), now_iso()),
    ).lastrowid
    conn.commit()
    return dict(conn.execute("SELECT * FROM topics WHERE id = ?", (tid,)).fetchone())


@router.patch("/topics/{topic_id}")
def update_topic(topic_id: int, body: TopicPatch, user=Depends(current_user), conn=Depends(get_conn)):
    topic = owned(conn, "topics", topic_id, user["id"], "Topic")
    fields = body.model_dump(exclude_unset=True)
    if "unit_id" in fields:
        target = owned(conn, "units", fields["unit_id"], user["id"], "Unit")
        if target["subject_id"] != topic["subject_id"] or topic["parent_id"]:
            raise HTTPException(status_code=422, detail="A topic can only move to another unit of the same subject.")
        fields["position"] = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM topics WHERE unit_id = ? AND parent_id IS NULL",
                                          (fields["unit_id"],)).fetchone()[0]
        conn.execute("UPDATE topics SET unit_id = ? WHERE parent_id = ?", (fields["unit_id"], topic_id))
    if "is_important" in fields:
        fields["is_important"] = 1 if fields["is_important"] else 0
    if fields:
        fields["updated_at"] = now_iso()
        conn.execute(f"UPDATE topics SET {', '.join(k + ' = ?' for k in fields)} WHERE id = ?", (*fields.values(), topic_id))
        conn.commit()
    return dict(conn.execute("SELECT * FROM topics WHERE id = ?", (topic_id,)).fetchone())


@router.delete("/topics/{topic_id}")
def delete_topic(topic_id: int, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "topics", topic_id, user["id"], "Topic")
    conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))
    conn.commit()
    return {"message": "Topic deleted."}


class TopicReorder(ReorderBody):
    parent_id: int | None = None


@router.post("/units/{unit_id}/topics/reorder")
def reorder_topics(unit_id: int, body: TopicReorder, user=Depends(current_user), conn=Depends(get_conn)):
    owned(conn, "units", unit_id, user["id"], "Unit")
    _reorder(conn, "topics", body.ids, "unit_id = ? AND user_id = ? AND parent_id IS ?", (unit_id, user["id"], body.parent_id))
    return {"message": "Order saved."}
