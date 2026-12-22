from src.services import avatar_beyond
from src.services.avatar_beyond import (
    add_session_correlation,
    load_call_ended_transcript,
    parse_video_transcript,
    upsert_speech_answer,
)
from src.services.scoring import (
    build_unverified_resume_scorecard,
    build_video_scorecard,
    video_turns_to_conversation,
)


def test_labeled_video_transcript_fallback_pairs_multiple_turns():
    raw = """Interviewer: Tell me about EduCompanion.
Candidate: I built it with Node.js and Express.
Interviewer: How did you handle authentication?
Candidate: I used JWT validation and MongoDB user records."""

    result = parse_video_transcript(raw)

    assert result["used_fallback"] is True
    assert result["error"] is None
    assert result["turns"] == [
        {"question": "Tell me about EduCompanion.", "answer": "I built it with Node.js and Express."},
        {"question": "How did you handle authentication?", "answer": "I used JWT validation and MongoDB user records."},
    ]
    messages, transcript = video_turns_to_conversation(result["turns"])
    assert [message["role"] for message in messages] == ["assistant", "user", "assistant", "user"]
    assert [message["role"] for message in transcript] == ["interviewer", "candidate", "interviewer", "candidate"]


def test_video_transcript_prefers_structured_groq_pairs():
    class FakeGroq:
        def json_chat(self, messages, **kwargs):
            assert "Return ONLY valid JSON" in messages[0]["content"]
            return {"turns": [{"question": "How did you secure ReelCart?", "answer": "I used JWT rotation."}]}

    result = parse_video_transcript("unstructured transcript text", FakeGroq())

    assert result["used_fallback"] is False
    assert result["turns"] == [{"question": "How did you secure ReelCart?", "answer": "I used JWT rotation."}]


def test_video_transcript_uses_labeled_fallback_after_groq_failure():
    class DownGroq:
        def json_chat(self, *args, **kwargs):
            raise RuntimeError("HTTP 400")

    result = parse_video_transcript(
        "Interviewer: How did you test it?\nCandidate: I tested the Express API with integration tests.",
        DownGroq(),
    )

    assert result["used_fallback"] is True
    assert "HTTP 400" in result["error"]
    assert len(result["turns"]) == 1


def test_video_transcript_accepts_json_and_markdown_speaker_labels():
    json_result = parse_video_transcript(
        '{"turns": [{"question": "How did you index MongoDB?", "answer": "I added a compound index."}]}'
    )
    markdown_result = parse_video_transcript(
        "**AI Mock Interviewer:** Describe your backend project.\n"
        "**You:** I built EduCompanion with Express."
    )

    assert json_result["turns"] == [{"question": "How did you index MongoDB?", "answer": "I added a compound index."}]
    assert markdown_result["turns"] == [{"question": "Describe your backend project.", "answer": "I built EduCompanion with Express."}]


def test_video_scorecard_uses_only_captured_turns():
    class FakeGroq:
        def json_chat(self, messages, **kwargs):
            prompt = messages[-1]["content"]
            assert "Captured video question" in prompt
            assert "Unused opening question" not in prompt
            return {
                "overall_score": 78,
                "category_scores": {
                    "technical_depth": 80,
                    "resume_alignment": 78,
                    "answer_structure": 77,
                    "clarity_communication": 77,
                },
                "per_question_breakdown": [{
                    "question": "Captured video question",
                    "user_answer_summary": "Captured answer",
                    "score": 78,
                    "what_worked": "The answer used an example.",
                    "concrete_improvement": "Add a measured result.",
                    "stronger_sample_answer": "Context, action, result.",
                }],
                "strengths": ["Specific example"],
                "gaps": ["Quantify impact"],
                "next_study_actions": ["Practice system design"],
            }

    report, error = build_video_scorecard(
        FakeGroq(),
        "Anway",
        "Backend Developer",
        {"skills": ["Node.js"]},
        [{"question": "Captured video question", "answer": "Captured answer"}],
        [],
        partial=True,
    )

    assert error is None
    assert report["partial_session"] is True
    assert report["per_question_breakdown"][0]["question"] == "Captured video question"


def test_call_ended_transcript_is_loaded_by_session_and_call_id(monkeypatch):
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            import json
            return json.dumps({
                "event": "call_ended",
                "event_id": "event-7",
                "session_id": "session-7",
                "call_id": "call-7",
                "turns": [{"question": "How did you index MongoDB?", "answer": "With a compound index."}],
            }).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(avatar_beyond, "urlopen", fake_urlopen)
    result = load_call_ended_transcript(
        "session-7", "call-7", api_url="https://transcripts.example/api", api_token="secret-token"
    )

    assert result["ready"] is True
    assert result["event_id"] == "event-7"
    assert "session_id=session-7" in captured["url"]
    assert "call_id=call-7" in captured["url"]
    assert captured["authorization"] == "Bearer secret-token"


def test_call_ended_loader_rejects_non_https_and_non_ended_calls(monkeypatch):
    insecure = load_call_ended_transcript("session", api_url="http://transcripts.example/api")
    assert insecure["ready"] is False
    assert "HTTPS" in insecure["error"]

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"event": "call_started", "session_id": "session", "turns": []}'

    monkeypatch.setattr(avatar_beyond, "urlopen", lambda *args, **kwargs: Response())
    waiting = load_call_ended_transcript("session", api_url="https://transcripts.example/api")
    assert waiting["ready"] is False
    assert "has not ended" in waiting["error"]


def test_embed_receives_session_correlation_and_unverified_report_is_labeled(monkeypatch):
    from urllib.parse import parse_qs, urlparse

    monkeypatch.setenv("BEYOND_PRESENCE_SESSION_QUERY_PARAM", "session_id")
    correlated = add_session_correlation("https://avatar.example/embed?locale=en", "session-123")
    assert parse_qs(urlparse(correlated).query) == {"locale": ["en"], "session_id": ["session-123"]}

    report = build_unverified_resume_scorecard(
        "Anway", "Backend Developer", {"skills": ["Node.js", "Express"], "projects": ["EduCompanion"]}
    )
    assert report["verification_label"].startswith("Unverified:")
    assert report["overall_label"] == "Unverified resume-role estimate"
    assert report["per_question_breakdown"] == []
    assert report["category_scores"]["answer_structure"] == 0


def test_speech_buffer_preserves_interim_final_and_exact_error_across_updates():
    answers = []
    interim = upsert_speech_answer(answers, {
        "status": "listening",
        "listening_active": True,
        "capture_id": "capture-1",
        "final_text": "I used Node.js",
        "interim_text": "with Express",
        "answer": "I used Node.js with Express",
    })
    final = upsert_speech_answer(answers, {
        "status": "error",
        "listening_active": False,
        "capture_id": "capture-1",
        "final_text": "I used Node.js with Express",
        "interim_text": "",
        "answer": "I used Node.js with Express",
        "error": "audio-capture",
    })

    assert len(answers) == 1
    assert interim is final
    assert final["text"] == "I used Node.js with Express"
    assert final["error"] == "audio-capture"
    assert final["status"] == "error"