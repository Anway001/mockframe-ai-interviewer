import sqlite3
import json
from datetime import datetime
from pathlib import Path


DB_PATH = Path("interview_history.db")


def _now_iso():
    return datetime.now().isoformat(timespec="seconds")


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
        if "session_id" not in columns:
            conn.execute("ALTER TABLE interviews ADD COLUMN session_id TEXT")
        # In-progress transcript snapshots: saved while an interview runs so an
        # interrupted/closed-tab session does not lose captured messages, and
        # a finalized snapshot exists before scoring/report generation.
        conn.execute("""CREATE TABLE IF NOT EXISTS interview_transcripts (
            session_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            candidate_name TEXT,
            target_role TEXT,
            mode TEXT,
            user_email TEXT,
            source TEXT,
            bey_conversation_id TEXT,
            status TEXT NOT NULL,
            messages_json TEXT NOT NULL,
            turns_json TEXT NOT NULL,
            trailing_question TEXT
        )""")
        # One Beyond Presence conversation belongs to exactly one MockFrame
        # session. Claims prevent timestamp-based resolution from attaching
        # the same call to two different interviews.
        conn.execute("""CREATE TABLE IF NOT EXISTS bey_conversation_claims (
            conversation_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            claimed_at TEXT NOT NULL
        )""")


def save_interview(candidate_name, target_role, mode, report, transcript, user_email=None, session_id=None):
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
              "INSERT INTO interviews (created_at, candidate_name, target_role, mode, overall_score, report_json, transcript_json, user_email, session_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (_now_iso(), candidate_name, target_role, mode,
               report["overall_score"], json.dumps(report), json.dumps(transcript), user_email, session_id or None),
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


def save_transcript_snapshot(session_id, candidate_name="", target_role="", mode="", user_email=None,
                             source="", bey_conversation_id="", status="in_progress",
                             messages=None, turns=None, trailing_question=""):
    """Upsert the current transcript for a session (call repeatedly during an
    interview; status moves in_progress -> finalized/incomplete at the end)."""
    session_id = str(session_id or "").strip()
    if not session_id:
        return False
    init_db()
    now = _now_iso()
    with sqlite3.connect(DB_PATH) as conn:
        existing = conn.execute(
            "SELECT created_at FROM interview_transcripts WHERE session_id = ?", (session_id,)
        ).fetchone()
        conn.execute(
            """INSERT INTO interview_transcripts
               (session_id, created_at, updated_at, candidate_name, target_role, mode, user_email,
                source, bey_conversation_id, status, messages_json, turns_json, trailing_question)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(session_id) DO UPDATE SET
                 updated_at = excluded.updated_at,
                 candidate_name = excluded.candidate_name,
                 target_role = excluded.target_role,
                 mode = excluded.mode,
                 user_email = excluded.user_email,
                 source = excluded.source,
                 bey_conversation_id = excluded.bey_conversation_id,
                 status = excluded.status,
                 messages_json = excluded.messages_json,
                 turns_json = excluded.turns_json,
                 trailing_question = excluded.trailing_question""",
            (session_id, existing[0] if existing else now, now, candidate_name, target_role, mode,
             user_email, source or "", bey_conversation_id or "", status,
             json.dumps(messages or []), json.dumps(turns or []), trailing_question or ""),
        )
    return True


def load_transcript_snapshot(session_id):
    session_id = str(session_id or "").strip()
    if not session_id:
        return None
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM interview_transcripts WHERE session_id = ?", (session_id,)
        ).fetchone()
    if not row:
        return None
    snapshot = dict(row)
    snapshot["messages"] = json.loads(snapshot.pop("messages_json") or "[]")
    snapshot["turns"] = json.loads(snapshot.pop("turns_json") or "[]")
    return snapshot


def claim_bey_conversation(conversation_id, session_id):
    """Claim a Beyond Presence conversation for one MockFrame session.

    Returns True when this session owns the claim (newly claimed or already
    claimed by the same session), False when another session owns it.
    """
    conversation_id = str(conversation_id or "").strip()
    session_id = str(session_id or "").strip()
    if not conversation_id or not session_id:
        return False
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO bey_conversation_claims (conversation_id, session_id, claimed_at) VALUES (?, ?, ?)",
            (conversation_id, session_id, _now_iso()),
        )
        row = conn.execute(
            "SELECT session_id FROM bey_conversation_claims WHERE conversation_id = ?", (conversation_id,)
        ).fetchone()
    return bool(row) and row[0] == session_id


def claimed_bey_conversation_ids(exclude_session_id=None):
    """Conversation ids claimed by sessions other than exclude_session_id."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        if exclude_session_id:
            rows = conn.execute(
                "SELECT conversation_id FROM bey_conversation_claims WHERE session_id != ?",
                (str(exclude_session_id),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT conversation_id FROM bey_conversation_claims").fetchall()
    return {row[0] for row in rows}
