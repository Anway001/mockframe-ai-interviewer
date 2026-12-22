from streamlit.testing.v1 import AppTest

from src.services.interview_engine import InterviewEngine
from src.services.scoring import build_scorecard, deterministic_scorecard


class RepeatingGroq:
    def __init__(self):
        self.calls = 0

    def chat(self, messages, temperature=0.3, max_tokens=500):
        self.calls += 1
        return "How did you handle authentication with JWT?"


def test_question_engine_regenerates_repeated_question_then_changes_angle():
    engine = InterviewEngine(RepeatingGroq(), "Maya", "Backend Developer", {"skills": ["JWT", "MongoDB"]})
    prior = ["How did you handle authentication with JWT?"]
    result = engine.next_question(
        [{"role": "assistant", "content": prior[0]}, {"role": "user", "content": "I built ReelCart with JWT and MongoDB."}],
        2,
        prior,
    )
    assert result not in prior
    assert "validation" in result.lower() or "rotation" in result.lower() or "mongodb" in result.lower()
    assert engine.groq.calls == 2


def test_empty_generation_uses_distinct_resume_fallback_for_short_answer():
    class EmptyGroq:
        def chat(self, *args, **kwargs):
            return ""

    prior = ["Tell me about your strongest experience for this backend role."]
    engine = InterviewEngine(
        EmptyGroq(), "Maya", "Backend Developer",
        {"skills": ["Node.js", "Express", "JWT", "MongoDB"], "projects": ["ReelCart"]},
    )
    question = engine.next_question(
        [{"role": "assistant", "content": prior[0]}, {"role": "user", "content": "helo"}],
        2,
        prior,
    )
    assert question and question not in prior
    assert "ReelCart" in question or any(skill in question for skill in ("Node.js", "Express", "JWT", "MongoDB"))
    assert engine.last_question_diagnostics["fallback_triggered"] is True


def test_empty_generation_retries_then_uses_technical_resume_fallback():
    class EmptyGroq:
        def __init__(self):
            self.calls = 0

        def chat(self, *args, **kwargs):
            self.calls += 1
            return ""

    prior = ["Tell me about your strongest experience for this backend role."]
    groq = EmptyGroq()
    engine = InterviewEngine(
        groq, "Maya", "Backend Developer",
        {"skills": ["Node.js", "Express", "JWT", "MongoDB"], "projects": ["ReelCart"]},
    )
    question = engine.next_question(
        [{"role": "assistant", "content": prior[0]}, {"role": "user", "content": "I used Node.js and Express with JWT auth and MongoDB indexes."}],
        2,
        prior,
    )
    assert question and question not in prior
    assert groq.calls == 2
    assert engine.last_question_diagnostics["retry_count"] == 1
    assert engine.last_question_diagnostics["fallback_triggered"] is True


def test_scorecard_falls_back_with_complete_partial_schema():
    class DownGroq:
        def json_chat(self, *args, **kwargs):
            raise RuntimeError("Groq request failed (HTTP 429)")

    report, error = build_scorecard(
        DownGroq(), "Maya", "Backend Developer", {"skills": ["Python"]},
        [{"role": "assistant", "content": "Describe your project."}, {"role": "user", "content": "I shipped a service and measured latency improvement."}],
        [], partial=True,
    )
    assert error and "429" in error
    assert report["used_fallback"] is True
    assert report["partial_session"] is True
    assert report["per_question_breakdown"][0]["question"] == "Describe your project."
    assert all(0 <= score <= 100 for score in report["category_scores"].values())


def test_demo_advances_three_answers_and_end_action_scores_partial_session(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    app = AppTest.from_file("app.py").run()
    app.button[1].click().run()
    for index, answer in enumerate([
        "ReelCart used JWT and Express; I validated token expiry.",
        "MongoDB indexing improved the ReelCart product search latency.",
        "I would separate auth middleware and measure query plans.",
    ], start=1):
        app.chat_input[0].set_value(answer).run()
        assert app.session_state["q_index"] == index
        assert app.metric[0].value == f"{index + 1} / 5"
    end_button = next(button for button in app.button if button.label == "End & Score Interview")
    end_button.click().run()
    assert app.session_state["phase"] == "report"
    assert app.session_state["report"]["partial_session"] is True
    assert len(app.session_state["report"]["per_question_breakdown"]) == 3


def test_fifth_answer_transitions_directly_to_complete_scorecard(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    app = AppTest.from_file("app.py").run()
    app.button[1].click().run()
    answers = [
        "I built the service and owned the API contract.",
        "I used retries and idempotency to protect writes.",
        "MongoDB indexes reduced query latency by 25 percent.",
        "I separated authentication middleware and validated JWT claims.",
        "I monitored error rates and adjusted backoff after load testing.",
    ]
    for index, answer in enumerate(answers, start=1):
        app.chat_input[0].set_value(answer).run()
        assert app.session_state["answered_count"] == index

    assert app.session_state["phase"] == "report"
    assert app.session_state["report"]["partial_session"] is False
    assert len(app.session_state["report"]["per_question_breakdown"]) == 5


def test_video_controls_allow_immediate_end_or_text_fallback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    app = AppTest.from_file("app.py").run()
    app.button[1].click().run()
    app.radio[0].set_value("Video Avatar — Beyond Presence").run()
    labels = [button.label for button in app.button]
    assert "End & Score Interview" in labels
    assert "Continue in Text Mode" in labels
    next(button for button in app.button if button.label == "Continue in Text Mode").click().run()
    assert app.session_state["mode"] == "Text"
