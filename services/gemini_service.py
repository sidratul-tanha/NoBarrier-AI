"""Cloud AI engine: Google Gemini (google-genai SDK).

Only called after the user has given explicit cloud consent. Never logs content.
"""
import io
import json
import logging
import re
import wave

from config import Config
from services import ServiceError

log = logging.getLogger(__name__)

_client = None


def is_configured() -> bool:
    return bool(Config.GEMINI_API_KEY)


def _get_client():
    global _client
    if not is_configured():
        raise ServiceError(
            "Gemini API key is not configured. Add GEMINI_API_KEY to the .env file and restart.",
            503, "gemini_not_configured")
    if _client is None:
        from google import genai
        from google.genai import types
        _client = genai.Client(
            api_key=Config.GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version=Config.GEMINI_API_VERSION,
                                           timeout=Config.GEMINI_TIMEOUT_S * 1000),
        )
    return _client


def _map_error(exc: Exception) -> ServiceError:
    """Translate SDK/network errors into safe messages (no internals leaked)."""
    if isinstance(exc, ServiceError):
        return exc
    text = str(exc).lower()
    code = getattr(exc, "code", None)
    log.warning("Gemini request failed: %s", type(exc).__name__)
    if code in (401, 403) or "api key" in text or "permission" in text:
        return ServiceError("Gemini rejected the API key. Check GEMINI_API_KEY in .env.", 502, "gemini_auth")
    if code == 404 or "not found" in text:
        return ServiceError("The configured Gemini model is not available. Check the model names in .env.",
                            502, "gemini_model")
    if (isinstance(code, int) and 500 <= code < 600) or "unavailable" in text or "high demand" in text \
            or "overloaded" in text:
        return ServiceError("Gemini is busy or having a server problem. Please try again in a moment.",
                            503, "gemini_busy")
    if code == 429 or "quota" in text or "rate" in text:
        return ServiceError("Gemini quota or rate limit reached. Please wait and try again.", 429, "gemini_quota")
    if "timeout" in text or "timed out" in text or "timeout" in type(exc).__name__.lower():
        return ServiceError("Gemini did not respond in time. Please try again.", 504, "gemini_timeout")
    if "connect" in text or "network" in text or "resolve" in text:
        return ServiceError("Could not reach Gemini. Check the internet connection.", 503, "gemini_network")
    return ServiceError("Gemini request failed. Please try again.", 502, "gemini_error")


def _parse_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    raise ServiceError("Gemini returned an unreadable answer. Please try again.", 502, "gemini_bad_output")


def generate_json(prompt: str, system: str, model: str | None = None, parts: list | None = None) -> dict:
    """Run a prompt (optionally with media parts) and return a JSON object.

    If the main model is busy or times out, the configured cloud fallback model is tried once.
    """
    from google.genai import types
    client = _get_client()
    primary = model or Config.GEMINI_TEXT_MODEL
    candidates = [primary] + ([Config.GEMINI_FALLBACK_MODEL]
                              if Config.GEMINI_FALLBACK_MODEL and Config.GEMINI_FALLBACK_MODEL != primary else [])
    last = None
    for name in candidates:
        try:
            resp = client.models.generate_content(
                model=name,
                contents=(parts or []) + [prompt],
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
        except Exception as exc:  # noqa: BLE001 - mapped to a safe message
            last = _map_error(exc)
            if last.code in ("gemini_busy", "gemini_timeout"):
                log.info("Gemini model busy, trying fallback")
                continue
            raise last from None
        data = _parse_json(resp.text)
        data["_model"] = name
        return data
    raise last


def audio_part(data: bytes, mime_type: str):
    from google.genai import types
    return types.Part.from_bytes(data=data, mime_type=mime_type)


def _pcm_to_wav(pcm: bytes, rate: int = 24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return buf.getvalue()


def synthesize_speech(text: str) -> bytes:
    """Gemini TTS -> WAV bytes."""
    from google.genai import types
    client = _get_client()
    try:
        resp = client.models.generate_content(
            model=Config.GEMINI_TTS_MODEL,
            contents=text,  # text only: any instruction prefix would be spoken aloud
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=Config.GEMINI_TTS_VOICE)
                    )
                ),
            ),
        )
        part = resp.candidates[0].content.parts[0].inline_data
    except Exception as exc:  # noqa: BLE001
        raise _map_error(exc) from None
    if not part or not part.data:
        raise ServiceError("Gemini did not return any audio.", 502, "gemini_no_audio")
    mime = (part.mime_type or "").lower()
    if "wav" in mime:
        return part.data
    rate = 24000
    m = re.search(r"rate=(\d+)", mime)
    if m:
        rate = int(m.group(1))
    return _pcm_to_wav(part.data, rate)


def health() -> dict:
    """Check key + that configured models exist. One cheap metadata call per model."""
    if not is_configured():
        return {"available": False, "reason": "GEMINI_API_KEY not set"}
    try:
        client = _get_client()
        models = {}
        for role, name in (("text", Config.GEMINI_TEXT_MODEL), ("audio", Config.GEMINI_AUDIO_MODEL),
                           ("tts", Config.GEMINI_TTS_MODEL)):
            if name in models.values():
                models[role] = name
                continue
            client.models.get(model=name)
            models[role] = name
        return {"available": True, "models": models}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": _map_error(exc).message}
