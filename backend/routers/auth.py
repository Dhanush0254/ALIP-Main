import json
import re
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from werkzeug.security import check_password_hash, generate_password_hash

from backend.database import now_iso
from backend.deps import current_user, extract_auth_user, get_conn, issue_token
from backend.services import planner

router = APIRouter(prefix="/api", tags=["auth & settings"])

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")

# Simple in-process login throttle: 8 failed attempts per username+IP in 10 minutes.
_failures: dict[str, deque] = defaultdict(deque)
WINDOW, MAX_FAILS = 600, 8


def _throttled(key):
    q = _failures[key]
    cutoff = time.time() - WINDOW
    while q and q[0] < cutoff:
        q.popleft()
    return len(q) >= MAX_FAILS


def _user_payload(row):
    return {"id": row["id"], "username": row["username"], "display_name": row["display_name"] or "",
            "interests": row["interests"] or ""}


class RegisterBody(BaseModel):
    username: str = ""
    password: str = ""
    display_name: str = Field("", max_length=60)
    interests: str = Field("", max_length=300)


class LoginBody(BaseModel):
    username: str = Field("", max_length=64)
    password: str = Field("", max_length=256)


class ProfileBody(BaseModel):
    display_name: str = Field("", max_length=60)
    interests: str = Field("", max_length=300)


class PasswordBody(BaseModel):
    current_password: str = Field(..., max_length=256)
    new_password: str = Field(..., max_length=256)


def validate_password(pw):
    if len(pw) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    if not (re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)):
        raise HTTPException(status_code=400, detail="Password must contain at least one letter and one number.")


@router.post("/auth/register", status_code=201)
def register(body: RegisterBody, conn=Depends(get_conn)):
    username = body.username.strip()
    if not username or not body.password:
        raise HTTPException(status_code=400, detail="Username and password are required.")
    if not USERNAME_RE.match(username):
        raise HTTPException(status_code=400, detail="Username must be 3-32 characters: letters, numbers, _ . -")
    validate_password(body.password)
    if conn.execute("SELECT id FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone():
        raise HTTPException(status_code=409, detail="Username already taken.")
    conn.execute(
        "INSERT INTO users (username, password_hash, interests, display_name, created_at) VALUES (?,?,?,?,?)",
        (username, generate_password_hash(body.password), body.interests.strip(), body.display_name.strip(), now_iso()),
    )
    conn.commit()
    return {"message": "Account created. Please log in."}


@router.post("/auth/login")
def login(body: LoginBody, request: Request, conn=Depends(get_conn)):
    key = f"{body.username.strip().lower()}|{request.client.host if request.client else ''}"
    if _throttled(key):
        raise HTTPException(status_code=429, detail="Too many failed attempts. Wait a few minutes and try again.")
    user = conn.execute("SELECT * FROM users WHERE LOWER(username) = LOWER(?)", (body.username.strip(),)).fetchone()
    if not (user and check_password_hash(user["password_hash"], body.password)):
        _failures[key].append(time.time())
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    _failures.pop(key, None)
    request.session.clear()
    request.session["user_id"] = user["id"]
    request.session["username"] = user["username"]
    return {**_user_payload(user), "token": issue_token(user)}


@router.post("/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out successfully."}


@router.get("/auth/me")
def me(request: Request, conn=Depends(get_conn)):
    """The signed-in user, or null (HTTP 200) when nobody is signed in."""
    auth_user = extract_auth_user(request)
    if not auth_user:
        return None
    row = conn.execute("SELECT * FROM users WHERE id = ?", (auth_user["id"],)).fetchone()
    if not row:
        request.session.clear()
        return None
    return _user_payload(row)


@router.patch("/auth/profile")
def update_profile(body: ProfileBody, user=Depends(current_user), conn=Depends(get_conn)):
    conn.execute("UPDATE users SET display_name = ?, interests = ? WHERE id = ?",
                 (body.display_name.strip(), body.interests.strip(), user["id"]))
    conn.commit()
    return _user_payload(conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())


@router.post("/auth/password")
def change_password(body: PasswordBody, user=Depends(current_user), conn=Depends(get_conn)):
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
    if not check_password_hash(row["password_hash"], body.current_password):
        raise HTTPException(status_code=400, detail="Your current password is incorrect.")
    validate_password(body.new_password)
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(body.new_password), user["id"]))
    conn.commit()
    return {"message": "Password updated."}


# ------------------------------------------------------- study preferences

class PreferencesBody(BaseModel):
    weekday_minutes: list[int] = Field(..., min_length=7, max_length=7)
    preferred_time: str = Field("evening", pattern="^(morning|afternoon|evening|night)$")
    session_minutes: int = Field(45, ge=10, le=180)
    max_tasks: int = Field(5, ge=1, le=12)
    revision_intervals: list[int] = Field([1, 3, 7, 14, 30], min_length=2, max_length=8)
    goal: str = Field("", max_length=300)

    @field_validator("weekday_minutes")
    @classmethod
    def _minutes(cls, v):
        if any(m < 0 or m > 720 for m in v):
            raise ValueError("Daily study time must be between 0 and 720 minutes.")
        return v

    @field_validator("revision_intervals")
    @classmethod
    def _intervals(cls, v):
        if any(d < 1 or d > 180 for d in v) or v != sorted(v):
            raise ValueError("Revision intervals must be increasing numbers of days between 1 and 180.")
        return v


@router.get("/preferences")
def get_preferences(user=Depends(current_user), conn=Depends(get_conn)):
    return planner.get_prefs(conn, user["id"])


@router.put("/preferences")
def put_preferences(body: PreferencesBody, user=Depends(current_user), conn=Depends(get_conn)):
    planner.get_prefs(conn, user["id"])
    conn.execute(
        "UPDATE study_preferences SET weekday_minutes=?, preferred_time=?, session_minutes=?, max_tasks=?, "
        "revision_intervals=?, goal=?, updated_at=? WHERE user_id=?",
        (json.dumps(body.weekday_minutes), body.preferred_time, body.session_minutes, body.max_tasks,
         json.dumps(body.revision_intervals), body.goal.strip(), now_iso(), user["id"]),
    )
    conn.commit()
    return planner.get_prefs(conn, user["id"])
