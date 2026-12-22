import json
import os
import re
import time
from typing import Optional

from groq import Groq


class GroqService:
    def __init__(self, api_key: Optional[str] = None):
        key = api_key or os.getenv("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY is not configured.")
        self.client = Groq(api_key=key)
        self.configured_model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        self.model = self.configured_model
        configured_fallbacks = os.getenv(
            "GROQ_FALLBACK_MODELS",
            "llama-3.1-8b-instant,llama-3.3-70b-versatile",
        )
        self.fallback_models = [model.strip() for model in configured_fallbacks.split(",") if model.strip()]
        self.last_request_diagnostics = {}

    def _chat(self, messages, temperature=0.3, max_tokens=1800, json_mode=False):
        kwargs = {}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        last_error = None
        retry_count = 0

        for model in self._models_to_try():
            for attempt in range(2):
                try:
                    response = self.client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        stream=False,
                        **kwargs,
                    )
                    choices = getattr(response, "choices", None) or []
                    choice = choices[0] if choices else None
                    message = getattr(choice, "message", None)
                    content = getattr(message, "content", None)
                    self.model = model
                    self.last_request_diagnostics = {
                        "status_code": getattr(response, "status_code", None) or 200,
                        "model": getattr(response, "model", None) or model,
                        "finish_reason": getattr(choice, "finish_reason", None),
                        "usage": self._plain_value(getattr(response, "usage", None)),
                        "reasoning": self._plain_value(getattr(message, "reasoning", None) or getattr(message, "reasoning_content", None)),
                        "tool_calls": self._plain_value(getattr(message, "tool_calls", None)),
                        "retry_count": retry_count,
                        "fallback_model_used": model != self.configured_model,
                        "empty_content": not bool(content and str(content).strip()),
                    }
                    return self._content_text(content)
                except Exception as exc:
                    last_error = exc
                    status = getattr(exc, "status_code", None)
                    self.last_request_diagnostics = {
                        "status_code": status,
                        "model": model,
                        "finish_reason": None,
                        "usage": None,
                        "reasoning": None,
                        "tool_calls": None,
                        "retry_count": retry_count,
                        "fallback_model_used": model != self.configured_model,
                        "error": self._redact(f"{type(exc).__name__}: {exc}"),
                    }
                    if status == 429 or "429" in str(exc):
                        retry_count += 1
                        if attempt == 0:
                            time.sleep(1)
                        continue
                    if self._resolve_model_error(exc):
                        break
                    status_label = f"HTTP {status}" if status is not None else "no HTTP status"
                    raise RuntimeError(f"Groq request failed ({status_label}): {type(exc).__name__}: {exc}") from exc

        raise RuntimeError(
            "No supported Groq chat model was available. "
            "Set GROQ_MODEL or GROQ_FALLBACK_MODELS to a currently available chat model. "
            f"Last error: {type(last_error).__name__ if last_error else 'Unknown'}: {last_error}"
        )

    def chat(self, messages, temperature=0.5, max_tokens=500):
        return self._chat(messages, temperature, max_tokens)

    def json_chat(self, messages, temperature=0.2, max_tokens=1800):
        content = self._chat(messages, temperature, max_tokens, json_mode=True)
        content = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content, flags=re.IGNORECASE)
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                return json.loads(content[start:end + 1])
            preview = content[:400].replace("\n", " ")
            raise RuntimeError(f"Groq schema/JSON error: {exc}. Response preview: {preview}") from exc

    @staticmethod
    def _content_text(content):
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            return "\n".join(
                str(getattr(part, "text", ""))
                for part in content
                if getattr(part, "text", None)
            ).strip()
        return str(content).strip() if content is not None else ""

    @staticmethod
    def _plain_value(value):
        if value is None:
            return None
        if hasattr(value, "model_dump"):
            return value.model_dump()
        if hasattr(value, "to_dict"):
            return value.to_dict()
        return str(value)

    @staticmethod
    def _redact(value):
        key = os.getenv("GROQ_API_KEY", "")
        return value.replace(key, "[REDACTED]") if key else value

    def _resolve_model_error(self, exc):
        text = str(exc)
        status = getattr(exc, "status_code", None)
        lowered = text.lower()
        return status == 404 or (
            status == 400
            and any(marker in lowered for marker in ("model", "decommission", "not found", "does not exist"))
        ) or "model_not_found" in lowered or "does not exist" in lowered

    def _models_to_try(self):
        candidates = [
            self.configured_model,
            self.model,
            *self.fallback_models,
        ]
        return list(dict.fromkeys(model for model in candidates if model))
