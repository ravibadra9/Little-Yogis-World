import json
import os
import shutil
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DS = r"C:\Users\admin\Documents\Yoga Kids\YogaGalaxyKids_Dataset"
ALL_CUTOUTS = os.path.join(DS, "_all_cutouts_tmp")
ANALYSIS = os.path.join(DS, "analysis")
SHEETS = os.path.join(DS, "sheets")
CHARS_DIR = os.path.join(DS, "characters")
BY_CHAR_DIR = os.path.join(DS, "unique_poses_by_character")
MASTER_DIR = os.path.join(DS, "unique_poses_master")

for d in [CHARS_DIR, BY_CHAR_DIR, MASTER_DIR, SHEETS]:
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)

all_vids = json.load(open(os.path.join(ANALYSIS, "all_91_videos.json"), encoding="utf-8"))
char_manifest = json.load(open(os.path.join(ANALYSIS, "unique_character_poses.json"), encoding="utf-8"))

# Exact visually verified mapping from the 91 thumbnails + titles
EXACT_CHAR_MAP = {
    "xukcKXsF4v8": "Duo_Anna_Masha",
    "IK2JQNMhnXQ": "Duo_Masha_Rumi",
    "srBShqbSicE": "Duo_Barbie_Masha",
    "Vvm_YUu45YM": "Duo_Barbie_Masha",
    "QrN_DjY4Bfg": "Duo_Barbie_Masha",
    "FWwFFvZro28": "Solo_Masha",
    "FJeHgLwjJwg": "Solo_Masha",
    "MMqNxa7agx4": "Duo_Barbie_Masha",
    "DihTbg2hd-0": "Solo_Rumi",
    "-ULKD03h1DY": "Duo_Barbie_Masha",
    "01JbWt1jmes": "Duo_Barbie_Rumi",
    "J8M8MNedebM": "Duo_Anna_Masha",
    "kqNcENk1Vas": "Duo_Barbie_Rumi",
    "yKfgg-T_CL8": "Solo_Masha",
    "4nEsknUcdp0": "Duo_Barbie_Masha",
    "Uefpa0CBTTI": "Duo_Barbie_Rumi",
    "_hz8d9jrPhg": "Solo_Ladybug",
    "xlghGamGCGw": "Duo_Barbie_Masha",
    "9B1i5KT8q2s": "Duo_Barbie_Masha",
    "4qM4LVzge-8": "Solo_Elsa",
    "_4gJZ7BR-Ok": "Solo_Ladybug",
    "RXkH9mpvir8": "Solo_Rumi",
    "asBY5LIsFeg": "Duo_Barbie_Rumi",
    "lLBNjbpBqv4": "Solo_Elsa",
    "JqNRbG4mT0U": "Duo_Barbie_Rumi",
    "jD7-BWta7Cg": "Solo_Ladybug",
    "8nwKhuoNVQM": "Solo_Elsa",
    "VRFlJTttgY4": "Duo_Barbie_Rumi",
    "xqyVUtZDJt8": "Solo_Zoey",
    "JRYukYUNCf4": "Duo_Barbie_Masha",
    "iZor5mZ9oo8": "Duo_Barbie_Rumi",
    "SpduoFAEI9Y": "Solo_Elsa",
    "LmeihL7FrK0": "Duo_Barbie_Masha",
    "uIzVgkwAQyI": "Solo_Rumi",
    "ej-9ZXnM7sg": "Duo_Barbie_Rumi",
    "hHQkJoxFoIc": "Solo_Rumi",
    "foheKVZKPSc": "Solo_Masha",
    "0sYDOcbR-oY": "Solo_Rumi",
    "jggnGYWWh1Q": "Duo_Barbie_Masha",
    "Q8-UDlHROb8": "Solo_Masha",
    "Vg2p4V1cp5A": "Solo_Zoey",
    "noaStugm4Ik": "Solo_Elsa",
    "2zDslhxw2ek": "Duo_Barbie_Rumi",
    "fInzFY24kWU": "Solo_Rumi",
    "_7Dzg34LtcU": "Solo_Rumi",
    "D1xxkcWsaEk": "Duo_Barbie_Masha",
    "mTP5zc5L0b0": "Solo_Masha",
    "TYWLR1AeRew": "Duo_Elsa_Masha",
    "8ogly__b_is": "Solo_Elsa",
    "SfLPMp5yAdg": "Solo_Rumi",
    "iSLpP7-l-xA": "Duo_Rapunzel_Masha",
    "lF-XF-46z30": "Duo_Barbie_Rumi",
    "CiR_ThSuy_Y": "Duo_Barbie_Rumi",
    "Ro27A9BMkP8": "Duo_Barbie_Rumi",
    "6fyyyKxl1DI": "Solo_SpiderMan",
    "BBpVhYKjrYs": "Solo_Rumi",
    "VPjIRDMjF4o": "Solo_Elsa",
    "goZv-75t0D0": "Solo_Masha",
    "Xv-C39-3bGo": "Solo_Rumi",
    "jlF7Z4_zDWE": "Solo_Masha",
    "y28_p96eltM": "Duo_Barbie_Masha",
    "rL8NcgReFgs": "Solo_Rumi",
    "ZCqXOXvnOvo": "Duo_Barbie_Rumi",
    "K8IA9d3fEjk": "Solo_Moana",
    "CoeaUT_6vlc": "Solo_Masha",
    "MtbRLWuO6m4": "Solo_Rumi",
    "fUFb9KvhBv8": "Duo_Barbie_Masha",
    "D9G_Ly3FJio": "Solo_Masha",
    "UKHYSnDZMF8": "Solo_Mira",
    "QWs8Aa59Hs8": "Solo_Masha",
    "hy3elF9MPTM": "Duo_Elsa_Masha",
    "hGRMwFob_18": "Solo_Elsa",
    "VPIplQwEOwg": "Solo_Rumi",
    "PfpWrpAz8pA": "Solo_Masha",
    "N2f2OF3_PT4": "Solo_Elsa",
    "DCWBAeKViTI": "Solo_Elsa",
    "IuWi6Bk7fc0": "Duo_Masha_Rumi",
    "bKDqlANvMcY": "Solo_Rumi",
    "-9jpS8h8ETA": "Duo_Barbie_Rumi",
    "dA6c3vVN2xU": "Solo_Mira",
    "43NMBuZX6aM": "Solo_Rumi",
    "CNE7VhN8mFc": "Solo_Elsa",
    "AvPG0qZDLfA": "Solo_Elsa",
    "HsBkz6nZSDo": "Solo_Rumi",
    "61eiaAVX0co": "Solo_Elsa",
    "DQrK5edHt00": "Solo_Elsa",
    "dnkOrW8eWVc": "Solo_Elsa",
    "zrKlKPJIFMI": "Solo_Elsa",
    "FenEhD-WIhA": "Solo_Rumi",
    "vi8dClTfZ9s": "Solo_Elsa",
    "3Uhd36dltIo": "Solo_Rumi",
}

vid_meta = {v["id"]: v for v in all_vids}

clean_items = []
dropped = 0
for rec in char_manifest:
    # Original cutout lives in ALL_CUTOUTS without the uXXXX_ prefix
    base_name = os.path.basename(rec["file"]).split("_", 1)[1]
    p = os.path.join(ALL_CUTOUTS, base_name)
    if not os.path.exists(p):
        continue
    rgba = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if rgba is None or rgba.shape[2] != 4:
        dropped += 1
        continue
    h, w = rgba.shape[:2]
    alpha = rgba[:, :, 3]
    fg = alpha > 50
    fg_area = int(np.sum(fg))
    if fg_area < 6500 or h < 90 or w < 70:
        dropped += 1
        continue

    rgb = rgba[:, :, :3][fg]
    color_std = float(np.mean(np.std(rgb, axis=0)))
    hsv = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_BGR2HSV)
    mean_sat = float(np.mean(hsv[:, :, 1][fg]))
    if color_std < 18.0 and mean_sat < 28.0:
        dropped += 1
        continue

    num, labels, stats, _ = cv2.connectedComponentsWithStats(fg.astype(np.uint8))
    if num > 1 and int(np.max(stats[1:, cv2.CC_STAT_AREA])) < 5500:
        dropped += 1
        continue

    side = max(h, w)
    sq = np.zeros((side, side, 4), dtype=np.uint8)
    sq[(side - h) // 2:(side - h) // 2 + h, (side - w) // 2:(side - w) // 2 + w] = rgba
    s64 = cv2.resize(sq, (64, 64), interpolation=cv2.INTER_AREA)
    a_bin = (s64[:, :, 3] > 60).astype(np.float32)
    a_soft = cv2.GaussianBlur(a_bin, (5, 5), 1.6)
    a_norm = a_soft / (np.linalg.norm(a_soft) + 1e-6)
    rgb_mask = (s64[:, :, :3].astype(np.float32)) * (s64[:, :, 3:4].astype(np.float32) / 255.0)

    v_id = rec["source_video_id"]
    v_info = vid_meta.get(v_id, {})
    char_grp = EXACT_CHAR_MAP.get(v_id, "Other")

    clean_items.append({
        **rec,
        "tmp_file": p,
        "cutout_name": base_name,
        "char_group": char_grp,
        "video_views": v_info.get("view_count", 0),
        "a_bin": a_bin,
        "a_norm": a_norm,
        "rgb_mask": rgb_mask,
    })

print(f"Quality filter: kept {len(clean_items)}, dropped {dropped} broken/ghost cutouts", flush=True)


def cosine_sim(a, b):
    return float(np.sum(a * b))


# Level A: Unique poses per character group (zero repeated same-character+pose)
dedup_by_char = {}
for item in sorted(clean_items, key=lambda x: (-x["occurrence_count"], -x["video_views"])):
    grp = item["char_group"]
    bucket = dedup_by_char.setdefault(grp, [])
    a1, r1 = item["a_norm"], item["rgb_mask"]
    a1_f, r1_f = np.fliplr(a1), np.fliplr(r1)
    ab1, ab1_f = item["a_bin"] > 0.5, np.fliplr(item["a_bin"]) > 0.5

    dup = False
    for u in bucket:
        s_dir = cosine_sim(a1, u["a_norm"])
        s_mir = cosine_sim(a1_f, u["a_norm"])
        if s_dir > 0.875:
            both = ab1 & (u["a_bin"] > 0.5)
            if np.any(both) and np.mean(np.abs(r1[both] - u["rgb_mask"][both])) < 30.0:
                u["occurrence_count"] += item["occurrence_count"]
                dup = True
                break
        if s_mir > 0.885:
            both = ab1_f & (u["a_bin"] > 0.5)
            if np.any(both) and np.mean(np.abs(r1_f[both] - u["rgb_mask"][both])) < 30.0:
                u["occurrence_count"] += item["occurrence_count"]
                dup = True
                break
    if not dup:
        bucket.append(item)

total_by_char = sum(len(v) for v in dedup_by_char.values())
print(f"Unique Character+Pose cutouts across {len(dedup_by_char)} character groups: {total_by_char}", flush=True)

# Level B: Cross-character Master Unique Pose Geometries (zero repeated pose geometry across all characters!)
all_unique_flat = []
for items in dedup_by_char.values():
    all_unique_flat.extend(items)

master_poses = []
for item in sorted(all_unique_flat, key=lambda x: (-x["occurrence_count"], -x["video_views"])):
    a1 = item["a_norm"]
    a1_f = np.fliplr(a1)
    matched = None
    for m in master_poses:
        if max(cosine_sim(a1, m["a_norm"]), cosine_sim(a1_f, m["a_norm"])) > 0.845:
            matched = m
            break
    if matched is not None:
        matched["cross_char_count"] += 1
        if item["char_group"] not in matched["seen_chars"]:
            matched["seen_chars"].append(item["char_group"])
    else:
        entry = dict(item)
        entry["cross_char_count"] = 1
        entry["seen_chars"] = [item["char_group"]]
        master_poses.append(entry)

print(f"Master Unique Pose Geometries (cross-character deduplicated): {len(master_poses)}", flush=True)

char_summary = []
for grp, items in sorted(dedup_by_char.items(), key=lambda kv: -len(kv[1])):
    gdir = os.path.join(BY_CHAR_DIR, grp)
    os.makedirs(gdir, exist_ok=True)
    for k, it in enumerate(items, 1):
        fname = f"{grp}_{k:03d}_{it['source_video_id']}_t{it['t_mid']:03d}.png"
        shutil.copy2(it["tmp_file"], os.path.join(gdir, fname))
    upright = sorted(items, key=lambda x: (-(x["size"][1] / max(1, x["size"][0])), -x["occurrence_count"]))[0]
    shutil.copy2(upright["tmp_file"], os.path.join(CHARS_DIR, f"{grp}.png"))
    char_summary.append({
        "character_group": grp,
        "unique_poses_count": len(items),
        "representative_file": os.path.join(CHARS_DIR, f"{grp}.png"),
    })

master_export = []
for idx, m in enumerate(master_poses, 1):
    fname = f"pose_{idx:03d}_{m['char_group']}_{m['source_video_id']}.png"
    dst = os.path.join(MASTER_DIR, fname)
    shutil.copy2(m["tmp_file"], dst)
    master_export.append({
        "pose_id": idx,
        "file": dst,
        "character_group": m["char_group"],
        "source_video_id": m["source_video_id"],
        "source_title": m["source_title"],
        "t_mid": m["t_mid"],
        "cross_char_variants": m["cross_char_count"],
        "seen_in_groups": m["seen_chars"],
    })

with open(os.path.join(ANALYSIS, "characters_summary.json"), "w", encoding="utf-8") as f:
    json.dump(char_summary, f, indent=2)
with open(os.path.join(ANALYSIS, "master_unique_poses_clean.json"), "w", encoding="utf-8") as f:
    json.dump(master_export, f, indent=2)

# Build Characters Overview Sheet
font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 16)
cw, ch, cols = 280, 260, 4
rows = max(1, (len(char_summary) + cols - 1) // cols)
c_sheet = Image.new("RGB", (cols * cw, rows * ch), (240, 232, 252))
dc = ImageDraw.Draw(c_sheet)
for k, cs in enumerate(char_summary):
    c, r = k % cols, k // cols
    im = Image.open(cs["representative_file"]).convert("RGBA")
    im.thumbnail((cw - 24, ch - 46), Image.Resampling.LANCZOS)
    c_sheet.paste(im, (c * cw + (cw - im.width) // 2, r * ch + (ch - 34 - im.height) // 2), im)
    dc.text((c * cw + 12, r * ch + ch - 28), f"{cs['character_group']} ({cs['unique_poses_count']} poses)", fill=(45, 20, 80), font=font)
c_sheet.save(os.path.join(SHEETS, "characters_overview.jpg"), quality=90)

# Build Master Unique Poses Sheets (48 per sheet)
font_sm = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 13)
mcw, mch, mcols = 230, 210, 6
per_sheet = 48
for si in range((len(master_export) + per_sheet - 1) // per_sheet):
    chunk = master_export[si * per_sheet:(si + 1) * per_sheet]
    mrows = max(1, (len(chunk) + mcols - 1) // mcols)
    ms = Image.new("RGB", (mcols * mcw, mrows * mch), (242, 236, 252))
    dm = ImageDraw.Draw(ms)
    for k, m in enumerate(chunk):
        c, r = k % mcols, k // mcols
        im = Image.open(m["file"]).convert("RGBA")
        im.thumbnail((mcw - 16, mch - 32), Image.Resampling.LANCZOS)
        ms.paste(im, (c * mcw + (mcw - im.width) // 2, r * mch + (mch - 26 - im.height) // 2), im)
        dm.text((c * mcw + 8, r * mch + mch - 22), f"#{m['pose_id']} {m['character_group'][:18]} (x{m['cross_char_variants']})", fill=(40, 20, 75), font=font_sm)
    ms.save(os.path.join(SHEETS, f"master_poses_sheet_{si+1:02d}.jpg"), quality=88)

print("All clean sheets & JSONs built successfully!")
