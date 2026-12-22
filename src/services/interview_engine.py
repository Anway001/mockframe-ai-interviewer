import re
from difflib import SequenceMatcher
from typing import Dict, List


class InterviewEngine:
    def __init__(self, groq: object, candidate_name: str, target_role: str,
                 resume_analysis: Dict, job_description: str = ""):
        self.groq = groq
        self.candidate_name = candidate_name
        self.target_role = target_role
        self.resume_analysis = resume_analysis
        self.job_description = job_description

    def analyze_resume(self, resume_text: str) -> Dict:
        prompt = f"""Analyze this resume for a candidate applying to: {self.target_role}.\n
Job description (optional): {self.job_description or 'Not provided'}\n
Resume:\n{resume_text}\n
Return ONLY valid JSON with these keys:
skills (array), soft_skills (array), years_of_experience (string), seniority_level (string), projects (array), achievements (array), potential_gaps (array)."""
        return self.groq.json_chat([
            {"role": "system", "content": "You are an expert technical recruiter. Extract concise, evidence-based resume insights."},
            {"role": "user", "content": prompt},
        ])

    def create_opening_question(self, question_count: int) -> str:
        prompt = f"""Create the first question for a real interview for the role: {self.target_role}. Candidate: {self.candidate_name}.\nResume analysis: {self.resume_analysis}\nJob description: {self.job_description or 'Not provided'}\nSession length: {question_count}.\n
Start with a warm greeting that uses the candidate's name and names the exact role. Ask one resume-grounded, role-specific opening question. It should ask the candidate to explain their strongest relevant project or experience and why it qualifies them for this exact role. Do not use a generic greeting or generic 'tell me about yourself' question. Use two short sentences. Return only the spoken message."""
        result = str(self.groq.chat([
            {"role": "system", "content": "You are a senior hiring manager for the exact role named in the prompt. Ask a specific, evidence-based question grounded in the candidate's resume."},
            {"role": "user", "content": prompt},
        ], temperature=0.25, max_tokens=700)).strip()

        if not result:
            result = (
                f"Hi {self.candidate_name}, could you walk me through your strongest project or experience "
                f"and explain why it makes you a strong fit for the {self.target_role} role?"
            )
        return result

    def next_question(self, transcript: List[Dict], question_number: int,
                      asked_questions: List[str] | None = None) -> str:
        prior_questions = asked_questions or [
            item["content"] for item in transcript
            if item.get("role") in ("interviewer", "assistant") and item.get("content")
        ]
        system = (
            "You are a senior hiring manager. Ask exactly one concise, role-specific interview question. "
            "Never repeat a previously asked question, its opening clause, or its central phrasing. "
            "Use the candidate's newest answer and the resume as evidence. Explore a different angle "
            "when a topic has already been covered. Return only the question."
        )
        prompt = f"""Target role: {self.target_role}
Candidate: {self.candidate_name}
Question number: {question_number}
Parsed resume (skills, projects, experience): {self.resume_analysis}
Raw resume context: {self._resume_text if hasattr(self, '_resume_text') else 'See parsed resume above.'}
Job description: {self.job_description or 'Not provided'}
Previously asked questions (do not repeat or paraphrase): {prior_questions}
Full conversation, in order: {transcript}

Ask the next question. The latest candidate answer should directly shape the next probe. Rotate angles across implementation detail, edge cases/security, data modeling/performance, trade-offs, system design, and behavioral ownership. If the candidate mentioned a project or technology, refer to it specifically. Do not include an answer, praise, or a summary."""
        latest_answer = next((item.get("content", "") for item in reversed(transcript)
                              if item.get("role") in ("user", "candidate")), "")
        low_effort = len(re.findall(r"[a-z0-9]+", latest_answer.lower())) <= 2
        diagnostics = {"retry_count": 0, "fallback_triggered": False, "reason": None}
        self.last_question_diagnostics = diagnostics
        if low_effort:
            diagnostics.update({"fallback_triggered": True, "reason": "low_effort_answer"})
            return self._distinct_fallback_question(transcript, prior_questions, question_number, clarify=True)

        for attempt in range(2):
            diagnostics["retry_count"] = attempt
            try:
                result = str(self.groq.chat([
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt if attempt == 0 else prompt + "\nReturn exactly one non-empty question, grounded in one resume skill or project, and avoid every previously asked topic."},
                ], temperature=0.45 if attempt == 0 else 0.4, max_tokens=650 if attempt == 0 else 800)).strip()
            except Exception as exc:
                diagnostics["reason"] = f"{type(exc).__name__}: {exc}"
                if attempt == 0:
                    continue
                break
            if not result:
                diagnostics["reason"] = "empty_content"
                continue
            if not self._question_is_duplicate(result, prior_questions):
                diagnostics["fallback_triggered"] = False
                return result
            diagnostics["reason"] = "duplicate_question"
            prompt += f"\nRejected duplicate generated question: {result}"

        diagnostics["fallback_triggered"] = True
        return self._distinct_fallback_question(transcript, prior_questions, question_number)

    def evaluate_answer(self, question: str, answer: str) -> Dict:
        base_context = f"Target role: {self.target_role}\nResume: {self.resume_analysis}\nQuestion: {question}\nAnswer: {answer}"
        prompts = [
            "Evaluate this interview answer. Return ONLY a valid JSON object with integer score (0-100), what_worked (one concise sentence), and improve (one concrete sentence).",
            "Return only compact JSON: {\"score\": 0, \"what_worked\": \"...\", \"improve\": \"...\"}. Score the answer fairly from 0 to 100.",
        ]
        self.last_answer_diagnostics = {"retry_count": 0, "fallback_triggered": False, "error": None}
        for attempt, instruction in enumerate(prompts):
            try:
                result = self.groq.json_chat([
                    {"role": "system", "content": instruction},
                    {"role": "user", "content": base_context},
                ], temperature=0.1, max_tokens=1200 if attempt == 0 else 900)
                if not isinstance(result, dict) or not str(result.get("score", "")).strip():
                    raise ValueError("Groq returned an incomplete answer evaluation.")
                score = max(0, min(100, int(float(result["score"]))))
                self.last_answer_diagnostics["retry_count"] = attempt
                return {
                    "score": score,
                    "what_worked": str(result.get("what_worked", "The answer addressed the interview question.")),
                    "improve": str(result.get("improve", "Add a specific decision, trade-off, and outcome.")),
                }
            except Exception as exc:
                self.last_answer_diagnostics.update({
                    "retry_count": attempt + 1,
                    "error": f"{type(exc).__name__}: {exc}",
                })

        from .scoring import deterministic_answer_note

        self.last_answer_diagnostics["fallback_triggered"] = True
        return deterministic_answer_note(question, answer, self.resume_analysis)

    @staticmethod
    def _question_is_duplicate(candidate: str, prior_questions: List[str]) -> bool:
        def tokens(text):
            return set(re.findall(r"[a-z0-9]+", text.lower())) - {"what", "how", "why", "the", "and", "for", "you", "your", "could", "would", "did", "can"}

        candidate_tokens = tokens(candidate)
        for prior in prior_questions:
            similarity = SequenceMatcher(None, candidate.lower(), prior.lower()).ratio()
            prior_tokens = tokens(prior)
            overlap = len(candidate_tokens & prior_tokens) / max(1, len(candidate_tokens | prior_tokens))
            if similarity >= 0.72 or overlap >= 0.62:
                return True
        return False

    def _distinct_fallback_question(self, transcript: List[Dict], prior_questions: List[str], question_number: int,
                                    clarify: bool = False) -> str:
        analysis = self.resume_analysis if isinstance(self.resume_analysis, dict) else {}
        skills = [str(skill) for skill in analysis.get("skills", []) if str(skill).strip()]
        projects = [str(project) for project in analysis.get("projects", []) if str(project).strip()]
        resume_text = str(self.resume_analysis).lower()
        conversation = " ".join(item.get("content", "") for item in transcript if item.get("role") in ("user", "candidate")).lower()
        resume_candidates = []
        for project in projects:
            resume_candidates.append(f"{f'I only caught a brief reply. ' if clarify else ''}Could you walk me through one concrete technical decision you made in {project} and how you validated it?")
        for skill in skills:
            resume_candidates.append(f"{f'I only caught a brief reply. ' if clarify else ''}Could you describe a specific problem where you used {skill} and how you knew your solution worked?")
        angles = [
            ("jwt", "Which JWT validation and rotation edge case did you account for, and how would you test it?"),
            ("mongo", "Which MongoDB index would you add for the busiest ReelCart query, and how would you verify its impact?"),
            ("node", "How did you handle asynchronous failures and retries in the Node.js request flow?"),
            ("trade", "What trade-off in your project would you revisit first if traffic increased tenfold?"),
            ("system", "How would you redesign the service boundaries and data flow for a system-design scale-up?"),
        ]
        candidates = [question for keyword, question in angles if keyword in resume_text or keyword in conversation]
        candidates.extend(resume_candidates)
        candidates.extend(question for _, question in angles)
        candidates.append(f"{f'I only caught a brief reply. ' if clarify else ''}What concrete design decision in your {self.target_role} work would you change, and what evidence would guide that change?")
        for question in candidates:
            if not self._question_is_duplicate(question, prior_questions):
                return question
        return f"For question {question_number}, what new technical or ownership detail from your {self.target_role} experience have we not covered yet?"

    def score_interview(self, transcript: List[Dict]) -> Dict:
        prompt = f"""Evaluate this complete mock interview transcript.\nCandidate: {self.candidate_name}\nTarget role: {self.target_role}\nResume analysis: {self.resume_analysis}\nTranscript: {transcript}\n
Return ONLY valid JSON matching this structure:
{{
  "overall_score": 0-100,
  "category_breakdown": {{
    "technical_role_knowledge": 0-100,
    "communication_clarity": 0-100,
    "relevance_resume_alignment": 0-100,
    "confidence_problem_solving": 0-100
  }},
  "strengths": ["top strength 1", "top strength 2", "top strength 3"],
  "improvements": ["improvement 1", "improvement 2", "improvement 3"],
  "question_reviews": [
    {{"question": "...", "answer": "...", "score": 0-100, "feedback": "...", "suggested_answer": "..."}}
  ]
}}
Weight: technical 40%, communication 25%, relevance 20%, confidence/problem-solving 15%."""
        return self.groq.json_chat([
            {"role": "system", "content": "You are a fair interview assessor. Be specific and avoid generic praise."},
            {"role": "user", "content": prompt},
        ], temperature=0.2, max_tokens=1600)
