import sqlite3
import json
from datetime import datetime
from pathlib import Path


DB_PATH = Path("interview_history.db")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS interviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            candidate_name TEXT NOT NULL,
            target_role TEXT NOT NULL,
            mode TEXT NOT NULL,
            overall_score INTEGER NOT NULL,
            report_json TEXT NOT NULL,
            transcript_json TEXT NOT NULL,
            user_email TEXT
        )""")
        columns = {row[1] for row in conn.execute("PRAGMA table_info(interviews)")}
        if "user_email" not in columns:
            conn.execute("ALTER TABLE interviews ADD COLUMN user_email TEXT")


def save_interview(candidate_name, target_role, mode, report, transcript, user_email=None):
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
              "INSERT INTO interviews (created_at, candidate_name, target_role, mode, overall_score, report_json, transcript_json, user_email) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), candidate_name, target_role, mode,
               report["overall_score"], json.dumps(report), json.dumps(transcript), user_email),
        )


def list_interviews(limit=20, user_email=None):
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if user_email:
            rows = conn.execute("SELECT * FROM interviews WHERE user_email = ? ORDER BY id DESC LIMIT ?", (user_email, limit)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM interviews ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]
