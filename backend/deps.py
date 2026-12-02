"""Shared API plumbing: DB connection per request, the signed-in user, ownership checks, dates, uploads."""
import os
import re
import uuid
from datetime import date

from fastapi import HTTPException, Request, UploadFile
from werkzeug.utils import secure_filename

from backend.database import connect
from backend.services import extraction
from config import Config

DATE_RE = r"^\d{4}-\d{2}-\d{2}$"
TIME_RE = r"^([01]\d|2[0-3]):[0-5]\d$"

TABLES_WITH_OWNER = {"semesters", "subjects", "units", "topics", "documents", "exams", "timetable_entries",
                     "study_tasks", "learning_sessions", "saved_notes", "generated_resources"}


def get_conn():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def current_user(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Please log in to continue.")
    return {"id": user_id, "username": request.session.get("username", "")}


def owned(conn, table, row_id, user_id, label=None):
    """Fetch a row the user owns, or 404 (never reveal that another user's row exists)."""
    assert table in TABLES_WITH_OWNER
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ? AND user_id = ?", (row_id, user_id)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail=f"{label or table[:-1].replace('_', ' ').capitalize()} not found.")
    return dict(row)


def today_from(value: str | None):
    """The client's local date (YYYY-MM-DD) when given, so 'today' matches the student's calendar."""
    if value:
        if not re.match(DATE_RE, value):
            raise HTTPException(status_code=422, detail="Dates must look like YYYY-MM-DD.")
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise HTTPException(status_code=422, detail="That date does not exist.")
    return date.today()


async def read_upload(upload: UploadFile, allowed: set[str]):
    """Validate name, extension, size and file signature. Returns (bytes, ext, safe_original_name)."""
    if not upload or not upload.filename:
        raise HTTPException(status_code=400, detail="Please choose a file to upload.")
    ext = extraction.ext_of(upload.filename)
    if ext == "doc":
        raise HTTPException(status_code=400, detail="Old .doc files aren't supported. Save it as .docx or PDF and upload again.")
    if ext not in allowed:
        nice = ", ".join(sorted(e.upper() for e in allowed))
        raise HTTPException(status_code=400, detail=f"Unsupported file type '.{ext or '?'}'. Allowed: {nice}.")
    data = await upload.read(Config.MAX_UPLOAD_BYTES + 1)
    if len(data) > Config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"'{upload.filename}' is larger than {Config.MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    if not data:
        raise HTTPException(status_code=400, detail=f"'{upload.filename}' is empty.")
    if not extraction.sniff_ok(ext, data):
        raise HTTPException(status_code=400, detail=f"'{upload.filename}' doesn't look like a valid .{ext} file.")
    name = secure_filename(upload.filename) or f"file.{ext}"
    return data, ext, name


def store_file(user_id, data, safe_name):
    """Files live under uploads/<user_id>/ with a random prefix; they are only served through owner-checked routes."""
    user_dir = os.path.join(Config.UPLOAD_FOLDER, str(int(user_id)))
    os.makedirs(user_dir, exist_ok=True)
    path = os.path.join(user_dir, f"{uuid.uuid4().hex[:12]}_{safe_name}")
    with open(path, "wb") as f:
        f.write(data)
    return path
