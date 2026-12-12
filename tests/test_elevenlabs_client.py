"""Unit, error-handling, retry-safety, edge-block, and OpenAPI contract tests for ElevenLabsClient."""

from __future__ import annotations

import io
import json
import re
import tempfile
import unittest
from pathlib import Path

import httpx

from app.config import Settings
from app.elevenlabs_client import (
    ALLOWED_AUDIO_EXTS,
    ElevenLabsClient,
    UpstreamAPIError,
    contains_non_latin,
    format_credits,
    redact_headers,
)

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "openapi_v1.json"


def make_test_settings(tmp_dir: Path, api_key: str = "elk_test_dummy_secret_value") -> Settings:
    return Settings(
        elevenlabs_base_url="https://elevenlabsofficial.com",
        elevenlabs_api_key=api_key,
        session_secret="test_session_secret_1234567890abcdef",
        db_path=tmp_dir / "test.db",
        cookie_secure=False,
    )


class TestElevenLabsClient(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.settings = make_test_settings(self.tmp_path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_headers_sent_and_key_never_leaked_in_redacted_or_errors(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["url"] = str(request.url)
            captured["headers"] = dict(request.headers)
            return httpx.Response(401, json={"error": "Invalid key"})

        client = ElevenLabsClient(self.settings, transport=httpx.MockTransport(handler))
        self.assertEqual(
            redact_headers({"Authorization": "Bearer elk_test_dummy_secret_value", "Accept": "application/json"})["Authorization"],
            "[REDACTED]",
        )
        with self.assertRaises(UpstreamAPIError) as ctx:
            client.get_me()

        self.assertEqual(captured["headers"]["authorization"], "Bearer elk_test_dummy_secret_value")
        self.assertEqual(captured["headers"]["user-agent"], "LittleYogisMasterEngine/1.0")
        self.assertEqual(captured["headers"]["accept"], "application/json")
        self.assertEqual(captured["url"], "https://elevenlabsofficial.com/v1/me")
        self.assertNotIn("elk_test_dummy_secret_value", json.dumps(ctx.exception.to_dict()))
        client.close()

    def test_credits_formatting_numeric_and_unlimited_variants(self):
        self.assertEqual(format_credits(1999989), 1999989)
        self.assertEqual(format_credits("unlimited"), "unlimited")
        self.assertEqual(format_credits("Unlimited"), "unlimited")
        self.assertEqual(format_credits(" UNLIMITED "), "unlimited")

    def test_cartesia_non_latin_validation_and_advanced_param_guards(self):
        def handler(request: httpx.Request) -> httpx.Response:
            raise AssertionError("Upstream should not be called when client validation fails")

        client = ElevenLabsClient(self.settings, transport=httpx.MockTransport(handler))
        self.assertTrue(contains_non_latin("नमस्ते बच्चों"))
        self.assertTrue(contains_non_latin("ہیلو دوستو"))
        self.assertFalse(contains_non_latin("Hello little yogis! Café & stretch 1, 2, 3."))

        with self.assertRaises(UpstreamAPIError) as c1:
            client.generate_tts(input_text="नमस्ते बच्चों", voice_id="EL:123", engine="cartesia")
        self.assertEqual(c1.exception.code, "non_latin_text")

        with self.assertRaises(UpstreamAPIError) as c2:
            client.generate_tts(input_text="Hello", voice_id="EL:123", engine="el", advanced=1, stability=0.5)
        self.assertEqual(c2.exception.code, "unsupported_advanced")

        with self.assertRaises(UpstreamAPIError) as c3:
            client.generate_tts(input_text="Hello", voice_id="EL:123", engine="hailuo", advanced=1, model="el_turbo")
        self.assertEqual(c3.exception.code, "unsupported_model")
        client.close()

    def test_error_codes_400_401_402_403_404_409_413_429_502_503(self):
        cases = [
            (400, {"error": "Bad input"}, "invalid_request", False, 0),
            (401, {"error": "Bad token"}, "upstream_auth_error", False, 0),
            (402, {"error": "No credits"}, "insufficient_credits", False, 0),
            (403, {"error": "Engine locked"}, "plan_or_account_restricted", False, 0),
            (404, {"error": "Missing"}, "not_found", False, 0),
            (409, {"error": "Sample gone"}, "sample_unavailable", False, 0),
            (413, {"error": "Too big"}, "payload_too_large", False, 0),
            (429, {"error": "Slow down", "code": "rate_limit", "retry_after": 2}, "rate_limit", True, 2),
            (502, {"error": "Engine failed", "code": "engine_unavailable"}, "engine_unavailable", True, 2),
            (503, {"error": "Down", "code": "engine_unavailable", "retry_after": 4}, "engine_unavailable", True, 2),
        ]
        for sc, body, exp_code, is_get_retryable, expected_extra_get_calls in cases:
            calls = {"n": 0}

            def handler(request: httpx.Request, sc=sc, body=body, calls=calls) -> httpx.Response:
                calls["n"] += 1
                hdrs = {"Retry-After": str(body["retry_after"])} if "retry_after" in body else {}
                return httpx.Response(sc, json=body, headers=hdrs)

            sleeps = []
            client = ElevenLabsClient(
                self.settings,
                transport=httpx.MockTransport(handler),
                sleep_fn=lambda s: sleeps.append(s),
                rand_fn=lambda: 0.1,
            )
            with self.assertRaises(UpstreamAPIError) as ctx:
                client.get_me()
            self.assertEqual(ctx.exception.code, exp_code)
            self.assertEqual(calls["n"], 1 + expected_extra_get_calls)
            if sc == 429:
                self.assertEqual(ctx.exception.retry_after, 2)
                self.assertTrue(all(s >= 2.0 for s in sleeps))
            client.close()

    def test_json_403_vs_cloudflare_edge_403_with_cf_ray(self):
        # 1. JSON 403 -> plan/account restriction, zero retries
        json_calls = {"n": 0}

        def json_403(request: httpx.Request) -> httpx.Response:
            json_calls["n"] += 1
            return httpx.Response(403, json={"error": "Cartesia locked on Pro plan"})

        c1 = ElevenLabsClient(self.settings, transport=httpx.MockTransport(json_403), sleep_fn=lambda _: None)
        with self.assertRaises(UpstreamAPIError) as ex1:
            c1.generate_tts(input_text="Hello", voice_id="EL:1", engine="cartesia")
        self.assertEqual(ex1.exception.code, "plan_or_account_restricted")
        self.assertEqual(json_calls["n"], 1)
        c1.close()

        # 2. Non-JSON Cloudflare Edge 403 -> edge_blocked with cf-ray, retried at most twice (=3 attempts), never auth error
        edge_calls = {"n": 0}

        def edge_403(request: httpx.Request) -> httpx.Response:
            edge_calls["n"] += 1
            return httpx.Response(
                403,
                text="error code: 1010",
                headers={"Content-Type": "text/plain", "Server": "cloudflare", "cf-ray": "9a1b2c3d4e5f-DEL"},
            )

        with self.assertLogs("little_yogis.elevenlabs", level="WARNING") as cm:
            c2 = ElevenLabsClient(self.settings, transport=httpx.MockTransport(edge_403), sleep_fn=lambda _: None)
            with self.assertRaises(UpstreamAPIError) as ex2:
                c2.get_me()
            c2.close()

        self.assertEqual(edge_calls["n"], 3)  # 1 initial + max 2 edge retries
        self.assertEqual(ex2.exception.code, "edge_blocked")
        self.assertEqual(ex2.exception.cf_ray, "9a1b2c3d4e5f-DEL")
        self.assertIn("API temporarily unreachable from this server", ex2.exception.message)
        self.assertNotIn("bad key", ex2.exception.message.lower())
        log_blob = "\n".join(cm.output)
        self.assertIn("9a1b2c3d4e5f-DEL", log_blob)
        self.assertNotIn("elk_test_dummy_secret_value", log_blob)

    def test_no_retry_after_uncertain_post_timeout(self):
        post_calls = {"n": 0}

        def timeout_post(request: httpx.Request) -> httpx.Response:
            post_calls["n"] += 1
            raise httpx.ReadTimeout("Timed out reading TTS response")

        client = ElevenLabsClient(self.settings, transport=httpx.MockTransport(timeout_post), sleep_fn=lambda _: None)
        with self.assertRaises(UpstreamAPIError) as ctx:
            client.generate_tts(input_text="Stretch tall!", voice_id="EL:123", engine="el")
        self.assertEqual(post_calls["n"], 1)
        self.assertEqual(ctx.exception.code, "uncertain_delivery")
        self.assertFalse(ctx.exception.retryable)
        client.close()

    def test_delete_voice_url_encodes_id_without_altering_stored_id(self):
        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["path"] = request.url.raw_path.decode("ascii")
            return httpx.Response(200, json={"success": True})

        client = ElevenLabsClient(self.settings, transport=httpx.MockTransport(handler))
        res = client.delete_voice("HL:6f1/abc+1==")
        self.assertTrue(res["success"])
        self.assertEqual(seen["path"], "/v1/voices/HL%3A6f1%2Fabc%2B1%3D%3D")
        client.close()

    def test_openapi_contract_every_client_path_exists_in_pinned_fixture(self):
        spec = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        spec_paths = set(spec["paths"].keys())

        # Inspect source of ElevenLabsClient to collect every literal /v1/... endpoint used
        client_src = Path(__file__).resolve().parent.parent / "app" / "elevenlabs_client.py"
        text = client_src.read_text(encoding="utf-8")
        raw_paths = re.findall(r'["\'](/v1/[a-zA-Z0-9_/{}/-]+)["\']', text)
        self.assertTrue(len(raw_paths) >= 10)
        normalized = set()
        for p in raw_paths:
            p_norm = p.replace("{tid}", "{task_id}").replace("{encoded_id}", "{voice_id}")
            normalized.add(p_norm)

        for used_path in normalized:
            self.assertIn(used_path, spec_paths, f"Path '{used_path}' missing from pinned OpenAPI fixture!")

        # Also check HTTP methods against OpenAPI paths
        expected_methods = {
            ("GET", "/v1/me"),
            ("GET", "/v1/library"),
            ("GET", "/v1/voices"),
            ("POST", "/v1/upload"),
            ("POST", "/v1/clone"),
            ("GET", "/v1/clone/status/{task_id}"),
            ("POST", "/v1/tts"),
            ("GET", "/v1/tts/result/{task_id}"),
            ("GET", "/v1/history"),
            ("POST", "/v1/carry"),
            ("POST", "/v1/voices/rename"),
            ("DELETE", "/v1/voices/{voice_id}"),
        }
        for method, path in expected_methods:
            self.assertIn(method.lower(), spec["paths"][path], f"{method} {path} missing from OpenAPI spec")
        self.assertIn(".mp3", ALLOWED_AUDIO_EXTS)


if __name__ == "__main__":
    unittest.main()
