import os
import uuid

import pytest
from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import app as api_app
from conftest import PASSWORD, create_semester, create_subject, upload_material


def uname():
    return "u_" + uuid.uuid4().hex[:10]


def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["llm_enabled"] is False


def test_register_login_me_logout(client):
    n = uname()
    assert client.get("/api/auth/me").json() is None
    assert client.post("/api/auth/register", json={"username": n, "password": PASSWORD, "display_name": "Asha"}).status_code == 201
    r = client.post("/api/auth/login", json={"username": n, "password": PASSWORD})
    assert r.status_code == 200 and r.json()["display_name"] == "Asha"
    assert client.get("/api/auth/me").json()["username"] == n
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").json() is None


@pytest.mark.parametrize("username,password", [("", PASSWORD), ("ab", PASSWORD), ("bad name!", PASSWORD),
                                               ("valid_name", "short1"), ("valid_name", "longbutnodigits")])
def test_register_validation(client, username, password):
    assert client.post("/api/auth/register", json={"username": username, "password": password}).status_code == 400


def test_duplicate_username_is_case_insensitive(client):
    n = uname()
    assert client.post("/api/auth/register", json={"username": n, "password": PASSWORD}).status_code == 201
    assert client.post("/api/auth/register", json={"username": n.upper(), "password": PASSWORD}).status_code == 409


def test_wrong_password_and_login_throttle(client):
    n = uname()
    client.post("/api/auth/register", json={"username": n, "password": PASSWORD})
    for _ in range(8):
        assert client.post("/api/auth/login", json={"username": n, "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": n, "password": PASSWORD}).status_code == 429


def test_passwords_are_stored_hashed(client):
    n = uname()
    client.post("/api/auth/register", json={"username": n, "password": "PlainText#1"})
    conn = connect()
    h = conn.execute("SELECT password_hash FROM users WHERE username=?", (n,)).fetchone()["password_hash"]
    conn.close()
    assert "PlainText#1" not in h and h.split(":")[0] in ("scrypt", "pbkdf2")


def test_change_password(user):
    c = user["client"]
    assert c.post("/api/auth/password", json={"current_password": "nope", "new_password": "NewPass#99"}).status_code == 400
    assert c.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": "NewPass#99"}).status_code == 200
    c.post("/api/auth/logout")
    assert c.post("/api/auth/login", json={"username": user["name"], "password": "NewPass#99"}).status_code == 200


def test_sql_injection_in_login_is_inert(client):
    payload = "' OR '1'='1' --"
    assert client.post("/api/auth/login", json={"username": payload, "password": payload}).status_code == 401


PROTECTED = [("get", "/api/dashboard"), ("get", "/api/semesters"), ("get", "/api/planner"), ("get", "/api/progress"),
             ("get", "/api/revision"), ("get", "/api/materials"), ("post", "/api/tutor/ask"), ("get", "/api/topics/1"),
             ("get", "/api/subjects/1"), ("get", "/api/preferences"), ("post", "/api/materials")]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_protected_routes_need_login(method, path):
    with TestClient(api_app) as anon:
        r = getattr(anon, method)(path, **({"json": {}} if method == "post" and path != "/api/materials" else {}))
        assert r.status_code == 401


def test_session_cookie_flags(user):
    c = user["client"]
    r = c.post("/api/auth/login", json={"username": user["name"], "password": PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "alip_session" in cookie and "httponly" in cookie and "samesite=lax" in cookie


def test_tampered_session_cookie_is_ignored(client):
    client.cookies.set("alip_session", "eyJ1c2VyX2lkIjogMX0=.abc.def")
    assert client.get("/api/auth/me").json() is None
    assert client.get("/api/dashboard").status_code == 401


def test_security_headers_and_cors(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    ok = client.options("/api/health", headers={"Origin": "http://localhost:5301", "Access-Control-Request-Method": "GET"})
    bad = client.options("/api/health", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5301"
    assert "access-control-allow-origin" not in bad.headers


def test_upload_validation(user):
    c = user["client"]
    sem = create_semester(c)
    subj = create_subject(c, sem["id"])
    assert upload_material(c, b"abc", "notes.exe", subject_id=subj["id"]).status_code == 400
    assert upload_material(c, b"abc", "notes.txt.exe", subject_id=subj["id"]).status_code == 400
    assert upload_material(c, b"abc", "old.doc", subject_id=subj["id"]).status_code == 400
    assert upload_material(c, b"not really a pdf", "fake.pdf", subject_id=subj["id"]).status_code == 400   # signature check
    assert upload_material(c, b"MZ\x00\x00binary", "fake.txt", subject_id=subj["id"]).status_code == 400
    assert upload_material(c, b"", "empty.txt", subject_id=subj["id"]).status_code == 400
    assert upload_material(c, b"x" * (21 * 1024 * 1024), "big.txt", subject_id=subj["id"]).status_code == 413
    assert upload_material(c, b"Real notes about trees and graphs.", "ok.txt").status_code == 422   # no academic context


def test_path_traversal_filename_stays_in_user_folder(user, tmp_root):
    c = user["client"]
    sem = create_semester(c)
    subj = create_subject(c, sem["id"])
    r = upload_material(c, b"Graphs are non linear data structures with vertices and edges.", "../../evil.txt", subject_id=subj["id"])
    assert r.status_code == 201
    folder = os.path.join(tmp_root, "uploads", str(user["id"]))
    assert any(f.endswith("evil.txt") for f in os.listdir(folder))
    assert not os.path.exists(os.path.join(tmp_root, "evil.txt"))


def test_same_filename_twice_keeps_two_files(user, tmp_root):
    c = user["client"]
    sem = create_semester(c)
    subj = create_subject(c, sem["id"])
    a = upload_material(c, b"Queues are first in first out structures.", "same.txt", subject_id=subj["id"]).json()[0]
    upload_material(c, b"Stacks are last in first out structures.", "same.txt", subject_id=subj["id"])
    folder = os.path.join(tmp_root, "uploads", str(user["id"]))
    before = len([f for f in os.listdir(folder) if f.endswith("same.txt")])
    c.delete(f"/api/materials/{a['id']}")
    after = len([f for f in os.listdir(folder) if f.endswith("same.txt")])
    assert before - after == 1


def test_validation_errors_are_readable(user):
    r = user["client"].post("/api/semesters", json={"name": "S", "start_date": "2026-05-01", "end_date": "2026-01-01"})
    assert r.status_code == 422 and "after" in r.json()["detail"]
