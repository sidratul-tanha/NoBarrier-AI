# NoBarrier-AI: System Architecture

```
┌──────────────────────────── Layer 1: Accessible UI (HTML/CSS/vanilla JS) ────────────────────────────┐
│  Dashboard · 4 feature cards · Adaptive engine box · Settings (font, theme, contrast, motion)        │
│  MediaRecorder → WAV encoder      SpeechSynthesis (device voice)      aria-live announcements        │
│  Cloud consent checkbox (session) ─────────────── "Send to" buttons connect module outputs           │
└───────────────────────────────────────────────┬──────────────────────────────────────────────────────┘
                                                │ JSON / multipart over localhost
┌───────────────────────────── Layer 2: Application logic (Flask, app.py) ─────────────────────────────┐
│  Validation (type, size, length) · consent gate (403) · safe error mapping · no content logging      │
│  /api/health  /api/transcribe  /api/tts  /api/simplify  /api/translate  /api/adapt                   │
│                     services/accessibility_engine.py  (shared rules)                                 │
│     detect_language · compression_metrics · fact_check (numbers) · plan_adaptation                  │
└───────────────┬───────────────────────────────────────────────────────────────┬──────────────────────┘
                │ only with consent                                             │ always local
┌───────────────▼────────── Layer 3a: Cloud AI ──────────┐   ┌──────────────────▼── Layer 3b: Local AI ──┐
│ services/gemini_service.py (google-genai)               │   │ services/ollama_service.py                │
│  • transcription.py  → audio understanding              │   │  • simplification.py (general/emergency)  │
│  • translation.py    → cloud mode                       │   │  • translation.py (private mode)          │
│  • TTS               → WAV                              │   │  Gemma (gemma3:1b) on this computer       │
└─────────────────────────────────────────────────────────┘   │  NO cloud fallback                         │
                                                              └────────────────────────────────────────────┘
┌──────────────────────────── Layer 4: Output processing ───────────────────────────┐
│ Readable text · spoken audio · simple Bengali · structured emergency fields        │
│ urgency (CRITICAL / WARNING / INFO) · UTF-8 payload metrics · number fact-check    │
└───────────────────────────────────────────────────────────────────────────────────┘
┌──────────────────────────── Layer 5: Accessibility and privacy ───────────────────┐
│ WCAG 2.2: keyboard, focus, labels, contrast, 44px targets, no colour-only status   │
│ Privacy: .env secrets, consent gate, localhost bind, nothing stored               │
└───────────────────────────────────────────────────────────────────────────────────┘
```

## Adaptive Accessibility Engine: decision rules

| Input language | Goal | Steps |
|---|---|---|
| English | Bengali text | translate (local) |
| English | Bengali audio | translate → speak |
| any | Short alert | simplify (emergency; output is Bengali) |
| any | Short alert + audio | simplify (emergency) → speak |
| Bengali, longer than 160 characters | Bengali text / audio | simplify (general) [→ speak] |
| Bengali, short | Bengali text / audio | none [→ speak] |

`speak` runs in the browser. If no Bengali voice is installed, the UI offers Gemini TTS, which needs consent.

## Semantic compression metric

```
Reduction (%) = (original_bytes − output_bytes) / original_bytes × 100      (UTF-8 bytes)
```

- If the input and output are in the same language, the result is labelled **semantic compression**.
- If the language changed, it is labelled a **payload-size comparison**, because Bengali needs 3 bytes per character in UTF-8.
- Negative values are shown as they are. They are never forced to look positive.

## Fact-preservation check

Numbers in the input and output are normalised (Bengali digits ০–৯ become 0–9) and compared. Any number that is missing from the output, or that appears in the output but not the input, is flagged for human review. This is a review aid, not a guarantee.
