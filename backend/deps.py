"""Shared API plumbing: DB connection per request, signed-in user (cookie or Bearer token), ownership checks, dates, uploads."""
from datetime import date
import os
import re

from fastapi import HTTPException, Request, UploadFile
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.utils import secure_filename

from backend.database import connect
from backend.services import extraction, storage
from config import Config

DATE_RE = r"^\d{4}-\d{2}-\d{2}$"
TIME_RE = r"^([01]\d|2[0-3]):[0-5]\d$"
TOKEN_MAX_AGE = 60 * 60 * 24 * 7

TABLES_WITH_OWNER = {"semesters", "subjects", "units", "topics", "documents", "exams", "timetable_entries",
                     "study_tasks", "learning_sessions", "saved_notes", "generated_resources"}


def _token_serializer():
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="alip-bearer-auth")


def issue_token(user_row):
    return _token_serializer().dumps({"id": user_row["id"], "username": user_row["username"]})


def extract_auth_user(request: Request):
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if not token:
            return None
        try:
            data = _token_serializer().loads(token, max_age=TOKEN_MAX_AGE)
            if isinstance(data, dict) and data.get("id"):
                return {"id": data["id"], "username": data.get("username", "")}
        except (BadSignature, SignatureExpired):
            return None
        return None

    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return {"id": user_id, "username": request.session.get("username", "")}


def get_conn():
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def current_user(request: Request):
    user = extract_auth_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Please log in to continue.")
    return user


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
    """Store uploaded bytes in Supabase Storage (when configured) or uploads/<user_id>/ locally."""
    return storage.save_bytes(user_id, data, safe_name)
