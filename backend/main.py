"""
Thin JSON API for the React frontend.

It reuses the existing Flask project code (db.py, config.py, utils/*, and the RAG-index helper in app.py)
and exposes the same operations that the Flask routes perform. Supports both local SQLite and
Supabase Data API, plus Gemini Flash -> Groq -> Anthropic -> offline TF-IDF fallback.

Run from the project root:  python -m uvicorn backend.main:app --port 8301
"""
from collections import defaultdict
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from starlette.middleware.sessions import SessionMiddleware  # noqa: E402
from werkzeug.security import check_password_hash, generate_password_hash  # noqa: E402
from werkzeug.utils import secure_filename  # noqa: E402

from config import Config  # noqa: E402
import db  # noqa: E402
from utils.quiz_generator import generate_quiz  # noqa: E402
from utils.text_extraction import allowed_file, chunk_text, clean_text, extract_text, extract_topics  # noqa: E402
import app as legacy  # noqa: E402  (reuses get_engine_for_user + the per-user RAG cache)

FRONTEND_PORT = os.environ.get("FRONTEND_PORT", "5301")
SESSION_MAX_AGE = 60 * 60 * 24 * 7

allowed_origins = [f"http://localhost:{FRONTEND_PORT}", f"http://127.0.0.1:{FRONTEND_PORT}"]
if Config.FRONTEND_URL:
    for origin in Config.FRONTEND_URL.split(","):
        origin = origin.strip().rstrip("/")
        if origin and origin not in allowed_origins:
            allowed_origins.append(origin)

cross_site_https = Config.FRONTEND_URL.startswith("https://")

api = FastAPI(
    title="Adaptive Learning Intelligence Platform API",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
api.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
api.add_middleware(
    SessionMiddleware,
    secret_key=Config.SECRET_KEY,
    session_cookie="alip_session",
    same_site="none" if cross_site_https else "lax",
    https_only=cross_site_https,
    max_age=SESSION_MAX_AGE,
)
app = api  # uvicorn backend.main:app

if not db.is_supabase_enabled():
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
db.init_db()

# user_id -> {"doc_name": str, "questions": [...]}  (Flask keeps this in the cookie session)
_active_quizzes = {}


@api.exception_handler(db.DatabaseSetupError)
def handle_db_setup_error(_request: Request, exc: db.DatabaseSetupError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


# ------------------------------------------------------------ helpers -----

def _token_serializer():
    return URLSafeTimedSerializer(Config.SECRET_KEY, salt="alip-bearer-auth")


def _issue_token(user_row):
    return _token_serializer().dumps({"id": user_row["id"], "username": user_row["username"]})


def _extract_auth_user(request: Request):
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if not token:
            return None
        try:
            data = _token_serializer().loads(token, max_age=SESSION_MAX_AGE)
            if isinstance(data, dict) and data.get("id"):
                return {"id": data["id"], "username": data.get("username", "")}
        except (BadSignature, SignatureExpired):
            return None
        return None

    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return {"id": user_id, "username": request.session.get("username", "")}


def current_user(request: Request):
    user = _extract_auth_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Please log in to continue.")
    return user


def _subject_scores(rows):
    scores = defaultdict(lambda: {"correct": 0, "total": 0})
    for row in rows:
        scores[row["subject"]]["total"] += 1
        scores[row["subject"]]["correct"] += row["correct"]
    return scores


def _doc_dict(row, chunk_count=None):
    d = dict(row)
    d.pop("filepath", None)
    d["topics"] = json.loads(d["topics"]) if d.get("topics") else []
    if chunk_count is not None:
        d["chunk_count"] = chunk_count
    elif "chunk_count" in d and d["chunk_count"] is None:
        d.pop("chunk_count")
    return d


# ------------------------------------------------------------- schemas ----

class RegisterBody(BaseModel):
    username: str = ""
    password: str = ""
    interests: str = ""


class LoginBody(BaseModel):
    username: str = ""
    password: str = ""


class AskBody(BaseModel):
    question: str = ""


class QuizGenerateBody(BaseModel):
    doc_id: int


class QuizSubmitBody(BaseModel):
    # answers[i] = chosen option index for question i, or null when left blank
    answers: list[int | None] = []


# ---------------------------------------------------------------- misc ----

@api.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_enabled": bool(Config.GEMINI_API_KEY or Config.GROQ_API_KEY or Config.ANTHROPIC_API_KEY),
    }


# ---------------------------------------------------------------- auth ----

@api.post("/api/auth/register", status_code=201)
def register(body: RegisterBody):
    username = body.username.strip()
    if not username or not body.password:
        raise HTTPException(status_code=400, detail="Username and password are required.")
    if db.get_user_by_username(username):
        raise HTTPException(status_code=409, detail="Username already taken.")
    try:
        db.create_user(username, generate_password_hash(body.password), body.interests.strip())
    except db.DuplicateUserError:
        raise HTTPException(status_code=409, detail="Username already taken.")
    return {"message": "Account created. Please log in."}


@api.post("/api/auth/login")
def login(body: LoginBody, request: Request):
    user = db.get_user_by_username(body.username.strip())
    if not (user and check_password_hash(user["password_hash"], body.password)):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    request.session["user_id"] = user["id"]
    request.session["username"] = user["username"]
    return {
        "id": user["id"],
        "username": user["username"],
        "interests": user["interests"] or "",
        "token": _issue_token(user),
    }


@api.post("/api/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out successfully."}


@api.get("/api/auth/me")
def me(request: Request):
    """The signed-in user, or null (HTTP 200) when nobody is signed in, so the app can check quietly on load."""
    auth_user = _extract_auth_user(request)
    if not auth_user:
        return None
    row = db.get_user_by_id(auth_user["id"])
    if not row:
        request.session.clear()
        return None
    return {"id": row["id"], "username": row["username"], "interests": row["interests"] or ""}


# ----------------------------------------------------------- dashboard ----

@api.get("/api/dashboard")
def dashboard(user=Depends(current_user)):
    stats = db.get_dashboard_stats(user["id"])
    performance = [
        {"subject": subj, "accuracy": round(100 * d["correct"] / d["total"], 1) if d["total"] else 0, "attempts": d["total"]}
        for subj, d in _subject_scores(stats["quiz_rows"]).items()
    ]
    return {
        "username": user["username"],
        "doc_count": stats["doc_count"],
        "query_count": stats["query_count"],
        "quiz_attempts": len(stats["quiz_rows"]),
        "performance": performance,
        "documents": [_doc_dict(r) for r in stats["recent_documents"]],
    }


# ----------------------------------------------------------- documents ----

@api.get("/api/documents")
def list_documents(user=Depends(current_user)):
    rows = db.list_documents(user["id"])
    return [_doc_dict(r, r.get("chunk_count", 0)) for r in rows]


@api.post("/api/documents", status_code=201)
async def upload_document(
    document: UploadFile = File(...),
    subject: str = Form(""),
    user=Depends(current_user),
):
    if not document.filename:
        raise HTTPException(status_code=400, detail="Please choose a file to upload.")
    if not allowed_file(document.filename, Config.ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Unsupported file type. Please upload PDF, DOCX, or TXT.")
    content = await document.read()
    if len(content) > Config.MAX_CONTENT_LENGTH:
        raise HTTPException(status_code=413, detail="File is too large. The limit is 16 MB.")

    subject = subject.strip() or "General"
    filename = secure_filename(document.filename)

    if db.is_supabase_enabled():
        ext = os.path.splitext(filename)[1]
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            raw_text = clean_text(extract_text(tmp_path))
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
        filepath = ""
    else:
        user_dir = os.path.join(Config.UPLOAD_FOLDER, str(user["id"]))
        os.makedirs(user_dir, exist_ok=True)
        filepath = os.path.join(user_dir, filename)
        with open(filepath, "wb") as f:
            f.write(content)
        raw_text = clean_text(extract_text(filepath))

    topics = extract_topics(raw_text)
    chunks = chunk_text(raw_text)

    row = db.create_document(user["id"], filename, filepath, subject, topics, chunks)
    legacy.get_engine_for_user(user["id"])  # refresh RAG index
    return {
        "document": _doc_dict(row, len(chunks)),
        "topics_count": len(topics),
        "chunks_count": len(chunks),
        "warning": None if chunks else "Could not extract any readable text from that file.",
    }


@api.delete("/api/documents/{doc_id}")
def delete_document(doc_id: int, user=Depends(current_user)):
    doc = db.delete_document(doc_id, user["id"])
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.get("filepath"):
        try:
            os.remove(doc["filepath"])
        except OSError:
            pass
    legacy.get_engine_for_user(user["id"])
    return {"message": "Document removed."}


# ------------------------------------------------------------ ask / RAG ---

@api.post("/api/ask")
def ask(body: AskBody, user=Depends(current_user)):
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Please type a question.")
    engine = legacy._rag_cache.get(user["id"]) or legacy.get_engine_for_user(user["id"])
    answer, sources, provider = engine.generate_answer_with_provider(
        question,
        gemini_api_key=Config.GEMINI_API_KEY or None,
        groq_api_key=Config.GROQ_API_KEY or None,
        anthropic_api_key=Config.ANTHROPIC_API_KEY or None,
    )

    created = db.create_query(user["id"], question, answer, [s["doc_name"] for s in sources])
    return {
        "id": created["id"],
        "question": question,
        "answer": answer,
        "sources": sources,
        "created_at": created["created_at"],
        "llm_enabled": provider is not None,
        "llm_provider": provider,
    }


@api.get("/api/ask/history")
def ask_history(user=Depends(current_user)):
    rows = db.get_query_history(user["id"], limit=10)
    out = []
    for r in rows:
        d = dict(r)
        d["sources"] = json.loads(d["sources"]) if d.get("sources") else []
        out.append(d)
    return out


# ---------------------------------------------------------------- quiz ----

@api.post("/api/quiz/generate")
def quiz_generate(body: QuizGenerateBody, user=Depends(current_user)):
    doc, chunk_texts = db.get_document_with_chunks(body.doc_id, user["id"])
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    questions = generate_quiz(chunk_texts, num_questions=5, subject=doc["subject"])
    if not questions:
        raise HTTPException(
            status_code=422,
            detail="Not enough content in this document to build a quiz yet. Try a longer document.",
        )
    _active_quizzes[user["id"]] = {"doc_name": doc["filename"], "questions": questions}
    return {
        "doc_id": doc["id"],
        "doc_name": doc["filename"],
        "subject": doc["subject"],
        # answer_index stays on the server until the quiz is graded
        "questions": [{"question": q["question"], "options": q["options"], "topic": q["topic"]} for q in questions],
    }


@api.post("/api/quiz/submit")
def quiz_submit(body: QuizSubmitBody, user=Depends(current_user)):
    active = _active_quizzes.get(user["id"])
    if not active:
        raise HTTPException(status_code=409, detail="No active quiz. Generate a quiz from one of your documents first.")
    questions = active["questions"]

    correct_count = 0
    results = []
    entries = []
    for i, q in enumerate(questions):
        selected = body.answers[i] if i < len(body.answers) else None
        is_correct = selected is not None and selected == q["answer_index"]
        if is_correct:
            correct_count += 1
        entries.append((q["subject"], q["topic"], 1 if is_correct else 0))
        results.append({**q, "selected": selected, "is_correct": is_correct})
    db.record_quiz_results(user["id"], entries)
    _active_quizzes.pop(user["id"], None)

    return {
        "doc_name": active["doc_name"],
        "correct": correct_count,
        "total": len(questions),
        "score_pct": round(100 * correct_count / len(questions), 1) if questions else 0,
        "results": results,
    }


# ------------------------------------------------------------- roadmap ----

@api.get("/api/roadmap")
def roadmap(user=Depends(current_user)):
    rows = db.get_quiz_results(user["id"])

    topic_stats = defaultdict(lambda: {"correct": 0, "total": 0, "subject": "General"})
    for r in rows:
        stats = topic_stats[r["topic"]]
        stats["total"] += 1
        stats["correct"] += r["correct"]
        stats["subject"] = r["subject"]

    items = []
    for topic, stats in topic_stats.items():
        accuracy = 100 * stats["correct"] / stats["total"]
        priority = "High" if accuracy < 50 else "Medium" if accuracy < 80 else "Low"
        items.append(
            {
                "topic": topic,
                "subject": stats["subject"],
                "accuracy": round(accuracy, 1),
                "attempts": stats["total"],
                "priority": priority,
            }
        )
    order = {"High": 0, "Medium": 1, "Low": 2}
    items.sort(key=lambda x: (order[x["priority"]], x["accuracy"]))
    return items
