from pydantic import BaseModel, Field, field_validator
from typing import List, Any


def normalize_string_list(value: Any) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        value = [value]

    normalized = []
    for item in value:
        if isinstance(item, str):
            normalized.append(item)
        elif isinstance(item, dict):
            name = item.get("name") or item.get("title") or item.get("project")
            description = item.get("description") or item.get("impact") or item.get("details")
            technology = item.get("technology") or item.get("technologies")

            pieces = []
            if name:
                pieces.append(str(name))
            if technology:
                if isinstance(technology, list):
                    technology = ", ".join(str(v) for v in technology)
                pieces.append(f"Tech: {technology}")
            if description:
                pieces.append(str(description))
            normalized.append(" — ".join(pieces) if pieces else str(item))
        else:
            normalized.append(str(item))
    return normalized


class ResumeAnalysis(BaseModel):
    skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    years_of_experience: str = "Not specified"
    seniority_level: str = "Not specified"
    projects: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    potential_gaps: List[str] = Field(default_factory=list)

    @field_validator("skills", "soft_skills", "projects", "achievements", "potential_gaps", mode="before")
    @classmethod
    def normalize_lists(cls, value):
        return normalize_string_list(value)


class Question(BaseModel):
    question: str
    category: str
    follow_up_allowed: bool = True


class CategoryScore(BaseModel):
    technical_role_knowledge: int = Field(ge=0, le=100)
    communication_clarity: int = Field(ge=0, le=100)
    relevance_resume_alignment: int = Field(ge=0, le=100)
    confidence_problem_solving: int = Field(ge=0, le=100)


class QuestionReview(BaseModel):
    question: str
    answer: str
    score: int = Field(ge=0, le=100)
    feedback: str
    suggested_answer: str


class ScoreReport(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    category_breakdown: CategoryScore
    strengths: List[str]
    improvements: List[str]
    question_reviews: List[QuestionReview]
