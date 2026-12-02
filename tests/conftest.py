"""Shared fixtures. The database and the upload folder are redirected to a temporary directory BEFORE the app
modules are imported, so the suite never touches instance/app.db or uploads/. The LLM is disabled so every test
exercises the offline engines deterministically."""
import os
import sys
import tempfile
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ["ALIP_TESTING"] = "1"

_TMP = tempfile.mkdtemp(prefix="alip_tests_")
from config import Config  # noqa: E402

Config.DATABASE = os.path.join(_TMP, "test.db")
Config.DATABASE_URL = ""
Config.UPLOAD_FOLDER = os.path.join(_TMP, "uploads")
Config.SUPABASE_URL = ""
Config.SUPABASE_SERVICE_ROLE_KEY = ""
Config.FRONTEND_URL = ""
Config.GEMINI_API_KEY = ""
Config.GROQ_API_KEY = ""
Config.ANTHROPIC_API_KEY = ""

from fastapi.testclient import TestClient  # noqa: E402
from backend.main import app as api_app  # noqa: E402

SAMPLE = os.path.join(ROOT, "sample_data", "sample_notes_data_structures.txt")
SYLLABUS = os.path.join(ROOT, "sample_data", "sample_syllabus_dbms.txt")
PASSWORD = "Pass#1234"

DBMS_NOTES = (
    "A database management system (DBMS) is a collection of interrelated data and a set of programs to access those data. "
    "Database system applications include banking, airlines, universities and sales. The purpose of database systems is to "
    "avoid data redundancy and inconsistency.\n\nView of data: a major purpose of a database system is to provide users with an "
    "abstract view of the data. Data abstraction has three levels: physical level, logical level and view level. For example, a "
    "university database stores student records at the physical level as blocks of storage.\n\nA data model is a collection of "
    "conceptual tools for describing data, data relationships, data semantics and consistency constraints. The relational model "
    "uses a collection of tables to represent data and the relationships among those data. The entity-relationship model is used "
    "in database design. A data definition language (DDL) is used to specify the database schema. SQL is the most widely used "
    "query language. First, the designer gathers requirements. Then the designer chooses a data model. Finally, the conceptual "
    "schema is translated into the implementation data model."
).encode()


@pytest.fixture(scope="session")
def tmp_root():
    return _TMP


@pytest.fixture()
def client():
    with TestClient(api_app) as c:
        yield c


def make_user(client):
    name = "u_" + uuid.uuid4().hex[:10]
    assert client.post("/api/auth/register", json={"username": name, "password": PASSWORD}).status_code == 201
    r = client.post("/api/auth/login", json={"username": name, "password": PASSWORD})
    assert r.status_code == 200
    return {"name": name, "id": r.json()["id"], "client": client}


@pytest.fixture()
def user(client):
    """A freshly registered and logged-in user (unique name per test)."""
    return make_user(client)


def create_semester(c, **kw):
    body = {"name": "Semester 5", "number": 5, "start_date": "2026-11-01", "end_date": "2027-04-30", **kw}
    r = c.post("/api/semesters", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def create_subject(c, semester_id, name="Database Management Systems", **kw):
    r = c.post("/api/subjects", json={"semester_id": semester_id, "name": name, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def apply_syllabus(c, subject_id):
    with open(SYLLABUS, "rb") as f:
        draft = c.post(f"/api/subjects/{subject_id}/syllabus", files={"file": ("syllabus.txt", f.read(), "text/plain")})
    assert draft.status_code == 200, draft.text
    d = draft.json()
    units = [{"title": u["title"], "description": u["description"], "hours": u["hours"], "topics": u["topics"]} for u in d["units"]]
    r = c.post(f"/api/subjects/{subject_id}/structure/apply", json={"units": units, "mode": "replace"})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def academic(user):
    """User + current semester + DBMS subject with the sample syllabus applied."""
    c = user["client"]
    sem = create_semester(c)
    subj = create_subject(c, sem["id"])
    detail = apply_syllabus(c, subj["id"])
    first_topic = detail["units"][0]["topics"][0]
    return {**user, "semester": sem, "subject": detail, "topic": first_topic, "unit": detail["units"][0]}


def upload_material(c, content, filename="notes.txt", **ctx):
    data = {k: str(v) for k, v in ctx.items()}
    return c.post("/api/materials", files=[("files", (filename, content, "application/octet-stream"))], data=data)


@pytest.fixture()
def sample_bytes():
    with open(SAMPLE, "rb") as f:
        return f.read()


def minimal_pdf(text):
    """Smallest valid one-page PDF carrying `text` (empty text = a page with no text layer, like a scan)."""
    stream = ("BT /F1 12 Tf 72 720 Td (%s) Tj ET" % text).encode("latin-1") if text else b""
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += ("%d 0 obj\n" % i).encode() + o + b"\nendobj\n"
    xref = len(out)
    out += ("xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)).encode()
    for off in offsets:
        out += ("%010d 00000 n \n" % off).encode()
    out += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)).encode()
    return out
