import json
import os
import re
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen


def avatar_configuration():
    embed_url = os.getenv("BEYOND_PRESENCE_EMBED_URL", "").strip()
    if not embed_url:
        return "", "No Beyond Presence embed URL configured. Text Interview Mode is ready as the fallback."
    parsed = urlparse(embed_url)
    if parsed.scheme != "https" or not parsed.netloc:
        return "", "The Beyond Presence embed URL must be a valid HTTPS URL. Text Interview Mode is ready."
    return embed_url, "Beyond Presence embed URL is configured. Browser camera and microphone permissions may be required."


def add_session_correlation(embed_url, session_id):
    parsed = urlparse(embed_url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    parameter = os.getenv("BEYOND_PRESENCE_SESSION_QUERY_PARAM", "session_id").strip()
    if parameter and session_id:
        query[parameter] = session_id
    return urlunparse(parsed._replace(query=urlencode(query)))


def upsert_speech_answer(video_answers, result):
    if not isinstance(result, dict):
        return None
    capture_id = str(result.get("capture_id", ""))
    if not capture_id:
        return None
    record = next((item for item in video_answers if item.get("capture_id") == capture_id), None)
    if record is None:
        record = {"capture_id": capture_id, "final_text": "", "interim_text": "", "text": ""}
        video_answers.append(record)
    record.update({
        "final_text": " ".join(str(result.get("final_text", "")).split()),
        "interim_text": " ".join(str(result.get("interim_text", "")).split()),
        "text": " ".join(str(result.get("answer", "")).split()),
        "status": str(result.get("status", "idle")),
        "error": str(result.get("error", "")),
    })
    return record


def load_call_ended_transcript(session_id, call_id="", api_url=None, api_token=None, timeout=8.0, groq=None):
    api_url = (api_url or os.getenv("BEYOND_PRESENCE_TRANSCRIPT_API_URL", "")).strip()
    api_token = api_token if api_token is not None else os.getenv("BEYOND_PRESENCE_TRANSCRIPT_API_TOKEN", "")
    parsed_url = urlparse(api_url)
    if not api_url:
        return {"ready": False, "error": "Transcript API is not configured.", "turns": []}
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        return {"ready": False, "error": "Transcript API URL must be a public HTTPS endpoint.", "turns": []}
    if not session_id and not call_id:
        return {"ready": False, "error": "A session ID or call ID is required.", "turns": []}

    headers = {"Accept": "application/json"}
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"
    try:
        params = urlencode({key: value for key, value in {"session_id": session_id, "call_id": call_id}.items() if value})
        request_url = f"{api_url}{'&' if parsed_url.query else '?'}{params}" if params else api_url
        request = Request(request_url, headers=headers)
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}"
        if api_token:
            detail = detail.replace(api_token, "[REDACTED]")
        return {"ready": False, "error": f"Transcript service unavailable: {detail}", "turns": []}

    if not isinstance(payload, dict):
        return {"ready": False, "error": "Transcript service returned an invalid response.", "turns": []}
    event = str(payload.get("event", payload.get("status", payload.get("type", "")))).lower()
    if event not in {"call_ended", "ended", "completed"}:
        return {"ready": False, "error": "Call has not ended or no call_ended transcript is stored yet.", "turns": []}
    returned_session_id = str(payload.get("session_id", ""))
    returned_call_id = str(payload.get("call_id", ""))
    if session_id and returned_session_id and returned_session_id != session_id:
        return {"ready": False, "error": "Transcript session ID did not match this interview.", "turns": []}
    if call_id and returned_call_id and returned_call_id != call_id:
        return {"ready": False, "error": "Transcript call ID did not match the requested call.", "turns": []}

    turns = _validated_turns(payload.get("turns", payload.get("pairs", [])))
    raw_transcript = payload.get("transcript", payload.get("raw_transcript", ""))
    if isinstance(raw_transcript, list):
        raw_transcript = "\n".join(
            f"{item.get('speaker', item.get('role', ''))}: {item.get('text', item.get('content', ''))}"
            for item in raw_transcript if isinstance(item, dict)
        )
    elif isinstance(raw_transcript, dict):
        turns = turns or _validated_turns(raw_transcript)
        raw_transcript = raw_transcript.get("text", "")
    if not turns and raw_transcript:
        turns = parse_video_transcript(raw_transcript, groq).get("turns", [])
    return {
        "ready": bool(turns),
        "event": event,
        "session_id": returned_session_id or session_id,
        "call_id": returned_call_id or call_id,
        "event_id": str(payload.get("event_id", payload.get("updated_at", ""))),
        "turns": turns,
        "error": None if turns else "The call ended, but the transcript contained no parseable Q&A turns.",
    }


def parse_video_transcript(raw_transcript, groq=None):
    raw_transcript = str(raw_transcript or "").strip()
    if not raw_transcript:
        return {"turns": [], "used_fallback": True, "error": "Transcript is empty."}

    json_text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw_transcript, flags=re.IGNORECASE)
    try:
        turns = _validated_turns(json.loads(json_text))
        if turns:
            return {"turns": turns, "used_fallback": True, "error": None}
    except (json.JSONDecodeError, TypeError):
        pass

    parse_error = None
    if groq is not None:
        try:
            parsed = groq.json_chat([
                {
                    "role": "system",
                    "content": (
                        "Parse interview transcripts into ordered question and candidate-answer pairs. "
                        "Ignore greetings, timestamps, navigation, advertisements, and external call-to-action text. "
                        "Return ONLY valid JSON with a turns array; each item has question and answer string fields. "
                        "Do not invent missing turns."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Transcript to parse:\n{raw_transcript}",
                },
            ], temperature=0, max_tokens=1600)
            turns = _validated_turns(parsed)
            if turns:
                return {"turns": turns, "used_fallback": False, "error": None}
            parse_error = "Groq returned no complete question-and-answer pairs."
        except Exception as exc:
            parse_error = f"{type(exc).__name__}: {exc}"

    turns = _parse_labeled_turns(raw_transcript)
    return {
        "turns": turns,
        "used_fallback": True,
        "error": parse_error if parse_error else (None if turns else "No labeled question-and-answer pairs were found."),
    }


def _validated_turns(parsed):
    if isinstance(parsed, dict):
        parsed_turns = parsed.get("turns", parsed.get("pairs", []))
    elif isinstance(parsed, list):
        parsed_turns = parsed
    else:
        return []
    turns = []
    for item in parsed_turns if isinstance(parsed_turns, list) else []:
        if not isinstance(item, dict):
            continue
        question = " ".join(str(item.get("question", "")).split())
        answer = " ".join(str(item.get("answer", item.get("candidate_answer", ""))).split())
        if question and answer:
            turns.append({"question": question, "answer": answer})
    return turns


def _parse_labeled_turns(raw_transcript):
    raw_transcript = re.sub(r"\*\*(.*?)\*\*", r"\1", raw_transcript)
    raw_transcript = re.sub(r"(?m)^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", raw_transcript)
    label_pattern = re.compile(
        r"^\s*(interviewer|ai mock interviewer|ai interviewer|ai|avatar|assistant|candidate|user|you|human|speaker\s*[12]|question|answer|q|a)\s*[:\-]\s*(.*)$",
        re.IGNORECASE,
    )
    statements = []
    current_role = None
    current_text = []
    for line in raw_transcript.splitlines():
        match = label_pattern.match(line)
        if match:
            if current_role and current_text:
                statements.append((current_role, " ".join(current_text).strip()))
            label = re.sub(r"\s+", " ", match.group(1).lower())
            if label in {"candidate", "user", "you", "human", "speaker 2", "answer", "a"}:
                current_role = "candidate"
            elif label in {"interviewer", "ai mock interviewer", "ai interviewer", "ai", "avatar", "assistant", "speaker 1", "question", "q"}:
                current_role = "interviewer"
            else:
                current_role = None
            current_text = [match.group(2).strip()] if match.group(2).strip() else []
        elif current_role and line.strip():
            current_text.append(line.strip())
    if current_role and current_text:
        statements.append((current_role, " ".join(current_text).strip()))

    turns = []
    pending_question = ""
    pending_answer = []
    for role, text in statements:
        if not text:
            continue
        if role == "interviewer":
            if pending_question and pending_answer:
                turns.append({"question": pending_question, "answer": " ".join(pending_answer)})
                pending_question = ""
                pending_answer = []
            if pending_question:
                pending_question = f"{pending_question} {text}"
            else:
                pending_question = text
        elif pending_question:
            pending_answer.append(text)
    if pending_question and pending_answer:
        turns.append({"question": pending_question, "answer": " ".join(pending_answer)})
    return turns
