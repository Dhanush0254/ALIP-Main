from fastapi.testclient import TestClient

from backend import database
from backend.main import app as api_app
from backend.services import llm, storage
from config import Config


def test_llm_gemini_primary_then_groq_fallback(monkeypatch):
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "g-key")
    monkeypatch.setattr(Config, "GROQ_API_KEY", "q-key")
    monkeypatch.setattr(Config, "ANTHROPIC_API_KEY", "")

    assert llm.available() is True
    assert "gemini" in (llm.active_model_label() or "").lower()

    called = []
    monkeypatch.setattr(llm, "_call_gemini", lambda *a, **k: (called.append("gemini"), "Gemini text")[1])
    monkeypatch.setattr(llm, "_call_groq", lambda *a, **k: (called.append("groq"), "Groq text")[1])
    assert llm.complete("sys", "hi") == "Gemini text"
    assert called == ["gemini"]

    def fail_gemini(*a, **k):
        raise llm.LLMError("429 rate limit")

    monkeypatch.setattr(llm, "_call_gemini", fail_gemini)
    assert llm.complete("sys", "hi") == "Groq text"


def test_llm_complete_json_falls_back_to_groq(monkeypatch):
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "g-key")
    monkeypatch.setattr(Config, "GROQ_API_KEY", "q-key")
    monkeypatch.setattr(Config, "ANTHROPIC_API_KEY", "")

    def fail_gemini(*a, **k):
        raise llm.LLMError("503 unavailable")

    monkeypatch.setattr(llm, "_call_gemini", fail_gemini)
    monkeypatch.setattr(llm, "_call_groq", lambda *a, **k: '```json\n{"ok": true, "items": ["a"]}\n```')
    out = llm.complete_json("sys", "hi", llm.obj({"ok": llm.BOOL, "items": llm.arr(llm.STR)}))
    assert out == {"ok": True, "items": ["a"]}


def test_llm_images_skip_text_only_groq(monkeypatch):
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "g-key")
    monkeypatch.setattr(Config, "GROQ_API_KEY", "q-key")
    monkeypatch.setattr(Config, "ANTHROPIC_API_KEY", "")

    def fail_gemini(*a, **k):
        raise llm.LLMError("gemini vision error")

    groq_called = []
    monkeypatch.setattr(llm, "_call_gemini", fail_gemini)
    monkeypatch.setattr(llm, "_call_groq", lambda *a, **k: groq_called.append(True))

    try:
        llm.complete("sys", "read image", images=[(b"png", "image/png")])
        assert False, "Expected LLMError"
    except llm.LLMError:
        assert groq_called == []


def test_bearer_token_auth_works_without_cookies(client):
    assert client.post("/api/auth/register", json={"username": "bearer_v2", "password": "Pass#1234"}).status_code == 201
    login = client.post("/api/auth/login", json={"username": "bearer_v2", "password": "Pass#1234"})
    assert login.status_code == 200
    token = login.json()["token"]
    assert token

    with TestClient(api_app) as fresh:
        assert fresh.get("/api/dashboard").status_code == 401
        r = fresh.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200 and r.json()["username"] == "bearer_v2"
        assert fresh.get("/api/dashboard", headers={"Authorization": f"Bearer {token}"}).status_code == 200
        assert fresh.get("/api/dashboard", headers={"Authorization": "Bearer bad.token"}).status_code == 401


def test_postgres_sql_translation_and_pgrow():
    row = database.PgRow(["id", "name"], [42, "DBMS"])
    assert row["id"] == 42 and row[0] == 42 and row["name"] == "DBMS" and dict(row) == {"id": 42, "name": "DBMS"}

    q1 = database._translate_sql("SELECT * FROM users WHERE username = ? COLLATE NOCASE", append_returning=True)
    assert "%s" in q1 and "COLLATE" not in q1 and "RETURNING" not in q1

    q2 = database._translate_sql("SELECT date(started_at,'localtime') AS d FROM learning_sessions WHERE user_id = ?")
    assert "substr(started_at, 1, 10)" in q2 and "%s" in q2

    q3 = database._translate_sql("INSERT INTO subjects (user_id, name) VALUES (?, ?)", append_returning=True)
    assert q3.endswith("RETURNING id") and q3.count("%s") == 2

    # topic_progress uses topic_id as PK, not id
    q4 = database._translate_sql("INSERT INTO topic_progress (topic_id, user_id) VALUES (?, ?)", append_returning=True)
    assert "RETURNING" not in q4


def test_supabase_storage_roundtrip_mocked(monkeypatch):
    monkeypatch.setattr(Config, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(Config, "SUPABASE_SERVICE_ROLE_KEY", "srv_key")
    monkeypatch.setattr(Config, "SUPABASE_BUCKET", "alip-materials")
    storage._bucket_ready.clear()

    objects = {}

    class FakeResp:
        def __init__(self, status_code=200, content=b"", text=""):
            self.status_code = status_code
            self.content = content
            self.text = text

    class FakeClient:
        def get(self, path):
            if path.startswith("/bucket/"):
                return FakeResp(200)
            if path.startswith("/object/alip-materials/"):
                key = path.split("/object/alip-materials/", 1)[1]
                return FakeResp(200, content=objects[key]) if key in objects else FakeResp(404)
            return FakeResp(404)

        def post(self, path, content=None, json=None, headers=None):
            if path == "/bucket":
                return FakeResp(201)
            key = path.split("/object/alip-materials/", 1)[1]
            objects[key] = content
            return FakeResp(200)

        def delete(self, path):
            key = path.split("/object/alip-materials/", 1)[1]
            objects.pop(key, None)
            return FakeResp(200)

    monkeypatch.setattr(storage, "_client", lambda: FakeClient())
    stored = storage.save_bytes(7, b"%PDF-sample", "notes.pdf")
    assert stored.startswith("sb://7/")
    assert storage.is_owned_path(stored, 7) is True
    assert storage.is_owned_path(stored, 8) is False
    assert storage.read_bytes(stored) == b"%PDF-sample"
    storage.delete_stored(stored)
    assert objects == {}
