# Test Report (truthful status)

Date: 2026-12-17 · Machine: Windows 11, 15.7 GB RAM (about 0.6 GB free commit memory during testing) · Python 3.12

## Automated tests: `pytest tests` → **19 passed**

AI calls are mocked in these tests, so they check app logic, not model quality.

| Area | Test | Result |
|---|---|---|
| Engine | language detection, compression formula, honest negative %, Bengali digit normalisation, fact-check, adaptation rules | Pass |
| TC6 Privacy | `/api/simplify` and `/api/adapt` never touch the Gemini client | Pass |
| TC7 Failures | Ollama down → 503 `ollama_down`, no cloud fallback; missing key → 503 with a clear message; invalid key mapped without internals; unhandled error does not leak details | Pass |
| Consent | `/api/translate` (cloud), `/api/tts` and `/api/transcribe` return 403 without consent | Pass |
| Validation | empty, non-JSON, too long, bad mode, bad audio type (415) | Pass |
| Injection | user text wrapped in `<text>` and marked untrusted | Pass |

## Live checks on this machine

| Case | Status |
|---|---|
| Server boots; `/`, CSS, JS return 200; `/api/health` reports both services | **Verified** |
| Consent gate and missing-key errors on the live server | **Verified** |
| TC3 / TC4 / TC5 with live Gemma | **Blocked**: Ollama could not allocate memory for `gemma3:1b` (about 724 MB buffer) while browsers held about 5 GB. The app returned `ollama_no_memory` correctly. Re-run `tests/integration_check.py` after freeing RAM. |
| TC1 transcription, cloud translation, Gemini TTS | **Not tested**: no `GEMINI_API_KEY` set yet |
| TC2 Bengali device voice | **Not tested**: depends on installed OS voices; check in the browser |
| TC8 Keyboard / accessibility | Built in (focus ring, labels, live region, shortcuts). **Manual check pending** |

Update this file with the real outputs, latency and payload reduction after the live run.
