"""
Little Yogis World — Secure Server-Side TTS Integration
Reads API key from environment variable TTS_API_KEY (never hardcoded).
Supports:
  1. Checking /v1/me and existing voices (/v1/voices?type=my_all)
  2. Cloning the existing host voice from INTRO_01_Main_Energy.mp3 if needed
  3. Generating & loudness-normalizing all 71 workout direction clips from
     master_workout_directions_script.txt with rate-limit & concurrency safety.
"""

import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

API = "https://elevenlabsofficial.com"
PACK_DIR = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_VoicePack"
SCRIPT_TXT = os.path.join(PACK_DIR, "master_workout_directions_script.txt")
SAMPLE_MP3 = os.path.join(PACK_DIR, "01_Intros", "INTRO_01_Main_Energy.mp3")

FOLDER_MAP = {
    "FORM": "06_Form_Coaching",
    "BREATH": "07_Breathing_Pace",
    "INST": "08_Pose_Instructions",
    "DUO": "09_Duo_Directions",
    "MILE": "10_Milestones_Cooldown",
}


def get_headers():
    key = os.environ.get("TTS_API_KEY", "").strip()
    if not key:
        raise SystemExit("ERROR: Set TTS_API_KEY environment variable before running.")
    return {"Authorization": f"Bearer {key}"}


def req_with_retry(method, path, headers, **kwargs):
    url = API + path
    for attempt in range(6):
        r = requests.request(method, url, headers=headers, timeout=180, **kwargs)
        if r.status_code == 429:
            wait_s = 10
            try:
                wait_s = int(r.json().get("retry_after", r.headers.get("Retry-After", 10))) + 1
            except Exception:
                pass
            print(f"[429] Rate/concurrency limit on {path}, waiting {wait_s}s...", flush=True)
            time.sleep(wait_s)
            continue
        if r.status_code in (502, 503):
            time.sleep(5 * (attempt + 1))
            continue
        if not r.ok:
            raise RuntimeError(f"{method} {path} -> HTTP {r.status_code}: {r.text}")
        return r.json()
    raise RuntimeError(f"Failed after retries: {method} {path}")


def parse_script_lines(txt_path):
    text = open(txt_path, encoding="utf-8").read()
    lines = text.splitlines()
    items = []
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        # Inline format: [FORM_01] "Stand tall..."
        m_inline = re.match(r'^\[([A-Z]+_\d+(?:_[A-Za-z0-9_]+)?)\]\s+"(.+)"$', ln)
        if m_inline:
            cid, body = m_inline.group(1), m_inline.group(2)
            prefix = cid.split("_")[0]
            items.append((FOLDER_MAP[prefix], f"{cid}.mp3", body))
            i += 1
            continue
        # Two-line format: [INST_01_Namaste] \n "Sit cross-legged..."
        m_hdr = re.match(r'^\[([A-Z]+_\d+_[A-Za-z0-9_]+)\]$', ln)
        if m_hdr and i + 1 < len(lines):
            nxt = lines[i + 1].strip()
            if nxt.startswith('"') and nxt.endswith('"'):
                cid = m_hdr.group(1)
                prefix = cid.split("_")[0]
                items.append((FOLDER_MAP[prefix], f"{cid}.mp3", nxt[1:-1]))
                i += 2
                continue
        i += 1
    return items


def ensure_host_voice(headers, preferred_voice_id=None, preferred_engine="elpro"):
    me = req_with_retry("GET", "/v1/me", headers)
    print(f"Account: plan={me.get('plan')}, credits={me.get('credits')}, concurrent={me.get('concurrent_jobs')}, rpm={me.get('rate_limit_per_min')}")

    my_voices = req_with_retry("GET", "/v1/voices", headers, params={"type": "my_all"}).get("voices", [])
    print(f"Existing cloned voices: {len(my_voices)}")
    for v in my_voices:
        print(f"  - {v.get('name')} | id={v.get('voice_id')} | engine={v.get('engine')}")

    if preferred_voice_id:
        return preferred_voice_id, preferred_engine

    for v in my_voices:
        if "little yogis" in (v.get("name") or "").lower():
            return v["voice_id"], v.get("engine", "elpro")

    # Clone from INTRO_01_Main_Energy.mp3 so all 71 clips match the first 40 clips!
    print("Cloning host voice from INTRO_01_Main_Energy.mp3...")
    with open(SAMPLE_MP3, "rb") as f:
        up = req_with_retry("POST", "/v1/upload", headers, files={"file": ("intro_sample.mp3", f, "audio/mpeg")})
    r2_url = up["r2_url"]
    print("Uploaded sample:", r2_url)

    # Pick fastest unlocked engine among elpro, hailuo, el
    unlocked = {e["engine"] for e in me.get("engines", []) if e.get("unlocked")}
    engine = "elpro" if "elpro" in unlocked else ("hailuo" if "hailuo" in unlocked else "el")
    clone_job = req_with_retry("POST", "/v1/clone", headers, json={
        "source_voice_file": r2_url,
        "name": "Little Yogis Host",
        "engine": engine,
        "gender": "Female",
        "age": "Young",
        "style": "Cheerful Kids Host",
        "scenario": "Kids Fitness",
    })
    tid = clone_job["task_id"]
    print(f"Clone started on {engine}, task_id={tid}")
    while True:
        st = req_with_retry("GET", f"/v1/clone/status/{tid}", headers)
        if st["status"] == "completed":
            print("Clone ready! voice_id=", st["voice_id"])
            return st["voice_id"], engine
        if st["status"] == "failed":
            raise RuntimeError(f"Clone failed: {st}")
        time.sleep(3)


def generate_one(headers, voice_id, engine, sub, fname, text):
    out_dir = os.path.join(PACK_DIR, sub)
    os.makedirs(out_dir, exist_ok=True)
    out_mp3 = os.path.join(out_dir, fname)
    if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 3000:
        return (sub, fname, "cached")

    res = req_with_retry("POST", "/v1/tts", headers, json={
        "input": text,
        "voice_id": voice_id,
        "engine": engine,
        "speed": 1.0,
    })
    audio_url = res.get("direct_url") or res.get("audio_url")
    if not audio_url and res.get("task_id"):
        while True:
            st = req_with_retry("GET", f"/v1/tts/result/{res['task_id']}", headers)
            if st["status"] == "completed":
                audio_url = st["audio_url"]
                break
            if st["status"] == "failed":
                raise RuntimeError(f"TTS job failed: {st}")
            time.sleep(2.5)

    raw_mp3 = out_mp3 + ".raw.mp3"
    r = requests.get(audio_url, timeout=120)
    r.raise_for_status()
    with open(raw_mp3, "wb") as f:
        f.write(r.content)

    # Normalize loudness to -16 LUFS cleanly to match base 40 clips
    subprocess.run([
        "ffmpeg", "-y", "-i", raw_mp3,
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:a", "libmp3lame", "-b:a", "192k", "-ar", "44100",
        out_mp3, "-loglevel", "error"
    ], check=True)
    os.remove(raw_mp3)
    return (sub, fname, "generated")


def main():
    headers = get_headers()
    items = parse_script_lines(SCRIPT_TXT)
    print(f"Parsed {len(items)} workout direction lines from script.")

    if "--check-only" in sys.argv:
        me = req_with_retry("GET", "/v1/me", headers)
        voices = req_with_retry("GET", "/v1/voices", headers, params={"type": "my_all"}).get("voices", [])
        print("ME:", json.dumps(me, indent=2))
        print("VOICES:", json.dumps(voices, indent=2))
        return

    pref_vid = os.environ.get("TTS_VOICE_ID", "").strip() or None
    pref_eng = os.environ.get("TTS_ENGINE", "elpro").strip()
    voice_id, engine = ensure_host_voice(headers, pref_vid, pref_eng)

    done = []
    # Keep max_workers=2 to stay comfortably below 4 concurrent_jobs & 60 rpm limit
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {}
        for sub, fname, text in items:
            time.sleep(1.1)  # pace requests under 60 req/min
            futs[ex.submit(generate_one, headers, voice_id, engine, sub, fname, text)] = (sub, fname)
        for fut in as_completed(futs):
            sub, fname, status = fut.result()
            done.append((sub, fname, status))
            print(f"[{len(done):02d}/{len(items)}] {sub}/{fname}: {status}", flush=True)

    print(f"Completed all {len(done)}/{len(items)} clips!")


if __name__ == "__main__":
    main()
