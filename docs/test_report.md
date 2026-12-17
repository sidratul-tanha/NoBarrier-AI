# Test Report (truthful status)

Date: 2026-12-17 · Gemini key: configured · Machine: Windows 11, 15.7 GB RAM (about 1.3 GB free commit memory) · Python 3.12 · Ollama `gemma3:1b` (Q4_K_M, `num_ctx` 2048), CPU only

## Automated tests: `pytest tests` → **21 passed**

AI calls are mocked in these tests, so they check app logic, not model quality.

| Area | Result |
|---|---|
| Engine: language detection, compression formula, honest negative %, Bengali digits, fact-check, adaptation rules | Pass |
| Quality checks: wrong language, leftover English, foreign script, invented or missing numbers, AM/PM flip, urgency safety floor | Pass |
| One bounded retry when quality checks fail | Pass |
| TC6 Privacy: simplify and adapt never touch the Gemini client | Pass |
| TC7 Failures: Ollama down, out of memory, missing key, invalid key, unhandled error → clear message, no internals, no cloud fallback | Pass |
| Consent gate (403), input validation, prompt-injection wrapping | Pass |

## Live local AI (Gemma 3 1B via Ollama): `tests/integration_check.py`

These are actual outputs from the final run. Judgments are mine, made by reading each output.

| Case | Latency | Output (abridged) | Verdict |
|---|---|---|---|
| TC3 Telecom SMS → Bengali | 3.3 s | "5GB ইন্টারনেট প্যাকেজ সক্রিয় হয়েছে, মূল্য 149 টাকা, 7 দিন মেয়াদ। স্বয়ংক্রিয় নবায়ন চালু।" | **Correct.** All numbers kept, and auto-renewal is translated properly. It leaves out the explanation that money may be deducted again. |
| TC4 Emergency → Bengali | 6.1 s (with retry) | "ঝড়ের সতর্কতা: ওয়ার드 5-এর residents সকাল ৬টার মধ্যে শীতল কেন্দ্রে সরে যান…" urgency CRITICAL | **Incorrect.** "6 PM" became *morning* (সকাল), "cyclone shelter" became "শীতল কেন্দ্র" (cooling centre), and there is a Hangul character and an untranslated word. The checks flagged three of these problems and the UI shows a warning. The shelter mistranslation was **not** detected. |
| TC5 Translation (private) | 0.5 s | "আপনার ইন্টারনেট ব্যালেন্স আগামীকাল আর থাকবে না।" | **Correct meaning,** with slightly different wording from the reference. |

Across the iterations, output quality varied from run to run. Earlier runs had an invented price (149 → 1149), answers in the wrong language and dropped numbers. These are the reason the quality checks and the retry exist. In those runs, the checks caught every number error.

### Payload size (UTF-8 bytes)

| Case | Original | Output | Change | Label |
|---|---|---|---|---|
| TC3 | 108 | 235 | −117.6 % (larger) | Payload comparison (English → Bengali) |
| TC4 | 180 | 268 | −48.9 % (larger) | Payload comparison (English → Bengali) |
| TC4, English output (earlier run) | 180 | 93 | **48.3 % smaller** | Semantic compression (same language) |

Bengali uses 3 bytes per character, so translating English into Bengali usually **increases** the byte count even when the text gets shorter. Real compression shows up only when the input and output are in the same language.

### Conclusion on the local model

`gemma3:1b` works for telecom SMS and short translations. It is **not reliable for Bengali emergency alerts**. The app reduces the risk by checking quality, retrying once, flagging problems in the UI and requiring human review. Even so, use `gemma3:4b` or larger (about 3.3 GB RAM) for emergency use. Setting `OLLAMA_MODEL` in `.env` is enough; no code change is needed.

## Live cloud AI (Gemini)

The key works. Findings and fixes:

- **API version.** TTS models exist only on the `v1beta` API, so the client now uses v1beta.
- **Prompt read aloud.** The first TTS test spoke the instruction prefix ("Read this aloud clearly…") as well as the text. Transcribing that audio exposed the bug. TTS now receives only the text.
- **Model availability on 2026-12-17.** `gemini-3.8-flash` and `3.7-flash` returned 503 or 504 (Google reported high demand). `3.6-flash` and `3.5-flash` answered in 13–25 s and sometimes timed out. `3.5-flash-lite` answered in about 0.8 s but its Bengali was weaker. The app now tries the main model and, if it is busy or times out after 30 s, makes **one** attempt with the cloud fallback model. Both are cloud models under the same consent, so this never falls back from local to cloud.

| Case | Latency | Result | Verdict |
|---|---|---|---|
| TC2 Gemini TTS, "আমি আপনার সাথে যোগাযোগ করতে চাই।" | 4.3 s | 100 KB WAV | **Works.** Checked by transcribing the audio back (next row). |
| TC1 Transcription of that TTS audio | 29.7 s (main model failed, fallback answered) | "আমি আপনার সাথে জোগাজোগ করতে চাই।" lang=bn | **Correct** except one spelling (জোগাজোগ instead of যোগাযোগ). Only synthetic speech was tested, no human voice yet. |
| TC5 Cloud translation | 31.5 s (fallback) | "আপনার ইন্টারনেট ডাটার মেয়াদ আগামীকাল শেষ হবে।" | **Mostly correct.** "balance" became "data", a small shift in meaning. |

Latency is high only because the main models were overloaded during testing. When the fast fallback is used directly, it answers in under 1 s.

## Not yet tested
| Case | Reason |
|---|---|
| TC1 with a real human voice and regional dialects | Needs a microphone test in the browser |
| TC2 Bengali device voice | Depends on OS voices; check in the browser |
| TC8 Keyboard and screen reader | Features are built (focus ring, labels, live region, Alt shortcuts). Manual check pending |
