import sqlite3
from contextlib import contextmanager
from datetime import date
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI()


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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/applications", status_code=201)
def create(item: Application):
    data = item.model_dump(mode="json")
    with get_db() as db:
        cur = db.execute(
            "INSERT INTO applications (company, role, status, applied_on, link, notes) "
            "VALUES (:company, :role, :status, :applied_on, :link, :notes)",
            data,
        )
    return {"id": cur.lastrowid, **data}


@app.get("/applications")
def list_all(status: Optional[str] = None):
    query, params = "SELECT * FROM applications", ()
    if status:
        query, params = query + " WHERE status = ?", (status,)
    with get_db() as db:
        return [dict(row) for row in db.execute(query, params)]


@app.patch("/applications/{app_id}")
def update(app_id: int, item: ApplicationUpdate):
    data = item.model_dump(mode="json", exclude_none=True)
    if not data:
        raise HTTPException(400, "Nothing to update")
    fields = ", ".join(f"{key} = ?" for key in data)
    with get_db() as db:
        cur = db.execute(
            f"UPDATE applications SET {fields} WHERE id = ?",
            (*data.values(), app_id),
        )
    if cur.rowcount == 0:
        raise HTTPException(404, "Application not found")
    return {"id": app_id, **data}


@app.delete("/applications/{app_id}")
def delete(app_id: int):
    with get_db() as db:
        cur = db.execute("DELETE FROM applications WHERE id = ?", (app_id,))
    if cur.rowcount == 0:
        raise HTTPException(404, "Application not found")
    return {"deleted": app_id}