"""NoBarrier-AI: Flask backend. Different Abilities. One Connection."""
import logging
import threading
import time
from collections import defaultdict, deque

from flask import Flask, Response, jsonify, render_template, request
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from services import ServiceError, gemini_service, ollama_service
from services import simplification, transcription, translation
from services.accessibility_engine import compression_metrics, detect_language, plan_adaptation

# Log requests and errors only, never message or audio content.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = Config.MAX_AUDIO_BYTES + 512 * 1024
if Config.HOSTED:  # behind the host's HTTPS proxy: trust one hop so client IPs are real
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


def _rate_limit() -> None:
    """Sliding 60 s window per IP for endpoints that spend the owner's Gemini quota."""
    limit = Config.RATE_LIMIT_PER_MIN
    if limit <= 0:
        return
    now = time.monotonic()
    with _hits_lock:
        q = _hits[request.remote_addr or "?"]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise ServiceError("Too many cloud requests. Please wait a minute and try again.", 429, "rate_limited")
        q.append(now)


def ok(payload: dict, started: float):
    payload["latency_ms"] = int((time.perf_counter() - started) * 1000)
    return jsonify({"ok": True, **payload})


def fail(message: str, status: int, code: str):
    return jsonify({"ok": False, "error": message, "code": code}), status


@app.errorhandler(ServiceError)
def _service_error(e: ServiceError):
    return fail(e.message, e.status, e.code)


@app.errorhandler(413)
def _too_large(_e):
    return fail("Upload is too large (max 10 MB).", 413, "too_large")


@app.errorhandler(404)
def _not_found(_e):
    return fail("Not found.", 404, "not_found")


@app.errorhandler(Exception)
def _unexpected(e):
    if isinstance(e, HTTPException):
        return fail(e.name, e.code or 500, "http_error")
    app.logger.exception("Unhandled error: %s", type(e).__name__)
    return fail("Something went wrong on the server. Please try again.", 500, "internal")


def _json_body() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ServiceError("Request body must be JSON.", 400, "bad_json")
    return data


def _text(data: dict, key: str = "text", limit: int = Config.MAX_TEXT_CHARS) -> str:
    value = data.get(key, "")
    if not isinstance(value, str) or not value.strip():
        raise ServiceError("Please enter some text.", 400, "empty_input")
    if len(value) > limit:
        raise ServiceError(f"Text is too long (max {limit} characters).", 413, "too_long")
    return value.strip()


def _require_consent(flag) -> None:
    if flag not in (True, "true", "1", "yes", "on"):
        raise ServiceError("Cloud processing needs your consent. Tick the cloud consent box first.",
                           403, "consent_required")


# ---------------------------------------------------------------- pages
@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    deep = request.args.get("deep") == "1"
    gem = gemini_service.health() if deep else {
        "available": gemini_service.is_configured(),
        "reason": None if gemini_service.is_configured() else "GEMINI_API_KEY not set",
        "models": {"text": Config.GEMINI_TEXT_MODEL, "audio": Config.GEMINI_AUDIO_MODEL,
                   "tts": Config.GEMINI_TTS_MODEL},
        "checked": False,
    }
    return jsonify({"ok": True, "app": "NoBarrier-AI", "hosted": Config.HOSTED, "gemini": gem,
                    "ollama": ollama_service.health()})


# ---------------------------------------------------------------- module 01
@app.post("/api/transcribe")
def api_transcribe():
    t0 = time.perf_counter()
    _require_consent(request.form.get("consent"))
    _rate_limit()
    f = request.files.get("audio")
    if f is None:
        raise ServiceError("No audio file received.", 400, "empty_audio")
    audio = f.read()
    result = transcription.transcribe(
        audio, f.mimetype or "", language=request.form.get("language", "auto"),
        normalize=request.form.get("normalize") in ("true", "1", "on"))
    return ok(result, t0)


# ---------------------------------------------------------------- module 02 (optional cloud voice)
@app.post("/api/tts")
def api_tts():
    data = _json_body()
    _require_consent(data.get("consent"))
    _rate_limit()
    text = _text(data, limit=Config.MAX_TTS_CHARS)
    wav = gemini_service.synthesize_speech(text)
    return Response(wav, mimetype="audio/wav", headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- module 03 (local only)
@app.post("/api/simplify")
def api_simplify():
    t0 = time.perf_counter()
    data = _json_body()
    result = simplification.simplify(_text(data, "message"), data.get("mode", "general"),
                                     data.get("output_language", "bn"))
    return ok(result, t0)


# ---------------------------------------------------------------- module 04
@app.post("/api/translate")
def api_translate():
    t0 = time.perf_counter()
    data = _json_body()
    engine = data.get("engine", "local")
    if engine == "cloud":
        _require_consent(data.get("consent"))
        _rate_limit()
    result = translation.translate(_text(data), data.get("style", "simple"), engine)
    return ok(result, t0)


# ---------------------------------------------------------------- adaptive engine
@app.post("/api/adapt")
def api_adapt():
    """Run the rule-based chain that turns any text into the user's preferred form."""
    t0 = time.perf_counter()
    data = _json_body()
    original = _text(data)
    goal = data.get("goal", "bn_audio")
    if goal not in ("bn_text", "bn_audio", "short_alert", "short_alert_audio"):
        raise ServiceError("Unknown goal.", 400, "bad_goal")
    engine = data.get("engine", "local")
    if engine == "cloud":
        _require_consent(data.get("consent"))
        _rate_limit()

    steps = plan_adaptation(original, goal)
    trace, current, extra = [], original, {}
    for step in steps:
        if step == "translate":
            r = translation.translate(current, "simple", engine)
            current = r["translation"]
            extra["quality_issues"] = r["quality_issues"]
            trace.append({"step": "translate", "engine": engine})
        elif step in ("simplify_emergency", "simplify_general"):
            mode = "emergency" if step == "simplify_emergency" else "general"
            r = simplification.simplify(current, mode, "bn")
            current = r["output"]
            extra = {"fields": r["fields"], "fact_check": r["fact_check"], "quality_issues": r["quality_issues"]}
            trace.append({"step": f"simplify ({mode})", "engine": "local"})
        elif step == "speak":
            trace.append({"step": "speak", "engine": "browser (or cloud voice with consent)"})
    return ok({"goal": goal, "steps": trace, "output": current, "output_language": detect_language(current),
               "speak": goal.endswith("audio"), "metrics": compression_metrics(original, current), **extra}, t0)


if __name__ == "__main__":
    print(f"NoBarrier-AI running at http://{Config.APP_HOST}:{Config.APP_PORT}")
    app.run(host=Config.APP_HOST, port=Config.APP_PORT, debug=False)
