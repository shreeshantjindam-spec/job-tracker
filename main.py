from fastapi.responses import FileResponse
import hashlib
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

app = FastAPI()
bearer = HTTPBearer()


@contextmanager
def get_db():
    conn = sqlite3.connect("jobs.db")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


with get_db() as db:
    db.execute("""CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company TEXT NOT NULL,
        role TEXT NOT NULL,
        status TEXT NOT NULL,
        applied_on TEXT,
        link TEXT,
        notes TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        expires_at TEXT NOT NULL)""")
    columns = [c["name"] for c in db.execute("PRAGMA table_info(applications)")]
    if "user_id" not in columns:
        db.execute("ALTER TABLE applications ADD COLUMN user_id INTEGER")


class Application(BaseModel):
    company: str
    role: str
    status: str = "applied"
    applied_on: Optional[date] = None
    link: Optional[str] = None
    notes: Optional[str] = None


class ApplicationUpdate(BaseModel):
    company: Optional[str] = None
    role: Optional[str] = None
    status: Optional[str] = None
    applied_on: Optional[date] = None
    link: Optional[str] = None
    notes: Optional[str] = None


class User(BaseModel):
    username: str = Field(min_length=3)
    password: str = Field(min_length=8)


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password, stored):
    salt, digest = stored.split(":")
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600000)
    return secrets.compare_digest(check.hex(), digest)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)):
    with get_db() as db:
        row = db.execute(
            "SELECT user_id FROM sessions "
            "WHERE token_hash = ? AND expires_at > datetime('now')",
            (hash_token(creds.credentials),),
        ).fetchone()
    if row is None:
        raise HTTPException(401, "Invalid or expired token")
    return row["user_id"]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/register", status_code=201)
def register(user: User):
    try:
        with get_db() as db:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (user.username, hash_password(user.password)),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Username already taken")
    return {"username": user.username}


@app.post("/login")
def login(user: User):
    with get_db() as db:
        row = db.execute(
            "SELECT * FROM users WHERE username = ?", (user.username,)
        ).fetchone()
        if row is None or not verify_password(user.password, row["password_hash"]):
            raise HTTPException(401, "Wrong username or password")
        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, datetime('now', '+1 day'))",
            (hash_token(token), row["id"]),
        )
    return {"token": token}


@app.post("/applications", status_code=201)
def create(item: Application, user_id: int = Depends(current_user)):
    data = item.model_dump(mode="json")
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO applications "
            "(company, role, status, applied_on, link, notes, user_id) "
            "VALUES (:company, :role, :status, :applied_on, :link, :notes, :user_id)",
            {**data, "user_id": user_id},
        )
    return {"id": cur.lastrowid, **data}


@app.get("/applications")
def list_all(status: Optional[str] = None, user_id: int = Depends(current_user)):
    query = "SELECT * FROM applications WHERE user_id = ?"
    params = [user_id]
    if status:
        query += " AND status = ?"
        params.append(status)
    with get_db() as db:
        return [dict(row) for row in db.execute(query, params)]


@app.patch("/applications/{app_id}")
def update(app_id: int, item: ApplicationUpdate, user_id: int = Depends(current_user)):
    data = item.model_dump(mode="json", exclude_none=True)
    if not data:
        raise HTTPException(400, "Nothing to update")
    fields = ", ".join(f"{key} = ?" for key in data)
    with get_db() as db:
        cur = db.execute(
            f"UPDATE applications SET {fields} WHERE id = ? AND user_id = ?",
            (*data.values(), app_id, user_id),
        )
    if cur.rowcount == 0:
        raise HTTPException(404, "Application not found")
    return {"id": app_id, **data}


@app.delete("/applications/{app_id}")
def delete(app_id: int, user_id: int = Depends(current_user)):
    with get_db() as db:
        cur = db.execute(
            "DELETE FROM applications WHERE id = ? AND user_id = ?",
            (app_id, user_id),
        )
    if cur.rowcount == 0:
        raise HTTPException(404, "Application not found")
    return {"deleted": app_id}
@app.get("/", include_in_schema=False)
def home():
    return FileResponse("index.html")