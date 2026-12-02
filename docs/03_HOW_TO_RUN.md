# How to run

Needs Python 3.11+ and Node 20+.

## Quick start (Windows)

```bat
run.bat
```

`run.bat` creates the virtual environment and installs packages when needed, then opens two windows:

| Window | What | URL |
|---|---|---|
| backend | FastAPI JSON API (`backend/main.py`) | http://localhost:8301/api/health (docs at `/api/docs`) |
| frontend | Vite dev server (React) | http://localhost:5301 |

## Manual start

```bat
python -m venv venv
venv\Scripts\python -m pip install -r backend\requirements.txt
venv\Scripts\python -m uvicorn backend.main:app --port 8301

cd frontend
npm install
npm run dev
```

The database (`instance/app.db`) is created and migrated automatically on start. Existing databases from the
earlier version are upgraded in place; old uploads appear as unassigned materials.

## Configuration (`.env`)

Copy `.env.example` to `.env`. Important settings:

| Key | Purpose |
|---|---|
| `SECRET_KEY` | Signs the login cookie. Use a long random value outside local development. |
| `COOKIE_SECURE` | `1` when served over HTTPS. |
| `MAX_UPLOAD_MB` | Per-file upload limit (default 20). |
| `ANTHROPIC_API_KEY` | Optional. Enables Claude-written lessons/tutor answers and AI parsing. Without it ALIP works fully offline. |
| `ANTHROPIC_MODEL` | Optional model override (default `claude-opus-5-5`). |

`GET /api/health` reports whether the AI model and OCR are available.

## Production

```bat
cd frontend && npm run build
cd .. && venv\Scripts\python -m uvicorn backend.main:app --host 0.0.0.0 --port 8301
```

When `frontend/dist` exists the backend also serves the built frontend, so one process serves the whole app at
port 8301. Put it behind HTTPS (and set `COOKIE_SECURE=1`) for any real deployment.

## Original Flask interface - port 5000 (kept)

```bat
venv\Scripts\python app.py
```

## Checks

```bat
venv\Scripts\python -m pytest -q          :: backend test suite
cd frontend && npm run build              :: type-check + production build
```
