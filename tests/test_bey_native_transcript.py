import json

from src.services import avatar_beyond, database
from src.services.avatar_beyond import (
    automatic_transcript_configured,
    bey_agent_id_from_embed_url,
    bey_messages_to_turns,
    bey_native_configured,
    load_bey_transcript,
    normalize_bey_messages,
    resolve_bey_conversation,
    upsert_speech_answer,
)
from src.services.scoring import video_turns_to_conversation


def test_agent_id_is_parsed_from_embed_url(monkeypatch):
    assert bey_agent_id_from_embed_url("https://bey.chat/abc-123") == "abc-123"
    assert bey_agent_id_from_embed_url("https://bey.chat/abc-123?session_id=x") == "abc-123"
    assert bey_agent_id_from_embed_url("") == ""
    monkeypatch.setenv("BEYOND_PRESENCE_EMBED_URL", "https://bey.chat/env-agent")
    assert bey_agent_id_from_embed_url() == "env-agent"


def test_native_messages_normalize_speaker_order_and_timestamps():
    raw = [
        {"sender": "ai", "message": "Hello, introduce yourself.", "sent_at": "2026-01-01T10:00:00Z"},
        {"sender": "user", "message": "I am a backend developer.", "sent_at": "2026-01-01T10:00:20Z"},
        {"sender": "agent", "message": "Tell me about your project.", "sent_at": "2026-01-01T10:00:30Z"},
        {"sender": "user", "message": "I built an Express API.", "sent_at": "2026-01-01T10:00:45Z"},
    ]
    messages = normalize_bey_messages(raw)
    assert [m["role"] for m in messages] == ["interviewer", "candidate", "interviewer", "candidate"]
    assert messages[0]["sent_at"] == "2026-01-01T10:00:00Z"

    turns, trailing = bey_messages_to_turns(messages)
    assert trailing == ""
    assert turns == [
        {
            "question": "Hello, introduce yourself.",
            "answer": "I am a backend developer.",
            "question_at": "2026-01-01T10:00:00Z",
            "answer_at": "2026-01-01T10:00:20Z",
            "source": "bey_native",
        },
        {
            "question": "Tell me about your project.",
            "answer": "I built an Express API.",
            "question_at": "2026-01-01T10:00:30Z",
            "answer_at": "2026-01-01T10:00:45Z",
            "source": "bey_native",
        },
    ]
    _, transcript = video_turns_to_conversation(turns)
    assert transcript[0]["sent_at"] == "2026-01-01T10:00:00Z"
    assert transcript[1]["sent_at"] == "2026-01-01T10:00:20Z"


def test_consecutive_same_speaker_messages_merge_and_trailing_question_is_flagged():
    messages = normalize_bey_messages([
        {"sender": "ai", "message": "Walk me through it.", "sent_at": "t1"},
        {"sender": "ai", "message": "Include trade-offs.", "sent_at": "t2"},
        {"sender": "user", "message": "I chose MongoDB.", "sent_at": "t3"},
        {"sender": "user", "message": "I added a compound index.", "sent_at": "t4"},
        {"sender": "ai", "message": "How did you test it?", "sent_at": "t5"},
    ])
    turns, trailing = bey_messages_to_turns(messages)
    assert len(turns) == 1
    assert turns[0]["question"] == "Walk me through it. Include trade-offs."
    assert turns[0]["answer_at"] == "t4"
    assert trailing == "How did you test it?"


def test_resolve_matches_agent_and_session_window_and_skips_claimed(monkeypatch):
    conversations = [
        {"id": "old", "agent_id": "agent-1", "user_name": "", "status_type": "completed",
         "started_at": "2026-01-01T09:00:00+00:00", "ended_at": "2026-01-01T09:10:00+00:00"},
        {"id": "other-agent", "agent_id": "agent-2", "user_name": "", "status_type": "ongoing",
         "started_at": "2026-01-01T12:05:00+00:00", "ended_at": ""},
        {"id": "claimed", "agent_id": "agent-1", "user_name": "", "status_type": "ongoing",
         "started_at": "2026-01-01T12:04:00+00:00", "ended_at": ""},
        {"id": "ours", "agent_id": "agent-1", "user_name": "", "status_type": "ongoing",
         "started_at": "2026-01-01T12:00:30+00:00", "ended_at": ""},
        {"id": "not-started", "agent_id": "agent-1", "user_name": "", "status_type": "to_start",
         "started_at": "2026-01-01T12:06:00+00:00", "ended_at": ""},
    ]
    monkeypatch.setattr(
        avatar_beyond, "bey_list_conversations",
        lambda **kwargs: {"ready": True, "conversations": conversations, "error": None},
    )
    resolved = resolve_bey_conversation(
        session_started_at="2026-01-01T12:00:00+00:00",
        agent_id="agent-1",
        exclude_ids={"claimed"},
    )
    assert resolved["ready"] is True
    assert resolved["conversation_id"] == "ours"
    assert resolved["status_type"] == "ongoing"


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self._payload).encode("utf-8")


def _fake_bey_urlopen(captured, status_type):
    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = {key.lower(): value for key, value in request.headers.items()}
        if request.full_url.endswith("/messages"):
            return _FakeResponse([
                {"sender": "ai", "message": "How did you secure the API?", "sent_at": "2026-01-01T12:01:00+00:00"},
                {"sender": "user", "message": "With short-lived JWTs.", "sent_at": "2026-01-01T12:01:20+00:00"},
            ])
        return _FakeResponse({
            "id": "conv-1",
            "agent_id": "agent-1",
            "status": {"type": status_type, "started_at": "2026-01-01T12:00:30+00:00"},
        })

    return fake_urlopen


def test_load_bey_transcript_uses_x_api_key_and_reports_completion(monkeypatch):
    captured = {}
    monkeypatch.setattr(avatar_beyond, "urlopen", _fake_bey_urlopen(captured, "completed"))
    result = load_bey_transcript(conversation_id="conv-1", api_key="test-bey-key")
    assert captured["headers"].get("x-api-key") == "test-bey-key"
    assert result["ready"] is True
    assert result["complete"] is True
    assert result["status_type"] == "completed"
    assert result["turns"][0]["answer"] == "With short-lived JWTs."
    assert len(result["messages"]) == 2

    monkeypatch.setattr(avatar_beyond, "urlopen", _fake_bey_urlopen(captured, "ongoing"))
    ongoing = load_bey_transcript(conversation_id="conv-1", api_key="test-bey-key")
    assert ongoing["ready"] is True
    assert ongoing["complete"] is False


def test_load_bey_transcript_without_api_key_is_not_ready(monkeypatch):
    monkeypatch.setenv("BEYOND_PRESENCE_API_KEY", "")
    result = load_bey_transcript(conversation_id="conv-1", api_key="")
    assert result["ready"] is False
    assert "BEYOND_PRESENCE_API_KEY" in result["error"]
    assert bey_native_configured(api_key="") is False
    assert automatic_transcript_configured() is False


def test_transcript_snapshot_and_conversation_claim_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test_history.db")
    database.init_db()

    assert database.save_transcript_snapshot(
        "session-1", candidate_name="Anway", target_role="Backend Developer",
        mode="Video Avatar", source="bey_native", bey_conversation_id="conv-1",
        status="in_progress",
        messages=[{"role": "interviewer", "content": "Q?", "sent_at": "t1"}],
        turns=[],
    ) is True
    snapshot = database.load_transcript_snapshot("session-1")
    assert snapshot["status"] == "in_progress"
    assert snapshot["bey_conversation_id"] == "conv-1"
    assert snapshot["messages"][0]["content"] == "Q?"

    # Upsert moves the same session snapshot to its terminal state.
    assert database.save_transcript_snapshot("session-1", status="finalized", messages=[], turns=[]) is True
    assert database.load_transcript_snapshot("session-1")["status"] == "finalized"

    assert database.claim_bey_conversation("conv-1", "session-1") is True
    assert database.claim_bey_conversation("conv-1", "session-1") is True
    assert database.claim_bey_conversation("conv-1", "session-2") is False
    assert database.claimed_bey_conversation_ids(exclude_session_id="session-1") == set()
    assert database.claimed_bey_conversation_ids(exclude_session_id="session-2") == {"conv-1"}


def test_browser_stt_buffer_keeps_capture_timestamp():
    answers = []
    record = upsert_speech_answer(answers, {
        "status": "captured",
        "capture_id": "capture-9",
        "answer": "I used JWT rotation.",
        "captured_at": "2026-01-01T12:02:00+00:00",
    })
    assert record["captured_at"] == "2026-01-01T12:02:00+00:00"
