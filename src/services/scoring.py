import re
from statistics import mean


CATEGORY_KEYS = (
    "technical_depth",
    "resume_alignment",
    "answer_structure",
    "clarity_communication",
)


def video_turns_to_conversation(turns):
    messages = []
    transcript = []
    for turn in turns:
        question = " ".join(str(turn.get("question", "")).split())
        answer = " ".join(str(turn.get("answer", "")).split())
        if not question or not answer:
            continue
        messages.extend([
            {"role": "assistant", "content": question},
            {"role": "user", "content": answer},
        ])
        interviewer_entry = {"role": "interviewer", "content": question}
        if turn.get("question_at"):
            interviewer_entry["sent_at"] = turn["question_at"]
        candidate_entry = {"role": "candidate", "content": answer}
        if turn.get("answer_at"):
            candidate_entry["sent_at"] = turn["answer_at"]
        transcript.extend([interviewer_entry, candidate_entry])
    return messages, transcript


def build_video_scorecard(groq, candidate_name, target_role, resume_analysis, video_turns, answer_notes, partial=False):
    messages, _ = video_turns_to_conversation(video_turns)
    if not any(message.get("role") == "user" for message in messages):
        return deterministic_scorecard(messages, resume_analysis, answer_notes, partial=True), "No verified video turns were available to score."
    return build_scorecard(groq, candidate_name, target_role, resume_analysis, messages, answer_notes, partial)


def build_unverified_resume_scorecard(candidate_name, target_role, resume_analysis):
    analysis = resume_analysis if isinstance(resume_analysis, dict) else {}
    skills = [str(skill).strip() for skill in analysis.get("skills", []) if str(skill).strip()]
    projects = [str(project).strip() for project in analysis.get("projects", []) if str(project).strip()]
    role_words = set(re.findall(r"[a-z0-9+#]+", target_role.lower()))
    skill_matches = [
        skill for skill in skills
        if role_words.intersection(re.findall(r"[a-z0-9+#]+", skill.lower()))
    ]
    technical = min(75, 35 + 5 * len(skills)) if skills else 25
    alignment = min(85, 35 + 10 * len(skill_matches) + 5 * len(projects))
    scores = {
        "technical_depth": technical,
        "resume_alignment": alignment,
        "answer_structure": 0,
        "clarity_communication": 0,
    }
    overall = round((technical + alignment) / 2)
    strengths = []
    if skills:
        strengths.append("Resume lists relevant skills: " + ", ".join(skills[:5]) + ".")
    if projects:
        strengths.append("Resume includes project evidence: " + ", ".join(projects[:3]) + ".")
    if not strengths:
        strengths.append("Resume and role details were used as context; no interview answers were captured.")
    gaps = _string_list(analysis.get("potential_gaps", [])) or [
        "No candidate answers were captured, so communication and answer quality cannot be verified."
    ]
    return {
        "overall_score": overall,
        "overall_label": "Unverified resume-role estimate",
        "verification_label": "Unverified: based on resume and target role only; no interview answers were captured.",
        "category_scores": scores,
        "per_question_breakdown": [],
        "strengths": strengths,
        "gaps": gaps,
        "next_study_actions": [
            f"Complete a Text Mode or transcript-backed interview for {target_role} to verify technical depth and communication.",
            "Prepare one project example with your implementation decisions, trade-offs, and measurable outcomes.",
        ],
        "used_fallback": False,
        "used_unverified_estimate": True,
        "partial_session": True,
        "candidate_name": candidate_name,
    }


def scorecard_prompt(candidate_name, target_role, resume_analysis, messages, answer_notes, partial):
    return f"""Evaluate this {'partial ' if partial else ''}mock interview for {candidate_name}, targeting {target_role}.
Parsed resume: {resume_analysis}
Complete ordered conversation: {messages}
Private per-answer notes: {answer_notes}

Return only valid JSON with exactly these fields:
{{
  "overall_score": 0,
  "category_scores": {{"technical_depth": 0, "resume_alignment": 0, "answer_structure": 0, "clarity_communication": 0}},
  "per_question_breakdown": [{{"question": "", "user_answer_summary": "", "score": 0, "what_worked": "", "concrete_improvement": "", "stronger_sample_answer": ""}}],
  "strengths": [""],
  "gaps": [""],
  "next_study_actions": [""]
}}
All scores are integers 0-100. Include one breakdown item per answered question, never score unanswered questions, and use specific evidence from the transcript and resume. Category meanings: Technical Depth, Resume Alignment, Answer Structure, Clarity & Communication. For a partial interview, explicitly assess only the answers received."""


def build_scorecard(groq, candidate_name, target_role, resume_analysis, messages, answer_notes, partial=False):
    try:
        raw = groq.json_chat([
            {"role": "system", "content": "You are a fair interview assessor. Follow the requested JSON schema exactly; do not invent candidate evidence."},
            {"role": "user", "content": scorecard_prompt(candidate_name, target_role, resume_analysis, messages, answer_notes, partial)},
        ], temperature=0.1, max_tokens=3000)
        report = normalize_scorecard(raw)
        expected_answers = sum(message.get("role") in ("user", "candidate") for message in messages)
        if len(report["per_question_breakdown"]) != expected_answers:
            raise ValueError(
                f"Scorecard schema error: expected {expected_answers} per-question items, "
                f"received {len(report['per_question_breakdown'])}."
            )
        if not report["strengths"] or not report["gaps"] or not report["next_study_actions"]:
            raise ValueError("Scorecard schema error: strengths, gaps, and next_study_actions must be non-empty.")
        report["used_fallback"] = False
        report["partial_session"] = partial
        return report, None
    except Exception as exc:
        return deterministic_scorecard(messages, resume_analysis, answer_notes, partial), str(exc)


def normalize_scorecard(raw):
    if not isinstance(raw, dict):
        raise ValueError("Groq scorecard response must be a JSON object.")
    categories = raw.get("category_scores") or raw.get("category_breakdown") or {}
    aliases = {
        "technical_depth": ("technical_depth", "technical_role_knowledge"),
        "resume_alignment": ("resume_alignment", "relevance_resume_alignment"),
        "answer_structure": ("answer_structure", "communication_clarity"),
        "clarity_communication": ("clarity_communication", "confidence_problem_solving"),
    }
    normalized_categories = {}
    for key, names in aliases.items():
        value = next((categories[name] for name in names if name in categories), None)
        if value is None:
            raise ValueError(f"Scorecard missing category score: {key}")
        normalized_categories[key] = _score(value)

    breakdown = raw.get("per_question_breakdown") or raw.get("question_reviews") or []
    normalized_items = []
    for item in breakdown:
        if not isinstance(item, dict):
            continue
        normalized_items.append({
            "question": str(item.get("question", "Question")),
            "user_answer_summary": str(item.get("user_answer_summary", item.get("answer", ""))),
            "score": _score(item.get("score", 0)),
            "what_worked": str(item.get("what_worked", item.get("feedback", ""))),
            "concrete_improvement": str(item.get("concrete_improvement", item.get("improvements", ""))),
            "stronger_sample_answer": str(item.get("stronger_sample_answer", item.get("suggested_answer", ""))),
        })
    score = _score(raw.get("overall_score", round(mean(normalized_categories.values()))))
    return {
        "overall_score": score,
        "category_scores": normalized_categories,
        "per_question_breakdown": normalized_items,
        "strengths": _string_list(raw.get("strengths", [])),
        "gaps": _string_list(raw.get("gaps", raw.get("improvements", []))),
        "next_study_actions": _string_list(raw.get("next_study_actions", [])),
    }


def deterministic_scorecard(messages, resume_analysis, answer_notes, partial=False):
    answers = []
    pending_question = ""
    for message in messages:
        role = message.get("role")
        if role in ("assistant", "interviewer"):
            pending_question = message.get("content", "")
        elif role in ("user", "candidate"):
            answer = message.get("content", "")
            words = re.findall(r"\b[\w+#.-]+\b", answer)
            specificity = min(35, len(set(words)) * 1.2)
            structure = 20 if len(words) >= 35 else 12 if len(words) >= 15 else 5
            evidence = 15 if re.search(r"\d|because|trade.?off|measur|result|impact", answer, re.I) else 6
            score = max(25, min(88, round(28 + specificity + structure + evidence)))
            note = answer_notes[len(answers)] if len(answer_notes) > len(answers) else {}
            answers.append({
                "question": pending_question or "Interview question",
                "user_answer_summary": " ".join(answer.split())[:260],
                "score": _score(note.get("score", score)) if isinstance(note, dict) else score,
                "what_worked": str(note.get("what_worked", "The answer provides a direct response.")) if isinstance(note, dict) else "The answer provides a direct response.",
                "concrete_improvement": str(note.get("improve", "Add a specific example, decision, and measurable outcome.")) if isinstance(note, dict) else "Add a specific example, decision, and measurable outcome.",
                "stronger_sample_answer": "State the context, your specific action, the technical trade-off, and the measured result.",
            })
            pending_question = ""

    if answers:
        avg = round(mean(item["score"] for item in answers))
        scores = {
            "technical_depth": max(25, min(90, avg - 2)),
            "resume_alignment": max(25, min(90, avg + 2)),
            "answer_structure": max(25, min(90, avg)),
            "clarity_communication": max(25, min(90, avg - 1)),
        }
        overall = round(mean(scores.values()))
    else:
        scores = {key: 0 for key in CATEGORY_KEYS}
        overall = 0
    return {
        "overall_score": overall,
        "category_scores": scores,
        "per_question_breakdown": answers,
        "strengths": ["Completed answers were captured in the session transcript."] if answers else [],
        "gaps": ["This score uses the local deterministic rubric because Groq scoring was unavailable."],
        "next_study_actions": ["Practice one role-specific example using context, action, trade-off, and result."],
        "used_fallback": True,
        "partial_session": partial,
    }


def deterministic_answer_note(question, answer, resume_analysis):
    words = re.findall(r"\b[\w+#.-]+\b", answer)
    unique_words = set(word.lower() for word in words)
    resume_analysis = resume_analysis if isinstance(resume_analysis, dict) else {}
    resume_terms = resume_analysis.get("skills", []) + resume_analysis.get("projects", [])
    mentions_resume = any(str(item).lower() in answer.lower() for item in resume_terms if str(item).strip())
    evidence = bool(re.search(r"\d|because|trade.?off|measur|result|impact|tested|latency", answer, re.I))
    score = max(25, min(88, round(35 + min(len(unique_words), 35) * 0.8 + (12 if mentions_resume else 0) + (10 if evidence else 0))))
    return {
        "score": score,
        "what_worked": "The answer was captured and assessed using its specificity and relevance to the resume.",
        "improve": "Connect your action to a technical trade-off and a measurable result.",
    }


def _score(value):
    if isinstance(value, str):
        value = value.strip()
        if "/" in value:
            value = value.split("/", 1)[0]
    result = int(round(float(value)))
    return max(0, min(100, result))


def _string_list(value):
    if isinstance(value, str):
        return [value] if value else []
    return [str(item) for item in value or []]
