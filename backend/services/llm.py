"""
Thin wrapper around the Anthropic SDK.

Every caller treats the LLM as optional: `available()` is False when no ANTHROPIC_API_KEY is configured (or the
SDK is missing), and every call raises LLMError on failure so the caller can fall back to its offline engine.
"""
import base64
import json
import logging

from config import Config

log = logging.getLogger("alip.llm")


class LLMError(RuntimeError):
    pass


_client = None


def available():
    if not Config.ANTHROPIC_API_KEY:
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _get_client():
    global _client
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY, max_retries=2, timeout=120)
    return _client


def _text_of(message):
    if getattr(message, "stop_reason", "") == "refusal":
        raise LLMError("The model declined this request.")
    parts = [b.text for b in message.content if getattr(b, "type", "") == "text"]
    text = "\n".join(parts).strip()
    if not text:
        raise LLMError("Empty response from the model.")
    return text


def complete(system, prompt, max_tokens=4000, effort="low", images=None):
    """Plain-text completion. `images` is a list of (bytes, media_type)."""
    if not available():
        raise LLMError("No language model is configured.")
    content = []
    for data, media_type in images or []:
        content.append(
            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}}
        )
    content.append({"type": "text", "text": prompt})
    try:
        message = _get_client().messages.create(
            model=Config.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=system,
            output_config={"effort": effort},
            messages=[{"role": "user", "content": content}],
        )
    except Exception as exc:  # network, auth, rate limit, bad request: caller falls back
        log.warning("LLM call failed: %s", exc)
        raise LLMError(str(exc)) from exc
    return _text_of(message)


def complete_json(system, prompt, schema, max_tokens=6000, effort="low", images=None):
    """Structured output constrained to `schema` (JSON Schema). Returns the parsed object."""
    if not available():
        raise LLMError("No language model is configured.")
    content = []
    for data, media_type in images or []:
        content.append(
            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}}
        )
    content.append({"type": "text", "text": prompt})
    try:
        message = _get_client().messages.create(
            model=Config.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=system,
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": content}],
        )
    except Exception as exc:
        log.warning("LLM JSON call failed: %s", exc)
        raise LLMError(str(exc)) from exc
    text = _text_of(message)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMError("The model returned malformed JSON.") from exc


def obj(properties, required=None):
    """Small helper for strict JSON schemas."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(required if required is not None else properties.keys()),
        "additionalProperties": False,
    }


def arr(items):
    return {"type": "array", "items": items}


STR = {"type": "string"}
INT = {"type": "integer"}
NUM = {"type": "number"}
BOOL = {"type": "boolean"}
