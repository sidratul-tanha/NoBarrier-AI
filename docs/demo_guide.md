# NoBarrier-AI: Demo Guide (about 5 minutes)

## Before the demo
- [ ] Close heavy apps. Gemma needs about 1 GB of free RAM.
- [ ] Ollama is running and `ollama list` shows `gemma3:1b`.
- [ ] `.env` contains `GEMINI_API_KEY`.
- [ ] Run `START_WINDOWS.bat` and check that both status pills are green.
- [ ] Do one warm-up simplify so the model is already loaded.
- [ ] Turn on speakers and allow the microphone in the browser.

## Script

**1. The problem (30 s).** Telecom assumes everyone can see, hear, speak and read English. Show a complex English SMS on a phone.

**2. Smart SMS, local (60 s).**
1. Open Smart SMS and click **Sample: telecom**, then **Simplify**.
2. Show the simple Bengali, the key facts and the "All numbers kept" check.
3. Show the byte chart. Explain that this English-to-Bengali result is labelled a payload comparison, which keeps the measurement honest.
4. Switch to **Emergency**, click **Sample: flood alert** and simplify.
5. Show the CRITICAL badge, which uses both an icon and text, and point out that missing fields say "Not provided".
6. Point to the 🔒 Local tag: this message never left the laptop.

**3. Adaptive engine (45 s).**
1. Go home and paste the flood alert.
2. Choose **Short alert + audio** and click **Adapt**.
3. The steps appear, followed by the Bengali alert being spoken.

**4. Speak to Text (45 s).**
1. Tick the consent box, record "আমার নাম রহিম, আমি ওয়ার্ড পাঁচে থাকি" and click **Transcribe**.
2. Click **→ Translate** or **→ Voice** to show that modules are connected.

**5. Text to Voice (30 s).** Tap a quick phrase, such as "আমি কথা বলতে পারি না।", for a non-speaking user. Adjust the speed.

**6. Translate (30 s).** Translate "Your internet balance will expire tomorrow." in Private mode, then in Cloud mode with consent.

**7. Accessibility (30 s).** Open Settings and switch on high contrast, 150% text and keyboard-only navigation (Tab, Alt+1…4).

**8. Close (15 s).** Hybrid AI, consent boundaries, measured compression. *Different Abilities. One Connection.*

## Hackathon deliverables
1. **Title:** NoBarrier-AI: AI-Powered Inclusive and Resilient Telecommunication Platform
2. **Sector:** Telecommunication
3. **Problem:** README §1
4. **Solution:** README §2
5. **Target audience:** README §3
6. **Tech stack:** README §4
7. **Working MVP:** this repository (`START_WINDOWS.bat`)
8. **Demo:** this guide

## If something fails during the demo
- **Local pill is red:** start Ollama, or close apps to free memory. The app shows a clear error and does not switch to the cloud.
- **Cloud pill is red:** the key is missing or invalid. Local features still work.
- **No Bengali voice:** use the cloud voice under Text to Voice.
