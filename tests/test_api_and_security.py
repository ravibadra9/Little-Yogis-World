"""End-to-end FastAPI route, security, isolation, Master Template, and optional live /v1/me tests."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings, normalize_base_url
from app.db import Database
from app.elevenlabs_client import ElevenLabsClient
from app.main import StudioServices, create_app
from app.master_template import GUI_PRESETS


class MockUpstreamRouter:
    """Stateful mock upstream server mimicking documented ElevenLabsOfficial behavior."""

    def __init__(self, credits_value=1999989, cartesia_unlocked=False):
        self.credits = credits_value
        self.cartesia_unlocked = cartesia_unlocked
        self.calls: list[tuple[str, str, dict]] = []
        self.tts_jobs: dict[str, dict] = {}
        self.clone_jobs: dict[str, dict] = {}
        self.my_voices: list[dict] = [
            {
                "voice_id": "HL:other_user_voice",
                "name": "Other User Voice",
                "engine": "hailuo",
                "tags": ["Female"],
                "preview": "https://cdn.example/p.mp3",
                "created_at": "2026-12-01 10:00:00",
            }
        ]
        self.history_rows: list[dict] = [
            {
                "task_id": "tsk_foreign_999",
                "audio_url": "https://cdn.example/foreign.mp3",
                "text": "Private text from another user",
                "char_count": 30,
                "voice_name": "Other User Voice",
                "engine": "hailuo",
                "voice_id": "HL:other_user_voice",
                "ts": "2026-12-12 09:00:00",
            }
        ]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        method = request.method.upper()
        q = dict(request.url.params)
        self.calls.append((method, path, q))

        if method == "GET" and path == "/v1/me":
            return httpx.Response(
                200,
                json={
                    "username": "studio_owner",
                    "plan": "Pro",
                    "credits": self.credits,
                    "chars_per_generation": 120,
                    "concurrent_jobs": 4,
                    "rate_limit_per_min": 60,
                    "poll_limit_per_min": 60,
                    "history_kept": 20,
                    "engines": [
                        {"engine": "el", "name": "Eleven Lite", "unlocked": True},
                        {"engine": "elpro", "name": "Eleven Pro", "unlocked": True},
                        {"engine": "hailuo", "name": "Hailuo", "unlocked": True},
                        {"engine": "cartesia", "name": "Cartesia", "unlocked": self.cartesia_unlocked},
                    ],
                },
            )

        if method == "GET" and path == "/v1/library":
            return httpx.Response(
                200,
                json={
                    "voices": [
                        {
                            "voice_id": "EL:21m00Tcm4TlvDq8ikWAM+exact/preserve==",
                            "el_voice_id": "21m00Tcm4TlvDq8ikWAM",
                            "engine": "el",
                            "name": "Rachel",
                            "preview_url": "https://cdn.example/rachel.mp3",
                            "tags": ["female", "calm"],
                        }
                    ],
                    "total": 1,
                    "page": int(q.get("page", 1)),
                    "pages": 1,
                },
            )

        if method == "GET" and path == "/v1/voices":
            return httpx.Response(200, json={"voices": self.my_voices})

        if method == "POST" and path == "/v1/upload":
            return httpx.Response(200, json={"r2_url": "https://r2.example/uploads/1762_sample.mp3"})

        if method == "POST" and path == "/v1/clone":
            body = json.loads(request.content.decode("utf-8"))
            tid = f"cln_{len(self.clone_jobs) + 1}"
            self.clone_jobs[tid] = {"status": "queued", "engine": body["engine"], "name": body["name"]}
            return httpx.Response(202, json={"task_id": tid, "status": "processing"})

        if method == "GET" and path.startswith("/v1/clone/status/"):
            tid = path.rsplit("/", 1)[-1]
            st = self.clone_jobs.get(tid, {"status": "processing"})
            if st["status"] == "completed":
                return httpx.Response(200, json={"status": "completed", "voice_id": st["voice_id"]})
            return httpx.Response(200, json=st)

        if method == "POST" and path == "/v1/tts":
            body = json.loads(request.content.decode("utf-8"))
            tid = f"tts_{len(self.tts_jobs) + 1}"
            if isinstance(self.credits, int):
                self.credits = max(0, self.credits - len(body["input"]))
            if body.get("async"):
                self.tts_jobs[tid] = {"status": "processing", "voice_id": body["voice_id"], "text": body["input"]}
                return httpx.Response(200, json={"task_id": tid, "queued": True, "credits_left": self.credits})
            self.history_rows.insert(
                0,
                {
                    "task_id": tid,
                    "audio_url": f"https://cdn.example/{tid}.mp3",
                    "text": body["input"],
                    "char_count": len(body["input"]),
                    "voice_name": "Test Voice",
                    "engine": body["engine"],
                    "voice_id": body["voice_id"],
                    "ts": "2026-12-12 10:00:00",
                },
            )
            return httpx.Response(
                200,
                json={"task_id": tid, "direct_url": f"https://cdn.example/{tid}.mp3", "credits_left": self.credits},
            )

        if method == "GET" and path.startswith("/v1/tts/result/"):
            tid = path.rsplit("/", 1)[-1]
            job = self.tts_jobs.get(tid, {"status": "processing"})
            return httpx.Response(200, json=job)

        if method == "GET" and path == "/v1/history":
            return httpx.Response(200, json={"history": self.history_rows})

        if method == "POST" and path == "/v1/carry":
            body = json.loads(request.content.decode("utf-8"))
            carried_id = f"ELP:carried_{len(self.my_voices)}"
            self.my_voices.append({"voice_id": carried_id, "name": "Carried", "engine": body["target"], "tags": []})
            return httpx.Response(200, json={"ok": True, "status": "ready", "voice_id": carried_id, "engine": body["target"]})

        if method == "POST" and path == "/v1/voices/rename":
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(200, json={"ok": True, "name": body["name"]})

        if method == "DELETE" and path.startswith("/v1/voices/"):
            return httpx.Response(200, json={"success": True})

        return httpx.Response(404, json={"error": "Unknown route"})


class TestBackendSecurityAndMasterEngine(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.router = MockUpstreamRouter(credits_value=1999989)
        self.settings = Settings(
            elevenlabs_base_url="https://elevenlabsofficial.com",
            elevenlabs_api_key="elk_secret_never_expose_in_client",
            session_secret="session_secret_9876543210",
            db_path=self.tmp_path / "studio.db",
            cookie_secure=False,
        )
        self.db = Database(self.settings.db_path)
        self.upstream = ElevenLabsClient(self.settings, transport=httpx.MockTransport(self.router))
        self.services = StudioServices(self.settings, db=self.db, client=self.upstream)
        self.app = create_app(settings=self.settings, services=self.services)
        self.client = TestClient(self.app)

    def tearDown(self):
        self.upstream.close()
        self._tmp.cleanup()

    def _register_and_auth(self, email: str, password: str = "Password123!") -> dict[str, str]:
        r = self.client.post("/api/auth/register", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 200)
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def test_no_secret_in_ui_html_or_health(self):
        ui = self.client.get("/")
        self.assertEqual(ui.status_code, 200)
        self.assertNotIn("elk_secret_never_expose_in_client", ui.text)
        h = self.client.get("/health")
        self.assertTrue(h.json()["api_configured"])
        self.assertNotIn("elk_secret_never_expose_in_client", h.text)

    def test_requires_authentication_everywhere(self):
        self.assertEqual(self.client.get("/api/elevenlabs/me").status_code, 401)
        self.assertEqual(self.client.get("/api/elevenlabs/voices").status_code, 401)
        self.assertEqual(self.client.post("/api/channels", json={}).status_code, 401)

    def test_me_unlimited_credits_locked_engine_and_char_limit_validation(self):
        hdr = self._register_and_auth("alice@example.com")
        self.router.credits = "Unlimited"
        me = self.client.get("/api/elevenlabs/me", headers=hdr)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["credits"], "unlimited")

        # Locked engine cartesia rejected with 403
        r_locked = self.client.post(
            "/api/elevenlabs/tts",
            headers=hdr,
            json={"input": "Hello kids", "voice_id": "EL:abc", "engine": "cartesia"},
        )
        self.assertEqual(r_locked.status_code, 403)

        # Lowercase 'unlimited' credits + TTS numeric & unlimited result test
        self.router.credits = "unlimited"
        me_lower = self.client.get("/api/elevenlabs/me?refresh=true", headers=hdr)
        self.assertEqual(me_lower.status_code, 200)
        self.assertEqual(me_lower.json()["credits"], "unlimited")
        r_unl = self.client.post(
            "/api/elevenlabs/tts",
            headers=hdr,
            json={"input": "Breath in calm!", "voice_id": "EL:abc", "engine": "el"},
        )
        self.assertEqual(r_unl.status_code, 200)
        self.assertEqual(r_unl.json()["credits_left"], "unlimited")

        # Exceeding live chars_per_generation (120 in mock) rejected cleanly
        r_long = self.client.post(
            "/api/elevenlabs/tts",
            headers=hdr,
            json={"input": "x" * 121, "voice_id": "EL:abc", "engine": "el"},
        )
        self.assertEqual(r_long.status_code, 400)

        # Shared concurrent_jobs cap enforced cleanly with 429 Retry-After across users
        hdr_other = self._register_and_auth("other@example.com")
        for _ in range(4):
            r_slot = self.client.post(
                "/api/elevenlabs/tts",
                headers=hdr_other,
                json={"input": "Hold pose", "voice_id": "EL:abc", "engine": "el", "async": True},
            )
            self.assertEqual(r_slot.status_code, 200)
        r_busy = self.client.post(
            "/api/elevenlabs/tts",
            headers=hdr,
            json={"input": "Wait in line", "voice_id": "EL:abc", "engine": "el"},
        )
        self.assertEqual(r_busy.status_code, 429)
        self.assertIn("Retry-After", r_busy.headers)

    def test_library_pagination_and_byte_for_byte_voice_id_preservation(self):
        hdr = self._register_and_auth("bob@example.com")
        res = self.client.get("/api/elevenlabs/library?q=calm&page=2&per=50", headers=hdr)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["voices"][0]["voice_id"], "EL:21m00Tcm4TlvDq8ikWAM+exact/preserve==")
        # Per above 100 blocked by FastAPI validation
        res_bad = self.client.get("/api/elevenlabs/library?per=101", headers=hdr)
        self.assertEqual(res_bad.status_code, 422)

    def test_sync_tts_async_tts_deadline_resume_and_history_isolation(self):
        h_alice = self._register_and_auth("alice@example.com")
        h_bob = self._register_and_auth("bob@example.com")

        # Sync TTS by Alice
        r_sync = self.client.post(
            "/api/elevenlabs/tts",
            headers=h_alice,
            json={"input": "Namaste balance!", "voice_id": "EL:21m00Tcm4TlvDq8ikWAM+exact/preserve==", "engine": "elpro", "idempotency_key": "idem-1"},
        )
        self.assertEqual(r_sync.status_code, 200)
        self.assertEqual(r_sync.json()["status"], "completed")
        self.assertTrue(r_sync.json()["direct_url"].endswith(".mp3"))

        # Deduplicated repeat with same idempotency_key returns cached result without calling upstream
        calls_before = len(self.router.calls)
        r_dup = self.client.post(
            "/api/elevenlabs/tts",
            headers=h_alice,
            json={"input": "Namaste balance!", "voice_id": "EL:21m00Tcm4TlvDq8ikWAM+exact/preserve==", "engine": "elpro", "idempotency_key": "idem-1"},
        )
        self.assertTrue(r_dup.json()["deduplicated"])
        self.assertEqual(len(self.router.calls), calls_before)

        # Async TTS -> processing -> deadline reached -> resume -> completed
        r_async = self.client.post(
            "/api/elevenlabs/tts",
            headers=h_alice,
            json={"input": "Hold tree pose!", "voice_id": "EL:1", "engine": "el", "async": True},
        )
        tid = r_async.json()["task_id"]
        self.assertEqual(r_async.json()["status"], "queued")

        # Cross-user denial: Bob cannot poll Alice's task
        self.assertEqual(self.client.get(f"/api/elevenlabs/tts/result/{tid}", headers=h_bob).status_code, 403)

        # Simulate elapsed local polling deadline -> stays processing & resumable (never falsely failed!)
        with self.db.transaction() as conn:
            conn.execute("UPDATE task_ownership SET deadline_at = ? WHERE task_id = ?", (time.time() - 5, tid))
        r_dl = self.client.get(f"/api/elevenlabs/tts/result/{tid}", headers=h_alice)
        self.assertEqual(r_dl.status_code, 200)
        self.assertTrue(r_dl.json()["deadline_reached"])
        self.assertTrue(r_dl.json()["resumable"])
        self.assertEqual(r_dl.json()["status"], "processing")

        # Upstream completes -> Bob clicks resume
        self.router.tts_jobs[tid] = {"status": "completed", "audio_url": f"https://cdn.example/{tid}.mp3", "credits_left": 1999950}
        r_res = self.client.post(f"/api/elevenlabs/tts/result/{tid}/resume", headers=h_alice)
        self.assertEqual(r_res.json()["status"], "completed")
        self.assertEqual(r_res.json()["credits_left"], 1999950)

        # Reconciled history isolation: Alice sees ONLY her own sync row, NOT foreign row; Bob sees 0 rows
        hist_alice = self.client.get("/api/elevenlabs/history", headers=h_alice).json()["history"]
        hist_bob = self.client.get("/api/elevenlabs/history", headers=h_bob).json()["history"]
        self.assertEqual(len(hist_alice), 1)
        self.assertEqual(hist_alice[0]["text"], "Namaste balance!")
        self.assertEqual(len(hist_bob), 0)

    def test_upload_clone_lifecycle_unknown_state_duplicate_guard_and_voice_management(self):
        h_alice = self._register_and_auth("alice@example.com")
        h_bob = self._register_and_auth("bob@example.com")

        # Reject non-audio upload
        bad_up = self.client.post(
            "/api/elevenlabs/upload",
            headers=h_alice,
            files={"file": ("script.txt", b"hello", "text/plain")},
        )
        self.assertEqual(bad_up.status_code, 400)

        # Reject oversized upload (> MAX_UPLOAD_BYTES) with 413
        import app.main as main_mod
        orig_max = main_mod.MAX_UPLOAD_BYTES
        try:
            main_mod.MAX_UPLOAD_BYTES = 16
            big_up = self.client.post(
                "/api/elevenlabs/upload",
                headers=h_alice,
                files={"file": ("big.mp3", b"0" * 32, "audio/mpeg")},
            )
            self.assertEqual(big_up.status_code, 413)
        finally:
            main_mod.MAX_UPLOAD_BYTES = orig_max

        # Reject unowned/arbitrary source_voice_file URL on clone
        arb_cl = self.client.post(
            "/api/elevenlabs/clone",
            headers=h_alice,
            json={"source_voice_file": "https://evil.example/a.mp3", "name": "Stolen", "engine": "elpro"},
        )
        self.assertEqual(arb_cl.status_code, 403)

        # Valid upload + clone start
        up = self.client.post(
            "/api/elevenlabs/upload",
            headers=h_alice,
            files={"file": ("host.mp3", b"ID3fake_mp3_data", "audio/mpeg")},
        )
        self.assertEqual(up.status_code, 200)
        r2_url = up.json()["r2_url"]

        cl = self.client.post(
            "/api/elevenlabs/clone",
            headers=h_alice,
            json={"source_voice_file": r2_url, "name": "Alice Coach", "engine": "elpro"},
        )
        self.assertEqual(cl.status_code, 200)
        ctid = cl.json()["task_id"]

        # Duplicate overlapping clone blocked with 409
        cl_dup = self.client.post(
            "/api/elevenlabs/clone",
            headers=h_alice,
            json={"source_voice_file": r2_url, "name": "Alice Coach 2", "engine": "elpro"},
        )
        self.assertEqual(cl_dup.status_code, 409)

        # Unknown clone status is NEVER treated as success
        self.router.clone_jobs[ctid] = {"status": "weird_interim_state"}
        st_unk = self.client.get(f"/api/elevenlabs/clone/status/{ctid}", headers=h_alice)
        self.assertEqual(st_unk.json()["status"], "unknown")

        # Cancelled clone handled safely
        self.router.clone_jobs[ctid] = {"status": "cancelled", "error": "User cancelled"}
        st_can = self.client.get(f"/api/elevenlabs/clone/status/{ctid}", headers=h_alice)
        self.assertEqual(st_can.json()["status"], "cancelled")

        # Complete clone -> voice owned by Alice (Bob cannot see, carry, rename, or delete)
        vid = "ELP:alice_clone_1"
        self.router.my_voices.append({"voice_id": vid, "name": "Alice Coach", "engine": "elpro", "tags": []})
        self.router.clone_jobs[ctid] = {"status": "completed", "voice_id": vid}
        st_done = self.client.get(f"/api/elevenlabs/clone/status/{ctid}", headers=h_alice)
        self.assertEqual(st_done.json()["voice_id"], vid)

        v_alice = self.client.get("/api/elevenlabs/voices", headers=h_alice).json()["voices"]
        v_bob = self.client.get("/api/elevenlabs/voices", headers=h_bob).json()["voices"]
        self.assertEqual([v["voice_id"] for v in v_alice], [vid])
        self.assertEqual(v_bob, [])

        # Cross-user carry / rename / delete denial
        self.assertEqual(self.client.post("/api/elevenlabs/voices/carry", headers=h_bob, json={"voice": vid, "target": "hailuo"}).status_code, 403)
        self.assertEqual(self.client.post("/api/elevenlabs/voices/rename", headers=h_bob, json={"voice_id": vid, "name": "Hacked", "engine": "elpro"}).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/elevenlabs/voices/{vid}?confirm=true", headers=h_bob).status_code, 403)

        # Destructive confirmation required on delete even for owner
        self.assertEqual(self.client.delete(f"/api/elevenlabs/voices/{vid}", headers=h_alice).status_code, 400)
        self.assertTrue(self.client.delete(f"/api/elevenlabs/voices/{vid}?confirm=true", headers=h_alice).json()["success"])

    def test_master_template_zero_repeat_presets_unique_dialogue_and_muse_handoff(self):
        h_alice = self._register_and_auth("alice@example.com")
        ch = self.client.post(
            "/api/channels",
            headers=h_alice,
            json={
                "channel_name": "Little Yogis World",
                "logo_ref": "Little_Yogis_World_Brand/little_yogis_world_logo.png",
                "charactersheet_ref": "charactersheet.jpg",
                "music_api": {"provider": "suno", "ducking": True},
                "sfx_api": {"provider": "sfx_bank"},
                "voice_style_prompt": "Cheerful warm young female yoga teacher",
                "voice_id": "EL:21m00",
                "engine": "elpro",
            },
        )
        self.assertEqual(ch.status_code, 200)
        cid = ch.json()["id"]

        seen_presets = set()
        seen_dialogues = set()
        for idx in range(len(GUI_PRESETS)):
            ep = self.client.post(
                f"/api/channels/{cid}/episodes/plan",
                headers=h_alice,
                json={"title": f"Yoga Adventure {idx + 1}", "pose_count": 6, "pose_duration_sec": 30},
            )
            self.assertEqual(ep.status_code, 200)
            bp = ep.json()["blueprint"]
            self.assertTrue(bp["locks"]["single_preset_for_entire_video"])
            self.assertEqual(bp["audio_ducking_plan"]["ducking_profile"]["method"], "sidechaincompress")
            self.assertIn("sidechaincompress", bp["audio_ducking_plan"]["ffmpeg_filter_complex"])
            seen_presets.add(bp["locks"]["gui_preset"]["id"])
            seen_dialogues.add(bp["locks"]["dialogue_signature"])
            self.assertTrue(bp["voice_config"]["requires_cloned_voice_first"])
            self.assertGreaterEqual(len(bp["voice_config"]["clone_first_workflow"]), 3)
            # Enforce crisp, balanced dialogue character budgets per slot
            max_map = bp["voice_config"]["slot_max_chars"]
            for seg in bp["voice_config"]["segments"]:
                self.assertLessEqual(len(seg["text"]), max_map[seg["slot_type"]])

            # Verify Muse.ai handoff fetch works for owner
            ep_id = ep.json()["episode_id"]
            handoff = self.client.get(f"/api/episodes/{ep_id}/muse-handoff", headers=h_alice)
            self.assertEqual(handoff.status_code, 200)

        # All 20 V3 presets used once each; zero repeats across episodes 1..20!
        self.assertEqual(len(seen_presets), len(GUI_PRESETS))
        self.assertEqual(len(seen_dialogues), len(GUI_PRESETS))

        # Episode 21 on same channel is cleanly blocked instead of repeating an old preset!
        ep21 = self.client.post(
            f"/api/channels/{cid}/episodes/plan",
            headers=h_alice,
            json={"title": "Yoga Adventure 21", "pose_count": 6},
        )
        self.assertEqual(ep21.status_code, 409)

    def test_optional_live_smoke_read_only_openapi_and_me(self):
        if os.environ.get("RUN_LIVE_ELEVENLABS_TESTS") != "1":
            self.skipTest("Set RUN_LIVE_ELEVENLABS_TESTS=1 to run read-only live OpenAPI /v1/me smoke test.")
        base = normalize_base_url(os.environ.get("ELEVENLABSOFFICIAL_BASE_URL"))
        r_spec = httpx.get(f"{base}/v1/openapi.json", timeout=15)
        self.assertEqual(r_spec.status_code, 200)
        key = os.environ.get("ELEVENLABSOFFICIAL_API_KEY", "").strip()
        if not key:
            self.skipTest("ELEVENLABSOFFICIAL_API_KEY not set for live /v1/me smoke test.")
        live_settings = Settings(
            elevenlabs_base_url=base,
            elevenlabs_api_key=key,
            session_secret="live_smoke_secret",
            db_path=self.tmp_path / "live.db",
            cookie_secure=False,
        )
        live_client = ElevenLabsClient(live_settings)
        me = live_client.get_me()
        self.assertIn("plan", me)
        live_client.close()


if __name__ == "__main__":
    unittest.main()
