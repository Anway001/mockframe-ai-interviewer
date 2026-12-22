from streamlit.testing.v1 import AppTest

from src.services import llm_groq


class FakeGroq:
    def __init__(self):
        self.chat_calls = 0
        self.json_calls = 0

    def json_chat(self, messages, temperature=0.2, max_tokens=1800):
        self.json_calls += 1
        system = messages[0]["content"]
        if "technical recruiter" in system.lower():
            return {
                "skills": ["Python", "JWT", "MongoDB"],
                "projects": ["ReelCart"],
                "years_of_experience": "3 years",
                "seniority_level": "Mid-level",
            }
        if "evaluate one mock interview answer" in system.lower():
            return {"score": 82, "what_worked": "Specific implementation details.", "improve": "Add a measured result."}
        return {
            "overall_score": 80,
            "category_scores": {
                "technical_depth": 82,
                "resume_alignment": 80,
                "answer_structure": 78,
                "clarity_communication": 80,
            },
            "per_question_breakdown": [{
                "question": "How would you secure ReelCart JWT sessions?",
                "user_answer_summary": "Explained token validation.",
                "score": 82,
                "what_worked": "Clear security reasoning.",
                "concrete_improvement": "Mention refresh rotation.",
                "stronger_sample_answer": "Validate claims and rotate refresh tokens.",
            }],
            "strengths": ["Concrete examples"],
            "gaps": ["Quantify impact"],
            "next_study_actions": ["Review token rotation patterns"],
        }

    def chat(self, messages, temperature=0.3, max_tokens=500):
        self.chat_calls += 1
        prompt = messages[-1]["content"]
        if "Create the first question" in prompt:
            return "Hi Maya, how did you design ReelCart's JWT authentication and what would you improve?"
        return "You mentioned JWT and ReelCart. How did you handle token expiry and refresh rotation?"


def test_demo_uses_live_resume_question_answer_and_score_services(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "configured-test-key")
    fake = FakeGroq()
    monkeypatch.setattr(llm_groq, "GroqService", lambda: fake)

    app = AppTest.from_file("app.py").run()
    app.button[1].click().run()

    assert app.session_state["demo_ai_enabled"] is True
    assert app.session_state["resume_analysis"]["projects"] == ["ReelCart"]
    assert app.session_state["asked_questions"][0].startswith("Hi Maya")

    app.chat_input[0].set_value("I used short lived JWTs for ReelCart and indexed MongoDB search.").run()
    assert app.session_state["q_index"] == 1
    assert "token expiry" in app.session_state["asked_questions"][-1].lower()
    assert fake.json_calls >= 2
    assert fake.chat_calls >= 2
