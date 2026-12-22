import sqlite3

from src.services import auth, avatar_beyond


def test_password_hash_uses_unique_salts_and_verifies(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "users.db")
    first_hash, first_salt = auth.hash_password("interview-pass-1")
    second_hash, second_salt = auth.hash_password("interview-pass-1")
    assert first_salt != second_salt
    assert first_hash != second_hash

    assert auth.create_user("candidate@example.com", "interview-pass-1")[0]
    assert auth.verify_user("candidate@example.com", "interview-pass-1") == (True, "candidate@example.com")
    assert auth.verify_user("candidate@example.com", "incorrect-pass")[0] is False


def test_signup_persists_optional_full_name_and_keeps_legacy_call_compatible(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "DB_PATH", tmp_path / "users.db")
    assert auth.create_user("named@example.com", "interview-pass-1", "  Alex Morgan  ")[0]
    assert auth.create_user("legacy@example.com", "interview-pass-2")[0]
    with sqlite3.connect(auth.DB_PATH) as conn:
        rows = dict(conn.execute("SELECT email, full_name FROM users"))
    assert rows == {"named@example.com": "Alex Morgan", "legacy@example.com": ""}


def test_avatar_requires_https_and_has_text_fallback(monkeypatch):
    monkeypatch.delenv("BEYOND_PRESENCE_EMBED_URL", raising=False)
    assert avatar_beyond.avatar_configuration()[0] == ""

    monkeypatch.setenv("BEYOND_PRESENCE_EMBED_URL", "http://example.com/embed")
    assert avatar_beyond.avatar_configuration()[0] == ""

    monkeypatch.setenv("BEYOND_PRESENCE_EMBED_URL", "https://example.com/embed")
    assert avatar_beyond.avatar_configuration()[0] == "https://example.com/embed"
