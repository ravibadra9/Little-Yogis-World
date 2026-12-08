import math
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

BRAND_DIR = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_Brand"
POSES_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\poses"
os.makedirs(BRAND_DIR, exist_ok=True)

F_SHOW = r"C:\Windows\Fonts\SHOWG.TTF"
F_COMIC = r"C:\Windows\Fonts\comicbd.ttf"
F_SEGOE = r"C:\Windows\Fonts\segoeuib.ttf"

S = 2
LW, LH = 820, 460


def draw_star4(d, cx, cy, r, fill):
    pts = []
    for i in range(8):
        a = i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.24
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    d.polygon(pts, fill=fill)


def build_logo():
    im = Image.new("RGBA", (LW * S, LH * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = (LW // 2) * S, (LH // 2) * S + 15 * S

    # Soft outer lotus / mandala petals behind text
    petal_col = (255, 255, 255, 175)
    ring_col = (255, 255, 255, 210)
    for k in range(12):
        a = k * (2 * math.pi / 12)
        px = cx + 148 * S * math.cos(a)
        py = cy + 148 * S * math.sin(a)
        d.ellipse([px - 42 * S, py - 42 * S, px + 42 * S, py + 42 * S],
                  outline=(240, 215, 255, 195), fill=(255, 255, 255, 60), width=3 * S)

    # Double clean circular halo
    d.ellipse([cx - 178 * S, cy - 178 * S, cx + 178 * S, cy + 178 * S], outline=ring_col, width=4 * S)
    d.ellipse([cx - 162 * S, cy - 162 * S, cx + 162 * S, cy + 162 * S], outline=(255, 225, 245, 185), width=2 * S)

    # Pastel rainbow arch crowning the top of emblem
    rb = [(255, 145, 185, 200), (255, 215, 130, 200), (155, 230, 195, 200), (155, 205, 255, 200)]
    for idx, col in enumerate(rb):
        rad = (152 - idx * 9) * S
        d.arc([cx - rad, cy - rad, cx + rad, cy + rad], 205, 335, fill=col, width=8 * S)

    # Tiny lotus crown at top center
    lcx, lcy = cx, cy - 176 * S
    d.ellipse([lcx - 16 * S, lcy - 28 * S, lcx + 16 * S, lcy + 8 * S], fill=(255, 255, 255, 235), outline=(235, 165, 215, 230), width=2 * S)
    d.ellipse([lcx - 32 * S, lcy - 14 * S, lcx - 2 * S, lcy + 12 * S], fill=(255, 225, 242, 225), outline=(235, 165, 215, 230), width=2 * S)
    d.ellipse([lcx + 2 * S, lcy - 14 * S, lcx + 32 * S, lcy + 12 * S], fill=(255, 225, 242, 225), outline=(235, 165, 215, 230), width=2 * S)

    # Bold playful "LITTLE YOGIS" text
    f_main = ImageFont.truetype(F_SHOW, 86 * S)
    d.text((cx, cy - 34 * S), "LITTLE", fill=(255, 255, 255, 248),
           stroke_width=5 * S, stroke_fill=(205, 145, 225, 230), font=f_main, anchor="mm")
    d.text((cx, cy + 44 * S), "YOGIS", fill=(255, 248, 175, 248),
           stroke_width=5 * S, stroke_fill=(205, 135, 205, 230), font=f_main, anchor="mm")

    # "WORLD" pill below
    d.rounded_rectangle([cx - 115 * S, cy + 92 * S, cx + 115 * S, cy + 138 * S],
                        radius=22 * S, fill=(255, 255, 255, 230), outline=(225, 155, 225, 235), width=3 * S)
    d.text((cx, cy + 115 * S), "W O R L D", fill=(185, 95, 195, 245),
           font=ImageFont.truetype(F_SEGOE, 26 * S), anchor="mm")

    # Sparkle stars around rim
    for sx, sy, sr in [(cx - 210 * S, cy - 85 * S, 18 * S), (cx + 210 * S, cy - 85 * S, 18 * S),
                       (cx - 225 * S, cy + 40 * S, 12 * S), (cx + 225 * S, cy + 40 * S, 12 * S)]:
        draw_star4(d, sx, sy, sr, (255, 255, 255, 235))

    full_logo = im.resize((LW, LH), Image.Resampling.LANCZOS)
    full_path = os.path.join(BRAND_DIR, "little_yogis_world_logo.png")
    full_logo.save(full_path)

    # Exact 50% opacity watermark version
    wm = full_logo.copy()
    wm.putalpha(wm.getchannel("A").point(lambda v: int(v * 0.50)))
    wm_path = os.path.join(BRAND_DIR, "little_yogis_world_watermark_50.png")
    wm.save(wm_path)

    # Preview behind Masha on pastel sky
    W, H = 1280, 720
    y = np.linspace(0, 1, H)[:, None]
    stops = [(0.0, (115, 225, 215)), (0.55, (215, 220, 252)), (1.0, (255, 234, 242))]
    arr = np.zeros((H, W, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]; p1, c1 = stops[i + 1]
        m = (y >= p0) & (y <= p1)
        t = np.clip((y - p0) / max(p1 - p0, 1e-6), 0, 1)
        for ch in range(3):
            arr[:, :, ch] = np.where(m, c0[ch] * (1 - t) + c1[ch] * t, arr[:, :, ch])
    bg = Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")

    # Yoga mat
    mat = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    dm = ImageDraw.Draw(mat)
    pts = [(290, 515), (990, 515), (1070, 640), (210, 640)]
    dm.polygon(pts, fill=(218, 165, 246, 245))
    dm.line([pts[3], pts[2]], fill=(186, 124, 228, 255), width=7)
    bg.alpha_composite(mat)

    # Blend 50%-opacity watermark behind character!
    wm_big = wm.resize((int(wm.width * 1.05), int(wm.height * 1.05)), Image.Resampling.LANCZOS)
    bg.alpha_composite(wm_big, ((W - wm_big.width) // 2, 75))

    # Character in front
    ch = Image.open(os.path.join(POSES_DIR, "03_dancer.png")).convert("RGBA")
    ch.thumbnail((460, 405), Image.Resampling.LANCZOS)
    bg.alpha_composite(ch, ((W - ch.width) // 2, 602 - ch.height))

    prev_path = os.path.join(BRAND_DIR, "preview_logo_behind_character.png")
    bg.convert("RGB").save(prev_path)
    print("Saved:", full_path, wm_path, prev_path)


if __name__ == "__main__":
    build_logo()
