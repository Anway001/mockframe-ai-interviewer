import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse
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
        "captured_at": str(result.get("captured_at") or record.get("captured_at", "")),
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


# --- Native Beyond Presence Managed Agent transcript API -------------------
# Docs: https://docs.bey.dev/concepts/agents/webhook-events (message/call_ended
# webhooks) and https://docs.bey.dev/concepts/api (REST). Streamlit cannot
# receive inbound webhooks, so this polls the same underlying conversation
# data over REST instead: GET /v1/conversations/{id}/messages returns the
# chronological, speaker-identified transcript. No candidate action needed.

DEFAULT_BEY_API_BASE_URL = "https://api.bey.dev"
# Conversation correlation allowance: the Bey conversation is created inside
# the cross-origin iframe shortly after this app renders it, so its
# started_at can precede our recorded render time only by clock/queue skew.
_BEY_MATCH_SKEW = timedelta(seconds=120)
_BEY_SENDER_ROLES = {
    "ai": "interviewer",
    "agent": "interviewer",
    "assistant": "interviewer",
    "interviewer": "interviewer",
    "avatar": "interviewer",
    "user": "candidate",
    "candidate": "candidate",
    "human": "candidate",
}


def bey_api_base_url(base_url=None):
    return (base_url or os.getenv("BEYOND_PRESENCE_API_BASE_URL", "") or DEFAULT_BEY_API_BASE_URL).strip().rstrip("/")


def bey_native_configured(api_key=None):
    key = os.getenv("BEYOND_PRESENCE_API_KEY", "").strip() if api_key is None else str(api_key).strip()
    return bool(key)


def automatic_transcript_configured():
    """True when a no-candidate-action transcript source exists (native Bey
    REST API, or the external webhook transcript store)."""
    return bey_native_configured() or bool(os.getenv("BEYOND_PRESENCE_TRANSCRIPT_API_URL", "").strip())


def bey_agent_id_from_embed_url(embed_url=None):
    """The Managed Agent id is the path segment after bey.chat/ in the embed URL."""
    url = (embed_url if embed_url is not None else os.getenv("BEYOND_PRESENCE_EMBED_URL", "")).strip()
    if not url:
        return ""
    path = urlparse(url).path.strip("/")
    return path.split("/")[0] if path else ""


def _parse_iso_datetime(value):
    if isinstance(value, datetime):
        parsed = value
    elif value:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _bey_request(path, api_key=None, timeout=8.0, base_url=None):
    key = os.getenv("BEYOND_PRESENCE_API_KEY", "").strip() if api_key is None else str(api_key).strip()
    if not key:
        return None, "BEYOND_PRESENCE_API_KEY is not configured, so the Beyond Presence conversation API cannot be queried."
    request = Request(
        f"{bey_api_base_url(base_url)}{path}",
        headers={"Accept": "application/json", "x-api-key": key},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8")), None
    except Exception as exc:
        detail = f"{type(exc).__name__}: {exc}".replace(key, "[REDACTED]")
        return None, f"Beyond Presence API request failed: {detail}"


def normalize_bey_messages(raw_messages):
    """Normalize Bey conversation messages to ordered, speaker-tagged turns.

    Input items look like {"message": "...", "sent_at": "...", "sender": "ai"|"user"}
    (webhook/message payloads use sender "agent" and a "text"/"content" field;
    both are accepted). Provider order is chronological and preserved.
    """
    messages = []
    for item in raw_messages or []:
        if not isinstance(item, dict):
            continue
        sender = str(item.get("sender", item.get("role", ""))).strip().lower()
        role = _BEY_SENDER_ROLES.get(sender)
        if not role:
            continue
        content = " ".join(str(item.get("message", item.get("text", item.get("content", "")))).split())
        if not content:
            continue
        messages.append({
            "role": role,
            "content": content,
            "sent_at": str(item.get("sent_at", item.get("timestamp", "")) or ""),
            "sender": sender,
        })
    return messages


def bey_messages_to_turns(messages):
    """Pair normalized messages into question/answer turns.

    Consecutive same-speaker messages are merged (preserving first/last
    timestamps). Returns (turns, trailing_question) where trailing_question
    is an interviewer message with no candidate answer yet (incomplete turn).
    """
    merged = []
    for item in messages or []:
        role = item.get("role")
        content = " ".join(str(item.get("content", "")).split())
        if role not in ("interviewer", "candidate") or not content:
            continue
        sent_at = str(item.get("sent_at", "") or "")
        if merged and merged[-1]["role"] == role:
            merged[-1]["content"] = f"{merged[-1]['content']} {content}"
            if sent_at:
                merged[-1]["sent_at"] = sent_at
        else:
            merged.append({"role": role, "content": content, "sent_at": sent_at})

    turns = []
    pending = None
    for item in merged:
        if item["role"] == "interviewer":
            if pending is not None:
                # Previous question never answered; it stays unpaired.
                pending = item
            else:
                pending = item
        elif pending is not None:
            turns.append({
                "question": pending["content"],
                "answer": item["content"],
                "question_at": pending.get("sent_at", ""),
                "answer_at": item.get("sent_at", ""),
                "source": "bey_native",
            })
            pending = None
    trailing_question = pending["content"] if pending else ""
    return turns, trailing_question


def _normalize_bey_conversation(item):
    if not isinstance(item, dict):
        return None
    status = item.get("status") if isinstance(item.get("status"), dict) else {}
    return {
        "id": str(item.get("id", "") or ""),
        "agent_id": str(item.get("agent_id", "") or ""),
        "user_name": str(item.get("user_name", "") or ""),
        "status_type": str(status.get("type", item.get("status", "")) or ""),
        "started_at": str(status.get("started_at", item.get("started_at", "")) or ""),
        "ended_at": str(status.get("ended_at", item.get("ended_at", "")) or ""),
    }


def bey_list_conversations(limit=10, api_key=None, timeout=8.0, base_url=None):
    payload, error = _bey_request(f"/v1/conversations?limit={int(limit)}", api_key=api_key, timeout=timeout, base_url=base_url)
    if error:
        return {"ready": False, "conversations": [], "error": error}
    items = payload.get("data", []) if isinstance(payload, dict) else payload
    conversations = [c for c in (_normalize_bey_conversation(item) for item in items or []) if c and c["id"]]
    return {"ready": True, "conversations": conversations, "error": None}


def bey_get_conversation_messages(conversation_id, api_key=None, timeout=8.0, base_url=None):
    payload, error = _bey_request(
        f"/v1/conversations/{quote(str(conversation_id), safe='')}/messages",
        api_key=api_key, timeout=timeout, base_url=base_url,
    )
    if error:
        return {"ready": False, "messages": [], "error": error}
    return {"ready": True, "messages": normalize_bey_messages(payload), "error": None}


def resolve_bey_conversation(session_started_at=None, agent_id=None, exclude_ids=(), limit=10, api_key=None, timeout=8.0, base_url=None):
    """Find the Bey conversation belonging to this MockFrame session.

    Matching: same agent (from the embed URL), started_at at/after the
    session start (minus a small skew), not already claimed by another
    MockFrame session (exclude_ids), status ongoing/completed. Most recent
    match wins.
    """
    listed = bey_list_conversations(limit=limit, api_key=api_key, timeout=timeout, base_url=base_url)
    if not listed["ready"]:
        return {"ready": False, "conversation_id": "", "status_type": "", "started_at": "", "error": listed["error"]}
    excluded = {str(item) for item in exclude_ids or () if str(item)}
    session_start = _parse_iso_datetime(session_started_at)
    earliest = session_start - _BEY_MATCH_SKEW if session_start else None
    candidates = []
    for conv in listed["conversations"]:
        if conv["id"] in excluded:
            continue
        if agent_id and conv["agent_id"] and conv["agent_id"] != agent_id:
            continue
        if conv["status_type"] == "to_start":
            continue
        started = _parse_iso_datetime(conv["started_at"])
        if earliest and started and started < earliest:
            continue
        candidates.append((started or datetime.min.replace(tzinfo=timezone.utc), conv))
    if not candidates:
        return {
            "ready": False, "conversation_id": "", "status_type": "", "started_at": "",
            "error": "No Beyond Presence conversation for this agent has started since this interview session began yet.",
        }
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    chosen = candidates[0][1]
    return {
        "ready": True,
        "conversation_id": chosen["id"],
        "status_type": chosen["status_type"],
        "started_at": chosen["started_at"],
        "error": None,
    }


def load_bey_transcript(conversation_id=None, session_started_at=None, agent_id=None, exclude_ids=(), api_key=None, timeout=8.0, base_url=None):
    """Retrieve the native Bey transcript for one interview session.

    With conversation_id, that conversation is used directly (manual entry or
    a previously resolved/pinned id). Without it, the conversation is resolved
    from the agent + session start window. Returns normalized messages plus
    paired turns, preserving order and timestamps.
    """
    base = {
        "ready": False, "source": "bey_native", "conversation_id": "",
        "status_type": "", "complete": False, "messages": [], "turns": [],
        "trailing_question": "", "error": None,
    }
    if not bey_native_configured(api_key):
        base["error"] = "BEYOND_PRESENCE_API_KEY is not configured, so the Beyond Presence conversation API cannot be queried."
        return base

    status_type = ""
    resolved_id = str(conversation_id or "").strip()
    if not resolved_id:
        resolved = resolve_bey_conversation(
            session_started_at=session_started_at, agent_id=agent_id,
            exclude_ids=exclude_ids, api_key=api_key, timeout=timeout, base_url=base_url,
        )
        if not resolved["ready"]:
            base["error"] = resolved["error"]
            return base
        resolved_id = resolved["conversation_id"]
        status_type = resolved["status_type"]
    else:
        # Refresh status so callers know whether the call has ended.
        payload, error = _bey_request(
            f"/v1/conversations/{quote(resolved_id, safe='')}",
            api_key=api_key, timeout=timeout, base_url=base_url,
        )
        if not error and isinstance(payload, dict):
            normalized = _normalize_bey_conversation(payload)
            if normalized:
                status_type = normalized["status_type"]

    fetched = bey_get_conversation_messages(resolved_id, api_key=api_key, timeout=timeout, base_url=base_url)
    if not fetched["ready"]:
        base.update({"conversation_id": resolved_id, "status_type": status_type, "error": fetched["error"]})
        return base
    turns, trailing_question = bey_messages_to_turns(fetched["messages"])
    base.update({
        "ready": True,
        "conversation_id": resolved_id,
        "status_type": status_type,
        "complete": status_type == "completed",
        "messages": fetched["messages"],
        "turns": turns,
        "trailing_question": trailing_question,
        "error": None if (turns or fetched["messages"]) else "The Beyond Presence conversation has no messages yet.",
    })
    return base
