"""Central configuration for NoBarrier-AI. All values come from environment variables (.env)."""
import os

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    # Cloud AI (Gemini). Model ids are configurable so deprecated ids are never hardcoded.
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_TEXT_MODEL = os.getenv("GEMINI_TEXT_MODEL", "gemini-3.8-flash").strip()
    GEMINI_AUDIO_MODEL = os.getenv("GEMINI_AUDIO_MODEL", "gemini-3.8-flash").strip()
    GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts").strip()
    # Tried once (still cloud, same consent) if the main model is overloaded (503) or times out.
    GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite").strip()
    GEMINI_API_VERSION = os.getenv("GEMINI_API_VERSION", "v1beta").strip()  # TTS models are v1beta-only
    GEMINI_TTS_VOICE = os.getenv("GEMINI_TTS_VOICE", "Kore").strip()
    GEMINI_TIMEOUT_S = _int("GEMINI_TIMEOUT_S", 30)

    # Local AI (Gemma via Ollama)
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:1b").strip()
    OLLAMA_TIMEOUT_S = _int("OLLAMA_TIMEOUT_S", 180)
    # Small context keeps RAM use low (SMS are short); model default (32k) needs far more memory.
    OLLAMA_NUM_CTX = _int("OLLAMA_NUM_CTX", 2048)

    # Hosted demo mode: no local AI exists on a remote server, and public cloud endpoints are rate limited.
    HOSTED = os.getenv("HOSTED", "").strip().lower() in ("1", "true", "yes")
    RATE_LIMIT_PER_MIN = _int("RATE_LIMIT_PER_MIN", 20)  # per IP, cloud endpoints only

    # App
    APP_HOST = os.getenv("APP_HOST", "127.0.0.1")  # localhost by default (privacy)
    APP_PORT = _int("APP_PORT", 5000)

    # Limits
    MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB
    MAX_TEXT_CHARS = 5000
    MAX_TTS_CHARS = 1500
    ALLOWED_AUDIO_TYPES = {
        "audio/wav", "audio/x-wav", "audio/wave", "audio/mpeg", "audio/mp3",
        "audio/aac", "audio/ogg", "audio/flac", "audio/x-flac", "audio/aiff",
        "audio/x-aiff", "audio/webm", "audio/mp4", "audio/x-m4a", "audio/m4a",
    }
