DEMO_RESUME = """
Candidate: Maya Chen
Target role: Backend Developer
Skills: Python, FastAPI, PostgreSQL, Redis, Docker, REST APIs
Experience: 3 years building high-availability APIs for ecommerce platforms
Projects:
- Order Platform: Designed idempotent order APIs, improved response time by 35%
- Inventory Sync: Built Redis-backed worker pipeline processing 25k daily updates
- Payments Adapter: Added retry and reconciliation logic for a payment provider
"""

DEMO_PROFILE = {
    "name": "Maya Chen",
    "role": "Backend Developer",
    "job_description": "Build reliable REST APIs, PostgreSQL data models, background jobs, and production observability.",
    "mode": "Text",
}

DEMO_TRANSCRIPT = [
    {"role": "interviewer", "content": "Hi Maya. Could you walk me through the architecture of the Order Platform and explain the most important trade-off you made?"},
    {"role": "candidate", "content": "The platform used FastAPI with PostgreSQL and a Redis-backed queue. I made writes idempotent by storing request keys, which improved retry safety but added an extra database lookup."},
    {"role": "interviewer", "content": "How did you verify that the idempotency approach reduced duplicate orders in production?"},
    {"role": "candidate", "content": "I added correlation IDs to logs and dashboards, compared duplicate-order metrics before and after rollout, and used a staged canary deployment."},
]

DEMO_REPORT = {
    "overall_score": 84,
    "category_breakdown": {
        "technical_role_knowledge": 88,
        "communication_clarity": 82,
        "relevance_resume_alignment": 86,
        "confidence_problem_solving": 80,
    },
    "strengths": ["Clear project ownership", "Strong operational trade-off explanations", "Evidence-based verification approach"],
    "improvements": ["Quantify production scale", "Discuss failure modes in more detail", "Give a shorter closing summary"],
    "question_reviews": [
        {"question": "Walk me through the Order Platform architecture.", "answer": DEMO_TRANSCRIPT[1]["content"], "score": 86, "feedback": "Strong architecture explanation with an explicit trade-off.", "suggested_answer": "Describe request flow, storage, queues, observability, and one measured trade-off."},
        {"question": "How did you verify duplicate orders decreased?", "answer": DEMO_TRANSCRIPT[3]["content"], "score": 82, "feedback": "Good use of metrics and staged rollout.", "suggested_answer": "State the baseline, success metric, rollout, and resulting quantitative improvement."},
    ],
}
