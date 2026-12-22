import hashlib
import secrets
import sqlite3
from pathlib import Path

DB_PATH = Path("interview_history.db")


def init_auth_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            salt TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
        if "full_name" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN full_name TEXT NOT NULL DEFAULT ''")


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=2**14, r=8, p=1, dklen=64)
    return digest.hex(), salt


def create_user(email: str, password: str, full_name: str = "") -> tuple[bool, str]:
    email = email.strip().lower()
    full_name = full_name.strip()
    if "@" not in email or len(password) < 8:
        return False, "Enter a valid email and a password of at least 8 characters."

    init_auth_db()
    password_hash, salt = hash_password(password)
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO users (email, salt, password_hash, full_name) VALUES (?, ?, ?, ?)",
                (email, salt, password_hash, full_name),
            )
        return True, "Account created. You can now start an interview."
    except sqlite3.IntegrityError:
        return False, "An account with this email already exists."


def verify_user(email: str, password: str) -> tuple[bool, str]:
    email = email.strip().lower()
    init_auth_db()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT salt, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if not row:
        return False, "No account was found with this email."

    digest, _ = hash_password(password, row[0])
    if not secrets.compare_digest(digest, row[1]):
        return False, "The password is incorrect."
    return True, email
