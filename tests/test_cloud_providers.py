from fastapi.testclient import TestClient

from backend.main import app as api_app
from config import Config
import db
from utils.rag_engine import RAGEngine


def _sample_engine():
    e = RAGEngine()
    e.build_index([
        {"text": "Stacks follow the LIFO principle with push and pop operations.", "doc_id": 1, "doc_name": "ds.txt", "chunk_index": 0},
        {"text": "Queues follow the FIFO principle with enqueue and dequeue operations.", "doc_id": 1, "doc_name": "ds.txt", "chunk_index": 1},
    ])
    return e


def test_gemini_primary_used_first(monkeypatch):
    e = _sample_engine()
    called = []
    monkeypatch.setattr(e, "_gemini_answer", lambda prompt, key: (called.append("gemini"), "Gemini answer")[1])
    monkeypatch.setattr(e, "_groq_answer", lambda prompt, key: (called.append("groq"), "Groq answer")[1])
    answer, src, provider = e.generate_answer_with_provider(
        "What is LIFO?", gemini_api_key="g", groq_api_key="q"
    )
    assert answer == "Gemini answer" and provider == "gemini" and called == ["gemini"] and src


def test_gemini_failure_falls_back_to_groq(monkeypatch):
    e = _sample_engine()
    monkeypatch.setattr(e, "_gemini_answer", lambda prompt, key: None)
    monkeypatch.setattr(e, "_groq_answer", lambda prompt, key: "Groq fallback answer")
    answer, src, provider = e.generate_answer_with_provider(
        "What is LIFO?", gemini_api_key="g", groq_api_key="q"
    )
    assert answer == "Groq fallback answer" and provider == "groq" and src


def test_both_llms_fail_falls_back_to_extractive(monkeypatch):
    e = _sample_engine()
    monkeypatch.setattr(e, "_gemini_answer", lambda prompt, key: None)
    monkeypatch.setattr(e, "_groq_answer", lambda prompt, key: None)
    answer, src, provider = e.generate_answer_with_provider(
        "What is LIFO?", gemini_api_key="g", groq_api_key="q"
    )
    assert provider is None and "LIFO" in answer and src


def test_no_retrieved_chunks_skips_llm_calls(monkeypatch):
    e = _sample_engine()
    monkeypatch.setattr(e, "_gemini_answer", lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not call")))
    monkeypatch.setattr(e, "_groq_answer", lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not call")))
    answer, src, provider = e.generate_answer_with_provider(
        "quantum entanglement", gemini_api_key="g", groq_api_key="q"
    )
    assert provider is None and src == [] and answer.startswith("No relevant content")


def test_bearer_token_auth_works_without_cookies(client):
    client.post("/api/auth/register", json={"username": "bearer_u", "password": "pw"})
    login = client.post("/api/auth/login", json={"username": "bearer_u", "password": "pw"})
    token = login.json()["token"]
    assert token

    with TestClient(api_app) as fresh:
        assert fresh.get("/api/dashboard").status_code == 401
        r = fresh.get("/api/dashboard", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200 and r.json()["username"] == "bearer_u"
        assert fresh.get("/api/dashboard", headers={"Authorization": "Bearer bad.token.value"}).status_code == 401


def test_supabase_missing_tables_returns_503(monkeypatch):
    monkeypatch.setattr(Config, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(Config, "SUPABASE_SERVICE_ROLE_KEY", "srv_key")

    def fake_request(method, path, **kwargs):
        raise db.DatabaseSetupError("Run supabase_schema.sql")

    monkeypatch.setattr(db, "_sb_request", fake_request)
    with TestClient(api_app) as c:
        r = c.post("/api/auth/login", json={"username": "x", "password": "y"})
        assert r.status_code == 503 and "supabase_schema.sql" in r.json()["detail"]


def test_supabase_repository_roundtrip_mocked(monkeypatch):
    monkeypatch.setattr(Config, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(Config, "SUPABASE_SERVICE_ROLE_KEY", "srv_key")

    calls = []

    class FakeResp:
        def __init__(self, data, headers=None):
            self._data = data
            self.headers = headers or {}
            self.status_code = 200
            self.text = ""

        def json(self):
            return self._data

    def fake_sb_request(method, path, *, params=None, json_body=None, headers=None):
        calls.append((method, path, params, json_body))
        if method == "POST" and path == "/documents":
            return FakeResp([{"id": 10, "user_id": 1, "filename": "a.txt", "filepath": "", "subject": "S", "topics": '["T"]', "uploaded_at": "now"}])
        if method == "POST" and path == "/chunks":
            return FakeResp([])
        if method == "GET" and path == "/documents":
            return FakeResp([{"id": 10, "user_id": 1, "filename": "a.txt", "subject": "S", "topics": '["T"]', "uploaded_at": "now", "chunks": [{"count": 2}]}])
        if method == "GET" and path == "/chunks":
            return FakeResp([
                {"document_id": 10, "chunk_index": 0, "text": "chunk 0"},
                {"document_id": 10, "chunk_index": 1, "text": "chunk 1"},
            ])
        return FakeResp([])

    monkeypatch.setattr(db, "_sb_request", fake_sb_request)
    doc = db.create_document(1, "a.txt", "", "S", ["T"], ["chunk 0", "chunk 1"])
    assert doc["id"] == 10
    docs = db.list_documents(1)
    assert docs[0]["chunk_count"] == 2
    chunks = db.get_user_chunks(1)
    assert [c["doc_name"] for c in chunks] == ["a.txt", "a.txt"]
    assert any(c[1] == "/chunks" and c[0] == "POST" and len(c[3]) == 2 for c in calls)
