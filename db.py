import sqlite3
from datetime import datetime
from typing import Optional, Dict, Any, List

import bcrypt

DB_PATH = "smartapply.db"


def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def init_db() -> None:
    with get_conn() as conn:
        # Users table
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash BLOB NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        # Applications table (base schema)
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

        # --- Lightweight migrations (add columns if missing) ---
        cols = conn.execute("PRAGMA table_info(applications)").fetchall()
        col_names = {c[1] for c in cols}

        if "user_id" not in col_names:
            conn.execute("ALTER TABLE applications ADD COLUMN user_id INTEGER")

        if "job_type" not in col_names:
            conn.execute("ALTER TABLE applications ADD COLUMN job_type TEXT")

        # Helpful index for duplicates per user/company
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_apps_user_company
            ON applications(user_id, company)
            """
        )

        conn.commit()


def insert_application(data: Dict[str, Any]) -> int:
    """
    Required keys in data:
      - company, role, status, applied_date, followup_date, user_id
    Optional keys:
      - location, job_link, source, notes, job_type
    """
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO applications
            (company, role, location, job_link, source, status, applied_date, followup_date, notes, created_at, updated_at, user_id, job_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                int(data["user_id"]),
                data.get("job_type", "").strip(),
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
        "job_type",  # ✅ important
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
    # Kept for backward compatibility (not used after login)
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM applications ORDER BY applied_date DESC").fetchall()
        return [dict(r) for r in rows]


def fetch_by_id(app_id: int) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return dict(row) if row else None


# ---------------- Users ----------------
def create_user(username: str, password: str) -> int:
    username = username.strip().lower()
    if not username or not password:
        raise ValueError("Username/password required.")

    pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    now = datetime.utcnow().isoformat()

    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, pw_hash, now),
        )
        conn.commit()
        return int(cur.lastrowid)


def verify_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    username = username.strip().lower()
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    if not row:
        return None

    ok = bcrypt.checkpw(password.encode("utf-8"), row["password_hash"])
    return dict(row) if ok else None


def fetch_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    username = username.strip().lower()
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None


# ---------------- Per-user apps ----------------
def fetch_all_by_user(user_id: int) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM applications WHERE user_id = ? ORDER BY applied_date DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def fetch_company_history(user_id: int, company: str) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, company, role, status, applied_date, followup_date, job_type, job_link
            FROM applications
            WHERE user_id = ? AND LOWER(company) = LOWER(?)
            ORDER BY applied_date DESC
            """,
            (user_id, company.strip()),
        ).fetchall()
        return [dict(r) for r in rows]