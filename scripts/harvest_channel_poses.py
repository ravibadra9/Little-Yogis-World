import json
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np

DS = r"C:\Users\admin\Documents\Yoga Kids\YogaGalaxyKids_Dataset"
ALL_JSON = os.path.join(DS, "analysis", "all_91_videos.json")
RAW_POSES = os.path.join(DS, "raw_poses")
TMP_ROOT = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\harvest_tmp"

os.makedirs(RAW_POSES, exist_ok=True)
os.makedirs(TMP_ROOT, exist_ok=True)

records = json.load(open(ALL_JSON, encoding="utf-8"))

# Group exact visual+duration duplicates so we process 85 unique videos cleanly
fps = []
for r in records:
    im = cv2.imread(r["jpg"])
    fps.append(cv2.resize(im, (32, 18)).astype(np.float32))

used = set()
unique_videos = []
dup_map = {}
for i in range(len(records)):
    if i in used:
        continue
    grp = [i]
    used.add(i)
    for j in range(i + 1, len(records)):
        if j in used:
            continue
        if np.mean(np.abs(fps[i] - fps[j])) < 22.0 and abs(records[i]["duration"] - records[j]["duration"]) <= 4:
            grp.append(j)
            used.add(j)
    # Pick highest-view representative in each group
    grp.sort(key=lambda k: -records[k]["view_count"])
    primary = records[grp[0]]
    unique_videos.append(primary)
    dup_map[primary["id"]] = [records[k]["id"] for k in grp[1:]]

with open(os.path.join(DS, "analysis", "unique_video_groups.json"), "w", encoding="utf-8") as f:
    json.dump({"unique_count": len(unique_videos), "duplicates": dup_map}, f, indent=2)

print(f"Harvesting {len(unique_videos)} unique videos (skipped {len(records)-len(unique_videos)} exact visual duplicates)...", flush=True)


def process_video(r):
    idx = r["idx"]
    vid = r["id"]
    vid_dir = os.path.join(RAW_POSES, f"{idx:02d}_{vid}")
    done_marker = os.path.join(vid_dir, "_done.json")
    if os.path.exists(done_marker):
        info = json.load(open(done_marker, encoding="utf-8"))
        return (idx, vid, True, len(info.get("segments", [])), "cached")

    os.makedirs(vid_dir, exist_ok=True)
    tmp_vid = os.path.join(TMP_ROOT, f"{idx:02d}_{vid}.mp4")
    tmp_frames = os.path.join(TMP_ROOT, f"frames_{idx:02d}_{vid}")
    os.makedirs(tmp_frames, exist_ok=True)

    try:
        # 1. Download 720p video-only (fast, no audio mux needed)
        dl_cmd = [
            "yt-dlp", "--no-update", "--js-runtimes", "node",
            "-f", "bestvideo[height<=720][ext=mp4]/best[height<=720][ext=mp4]/18",
            "-o", tmp_vid,
            f"https://www.youtube.com/watch?v={vid}",
        ]
        dl_res = subprocess.run(dl_cmd, capture_output=True, text=True)
        if dl_res.returncode != 0 or not os.path.exists(tmp_vid):
            return (idx, vid, False, 0, f"dl failed: {dl_res.stderr.splitlines()[-1] if dl_res.stderr else ''}")

        # 2. Extract 1 keyframe every 4 seconds (fps=0.25)
        ff_cmd = [
            "ffmpeg", "-y", "-skip_frame", "nokey",
            "-i", tmp_vid, "-vf", "fps=0.25",
            os.path.join(tmp_frames, "f_%04d.jpg"),
            "-loglevel", "error",
        ]
        ff_res = subprocess.run(ff_cmd, capture_output=True, text=True)
        frame_files = sorted(f for f in os.listdir(tmp_frames) if f.endswith(".jpg"))
        if not frame_files:
            return (idx, vid, False, 0, "no frames extracted")

        # 3. Segment poses using center ROI (ignoring timer, floating emojis, corners)
        # Skip first 3 frames (0..12s intro)
        samples = []
        for fn in frame_files:
            fnum = int(fn.split("_")[1].split(".")[0])
            t_sec = (fnum - 1) * 4
            if t_sec < 12:
                continue
            p = os.path.join(tmp_frames, fn)
            im = cv2.imread(p)
            if im is None:
                continue
            h, w = im.shape[:2]
            roi = im[int(h * 0.14):int(h * 0.86), int(w * 0.22):int(w * 0.78)]
            small = cv2.resize(roi, (64, 48)).astype(np.float32)
            samples.append((t_sec, small, p))

        segs = []
        if samples:
            cur = [0]
            for i in range(1, len(samples)):
                diff = np.mean(np.abs(samples[i][1] - samples[i - 1][1]))
                if diff > 9.5:
                    segs.append(cur)
                    cur = [i]
                else:
                    cur.append(i)
            segs.append(cur)

        saved_segs = []
        pose_num = 0
        for s in segs:
            # Keep segments with >= 2 samples (>= 8s) so transition frames are ignored
            if len(s) < 2 and len(segs) > 5:
                continue
            pose_num += 1
            mid_idx = s[len(s) // 2]
            t_mid = samples[mid_idx][0]
            t_start = samples[s[0]][0]
            t_end = samples[s[-1]][0] + 4
            out_jpg = os.path.join(vid_dir, f"pose_{pose_num:02d}_t{t_mid:03d}.jpg")
            shutil.copy2(samples[mid_idx][2], out_jpg)
            saved_segs.append({
                "pose_idx": pose_num,
                "t_start": t_start,
                "t_end": t_end,
                "t_mid": t_mid,
                "duration_est": t_end - t_start,
                "file": out_jpg,
            })

        with open(done_marker, "w", encoding="utf-8") as f:
            json.dump({"idx": idx, "id": vid, "title": r["title"], "duration": r["duration"], "view_count": r["view_count"], "segments": saved_segs}, f, indent=2)

        return (idx, vid, True, len(saved_segs), "ok")
    finally:
        if os.path.exists(tmp_vid):
            try:
                os.remove(tmp_vid)
            except Exception:
                pass
        if os.path.exists(tmp_frames):
            shutil.rmtree(tmp_frames, ignore_errors=True)


t0 = time.time()
results = []
with ThreadPoolExecutor(max_workers=5) as ex:
    for res in ex.map(process_video, unique_videos):
        results.append(res)
        idx, vid, ok, cnt, msg = res
        print(f"[{len(results):02d}/{len(unique_videos)}] #{idx:02d} {vid}: ok={ok}, poses={cnt} ({msg})", flush=True)

ok_cnt = sum(1 for r in results if r[2])
total_poses = sum(r[3] for r in results)
print(f"\nDONE in {time.time()-t0:.1f}s! Videos OK: {ok_cnt}/{len(unique_videos)}, Total pose segments extracted: {total_poses}")
