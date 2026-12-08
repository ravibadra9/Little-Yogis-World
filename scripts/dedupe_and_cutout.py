import glob
import json
import os
import shutil
import time
import cv2
import numpy as np
from PIL import Image
from rembg import new_session, remove

DS = r"C:\Users\admin\Documents\Yoga Kids\YogaGalaxyKids_Dataset"
RAW_POSES = os.path.join(DS, "raw_poses")
ALL_CUTOUTS = os.path.join(DS, "_all_cutouts_tmp")
UNIQUE_CHAR_POSES = os.path.join(DS, "unique_poses_by_character")
UNIQUE_MASTER_POSES = os.path.join(DS, "unique_poses_master")
SHEETS = os.path.join(DS, "sheets")
ANALYSIS = os.path.join(DS, "analysis")

for d in [ALL_CUTOUTS, UNIQUE_CHAR_POSES, UNIQUE_MASTER_POSES, SHEETS]:
    os.makedirs(d, exist_ok=True)

# 1. Load all harvested pose segment records
meta_files = sorted(glob.glob(os.path.join(RAW_POSES, "*", "_done.json")))
all_items = []
for mf in meta_files:
    vinfo = json.load(open(mf, encoding="utf-8"))
    for seg in vinfo.get("segments", []):
        all_items.append({
            "video_idx": vinfo["idx"],
            "video_id": vinfo["id"],
            "title": vinfo["title"],
            "view_count": vinfo["view_count"],
            "pose_idx": seg["pose_idx"],
            "t_start": seg["t_start"],
            "t_end": seg["t_end"],
            "t_mid": seg["t_mid"],
            "duration_est": seg["duration_est"],
            "src_jpg": seg["file"],
        })

print(f"Total raw pose segments to process: {len(all_items)}", flush=True)

# 2. Pre-filter near-identical raw frames within/across videos (exact same bg+pose) BEFORE rembg
# Wait: actually rembg is ~0.13s/img (~4.3 min for 2007), AND cutting out first lets us deduplicate
# across DIFFERENT backgrounds! Let's still skip exact pixel-identical frames (MAE < 2.5 on center ROI)
# to save time without losing any distinct pose or character!
t0 = time.time()
sess = new_session("u2net")

seen_raw_sigs = []
cutout_records = []
skipped_exact = 0

for i, item in enumerate(all_items):
    bgr = cv2.imread(item["src_jpg"])
    if bgr is None:
        continue
    h, w = bgr.shape[:2]
    # Center crop: keep wide partner poses (x: 10%..90%, y: 8%..88%)
    cx1, cx2 = int(w * 0.10), int(w * 0.90)
    cy1, cy2 = int(h * 0.08), int(h * 0.88)
    crop_bgr = bgr[cy1:cy2, cx1:cx2]

    # Quick exact-frame check on tight center
    tight = cv2.resize(bgr[int(h*0.18):int(h*0.82), int(w*0.24):int(w*0.76)], (48, 36)).astype(np.float32)
    dup_found = False
    for prev_sig, prev_idx in seen_raw_sigs[-120:]:
        if np.mean(np.abs(tight - prev_sig)) < 2.8:
            dup_found = True
            cutout_records[prev_idx]["occurrences"].append({
                "video_idx": item["video_idx"],
                "video_id": item["video_id"],
                "t_mid": item["t_mid"],
            })
            break
    if dup_found:
        skipped_exact += 1
        continue

    # Run rembg
    pil_crop = Image.fromarray(cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB))
    rgba = np.array(remove(pil_crop, session=sess))

    # Clean up corner artifacts (e.g. timer circle/cloud in top corners, floating hearts/likes on sides)
    # Keep only connected components that overlap the central mat/character zone (x: 20%..80% of crop, y: 15%..95%)
    ch, cw = rgba.shape[:2]
    a_bin = (rgba[:, :, 3] > 40).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(a_bin)
    keep_mask = np.zeros((ch, cw), dtype=bool)
    zone_x1, zone_x2 = int(cw * 0.22), int(cw * 0.78)
    zone_y1, zone_y2 = int(ch * 0.16), int(ch * 0.96)

    for cidx in range(1, num):
        area = stats[cidx, cv2.CC_STAT_AREA]
        if area < 450:
            continue
        bx, by, bw, bh = stats[cidx, :4]
        # Exclude corner timer widgets (strictly inside top-left/top-right corners and disconnected from center)
        in_tl = (bx + bw < cw * 0.24) and (by + bh < ch * 0.36)
        in_tr = (bx > cw * 0.76) and (by + bh < ch * 0.36)
        in_bl = (bx + bw < cw * 0.18) and (by > ch * 0.62)
        in_br = (bx > cw * 0.82) and (by > ch * 0.62)
        if in_tl or in_tr or in_bl or in_br:
            continue
        # Must overlap central character region
        comp = (labels == cidx)
        if np.any(comp[zone_y1:zone_y2, zone_x1:zone_x2]):
            keep_mask |= comp

    if np.sum(keep_mask) < 2500:
        # Likely blank transition or text-only intro screen
        continue

    rgba[~keep_mask] = [0, 0, 0, 0]
    ys, xs = np.where(rgba[:, :, 3] > 25)
    pad = 8
    y0, y1 = max(0, ys.min() - pad), min(ch, ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(cw, xs.max() + pad + 1)
    cut = rgba[y0:y1, x0:x1]

    # Filter out obvious full-width yoga mats or non-character wide bars if aspect > 3.2 and short
    if cut.shape[1] / max(1, cut.shape[0]) > 3.2 and cut.shape[0] < 140:
        continue

    out_name = f"v{item['video_idx']:02d}_{item['video_id']}_p{item['pose_idx']:02d}_t{item['t_mid']:03d}.png"
    out_path = os.path.join(ALL_CUTOUTS, out_name)
    Image.fromarray(cut, "RGBA").save(out_path)

    # Compute normalized cutout signature (64x64 RGBA on square padded canvas) for deduplication
    side = max(cut.shape[0], cut.shape[1])
    sq = np.zeros((side, side, 4), dtype=np.uint8)
    oy = (side - cut.shape[0]) // 2
    ox = (side - cut.shape[1]) // 2
    sq[oy:oy + cut.shape[0], ox:ox + cut.shape[1]] = cut
    sig_rgba = cv2.resize(sq, (48, 48), interpolation=cv2.INTER_AREA).astype(np.float32)
    sig_alpha = (sig_rgba[:, :, 3] > 64).astype(np.float32)
    sig_rgb = sig_rgba[:, :, :3] * (sig_rgba[:, :, 3:4] / 255.0)

    seen_raw_sigs.append((tight, len(cutout_records)))
    cutout_records.append({
        **item,
        "cutout_path": out_path,
        "cutout_name": out_name,
        "cut_w": int(cut.shape[1]),
        "cut_h": int(cut.shape[0]),
        "sig_alpha": sig_alpha,
        "sig_rgb": sig_rgb,
        "occurrences": [{
            "video_idx": item["video_idx"],
            "video_id": item["video_id"],
            "t_mid": item["t_mid"],
        }],
    })

    if (i + 1) % 200 == 0:
        print(f"Processed {i+1}/{len(all_items)} | kept={len(cutout_records)}, skipped_exact={skipped_exact} ({time.time()-t0:.1f}s)", flush=True)

print(f"\nRembg stage done in {time.time()-t0:.1f}s! Cutouts kept: {len(cutout_records)}, skipped exact: {skipped_exact}", flush=True)

# 3. Deduplicate:
#    Level A: Same Character + Same Pose (even on different backgrounds!)
#    Metric: Alpha IoU > 0.78 AND Masked RGB MAE < 26.0 (or flipped horizontally if mirrored)
unique_char_poses = []
for rec in cutout_records:
    sa, sr = rec["sig_alpha"], rec["sig_rgb"]
    sa_f, sr_f = np.fliplr(sa), np.fliplr(sr)
    matched = None
    for u in unique_char_poses:
        ua, ur = u["sig_alpha"], u["sig_rgb"]
        # Direct match
        inter = np.sum((sa > 0.5) & (ua > 0.5))
        union = np.sum((sa > 0.5) | (ua > 0.5)) + 1e-6
        iou = inter / union
        if iou > 0.76:
            both = (sa > 0.5) & (ua > 0.5)
            rgb_diff = np.mean(np.abs(sr[both] - ur[both])) if np.any(both) else 999
            if rgb_diff < 26.0:
                matched = u
                break
        # Mirrored check (same character, mirrored pose)
        inter_f = np.sum((sa_f > 0.5) & (ua > 0.5))
        union_f = np.sum((sa_f > 0.5) | (ua > 0.5)) + 1e-6
        iou_f = inter_f / union_f
        if iou_f > 0.78:
            both_f = (sa_f > 0.5) & (ua > 0.5)
            rgb_diff_f = np.mean(np.abs(sr_f[both_f] - ur[both_f])) if np.any(both_f) else 999
            if rgb_diff_f < 26.0:
                matched = u
                break
    if matched is not None:
        matched["occurrences"].extend(rec["occurrences"])
        # Keep the higher-resolution/cleaner cutout if significantly sharper/bigger
        if rec["cut_w"] * rec["cut_h"] > matched["cut_w"] * matched["cut_h"] * 1.15:
            matched["cutout_path"] = rec["cutout_path"]
            matched["cut_w"] = rec["cut_w"]
            matched["cut_h"] = rec["cut_h"]
    else:
        unique_char_poses.append(dict(rec))

print(f"Level A (Unique Character+Pose cutouts, zero duplicates): {len(unique_char_poses)}", flush=True)

#    Level B: Cross-character Master Unique Pose Shapes (silhouette IoU > 0.72 regardless of character outfit/color!)
unique_master_poses = []
for u in sorted(unique_char_poses, key=lambda x: (-len(x["occurrences"]), -x["view_count"])):
    sa = u["sig_alpha"]
    sa_f = np.fliplr(sa)
    matched_m = None
    for m in unique_master_poses:
        ma = m["sig_alpha"]
        iou1 = np.sum((sa > 0.5) & (ma > 0.5)) / (np.sum((sa > 0.5) | (ma > 0.5)) + 1e-6)
        iou2 = np.sum((sa_f > 0.5) & (ma > 0.5)) / (np.sum((sa_f > 0.5) | (ma > 0.5)) + 1e-6)
        if max(iou1, iou2) > 0.72:
            matched_m = m
            break
    if matched_m is not None:
        matched_m["variants"].append(u["cutout_name"])
    else:
        m_entry = dict(u)
        m_entry["variants"] = [u["cutout_name"]]
        unique_master_poses.append(m_entry)

print(f"Level B (Master Unique Pose Geometries across all characters): {len(unique_master_poses)}", flush=True)

# Save final deduplicated cutouts
char_manifest = []
for idx, u in enumerate(unique_char_poses, 1):
    dst = os.path.join(UNIQUE_CHAR_POSES, f"u{idx:04d}_{u['cutout_name']}")
    shutil.copy2(u["cutout_path"], dst)
    char_manifest.append({
        "uid": idx,
        "file": dst,
        "source_video_idx": u["video_idx"],
        "source_video_id": u["video_id"],
        "source_title": u["title"],
        "t_mid": u["t_mid"],
        "size": [u["cut_w"], u["cut_h"]],
        "occurrence_count": len(u["occurrences"]),
        "occurrences": u["occurrences"],
    })

master_manifest = []
for idx, m in enumerate(unique_master_poses, 1):
    dst = os.path.join(UNIQUE_MASTER_POSES, f"pose_{idx:03d}_{m['cutout_name']}")
    shutil.copy2(m["cutout_path"], dst)
    master_manifest.append({
        "pose_id": idx,
        "file": dst,
        "representative_video": m["video_id"],
        "representative_title": m["title"],
        "t_mid": m["t_mid"],
        "variant_count": len(m["variants"]),
        "variants": m["variants"][:20],
    })

with open(os.path.join(ANALYSIS, "unique_character_poses.json"), "w", encoding="utf-8") as f:
    json.dump(char_manifest, f, indent=2, ensure_ascii=False)
with open(os.path.join(ANALYSIS, "unique_master_poses.json"), "w", encoding="utf-8") as f:
    json.dump(master_manifest, f, indent=2, ensure_ascii=False)

print("Manifests saved in", ANALYSIS)
