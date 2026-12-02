import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_env(path):
    """Minimal .env reader (KEY=VALUE lines); real environment variables win."""
    if os.environ.get("ALIP_TESTING") == "1" or not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env(os.path.join(BASE_DIR, ".env"))


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    DATABASE = os.environ.get("ALIP_DATABASE", os.path.join(BASE_DIR, "instance", "app.db"))
    # Set DATABASE_URL to your Supabase PostgreSQL Pooler URI on Render to persist the 20-table DB.
    DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
    UPLOAD_FOLDER = os.environ.get("ALIP_UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))

    # Optional Supabase Storage for uploaded study materials (prevents file loss on Render ephemeral disk).
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    SUPABASE_BUCKET = os.environ.get("SUPABASE_BUCKET", "alip-materials").strip() or "alip-materials"

    # Frontend URL(s) for CORS when hosted separately (comma-separated, e.g. https://alip-frontend.onrender.com).
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "").strip().rstrip("/")

    # Legacy Flask app (python app.py) still uses these two.
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB

    # ALIP upload rules: study materials (notes, scans, photos of handwritten pages), syllabi and timetables.
    MATERIAL_EXTENSIONS = {"pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"}
    TIMETABLE_EXTENSIONS = {"pdf", "docx", "txt", "png", "jpg", "jpeg", "webp"}
    SYLLABUS_EXTENSIONS = {"pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"}
    MAX_UPLOAD_BYTES = _int("MAX_UPLOAD_MB", 20) * 1024 * 1024
    MAX_FILES_PER_UPLOAD = 10

    # LLM priority: Gemini Flash -> Groq -> Anthropic -> built-in offline extractive/heuristic engines.
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
    GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")

    # Session cookie: set COOKIE_SECURE=1 when served over HTTPS.
    COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
