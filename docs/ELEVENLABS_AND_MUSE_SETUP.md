# Little Yogis World — ElevenLabsOfficial & Muse.ai Master Setup Guide

## 1. Architecture Summary
- **Backend Framework:** FastAPI + SQLite3 (`app/main.py`, `app/elevenlabs_client.py`, `app/master_template.py`, `app/rate_budget.py`, `app/auth.py`, `app/db.py`).
- **Tenancy Model:** Multi-user / Multi-channel (`users` & `sessions` tables). All channel operators share the single server-side `ELEVENLABSOFFICIAL_API_KEY`, while uploads (`upload_records`), tasks (`task_ownership`), cloned/carried voices (`voice_ownership`), channels (`channels`), and video presets (`episode_ledger`) remain strictly isolated per authenticated user.
- **Muse.ai Handoff ("Aatma"):** Each channel locks one V3 GUI preset per video and tracks used presets in `episode_ledger` (`UNIQUE(channel_id, gui_preset_id)`), preventing any GUI preset or voiceover script from repeating across videos on the same channel, while generating sidechain BGM ducking specs (`ffmpeg` `sidechaincompress`) ready for `muse.ai`.

---

## 2. Environment Variables (Server-Side Only)
Copy `.env.example` to `.env` locally (never commit `.env`) or set these in your server/hosting environment:

- `ELEVENLABSOFFICIAL_BASE_URL` — Exact upstream URL (`https://elevenlabsofficial.com` — no `www` change, no trailing path).
- `ELEVENLABSOFFICIAL_API_KEY` — Your ElevenLabsOfficial Bearer token (kept strictly on the backend, never exposed to browser JS/HTML/logs).
- `APP_SESSION_SECRET` — Long random secret used for HMAC-SHA256 session token hashing (`openssl rand -hex 32`).
- `APP_DB_PATH` — Path to SQLite database (defaults to `./data/little_yogis_studio.db`).
- `APP_COOKIE_SECURE` — Set `true` behind HTTPS in production.
- `APP_BOOTSTRAP_ADMIN_EMAIL` / `APP_BOOTSTRAP_ADMIN_PASSWORD` — Optional initial admin account for first startup.
- `RUN_LIVE_ELEVENLABS_TESTS` — Optional `1` to run the read-only `/v1/openapi.json` and `GET /v1/me` smoke test (never triggers paid calls).

---

## 3. Running Locally
```powershell
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env privately and add your ELEVENLABSOFFICIAL_API_KEY and APP_SESSION_SECRET
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Open `http://127.0.0.1:8000/` in your browser.

---

## 4. Running Automated Tests
All normal unit, security, isolation, error-code, edge-block (`cf-ray`), OpenAPI contract, and Master Template tests run offline against the pinned OpenAPI fixture (`tests/fixtures/openapi_v1.json`) and mocked transport:
```powershell
python -m unittest discover -s tests -v
```

---

## 6. Sharp Kids Voice Clone-First Workflow & Dialogue Sizing Rules (Muse.ai Standard)
Har naye channel ke liye dialogue generate karne se **pehle** ye sequence strictly follow karein:
1. **Stage 1 — Clone Sharp Kids Voice First:**
   - Clean `15–45s` vocal sample select karein (no BGM, no echo, bright energetic tone, crisp consonants).
   - Tags & Style Prompt (`sharp_kids_voice` preset):
     - `gender`: `Female`, `age`: `Young`, `style`: `Sharp Crisp Kids Host`, `scenario`: `Kids Fitness`
     - `prompt`: *"Sharp, crystal-clear, bright enthusiastic young kids yoga host voice; snappy upbeat articulation, cheerful smile in tone, clean studio close-mic clarity, zero mumble."*
   - `POST /api/elevenlabs/upload` -> `POST /api/elevenlabs/clone` (`elpro` or `hailuo`), poll `/api/elevenlabs/clone/status/{task_id}` until `completed`.
   - Lock the cloned `voice_id` onto the channel via `POST /api/channels/{channel_id}/bind-voice`.
2. **Stage 2 — Slot-Calibrated Balanced Dialogue Lengths:**
   - Dialogues ko video timer aur beat-drop windows ke hisab se crisp bounds mein rakha gaya hai (`SLOT_MAX_CHARS`):
     - `disclaimer` (~4s): `<= 85 chars`
     - `intro` (~12–14s): `<= 165 chars`
     - `pose_callout` (first ~6.5s of pose): `<= 115 chars`
     - `breath` (mid-pose ~4s): `<= 72 chars`
     - `transition` (last ~4.5s countdown): `<= 72 chars`
   - `muse.ai` blueprint (`GET /api/episodes/{episode_id}/muse-handoff`) automatic `sidechaincompress` BGM ducking graph ke saath ready milta hai.

---

## 5. Safe API Key Rotation
1. Generate a new API key in your ElevenLabsOfficial dashboard.
2. Update `ELEVENLABSOFFICIAL_API_KEY` in your server's private `.env` or secret manager and restart `uvicorn` (existing active tasks keep their `task_id` ownership in SQLite).
3. Verify connection health via `GET /api/elevenlabs/me?refresh=true` (requires auth).
4. Revoke the old API key once verified.
