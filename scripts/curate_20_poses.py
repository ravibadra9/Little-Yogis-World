import glob
import os
import shutil
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC_DIR = r"C:\Users\admin\Documents\Yoga Kids\YogaGalaxyKids_Dataset\unique_poses_by_character\Solo_Masha"
OUT_DIR = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_20_More_Poses"
ART_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279"
os.makedirs(OUT_DIR, exist_ok=True)

all_masha = sorted(glob.glob(os.path.join(SRC_DIR, "*.png")))

# 20 distinct new poses (excluding the original 9 sheet poses: namaste, butterfly, dancer, handstand_split, shoulder_stand, seated_compass, chin_stand, wheel_bridge, crow_balance)
SELECTED = [
    ("01_cobra_pose",          "049_yKfgg-T_CL8"),
    ("02_bow_pose",            "051_yKfgg-T_CL8"),
    ("03_pigeon_swan_pose",    "052_yKfgg-T_CL8"),
    ("04_side_reclining",      "053_yKfgg-T_CL8"),
    ("05_seated_twist",        "054_yKfgg-T_CL8"),
    ("06_head_to_knee",        "057_yKfgg-T_CL8"),
    ("07_locust_boat_arch",    "059_yKfgg-T_CL8"),
    ("08_garland_squat",       "060_yKfgg-T_CL8"),
    ("09_bridge_pose",         "062_yKfgg-T_CL8"),
    ("10_seated_forward_fold", "063_yKfgg-T_CL8"),
    ("11_triangle_pose",       "065_yKfgg-T_CL8"),
    ("12_savasana_relax",      "066_yKfgg-T_CL8"),
    ("13_mountain_arms_up",    "067_yKfgg-T_CL8"),
    ("14_camel_pose",          "068_yKfgg-T_CL8"),
    ("15_warrior_two",         "069_yKfgg-T_CL8"),
    ("16_cat_tabletop",        "070_yKfgg-T_CL8"),
    ("17_star_pose",           "071_yKfgg-T_CL8"),
    ("18_standing_forward",    "072_yKfgg-T_CL8"),
    ("19_chair_pose",          "073_yKfgg-T_CL8"),
    ("20_downward_dog",        "048_yKfgg-T_CL8"),
]

saved = []
for name, match_substr in SELECTED:
    matches = [p for p in all_masha if match_substr in os.path.basename(p)]
    if not matches:
        print("MISSING:", name, match_substr)
        continue
    src_p = matches[0]
    im = Image.open(src_p).convert("RGBA")
    # Remove any small disconnected stray fragments (like cloud wisps)
    arr = np.array(im)
    a = (arr[:, :, 3] > 35).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(a)
    if num > 1:
        best = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        keep = (labels == best)
        main_dil = cv2.dilate(keep.astype(np.uint8), np.ones((15, 15), np.uint8), iterations=1) > 0
        for idx in range(1, num):
            if idx != best and stats[idx, cv2.CC_STAT_AREA] > 200 and np.any((labels == idx) & main_dil):
                keep |= (labels == idx)
        arr[~keep] = [0, 0, 0, 0]

    # Tight crop & 2x crisp upscale
    ys, xs = np.where(arr[:, :, 3] > 15)
    pad = 6
    arr = arr[max(0, ys.min()-pad):min(arr.shape[0], ys.max()+pad+1),
              max(0, xs.min()-pad):min(arr.shape[1], xs.max()+pad+1)]
    pil = Image.fromarray(arr, "RGBA")
    new_sz = (pil.width * 2, pil.height * 2)
    r, g, b, al = pil.split()
    rgb = Image.merge("RGB", (r, g, b)).resize(new_sz, Image.Resampling.LANCZOS)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.3, percent=95, threshold=3))
    al = al.resize(new_sz, Image.Resampling.LANCZOS)
    out_im = Image.merge("RGBA", (*rgb.split(), al))
    out_p = os.path.join(OUT_DIR, f"{name}.png")
    out_im.save(out_p)
    saved.append((name, out_p, out_im.size))
    print(f"Saved {name}: {out_im.size}")

# Build preview sheet (5 cols x 4 rows)
cw, ch, cols = 260, 230, 5
rows = 4
sheet = Image.new("RGB", (cols * cw, rows * ch), (242, 234, 252))
d = ImageDraw.Draw(sheet)
font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 15)
for idx, (name, p, sz) in enumerate(saved):
    c, r = idx % cols, idx // cols
    im = Image.open(p).convert("RGBA")
    im.thumbnail((cw - 24, ch - 42), Image.Resampling.LANCZOS)
    sheet.paste(im, (c * cw + (cw - im.width) // 2, r * ch + (ch - 32 - im.height) // 2), im)
    d.text((c * cw + 12, r * ch + ch - 26), name.replace("_", " ").title(), fill=(45, 20, 80), font=font)

sheet_path = os.path.join(OUT_DIR, "20_more_poses_sheet.jpg")
sheet.save(sheet_path, quality=92)
sheet.save(os.path.join(ART_DIR, "20_more_poses_sheet.jpg"), quality=92)
print("Preview sheet saved:", sheet_path)
