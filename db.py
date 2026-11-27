"""
Database layer supporting local SQLite (default / tests) and Supabase Data API
(PostgREST over HTTPS when SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are set).
"""
from datetime import datetime, timezone
import json
import os
import sqlite3

import httpx

from config import Config


class DatabaseSetupError(RuntimeError):
    """Raised when Supabase tables have not been created yet."""


class DuplicateUserError(ValueError):
    """Raised when registering an already existing username."""


def is_supabase_enabled():
    return bool(Config.SUPABASE_URL and Config.SUPABASE_SERVICE_ROLE_KEY)


def get_db():
    os.makedirs(os.path.dirname(Config.DATABASE), exist_ok=True)
    conn = sqlite3.connect(Config.DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    interests TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    filepath TEXT NOT NULL,
    subject TEXT DEFAULT 'General',
    topics TEXT DEFAULT '',
    uploaded_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS queries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    sources TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS quiz_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    correct INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
"""


def init_db():
    if is_supabase_enabled():
        return
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


# ------------------------------------------------ Supabase REST client ----

_sb_client_cache = {"key": None, "client": None}


def _sb_client():
    cache_key = (Config.SUPABASE_URL, Config.SUPABASE_SERVICE_ROLE_KEY)
    if _sb_client_cache["client"] is None or _sb_client_cache["key"] != cache_key:
        if _sb_client_cache["client"] is not None:
            _sb_client_cache["client"].close()
        _sb_client_cache["client"] = httpx.Client(
            base_url=f"{Config.SUPABASE_URL}/rest/v1",
            headers={
                "apikey": Config.SUPABASE_SERVICE_ROLE_KEY,
                "Authorization": f"Bearer {Config.SUPABASE_SERVICE_ROLE_KEY}",
                "Content-Type": "application/json",
            },
            timeout=15.0,
        )
        _sb_client_cache["key"] = cache_key
    return _sb_client_cache["client"]


def _sb_request(method, path, *, params=None, json_body=None, headers=None):
    resp = _sb_client().request(method, path, params=params, json=json_body, headers=headers)
    if resp.status_code >= 400:
        body = resp.text
        if resp.status_code == 404 or "PGRST205" in body or "relation" in body and "does not exist" in body:
            raise DatabaseSetupError(
                "Supabase tables are not initialized yet. Run supabase_schema.sql in the Supabase SQL Editor."
            )
        if resp.status_code == 409 or "23505" in body:
            raise DuplicateUserError("Username already taken.")
        raise RuntimeError(f"Supabase error ({resp.status_code}): {body[:300]}")
    return resp


def _sb_count(table, params):
    resp = _sb_request(
        "GET",
        f"/{table}",
        params={**params, "select": "id", "limit": "1"},
        headers={"Prefer": "count=exact"},
    )
    content_range = resp.headers.get("content-range", "")
    if "/" in content_range:
        total = content_range.rsplit("/", 1)[-1]
        if total.isdigit():
            return int(total)
    return 0


# --------------------------------------------------------- repository -----

def get_user_by_username(username):
    if is_supabase_enabled():
        rows = _sb_request("GET", "/users", params={"username": f"eq.{username}", "select": "*", "limit": "1"}).json()
        return rows[0] if rows else None
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_id(user_id):
    if is_supabase_enabled():
        rows = _sb_request(
            "GET", "/users", params={"id": f"eq.{user_id}", "select": "id,username,interests", "limit": "1"}
        ).json()
        return rows[0] if rows else None
    conn = get_db()
    row = conn.execute("SELECT id, username, interests FROM users WHERE id=?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_user(username, password_hash, interests):
    ts = now()
    if is_supabase_enabled():
        rows = _sb_request(
            "POST",
            "/users",
            json_body={"username": username, "password_hash": password_hash, "interests": interests, "created_at": ts},
            headers={"Prefer": "return=representation"},
        ).json()
        return rows[0]
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, interests, created_at) VALUES (?, ?, ?, ?)",
            (username, password_hash, interests, ts),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
        return dict(row)
    except sqlite3.IntegrityError as exc:
        raise DuplicateUserError("Username already taken.") from exc
    finally:
        conn.close()


def create_document(user_id, filename, filepath, subject, topics, chunks):
    ts = now()
    topics_json = json.dumps(topics)
    if is_supabase_enabled():
        rows = _sb_request(
            "POST",
            "/documents",
            json_body={
                "user_id": user_id,
                "filename": filename,
                "filepath": filepath,
                "subject": subject,
                "topics": topics_json,
                "uploaded_at": ts,
            },
            headers={"Prefer": "return=representation"},
        ).json()
        doc = rows[0]
        if chunks:
            # Batch in slices of 500 to stay well within PostgREST payload limits
            for start in range(0, len(chunks), 500):
                batch = [
                    {"document_id": doc["id"], "chunk_index": start + i, "text": c}
                    for i, c in enumerate(chunks[start : start + 500])
                ]
                _sb_request("POST", "/chunks", json_body=batch)
        return doc

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO documents (user_id, filename, filepath, subject, topics, uploaded_at) VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, filename, filepath, subject, topics_json, ts),
    )
    doc_id = cur.lastrowid
    if chunks:
        conn.executemany(
            "INSERT INTO chunks (document_id, chunk_index, text) VALUES (?, ?, ?)",
            [(doc_id, idx, chunk) for idx, chunk in enumerate(chunks)],
        )
    conn.commit()
    row = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    conn.close()
    return dict(row)


def list_documents(user_id):
    if is_supabase_enabled():
        rows = _sb_request(
            "GET",
            "/documents",
            params={"user_id": f"eq.{user_id}", "order": "uploaded_at.desc", "select": "*,chunks(count)"},
        ).json()
        for r in rows:
            counts = r.pop("chunks", None) or []
            r["chunk_count"] = counts[0]["count"] if counts else 0
        return rows

    conn = get_db()
    rows = conn.execute(
        """SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id = d.id) AS chunk_count
           FROM documents d WHERE d.user_id=? ORDER BY d.uploaded_at DESC""",
        (user_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_document_with_chunks(doc_id, user_id):
    if is_supabase_enabled():
        docs = _sb_request(
            "GET",
            "/documents",
            params={"id": f"eq.{doc_id}", "user_id": f"eq.{user_id}", "select": "*", "limit": "1"},
        ).json()
        if not docs:
            return None, []
        chunks = _sb_request(
            "GET",
            "/chunks",
            params={"document_id": f"eq.{doc_id}", "select": "text", "order": "chunk_index.asc"},
        ).json()
        return docs[0], [c["text"] for c in chunks]

    conn = get_db()
    doc = conn.execute("SELECT * FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)).fetchone()
    if not doc:
        conn.close()
        return None, []
    chunk_rows = conn.execute(
        "SELECT text FROM chunks WHERE document_id=? ORDER BY chunk_index ASC", (doc_id,)
    ).fetchall()
    conn.close()
    return dict(doc), [r["text"] for r in chunk_rows]


def delete_document(doc_id, user_id):
    if is_supabase_enabled():
        deleted = _sb_request(
            "DELETE",
            "/documents",
            params={"id": f"eq.{doc_id}", "user_id": f"eq.{user_id}"},
            headers={"Prefer": "return=representation"},
        ).json()
        return deleted[0] if deleted else None

    conn = get_db()
    doc = conn.execute("SELECT * FROM documents WHERE id=? AND user_id=?", (doc_id, user_id)).fetchone()
    if not doc:
        conn.close()
        return None
    conn.execute("DELETE FROM chunks WHERE document_id=?", (doc_id,))
    conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    conn.commit()
    conn.close()
    return dict(doc)


def get_user_chunks(user_id):
    if is_supabase_enabled():
        docs = _sb_request(
            "GET", "/documents", params={"user_id": f"eq.{user_id}", "select": "id,filename"}
        ).json()
        if not docs:
            return []
        doc_names = {d["id"]: d["filename"] for d in docs}
        records = []
        doc_ids = list(doc_names.keys())
        for i in range(0, len(doc_ids), 100):
            batch_ids = ",".join(str(x) for x in doc_ids[i : i + 100])
            offset = 0
            while True:
                rows = _sb_request(
                    "GET",
                    "/chunks",
                    params={
                        "document_id": f"in.({batch_ids})",
                        "select": "document_id,chunk_index,text",
                        "order": "document_id.asc,chunk_index.asc",
                        "limit": "1000",
                        "offset": str(offset),
                    },
                ).json()
                for r in rows:
                    records.append({
                        "text": r["text"],
                        "doc_id": r["document_id"],
                        "doc_name": doc_names.get(r["document_id"], ""),
                        "chunk_index": r["chunk_index"],
                    })
                if len(rows) < 1000:
                    break
                offset += 1000
        return records

    conn = get_db()
    rows = conn.execute(
        """SELECT c.text, c.chunk_index, d.id as doc_id, d.filename as doc_name
           FROM chunks c JOIN documents d ON c.document_id = d.id
           WHERE d.user_id = ?""",
        (user_id,),
    ).fetchall()
    conn.close()
    return [
        {"text": r["text"], "doc_id": r["doc_id"], "doc_name": r["doc_name"], "chunk_index": r["chunk_index"]}
        for r in rows
    ]


def create_query(user_id, question, answer, source_names):
    ts = now()
    sources_json = json.dumps(source_names)
    if is_supabase_enabled():
        rows = _sb_request(
            "POST",
            "/queries",
            json_body={
                "user_id": user_id,
                "question": question,
                "answer": answer,
                "sources": sources_json,
                "created_at": ts,
            },
            headers={"Prefer": "return=representation"},
        ).json()
        return {"id": rows[0]["id"], "created_at": rows[0]["created_at"]}

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO queries (user_id, question, answer, sources, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, question, answer, sources_json, ts),
    )
    conn.commit()
    created = conn.execute("SELECT id, created_at FROM queries WHERE id=?", (cur.lastrowid,)).fetchone()
    conn.close()
    return {"id": created["id"], "created_at": created["created_at"]}


def get_query_history(user_id, limit=10):
    if is_supabase_enabled():
        return _sb_request(
            "GET",
            "/queries",
            params={"user_id": f"eq.{user_id}", "order": "created_at.desc", "limit": str(limit), "select": "*"},
        ).json()

    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM queries WHERE user_id=? ORDER BY created_at DESC LIMIT ?", (user_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def record_quiz_results(user_id, entries):
    """entries: list of (subject, topic, correct_int) tuples."""
    if not entries:
        return
    ts = now()
    if is_supabase_enabled():
        payload = [
            {"user_id": user_id, "subject": subj, "topic": topic, "correct": correct, "created_at": ts}
            for subj, topic, correct in entries
        ]
        _sb_request("POST", "/quiz_results", json_body=payload)
        return

    conn = get_db()
    conn.executemany(
        "INSERT INTO quiz_results (user_id, subject, topic, correct, created_at) VALUES (?, ?, ?, ?, ?)",
        [(user_id, subj, topic, correct, ts) for subj, topic, correct in entries],
    )
    conn.commit()
    conn.close()


def get_quiz_results(user_id):
    if is_supabase_enabled():
        return _sb_request(
            "GET",
            "/quiz_results",
            params={"user_id": f"eq.{user_id}", "select": "subject,topic,correct"},
        ).json()

    conn = get_db()
    rows = conn.execute(
        "SELECT subject, topic, correct FROM quiz_results WHERE user_id=?", (user_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_dashboard_stats(user_id):
    if is_supabase_enabled():
        doc_count = _sb_count("documents", {"user_id": f"eq.{user_id}"})
        query_count = _sb_count("queries", {"user_id": f"eq.{user_id}"})
        quiz_rows = get_quiz_results(user_id)
        recent_docs = _sb_request(
            "GET",
            "/documents",
            params={"user_id": f"eq.{user_id}", "order": "uploaded_at.desc", "limit": "5", "select": "*"},
        ).json()
        return {
            "doc_count": doc_count,
            "query_count": query_count,
            "quiz_rows": quiz_rows,
            "recent_documents": recent_docs,
        }

    conn = get_db()
    doc_count = conn.execute("SELECT COUNT(*) c FROM documents WHERE user_id=?", (user_id,)).fetchone()["c"]
    query_count = conn.execute("SELECT COUNT(*) c FROM queries WHERE user_id=?", (user_id,)).fetchone()["c"]
    quiz_rows = [
        dict(r)
        for r in conn.execute("SELECT subject, topic, correct FROM quiz_results WHERE user_id=?", (user_id,)).fetchall()
    ]
    recent_docs = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM documents WHERE user_id=? ORDER BY uploaded_at DESC LIMIT 5", (user_id,)
        ).fetchall()
    ]
    conn.close()
    return {
        "doc_count": doc_count,
        "query_count": query_count,
        "quiz_rows": quiz_rows,
        "recent_documents": recent_docs,
    }
