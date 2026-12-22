from src.models.schemas import ResumeAnalysis, ScoreReport


def test_resume_analysis_defaults():
    data = ResumeAnalysis.model_validate({"skills": ["Python"]})
    assert data.skills == ["Python"]
    assert data.seniority_level == "Not specified"


def test_score_report_validation():
    report = ScoreReport.model_validate({
        "overall_score": 82,
        "category_breakdown": {
            "technical_role_knowledge": 85,
            "communication_clarity": 80,
            "relevance_resume_alignment": 84,
            "confidence_problem_solving": 79,
        },
        "strengths": ["Clear examples"],
        "improvements": ["Add depth"],
        "question_reviews": [],
    })
    assert report.overall_score == 82


def test_resume_project_dicts_are_normalized():
    data = ResumeAnalysis.model_validate({
        "projects": [{
            "name": "IndianMadeMart",
            "technology": ["Python", "Django"],
            "description": "Improved response time.",
        }]
    })
    assert data.projects == ["IndianMadeMart — Tech: Python, Django — Improved response time."]
