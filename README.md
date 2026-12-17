# NoBarrier-AI

**AI-Powered Inclusive and Resilient Telecommunication Platform for Accessible Digital Communication**

*Different Abilities. One Connection.*

GDG DevFest Hackathon · Sector: **Telecommunication**

---

## 1. Problem

Most telecom systems assume that users can see, hear, speak and read English.

- Blind and low-vision users cannot read SMS easily.
- Deaf and hard-of-hearing users miss voice communication.
- Non-speaking users cannot make themselves heard on a call.
- In Bangladesh, telecom notifications are often written in complex English.
- During floods and cyclones, long alerts are slow to send and hard to understand on weak networks.

Existing tools handle each of these problems separately.

## 2. Solution

NoBarrier-AI is one lightweight web app with four connected modules. Output from one module can feed straight into another.

| # | Module | Bengali name | Engine |
|---|---|---|---|
| 01 | Speak to Text | কথা থেকে লেখা | Google Gemini (cloud, needs consent) |
| 02 | Text to Voice | লেখা থেকে কথা | Browser SpeechSynthesis (on device); Gemini TTS optional, needs consent |
| 03 | Smart SMS: simplification and semantic compression | সহজ বার্তা | Gemma via Ollama (**local only**) |
| 04 | English → Bengali translation | বাংলা অনুবাদ | Gemma (private, default) or Gemini (cloud, needs consent) |

**Adaptive Accessibility Engine.** A small set of rules picks the steps needed to turn any message into the form the user wants:

- English → Bengali → audio
- Long emergency report → short Bengali alert → audio
- Complex telecom SMS → simple Bengali

It also measures UTF-8 payload size and checks whether any numbers were dropped or added. See [docs/architecture.md](docs/architecture.md).

## 3. Target users

- Blind and low-vision people
- Deaf and hard-of-hearing people
- People with speech disabilities
- Elderly people
- People with limited English or low digital literacy
- People in disaster-prone or low-connectivity areas

Users pick input and output methods. The app never asks about disability.

## 4. Technology stack

- **Google Antigravity 2.0**: AI-assisted development.
- **Gemini API** (`google-genai` SDK): audio transcription, cloud translation and TTS.
- **Gemma** (`gemma3:1b`) via **Ollama**: local simplification and private translation.
- **Backend**: Python 3.12 and Flask.
- **Frontend**: HTML5, CSS3 and vanilla JS, with no frameworks and no external fonts.
- **Browser APIs**: MediaRecorder, Web Audio (WAV encoding) and SpeechSynthesis.
- **Version control**: Git.

## 5. Setup (Windows)

1. Install **Python 3.10+** and **[Ollama](https://ollama.com/download)**.
2. Pull the local model:
   ```
   ollama pull gemma3:1b
   ```
3. Double-click **`START_WINDOWS.bat`**. It creates `.venv`, installs the requirements, creates `.env`, starts Ollama if needed and opens http://127.0.0.1:5000.
4. For cloud features, put your key in `.env`:
   ```
   GEMINI_API_KEY=your-key-from-aistudio.google.com
   ```
   Then restart the app.

Manual start:
```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python app.py
```

### Configuration (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | (empty) | Cloud features. Stays on the server only. |
| `GEMINI_TEXT_MODEL` / `GEMINI_AUDIO_MODEL` | `gemini-3.8-flash` | Translation / transcription |
| `GEMINI_TTS_MODEL` | `gemini-3.8-flash-tts` | Cloud voice |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.5-flash-lite` | Tried once if the main model is busy or times out (still cloud, same consent) |
| `GEMINI_API_VERSION` | `v1beta` | Required for TTS models |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Local AI |
| `OLLAMA_MODEL` | `gemma3:1b` | Any installed Gemma model |
| `OLLAMA_NUM_CTX` | `2048` | A small context keeps RAM use low |
| `APP_HOST` / `APP_PORT` | `127.0.0.1` / `5000` | Bound to localhost by default |
| `HOSTED` / `RATE_LIMIT_PER_MIN` | off / `20` | Hosted demo mode and per-IP limit on cloud endpoints |

Model ids can be changed without code edits. Open `/api/health?deep=1` to check that the configured Gemini models exist for your key.

### Hosted demo

A Gemini-only version can be deployed to Render. See [docs/deploy.md](docs/deploy.md). Local Gemma and Smart SMS
need your own computer, so the hosted app says they are unavailable.

## 6. API

All endpoints return JSON `{ "ok": true, ... }` or `{ "ok": false, "error": "...", "code": "..." }` with proper HTTP status codes.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Dashboard |
| GET | `/api/health` | Status of Gemini and Ollama (`?deep=1` verifies the models) |
| POST | `/api/transcribe` | multipart: `audio`, `consent=true`, `language=auto\|bn\|en`, `normalize` |
| POST | `/api/tts` | `{text, consent:true}` → `audio/wav` |
| POST | `/api/simplify` | `{message, mode: general\|emergency, output_language: bn\|en}`, local only |
| POST | `/api/translate` | `{text, engine: local\|cloud, style: simple\|standard, consent}` |
| POST | `/api/adapt` | `{text, goal: bn_text\|bn_audio\|short_alert\|short_alert_audio}` |

## 7. Privacy and security

- The API key is read from `.env`, which is git-ignored, and never reaches the browser.
- Cloud endpoints return **403** unless the request includes `consent: true`. In the UI this is a consent checkbox that lasts for the session.
- Smart SMS and the adapt engine only call local Ollama. If Ollama is down, the app shows an error and **never falls back to the cloud**. A test checks this.
- No messages or audio are stored, and logs never include message content.
- User text is wrapped in delimiters and labelled as untrusted data in every prompt.
- File type and size (10 MB) and text length (5,000 characters) are validated.
- All AI output is rendered with `textContent`, so no HTML can be injected.
- Exception details are never returned to the client.
- "Local" means Ollama on **this** computer. If the app is deployed to a server, processing happens on that server, not on the user's device.

## 8. Accessibility (WCAG 2.2)

- Skip link, semantic landmarks, labelled controls, and an `aria-live` region that announces results.
- Every action works from the keyboard, with a visible focus ring. Alt+1…4 open the modules and Alt+0 returns home.
- Buttons are at least 44 px. Text size goes from 90% to 160%.
- Light, dark and **high-contrast** themes, plus reduced motion.
- Urgency and errors are shown with text and icons, never colour alone.
- Important labels appear in both English and Bengali.
- Optional auto read-aloud of results.

## 9. Tests

```
.venv\Scripts\python -m pytest -q tests            # 24 automated tests (AI calls mocked)
.venv\Scripts\python tests\integration_check.py    # live Ollama test cases
.venv\Scripts\python tests\integration_check.py --cloud   # also live Gemini
```

See [docs/test_report.md](docs/test_report.md) for actual results. Nothing in it is fabricated.

## 10. Scope and honest limits

- This is an accessibility toolkit MVP. It is **not** connected to any telecom operator and is **not** an official emergency broadcast system.
- Summaries are AI-generated and must be reviewed by a person before they are shared.
- Recognition of regional Bengali dialects (Chattogram, Sylhet, Cumilla) is attempted but **not validated**.
- `gemma3:1b` is small. Its Bengali is weaker than larger models, so use `gemma3:4b` if you have the RAM.
- Bengali device voices depend on the operating system. If none is installed, the cloud voice is offered.

**Future work:** sign-language recognition, operator SMS gateway integration, offline PWA, larger dialect evaluation sets.

## 11. Contributions

1. Multimodal communication for visual, hearing and speech disabilities in one interface.
2. Bengali-first speech and language accessibility.
3. Connected workflows that chain speech, text, translation and audio.
4. Private local AI for sensitive SMS.
5. Semantic compression of telecom and emergency messages, with **measured** payload reduction.
6. A hybrid cloud and local architecture with explicit consent boundaries.

Speech recognition, translation and TTS are not new on their own. The novelty is combining them into one locally relevant, accessibility-focused and bandwidth-conscious tool.
