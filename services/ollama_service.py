"""Local AI engine: Gemma through Ollama, running on this computer.

There is deliberately NO fallback to the cloud here: if Ollama is down, the caller gets an error.
"""
import json
import logging
import re

import requests

from config import Config
from services import ServiceError

log = logging.getLogger(__name__)


HOSTED_MSG = ("Local AI (Gemma) runs only on your own computer, so it is not available in this hosted demo. "
              "Use the cloud options, or run NoBarrier-AI locally for private processing.")


def chat_json(system: str, user: str) -> dict:
    """Send one chat turn to the local Gemma model and return its JSON object answer."""
    if Config.HOSTED:
        raise ServiceError(HOSTED_MSG, 503, "local_unavailable")
    payload = {
        "model": Config.OLLAMA_MODEL,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1, "num_ctx": Config.OLLAMA_NUM_CTX},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    try:
        r = requests.post(f"{Config.OLLAMA_BASE_URL}/api/chat", json=payload, timeout=Config.OLLAMA_TIMEOUT_S)
    except requests.exceptions.ConnectionError:
        raise ServiceError("Local AI (Ollama) is not running. Start Ollama and try again. "
                           "No cloud fallback is used for private messages.", 503, "ollama_down") from None
    except requests.exceptions.Timeout:
        raise ServiceError("Local AI took too long to answer. Try a shorter message.", 504, "ollama_timeout") from None
    if r.status_code == 404:
        raise ServiceError(f"Local model '{Config.OLLAMA_MODEL}' is not installed. "
                           f"Run: ollama pull {Config.OLLAMA_MODEL}", 503, "ollama_model_missing")
    if r.status_code >= 400:
        log.warning("Ollama returned HTTP %s", r.status_code)
        try:
            detail = str(r.json().get("error", "")).lower()
        except ValueError:
            detail = ""
        if "allocate" in detail or "memory" in detail or "mem_buffer" in detail:
            raise ServiceError("Local AI could not load: the computer is out of free memory. "
                               "Close some apps or browser tabs and try again.", 503, "ollama_no_memory")
        raise ServiceError("Local AI returned an error. Check that Ollama is healthy.", 502, "ollama_error")
    try:
        content = r.json()["message"]["content"]
    except (ValueError, KeyError, TypeError):
        raise ServiceError("Local AI returned an unexpected response.", 502, "ollama_bad_output") from None
    return parse_json_loose(content)


def parse_json_loose(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not m:
            raise ServiceError("Local AI answer could not be read. Please try again.", 502, "ollama_bad_output") from None
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            raise ServiceError("Local AI answer could not be read. Please try again.", 502,
                               "ollama_bad_output") from None
    if not isinstance(data, dict):
        raise ServiceError("Local AI answer had the wrong format.", 502, "ollama_bad_output")
    return data


def health() -> dict:
    if Config.HOSTED:
        return {"available": False, "model": Config.OLLAMA_MODEL, "reason": HOSTED_MSG}
    try:
        r = requests.get(f"{Config.OLLAMA_BASE_URL}/api/tags", timeout=3)
        r.raise_for_status()
        names = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:  # noqa: BLE001
        return {"available": False, "reason": "Ollama is not running", "model": Config.OLLAMA_MODEL}
    want = Config.OLLAMA_MODEL
    installed = want in names or f"{want}:latest" in names
    return {
        "available": installed,
        "model": want,
        "reason": None if installed else f"Model not installed. Run: ollama pull {want}",
    }
