"""
Unified LLM wrapper with automatic free-tier fallback:
  Gemini Flash (primary, supports Vision + JSON schema) -> Groq (fallback) -> Anthropic (optional)

Every caller treats the LLM as optional: `available()` is False when no API key is configured,
and every call raises LLMError on failure so callers fall back cleanly to offline engines.
"""
import base64
import json
import logging

import httpx

from config import Config

log = logging.getLogger("alip.llm")


class LLMError(RuntimeError):
    pass


_anthropic_client = None


def _unique_models(*candidates):
    seen, out = set(), []
    for m in candidates:
        m = (m or "").strip()
        if m and m not in seen:
            seen.add(m)
            out.append(m)
    return out


def _gemini_models():
    return _unique_models(Config.GEMINI_MODEL, "gemini-3.5-flash-lite", "gemini-3.1-flash-lite")


def _groq_models():
    return _unique_models(Config.GROQ_MODEL, "openai/gpt-oss-120b", "openai/gpt-oss-20b")


def _anthropic_available():
    if not Config.ANTHROPIC_API_KEY:
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def available():
    return bool(Config.GEMINI_API_KEY or Config.GROQ_API_KEY or _anthropic_available())


def active_model_label():
    parts = []
    if Config.GEMINI_API_KEY:
        parts.append(Config.GEMINI_MODEL or "gemini-3.5-flash-lite")
    if Config.GROQ_API_KEY:
        parts.append(Config.GROQ_MODEL or "openai/gpt-oss-120b")
    if _anthropic_available():
        parts.append(Config.ANTHROPIC_MODEL)
    return " -> ".join(parts) if parts else None


def _get_anthropic_client():
    global _anthropic_client
    if _anthropic_client is None:
        import anthropic

        _anthropic_client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY, max_retries=2, timeout=120)
    return _anthropic_client


def _strip_json_fences(text):
    t = text.strip()
    if t.startswith("```"):
        lines = t.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    return t


def _call_gemini(system, prompt, *, max_tokens=4000, images=None, schema=None):
    parts = []
    for data, media_type in images or []:
        parts.append({"inline_data": {"mime_type": media_type, "data": base64.b64encode(data).decode()}})
    parts.append({"text": prompt})

    gen_config = {"maxOutputTokens": max_tokens, "temperature": 0.2}
    if schema is not None:
        gen_config["responseMimeType"] = "application/json"
        gen_config["responseJsonSchema"] = schema

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": gen_config,
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}

    last_err = "Gemini failed"
    for model in _gemini_models():
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            resp = httpx.post(url, headers={"x-goog-api-key": Config.GEMINI_API_KEY}, json=payload, timeout=45.0)
            if resp.status_code != 200:
                last_err = f"Gemini {model} HTTP {resp.status_code}"
                log.warning("%s: %s", last_err, resp.text[:200])
                continue
            candidates = resp.json().get("candidates") or []
            if not candidates:
                last_err = f"Gemini {model} returned no candidates"
                continue
            out_parts = candidates[0].get("content", {}).get("parts") or []
            text = "\n".join(p.get("text", "") for p in out_parts if p.get("text") and not p.get("thought")).strip()
            if text:
                return text
            last_err = f"Gemini {model} returned empty text"
        except Exception as exc:
            last_err = f"Gemini {model}: {exc}"
            log.warning("Gemini call failed (%s): %s", model, exc)
    raise LLMError(last_err)


def _call_groq(system, prompt, *, max_tokens=4000, schema=None):
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    user_content = prompt
    if schema is not None:
        user_content = (
            f"{prompt}\n\nReturn ONLY a valid JSON object strictly matching this JSON Schema:\n{json.dumps(schema)}"
        )
    messages.append({"role": "user", "content": user_content})

    last_err = "Groq failed"
    for model in _groq_models():
        body = {
            "model": model,
            "messages": messages,
            "max_tokens": min(max_tokens, 6000),
            "temperature": 0.2,
        }
        if schema is not None:
            body["response_format"] = {"type": "json_object"}
        try:
            resp = httpx.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {Config.GROQ_API_KEY}"},
                json=body,
                timeout=45.0,
            )
            if resp.status_code != 200:
                last_err = f"Groq {model} HTTP {resp.status_code}"
                log.warning("%s: %s", last_err, resp.text[:200])
                continue
            choices = resp.json().get("choices") or []
            if not choices:
                last_err = f"Groq {model} returned no choices"
                continue
            text = (choices[0].get("message", {}).get("content") or "").strip()
            if text:
                return text
            last_err = f"Groq {model} returned empty text"
        except Exception as exc:
            last_err = f"Groq {model}: {exc}"
            log.warning("Groq call failed (%s): %s", model, exc)
    raise LLMError(last_err)


def _anthropic_text(message):
    if getattr(message, "stop_reason", "") == "refusal":
        raise LLMError("The model declined this request.")
    parts = [b.text for b in message.content if getattr(b, "type", "") == "text"]
    text = "\n".join(parts).strip()
    if not text:
        raise LLMError("Empty response from the model.")
    return text


def _call_anthropic(system, prompt, *, max_tokens=4000, effort="low", images=None, schema=None):
    content = []
    for data, media_type in images or []:
        content.append(
            {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}}
        )
    content.append({"type": "text", "text": prompt})
    output_config = {"effort": effort}
    if schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    try:
        message = _get_anthropic_client().messages.create(
            model=Config.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=system,
            output_config=output_config,
            messages=[{"role": "user", "content": content}],
        )
    except Exception as exc:
        log.warning("Anthropic call failed: %s", exc)
        raise LLMError(str(exc)) from exc
    return _anthropic_text(message)


def complete(system, prompt, max_tokens=4000, effort="low", images=None):
    """Plain-text completion. `images` is a list of (bytes, media_type)."""
    if not available():
        raise LLMError("No language model is configured.")
    errors = []
    if Config.GEMINI_API_KEY:
        try:
            return _call_gemini(system, prompt, max_tokens=max_tokens, images=images)
        except LLMError as exc:
            errors.append(str(exc))
    if Config.GROQ_API_KEY and not images:
        try:
            return _call_groq(system, prompt, max_tokens=max_tokens)
        except LLMError as exc:
            errors.append(str(exc))
    if _anthropic_available():
        try:
            return _call_anthropic(system, prompt, max_tokens=max_tokens, effort=effort, images=images)
        except LLMError as exc:
            errors.append(str(exc))
    raise LLMError("; ".join(errors) or "All configured language models failed.")


def complete_json(system, prompt, schema, max_tokens=6000, effort="low", images=None):
    """Structured output constrained to `schema` (JSON Schema). Returns the parsed object."""
    if not available():
        raise LLMError("No language model is configured.")
    errors = []
    if Config.GEMINI_API_KEY:
        try:
            raw = _call_gemini(system, prompt, max_tokens=max_tokens, images=images, schema=schema)
            return json.loads(_strip_json_fences(raw))
        except (LLMError, json.JSONDecodeError) as exc:
            errors.append(str(exc))
    if Config.GROQ_API_KEY and not images:
        try:
            raw = _call_groq(system, prompt, max_tokens=max_tokens, schema=schema)
            return json.loads(_strip_json_fences(raw))
        except (LLMError, json.JSONDecodeError) as exc:
            errors.append(str(exc))
    if _anthropic_available():
        try:
            raw = _call_anthropic(system, prompt, max_tokens=max_tokens, effort=effort, images=images, schema=schema)
            return json.loads(_strip_json_fences(raw))
        except (LLMError, json.JSONDecodeError) as exc:
            errors.append(str(exc))
    raise LLMError("; ".join(errors) or "The model returned malformed JSON.")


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
