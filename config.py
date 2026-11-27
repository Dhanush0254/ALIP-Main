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


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    DATABASE = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "instance", "app.db"))
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB

    # Supabase Data API (PostgREST). When set, replaces local SQLite + disk uploads.
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    SUPABASE_SERVICE_ROLE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()

    # Frontend URL for CORS (e.g. https://alip-frontend.onrender.com)
    FRONTEND_URL = os.environ.get("FRONTEND_URL", "").strip().rstrip("/")

    # LLM API keys (priority: Gemini Flash -> Groq -> Anthropic -> offline TF-IDF extractive fallback)
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
