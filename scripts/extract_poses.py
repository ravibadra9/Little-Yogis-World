import os
import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from rembg import remove

SHEET_PATH = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\.user_uploaded\media_1796750359683_9c89979f.jpg"
OUT_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\poses"
os.makedirs(OUT_DIR, exist_ok=True)

bgr = cv2.imread(SHEET_PATH)
pil_orig = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))

# Run rembg on original unmodified sheet so blonde hair highlights are 100% preserved!
rgba_full = np.array(remove(pil_orig))

poses_spec = [
    ("01_namaste",        (205, 0, 365, 266)),
    ("02_butterfly",      (398, 0, 612, 264)),
    ("03_dancer",         (575, 0, 810, 264)),
    ("04_handstand_split",(0, 0, 175, 268)),
    ("05_shoulder_stand", (838, 0, 1024, 295)),
    ("06_seated_compass", (5, 298, 228, 576)),
    ("07_chin_stand",     (228, 362, 518, 576)),
    ("08_wheel_bridge",   (528, 345, 785, 576)),
    ("09_crow_balance",   (732, 326, 1024, 576)),
]

saved = []
for name, (x1, y1, x2, y2) in poses_spec:
    sub_rgba = rgba_full[y1:y2, x1:x2].copy()
    sub_a = (sub_rgba[:, :, 3] > 25).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(sub_a)
    if num <= 1:
        print(f"WARNING: {name} empty!")
        continue

    best_idx = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    keep = (labels == best_idx)
    main_dil = cv2.dilate(keep.astype(np.uint8), np.ones((11, 11), np.uint8), iterations=1) > 0
    for idx in range(1, num):
        if idx != best_idx and stats[idx, cv2.CC_STAT_AREA] < 600:
            if np.any((labels == idx) & main_dil):
                keep |= (labels == idx)

    # Fill any interior transparent holes inside the character (only small holes <= 250px, so leg gaps in wheel/compass stay transparent!)
    keep_u8 = (keep.astype(np.uint8) * 255)
    inv = cv2.bitwise_not(keep_u8)
    inv_pad = cv2.copyMakeBorder(inv, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=255)
    mask_pad = np.zeros((inv_pad.shape[0] + 2, inv_pad.shape[1] + 2), np.uint8)
    cv2.floodFill(inv_pad, mask_pad, (0, 0), 0)
    interior = (inv_pad[1:-1, 1:-1] > 0).astype(np.uint8)
    hn, hlabels, hstats, _ = cv2.connectedComponentsWithStats(interior)
    for hidx in range(1, hn):
        if hstats[hidx, cv2.CC_STAT_AREA] <= 250:
            hole_mask = (hlabels == hidx)
            sub_rgba[hole_mask, 3] = 255
            keep |= hole_mask

    sub_rgba[~keep] = [0, 0, 0, 0]

    # Gentle edge de-halo
    a_float = sub_rgba[:, :, 3].astype(np.float32) / 255.0
    rgb_float = sub_rgba[:, :, :3].astype(np.float32)
    edge = (a_float > 0.05) & (a_float < 0.92)
    for c in range(3):
        unmixed = (rgb_float[:, :, c] - (1.0 - a_float) * 255.0) / np.maximum(a_float, 0.35)
        rgb_float[:, :, c] = np.where(edge, np.clip(unmixed, 0, 255), rgb_float[:, :, c])
    sub_rgba[:, :, :3] = rgb_float.astype(np.uint8)

    ys, xs = np.where(sub_rgba[:, :, 3] > 10)
    pad = 6
    cy1, cy2 = max(0, ys.min() - pad), min(sub_rgba.shape[0], ys.max() + pad + 1)
    cx1, cx2 = max(0, xs.min() - pad), min(sub_rgba.shape[1], xs.max() + pad + 1)
    cropped = sub_rgba[cy1:cy2, cx1:cx2]

    pil_pose = Image.fromarray(cropped, "RGBA")
    new_size = (pil_pose.width * 3, pil_pose.height * 3)
    r, g, b, a = pil_pose.split()
    rgb = Image.merge("RGB", (r, g, b)).resize(new_size, Image.Resampling.LANCZOS)
    rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.4, percent=105, threshold=3))
    a = a.resize(new_size, Image.Resampling.LANCZOS)
    final_pose = Image.merge("RGBA", (*rgb.split(), a))

    out_path = os.path.join(OUT_DIR, f"{name}.png")
    final_pose.save(out_path)
    saved.append((name, out_path, final_pose.size))
    print(f"Saved {name}: {final_pose.size}")

cell_w, cell_h = 360, 320
grid = Image.new("RGB", (cell_w * 3, cell_h * 3), (215, 200, 245))
draw = ImageDraw.Draw(grid)
for idx, (name, path, sz) in enumerate(saved):
    col = idx % 3
    row = idx // 3
    ox = col * cell_w
    oy = row * cell_h
    p = Image.open(path).convert("RGBA")
    p.thumbnail((cell_w - 30, cell_h - 50), Image.Resampling.LANCZOS)
    px = ox + (cell_w - p.width) // 2
    py = oy + (cell_h - 30 - p.height) // 2
    grid.paste(p, (px, py), p)
    draw.text((ox + 15, oy + cell_h - 28), f"{name} ({sz[0]}x{sz[1]})", fill=(40, 20, 80))

preview_path = os.path.join(OUT_DIR, "poses_preview.png")
grid.save(preview_path)
print("Preview saved:", preview_path)
