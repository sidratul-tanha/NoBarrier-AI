# Deploying the hosted demo (Render, free tier)

The hosted demo runs **Gemini cloud features only**: speech-to-text, cloud translation, cloud voice
and the adapt engine's translate step. **Local Gemma (private mode, Smart SMS) cannot run on a remote
server**, so the hosted app says so and never pretends otherwise. For the full private experience, run
NoBarrier-AI on your own computer (`START_WINDOWS.bat`).

## Steps

1. Create a free account at https://render.com and connect your GitHub account.
2. **New → Blueprint**, pick the `NoBarrier-AI` repository. Render reads [`render.yaml`](../render.yaml).
3. When asked for `GEMINI_API_KEY`, paste your key. It is stored as a Render secret, never in git.
4. Deploy. The public URL is `https://nobarrier-ai.onrender.com` (or similar).
5. Open `/api/health`. You should see `"hosted": true` and `"gemini": {"available": true}`.

Microphone recording needs HTTPS, which Render provides.

## Cost and abuse protection

Anyone with the link can call your Gemini key through the cloud endpoints, so:

- Cloud endpoints require the consent flag and are limited to **20 requests per minute per IP**
  (`RATE_LIMIT_PER_MIN`).
- Set a **quota / budget alert** for the key in Google AI Studio.
- **Rotate the key after the hackathon** (or delete the Render service).
- The free tier sleeps after about 15 minutes idle; the first request then takes about 30 s. Open the
  site once before presenting.

## Environment variables

| Variable | Value |
|---|---|
| `HOSTED` | `true`: disables local Gemma and trusts the host's proxy for client IPs |
| `GEMINI_API_KEY` | secret, set in the dashboard |
| `GEMINI_*_MODEL`, `GEMINI_FALLBACK_MODEL` | see [README](../README.md) |
| `RATE_LIMIT_PER_MIN` | `20` |

## Other hosts

The [`Procfile`](../Procfile) works on Railway, Heroku and similar: set `HOSTED=true` and `GEMINI_API_KEY`.
