import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    DATABASE = os.environ.get("ALIP_DATABASE", os.path.join(BASE_DIR, "instance", "app.db"))
    UPLOAD_FOLDER = os.environ.get("ALIP_UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))

    # Legacy Flask app (python app.py) still uses these two.
    ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB

    # ALIP upload rules: study materials (notes, scans, photos of handwritten pages), syllabi and timetables.
    MATERIAL_EXTENSIONS = {"pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"}
    TIMETABLE_EXTENSIONS = {"pdf", "docx", "txt", "png", "jpg", "jpeg", "webp"}
    SYLLABUS_EXTENSIONS = {"pdf", "docx", "txt", "md", "png", "jpg", "jpeg", "webp"}
    MAX_UPLOAD_BYTES = _int("MAX_UPLOAD_MB", 20) * 1024 * 1024
    MAX_FILES_PER_UPLOAD = 10

    # Optional: set ANTHROPIC_API_KEY to enable Claude-written lessons, tutor answers, OCR fallback and
    # structured parsing. Without it every feature still works using the offline (extractive / heuristic) engines.
    ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
    ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")

    # Session cookie: set COOKIE_SECURE=1 when served over HTTPS.
    COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
