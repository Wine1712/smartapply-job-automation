import sqlite3
from datetime import datetime
from typing import Optional, Dict, Any, List

DB_PATH = "smartapply.db"


def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                location TEXT,
                job_link TEXT,
                source TEXT,
                status TEXT NOT NULL,
                applied_date TEXT NOT NULL,
                followup_date TEXT NOT NULL,
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def insert_application(data: Dict[str, Any]) -> int:
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO applications
            (company, role, location, job_link, source, status, applied_date, followup_date, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["company"].strip(),
                data["role"].strip(),
                data.get("location", "").strip(),
                data.get("job_link", "").strip(),
                data.get("source", "").strip(),
                data["status"],
                data["applied_date"],
                data["followup_date"],
                data.get("notes", "").strip(),
                now,
                now,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def update_application(app_id: int, updates: Dict[str, Any]) -> None:
    now = datetime.utcnow().isoformat()
    fields = []
    values = []

    allowed = {
        "company",
        "role",
        "location",
        "job_link",
        "source",
        "status",
        "applied_date",
        "followup_date",
        "notes",
    }
    for k, v in updates.items():
        if k in allowed:
            fields.append(f"{k} = ?")
            values.append(v)

    if not fields:
        return

    values.append(now)
    values.append(app_id)

    with get_conn() as conn:
        conn.execute(
            f"""
            UPDATE applications
            SET {", ".join(fields)}, updated_at = ?
            WHERE id = ?
            """,
            tuple(values),
        )
        conn.commit()


def delete_application(app_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        conn.commit()


def fetch_all() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM applications ORDER BY applied_date DESC").fetchall()
        return [dict(r) for r in rows]


def fetch_by_id(app_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return dict(row) if row else None