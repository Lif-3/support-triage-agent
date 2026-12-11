"""SQLite storage: zero setup, one file. Swap for Postgres in production."""
import json
import os
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    ticket TEXT NOT NULL,
    triage TEXT NOT NULL,
    decision TEXT NOT NULL,
    status TEXT NOT NULL,
    model TEXT NOT NULL,
    latency_ms INTEGER NOT NULL
);
"""


def db_path() -> str:
    return os.getenv("DATABASE_PATH", "data/triage.db")


@contextmanager
def connect():
    path = db_path()
    if path != ":memory:":
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def insert(ticket: dict, triage: dict, decision: dict, status: str, model: str, latency_ms: int) -> int:
    with connect() as c:
        cur = c.execute(
            "INSERT INTO tickets (ticket, triage, decision, status, model, latency_ms) VALUES (?,?,?,?,?,?)",
            (json.dumps(ticket), json.dumps(triage), json.dumps(decision), status, model, latency_ms),
        )
        return int(cur.lastrowid)


def _row(r: sqlite3.Row) -> dict:
    return {
        "id": r["id"],
        "created_at": r["created_at"],
        "ticket": json.loads(r["ticket"]),
        "triage": json.loads(r["triage"]),
        "decision": json.loads(r["decision"]),
        "status": r["status"],
        "model": r["model"],
        "latency_ms": r["latency_ms"],
    }


def list_all(status: str | None = None) -> list[dict]:
    with connect() as c:
        if status:
            rows = c.execute("SELECT * FROM tickets WHERE status=? ORDER BY id DESC", (status,)).fetchall()
        else:
            rows = c.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        return [_row(r) for r in rows]


def get(ticket_id: int) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
        return _row(r) if r else None


def set_status(ticket_id: int, status: str) -> None:
    with connect() as c:
        c.execute("UPDATE tickets SET status=? WHERE id=?", (status, ticket_id))
