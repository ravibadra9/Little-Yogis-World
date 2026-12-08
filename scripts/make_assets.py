import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ASSETS_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\assets"
POSES_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\poses"
os.makedirs(ASSETS_DIR, exist_ok=True)

W, H = 1280, 720
S = 2  # 2x supersampling for crisp anti-aliased vector art

FONT_SHOW = r"C:\Windows\Fonts\SHOWG.TTF"
FONT_RAVIE = r"C:\Windows\Fonts\RAVIE.TTF"
FONT_COMIC = r"C:\Windows\Fonts\comicbd.ttf"
FONT_GEORG = r"C:\Windows\Fonts\georgiab.ttf"
FONT_ARIAL = r"C:\Windows\Fonts\arialbd.ttf"


def make_gradient(w, h, stops):
    """Vertical multi-stop smooth gradient RGB image."""
    y = np.linspace(0, 1, h)[:, None]
    out = np.zeros((h, w, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        mask = (y >= p0) & (y <= p1)
        t = np.clip((y - p0) / max(p1 - p0, 1e-6), 0, 1)
        for ch in range(3):
            vals = c0[ch] * (1 - t) + c1[ch] * t
            out[:, :, ch] = np.where(mask, vals, out[:, :, ch])
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


def draw_star(draw, cx, cy, r_outer, r_inner, points=5, fill=(255, 255, 255, 220), outline=None, width=2, rot=0.0):
    pts = []
    for i in range(points * 2):
        ang = rot + i * math.pi / points - math.pi / 2
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=fill, outline=outline, width=width)


def draw_sparkle4(draw, cx, cy, r, fill=(255, 255, 255, 230)):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.22
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def draw_fluffy_cloud(draw, cx, cy, scale, fill=(255, 255, 255, 235), outline=None, outline_w=4):
    blobs = [
        (-0.55, 0.12, 0.36),
        (-0.22, -0.18, 0.44),
        (0.22, -0.14, 0.42),
        (0.56, 0.14, 0.34),
        (0.0, 0.22, 0.45),
    ]
    if outline:
        for dx, dy, r in blobs:
            x, y, rad = cx + dx * scale, cy + dy * scale, r * scale + outline_w
            draw.ellipse([x - rad, y - rad, x + rad, y + rad], fill=outline)
    for dx, dy, r in blobs:
        x, y, rad = cx + dx * scale, cy + dy * scale, r * scale
        draw.ellipse([x - rad, y - rad, x + rad, y + rad], fill=fill)


def draw_heart_shape(draw, cx, cy, size, fill, outline=None, width=4):
    pts = []
    for deg in range(0, 360, 4):
        t = math.radians(deg)
        x = 16 * (math.sin(t) ** 3)
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * size / 16.0, cy + y * size / 16.0))
    draw.polygon(pts, fill=fill, outline=outline)
    if outline and width > 1:
        draw.line(pts + [pts[0]], fill=outline, width=width, joint="curve")


def draw_perspective_mat(canvas, cx, y_top, top_w, bot_w, height, fill_top, fill_bot, border_col):
    """Draw a clean 3D perspective yoga mat with soft drop shadow."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # Soft shadow beneath mat
    pad = 12 * S
    sh_pts = [
        (cx - top_w / 2 - pad, y_top + 10 * S),
        (cx + top_w / 2 + pad, y_top + 10 * S),
        (cx + bot_w / 2 + pad, y_top + height + 16 * S),
        (cx - bot_w / 2 - pad, y_top + height + 16 * S),
    ]
    d.polygon(sh_pts, fill=(100, 60, 120, 55))
    layer = layer.filter(ImageFilter.GaussianBlur(10 * S))
    canvas.alpha_composite(layer)

    mat = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    dm = ImageDraw.Draw(mat)
    pts = [
        (cx - top_w / 2, y_top),
        (cx + top_w / 2, y_top),
        (cx + bot_w / 2, y_top + height),
        (cx - bot_w / 2, y_top + height),
    ]
    dm.polygon(pts, fill=fill_top)
    # Highlight edge along front
    dm.line([pts[3], pts[2]], fill=fill_bot, width=8 * S)
    dm.line(pts + [pts[0]], fill=border_col, width=4 * S, joint="curve")
    # Subtle mandala circle on mat center
    dm.ellipse([cx - 120 * S, y_top + height * 0.25, cx + 120 * S, y_top + height * 0.78],
               outline=(255, 255, 255, 55), width=3 * S)
    canvas.alpha_composite(mat)


def build_scene1_bg():
    """Dreamy mint-lavender sky + drifting clouds + stars + purple yoga mat."""
    bg = make_gradient(W * S, H * S, [
        (0.0, (98, 222, 208)),
        (0.32, (186, 206, 248)),
        (0.66, (238, 196, 240)),
        (1.0, (255, 242, 218)),
    ]).convert("RGBA")

    ov = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Soft distant clouds
    cloud_specs = [
        (240 * S, 190 * S, 140 * S, (255, 255, 255, 130)),
        (430 * S, 110 * S, 95 * S, (255, 255, 255, 110)),
        (930 * S, 210 * S, 165 * S, (255, 255, 255, 140)),
        (720 * S, 140 * S, 110 * S, (255, 255, 255, 95)),
        (130 * S, 560 * S, 210 * S, (255, 255, 255, 205)),
        (450 * S, 620 * S, 230 * S, (255, 255, 255, 215)),
        (820 * S, 600 * S, 240 * S, (255, 255, 255, 215)),
        (1140 * S, 570 * S, 210 * S, (255, 255, 255, 205)),
    ]
    for cx, cy, sc, col in cloud_specs:
        draw_fluffy_cloud(d, cx, cy, sc, fill=col)

    # Soft glowing stars & sparkles
    rng = random.Random(42)
    for _ in range(38):
        sx = rng.randint(40 * S, (W - 40) * S)
        sy = rng.randint(25 * S, 460 * S)
        sr = rng.randint(8 * S, 24 * S)
        if rng.random() < 0.55:
            draw_sparkle4(d, sx, sy, sr, fill=(255, 255, 240, rng.randint(120, 220)))
        else:
            draw_star(d, sx, sy, sr, sr * 0.45, fill=(255, 255, 255, rng.randint(80, 150)), rot=rng.random() * 3)

    bg.alpha_composite(ov)
    # Yoga mat
    draw_perspective_mat(
        bg,
        cx=(W // 2) * S,
        y_top=525 * S,
        top_w=730 * S,
        bot_w=880 * S,
        height=135 * S,
        fill_top=(219, 166, 246, 245),
        fill_bot=(196, 134, 235, 255),
        border_col=(182, 118, 220, 255),
    )
    out = bg.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out.save(os.path.join(ASSETS_DIR, "scene1_bg.png"))


def build_scene2_bg():
    """Dreamy pink-peach garden + mandala + fairy lights + corner flowers + magenta yoga mat."""
    bg = make_gradient(W * S, H * S, [
        (0.0, (255, 202, 226)),
        (0.55, (255, 226, 238)),
        (1.0, (255, 244, 235)),
    ]).convert("RGBA")

    ov = Image.new("RGBA", bg.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # Subtle decorative mandala in center
    mcx, mcy = (W // 2) * S, 335 * S
    mcol = (210, 120, 175, 72)
    for r in [90 * S, 145 * S, 205 * S, 255 * S]:
        d.ellipse([mcx - r, mcy - r, mcx + r, mcy + r], outline=mcol, width=3 * S)
    for k in range(16):
        ang = k * (2 * math.pi / 16)
        px = mcx + 195 * S * math.cos(ang)
        py = mcy + 195 * S * math.sin(ang)
        d.ellipse([px - 42 * S, py - 42 * S, px + 42 * S, py + 42 * S], outline=mcol, width=2 * S)
        px2 = mcx + 115 * S * math.cos(ang + math.pi / 16)
        py2 = mcy + 115 * S * math.sin(ang + math.pi / 16)
        d.ellipse([px2 - 26 * S, py2 - 26 * S, px2 + 26 * S, py2 + 26 * S], outline=mcol, width=2 * S)

    # Fairy string lights garlands across top
    for curve_y, x0, x1 in [(75 * S, 0, 680 * S), (95 * S, 600 * S, W * S), (125 * S, 160 * S, 1120 * S)]:
        pts = []
        for i in range(41):
            t = i / 40.0
            x = x0 + (x1 - x0) * t
            y = curve_y * math.sin(t * math.pi) + 8 * S
            pts.append((x, y))
        d.line(pts, fill=(255, 160, 205, 180), width=3 * S)
        for i in range(2, 40, 4):
            bx, by = pts[i]
            d.ellipse([bx - 16 * S, by - 16 * S, bx + 16 * S, by + 16 * S], fill=(255, 250, 220, 95))
            d.ellipse([bx - 7 * S, by - 7 * S, bx + 7 * S, by + 7 * S], fill=(255, 255, 245, 245))

    # Decorative corner flowers along bottom-left & bottom-right
    flower_cols = [(255, 95, 145), (255, 185, 65), (165, 130, 255), (255, 130, 190), (110, 210, 245)]
    rng = random.Random(108)
    for side in [0, 1]:
        for idx in range(11):
            fx = rng.randint(25 * S, 240 * S) if side == 0 else rng.randint((W - 240) * S, (W - 25) * S)
            fy = rng.randint(575 * S, 695 * S)
            # Green stem & leaves
            d.line([(fx, fy), (fx, 720 * S)], fill=(95, 185, 95, 230), width=5 * S)
            d.ellipse([fx - 18 * S, fy + 25 * S, fx, fy + 40 * S], fill=(110, 200, 105, 220))
            col = flower_cols[idx % len(flower_cols)]
            pr = rng.randint(14 * S, 22 * S)
            for p in range(6):
                a = p * math.pi / 3
                px = fx + pr * 0.9 * math.cos(a)
                py = fy + pr * 0.9 * math.sin(a)
                d.ellipse([px - pr * 0.55, py - pr * 0.55, px + pr * 0.55, py + pr * 0.55], fill=col + (240,))
            d.ellipse([fx - pr * 0.4, fy - pr * 0.4, fx + pr * 0.4, fy + pr * 0.4], fill=(255, 230, 90, 255))

    bg.alpha_composite(ov)
    draw_perspective_mat(
        bg,
        cx=(W // 2) * S,
        y_top=525 * S,
        top_w=730 * S,
        bot_w=880 * S,
        height=135 * S,
        fill_top=(255, 38, 155, 245),
        fill_bot=(220, 15, 125, 255),
        border_col=(200, 10, 115, 255),
    )
    out = bg.resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    out.save(os.path.join(ASSETS_DIR, "scene2_bg.png"))


def build_sprites():
    """Pre-render crisp supersampled UI & mascot sprites as RGBA PNGs."""
    # 1. Pink Cloud Timer backing (310x220) - generous padding so outline is never clipped
    cw, ch = 310, 220
    im = Image.new("RGBA", (cw * S, ch * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    draw_fluffy_cloud(d, (cw // 2) * S, (ch // 2) * S, 162 * S,
                      fill=(255, 92, 168, 255), outline=(45, 20, 60, 255), outline_w=5 * S)
    im.resize((cw, ch), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_DIR, "timer_cloud.png"))

    # 2. Smiling Yellow Crescent Moon + 2 tiny stars (210x210)
    mw = 210
    im = Image.new("RGBA", (mw * S, mw * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = (mw // 2) * S, (mw // 2) * S
    # Draw moon using difference of two circles on mask
    moon_mask = Image.new("L", im.size, 0)
    dm = ImageDraw.Draw(moon_mask)
    dm.ellipse([cx - 82 * S, cy - 82 * S, cx + 82 * S, cy + 82 * S], fill=255)
    dm.ellipse([cx - 25 * S, cy - 92 * S, cx + 115 * S, cy + 68 * S], fill=0)
    moon_col = Image.new("RGBA", im.size, (255, 228, 88, 255))
    im.paste(moon_col, (0, 0), moon_mask)
    d = ImageDraw.Draw(im)
    # Cute closed sleeping eyes + rosy cheek + smile
    d.arc([cx - 55 * S, cy - 5 * S, cx - 35 * S, cy + 12 * S], 10, 170, fill=(75, 45, 30, 255), width=3 * S)
    d.arc([cx - 20 * S, cy - 5 * S, cx + 0 * S, cy + 12 * S], 10, 170, fill=(75, 45, 30, 255), width=3 * S)
    d.arc([cx - 38 * S, cy + 10 * S, cx - 18 * S, cy + 25 * S], 15, 165, fill=(75, 45, 30, 255), width=3 * S)
    d.ellipse([cx - 62 * S, cy + 8 * S, cx - 46 * S, cy + 19 * S], fill=(255, 145, 150, 190))
    # Two cute purple stars beside moon
    for sx, sy, sr in [(cx + 42 * S, cy - 18 * S, 24 * S), (cx + 58 * S, cy + 24 * S, 16 * S)]:
        draw_star(d, sx, sy, sr, sr * 0.55, fill=(195, 160, 245, 255), outline=(150, 115, 210, 255), width=2 * S)
        d.arc([sx - 6 * S, sy - 2 * S, sx - 1 * S, sy + 3 * S], 10, 170, fill=(70, 45, 90, 255), width=2 * S)
        d.arc([sx + 1 * S, sy - 2 * S, sx + 6 * S, sy + 3 * S], 10, 170, fill=(70, 45, 90, 255), width=2 * S)
    im.resize((mw, mw), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_DIR, "moon_sticker.png"))

    # 3. Cute Left Pink Heart Mascot (130x150)
    hw, hh = 130, 150
    im = Image.new("RGBA", (hw * S, hh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    hcx, hcy = (hw // 2) * S, 55 * S
    # Arms & legs
    d.line([(hcx - 18 * S, hcy + 30 * S), (hcx - 22 * S, hcy + 75 * S), (hcx - 32 * S, hcy + 78 * S)], fill=(50, 20, 35), width=5 * S)
    d.line([(hcx + 18 * S, hcy + 30 * S), (hcx + 22 * S, hcy + 75 * S), (hcx + 32 * S, hcy + 78 * S)], fill=(50, 20, 35), width=5 * S)
    d.line([(hcx - 34 * S, hcy + 5 * S), (hcx - 52 * S, hcy - 15 * S)], fill=(50, 20, 35), width=4 * S)
    d.line([(hcx + 34 * S, hcy + 5 * S), (hcx + 52 * S, hcy - 18 * S)], fill=(50, 20, 35), width=4 * S)
    draw_heart_shape(d, hcx, hcy, 44 * S, fill=(255, 45, 135, 255), outline=(70, 15, 45, 255), width=4 * S)
    # Cute face
    d.arc([hcx - 22 * S, hcy - 10 * S, hcx - 6 * S, hcy + 5 * S], 190, 350, fill=(50, 15, 30), width=4 * S)
    d.arc([hcx + 6 * S, hcy - 10 * S, hcx + 22 * S, hcy + 5 * S], 190, 350, fill=(50, 15, 30), width=4 * S)
    d.arc([hcx - 10 * S, hcy + 5 * S, hcx + 10 * S, hcy + 20 * S], 15, 165, fill=(50, 15, 30), width=4 * S)
    im.resize((hw, hh), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_DIR, "heart_left.png"))

    # 4. Cute Right Red Heart Mascot (160x185)
    rw, rh = 160, 185
    im = Image.new("RGBA", (rw * S, rh * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rcx, rcy = (rw // 2) * S, 68 * S
    d.line([(rcx - 22 * S, rcy + 36 * S), (rcx - 28 * S, rcy + 98 * S), (rcx - 42 * S, rcy + 102 * S)], fill=(45, 10, 15), width=6 * S)
    d.line([(rcx + 22 * S, rcy + 36 * S), (rcx + 28 * S, rcy + 98 * S), (rcx + 42 * S, rcy + 102 * S)], fill=(45, 10, 15), width=6 * S)
    draw_heart_shape(d, rcx, rcy, 58 * S, fill=(235, 28, 58, 255), outline=(65, 10, 20, 255), width=5 * S)
    d.arc([rcx - 30 * S, rcy - 14 * S, rcx - 8 * S, rcy + 6 * S], 190, 350, fill=(55, 10, 20), width=5 * S)
    d.arc([rcx + 8 * S, rcy - 14 * S, rcx + 30 * S, rcy + 6 * S], 190, 350, fill=(55, 10, 20), width=5 * S)
    d.arc([rcx - 16 * S, rcy + 8 * S, rcx + 16 * S, rcy + 26 * S], 15, 165, fill=(55, 10, 20), width=5 * S)
    im.resize((rw, rh), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_DIR, "heart_right.png"))

    # 5. Floating Reaction Bubbles (pink heart bubble + blue thumbs-up bubble)
    bw = 54
    for kind in ["heart", "like", "star"]:
        im = Image.new("RGBA", (bw * S, bw * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        bcx, bcy = (bw // 2) * S, (bw // 2) * S
        if kind == "heart":
            draw_heart_shape(d, bcx, bcy, 20 * S, fill=(255, 65, 145, 240))
        elif kind == "like":
            d.ellipse([4 * S, 4 * S, (bw - 4) * S, (bw - 4) * S], fill=(60, 88, 240, 240))
            # Cute white star/heart inside blue badge or crisp thumbs up icon
            d.rounded_rectangle([bcx - 11 * S, bcy - 2 * S, bcx + 12 * S, bcy + 13 * S], radius=4 * S, fill=(255, 255, 255, 255))
            d.rounded_rectangle([bcx - 3 * S, bcy - 14 * S, bcx + 5 * S, bcy + 2 * S], radius=3 * S, fill=(255, 255, 255, 255))
        else:
            draw_star(d, bcx, bcy, 20 * S, 9 * S, fill=(255, 215, 60, 245))
        im.resize((bw, bw), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_DIR, f"bubble_{kind}.png"))


def build_intro_screens():
    """Build 3 bright, studio-clean intro scenes + outro screen."""
    # --- INTRO 1: YOGA FOR BALANCE Welcome Screen ---
    im = make_gradient(W * S, H * S, [
        (0.0, (238, 248, 255)),
        (0.65, (252, 242, 255)),
        (1.0, (232, 246, 255)),
    ]).convert("RGBA")
    d = ImageDraw.Draw(im)

    # Disclaimer header (matching reference style)
    f_disc = ImageFont.truetype(FONT_ARIAL, 16 * S)
    d.text((W * S // 2, 22 * S), "EDUCATIONAL DISCLAIMER", fill=(210, 45, 95), font=f_disc, anchor="mm")
    d.text((W * S // 2, 44 * S), "THIS CONTENT IS PROVIDED FOR EDUCATIONAL & FUN FITNESS PURPOSES. PRACTICE SAFELY WITH AN ADULT.",
           fill=(200, 50, 95), font=ImageFont.truetype(FONT_ARIAL, 13 * S), anchor="mm")

    # Decorative rolled yoga mat at bottom
    draw_perspective_mat(im, (W // 2) * S, 555 * S, 820 * S, 960 * S, 115 * S,
                         (135, 215, 212, 245), (100, 185, 185, 255), (80, 165, 165, 255))
    d = ImageDraw.Draw(im)

    # Colorful 3D-look playful letters for "YOGA"
    f_big = ImageFont.truetype(FONT_SHOW, 150 * S)
    letters = [("Y", (245, 95, 135)), ("O", (255, 185, 55)), ("G", (75, 195, 210)), ("A", (255, 120, 165))]
    start_x = (W * S) // 2 - 285 * S
    for idx, (ch, col) in enumerate(letters):
        lx = start_x + idx * 185 * S
        ly = 235 * S
        d.text((lx + 8 * S, ly + 8 * S), ch, fill=(195, 175, 210, 160), font=f_big, anchor="mm")
        d.text((lx, ly), ch, fill=col, stroke_width=6 * S, stroke_fill=(255, 255, 255), font=f_big, anchor="mm")

    # Subtitle "FOR BALANCE" pill
    f_sub = ImageFont.truetype(FONT_SHOW, 46 * S)
    d.rounded_rectangle([(W // 2 - 220) * S, 345 * S, (W // 2 + 220) * S, 415 * S],
                        radius=35 * S, fill=(255, 95, 165, 255), outline=(255, 255, 255, 255), width=5 * S)
    d.text((W * S // 2, 380 * S), "FOR BALANCE", fill=(255, 245, 110), font=f_sub, anchor="mm")

    # Three cute smiling cartoon flowers standing on the mat + 2 on right for balance
    fl_specs = [
        (240 * S, 520 * S, (255, 175, 200)),
        (370 * S, 505 * S, (255, 195, 110)),
        (500 * S, 522 * S, (195, 165, 245)),
        (915 * S, 515 * S, (140, 220, 245)),
        (1040 * S, 525 * S, (255, 160, 190)),
    ]
    for fx, fy, fcol in fl_specs:
        d.line([(fx, fy), (fx, fy + 88 * S)], fill=(95, 175, 85), width=8 * S)
        for p in range(10):
            a = p * (2 * math.pi / 10)
            px = fx + 44 * S * math.cos(a)
            py = fy + 44 * S * math.sin(a)
            d.ellipse([px - 18 * S, py - 18 * S, px + 18 * S, py + 18 * S], fill=fcol)
        d.ellipse([fx - 34 * S, fy - 34 * S, fx + 34 * S, fy + 34 * S], fill=(255, 232, 130))
        d.ellipse([fx - 15 * S, fy - 12 * S, fx - 5 * S, fy - 2 * S], fill=(45, 30, 25))
        d.ellipse([fx + 5 * S, fy - 12 * S, fx + 15 * S, fy - 2 * S], fill=(45, 30, 25))
        d.arc([fx - 12 * S, fy + 0 * S, fx + 12 * S, fy + 16 * S], 15, 165, fill=(45, 30, 25), width=4 * S)

    # Sparkles & butterflies
    rng = random.Random(7)
    for bx, by, bc in [(210 * S, 160 * S, (120, 205, 240)), (940 * S, 150 * S, (255, 155, 195)), (1020 * S, 360 * S, (255, 205, 95))]:
        d.ellipse([bx - 22 * S, by - 14 * S, bx, by + 12 * S], fill=bc)
        d.ellipse([bx, by - 14 * S, bx + 22 * S, by + 12 * S], fill=bc)
        d.line([(bx, by - 12 * S), (bx, by + 16 * S)], fill=(70, 50, 70), width=4 * S)

    im.resize((W, H), Image.Resampling.LANCZOS).convert("RGB").save(os.path.join(ASSETS_DIR, "intro_1_welcome.png"))

    # --- INTRO 2: SURPRISE! Rainbow Gift Box ---
    im = make_gradient(W * S, H * S, [
        (0.0, (25, 145, 245)),
        (0.6, (85, 195, 255)),
        (1.0, (195, 238, 255)),
    ]).convert("RGBA")
    d = ImageDraw.Draw(im)

    # Sunburst rays from center
    rcx, rcy = (W // 2) * S, (H // 2) * S
    for k in range(24):
        if k % 2 == 0:
            a1 = k * (2 * math.pi / 24)
            a2 = (k + 0.9) * (2 * math.pi / 24)
            pts = [
                (rcx, rcy),
                (rcx + 1500 * S * math.cos(a1), rcy + 1500 * S * math.sin(a1)),
                (rcx + 1500 * S * math.cos(a2), rcy + 1500 * S * math.sin(a2)),
            ]
            d.polygon(pts, fill=(255, 255, 255, 38))

    # Pastel rainbow arch
    rb_cols = [(255, 105, 125), (255, 185, 90), (255, 240, 110), (145, 225, 155), (135, 195, 255), (195, 150, 245)]
    for idx, col in enumerate(rb_cols):
        rad = (490 - idx * 24) * S
        d.arc([rcx - rad, rcy - rad + 200 * S, rcx + rad, rcy + rad + 200 * S], 180, 360, fill=col, width=26 * S)

    # Fluffy bottom clouds + cute smiling side clouds
    for cx, cy, sc in [(160 * S, 640 * S, 220 * S), (500 * S, 670 * S, 240 * S), (880 * S, 660 * S, 240 * S), (1160 * S, 640 * S, 210 * S)]:
        draw_fluffy_cloud(d, cx, cy, sc, fill=(255, 255, 255, 245))
    for kcx, kcy in [(210 * S, 540 * S), (1050 * S, 540 * S)]:
        draw_fluffy_cloud(d, kcx, kcy, 155 * S, fill=(242, 248, 255, 245), outline=(145, 165, 185, 220), outline_w=4 * S)
        d.ellipse([kcx - 32 * S, kcy + 5 * S, kcx - 18 * S, kcy + 19 * S], fill=(95, 110, 125))
        d.ellipse([kcx + 18 * S, kcy + 5 * S, kcx + 32 * S, kcy + 19 * S], fill=(95, 110, 125))
        d.arc([kcx - 14 * S, kcy + 12 * S, kcx + 14 * S, kcy + 28 * S], 15, 165, fill=(95, 110, 125), width=4 * S)

    # Big cute pink kawaii gift box in center (save separate sprite so it can bounce!)
    gb_w, gb_h = 460, 500
    gb = Image.new("RGBA", (gb_w * S, gb_h * S), (0, 0, 0, 0))
    dg = ImageDraw.Draw(gb)
    gx, gy = (gb_w // 2) * S, 310 * S
    # Bow loops
    dg.ellipse([gx - 130 * S, gy - 260 * S, gx - 5 * S, gy - 140 * S], outline=(35, 15, 35), fill=(255, 225, 240), width=8 * S)
    dg.ellipse([gx + 5 * S, gy - 260 * S, gx + 130 * S, gy - 140 * S], outline=(35, 15, 35), fill=(255, 225, 240), width=8 * S)
    # Box body + lid
    dg.rounded_rectangle([gx - 155 * S, gy - 120 * S, gx + 155 * S, gy + 145 * S], radius=24 * S, fill=(255, 110, 160), outline=(35, 15, 35), width=8 * S)
    dg.rounded_rectangle([gx - 180 * S, gy - 165 * S, gx + 180 * S, gy - 95 * S], radius=18 * S, fill=(255, 128, 175), outline=(35, 15, 35), width=8 * S)
    # Vertical ribbon
    dg.rectangle([gx - 32 * S, gy - 165 * S, gx + 32 * S, gy + 145 * S], fill=(255, 225, 240), outline=(35, 15, 35), width=6 * S)
    # Happy kawaii face
    dg.arc([gx - 105 * S, gy - 40 * S, gx - 55 * S, gy + 5 * S], 190, 350, fill=(35, 15, 35), width=7 * S)
    dg.arc([gx + 55 * S, gy - 40 * S, gx + 105 * S, gy + 5 * S], 190, 350, fill=(35, 15, 35), width=7 * S)
    dg.arc([gx - 22 * S, gy - 5 * S, gx + 22 * S, gy + 28 * S], 15, 165, fill=(35, 15, 35), width=7 * S)
    dg.ellipse([gx - 110 * S, gy + 18 * S, gx - 58 * S, gy + 45 * S], fill=(130, 85, 245))
    dg.ellipse([gx + 58 * S, gy + 18 * S, gx + 110 * S, gy + 45 * S], fill=(130, 85, 245))
    gb.resize((gb_w, gb_h), Image.Resampling.LANCZOS).save(os.path.join(ASSETS_DIR, "gift_box.png"))

    # "SURPRISE!" splash in top-left
    draw_star(d, 235 * S, 130 * S, 175 * S, 105 * S, points=11, fill=(255, 65, 135, 245), rot=0.2)
    f_sur = ImageFont.truetype(FONT_SHOW, 62 * S)
    d.text((235 * S, 130 * S), "SURPRISE!", fill=(255, 245, 110), stroke_width=5 * S, stroke_fill=(85, 20, 95), font=f_sur, anchor="mm")

    # Twinkling stars
    for sx, sy, sr in [(1080 * S, 110 * S, 26 * S), (960 * S, 190 * S, 18 * S), (1180 * S, 240 * S, 22 * S), (480 * S, 90 * S, 20 * S)]:
        draw_sparkle4(d, sx, sy, sr, fill=(255, 255, 255, 235))

    im.resize((W, H), Image.Resampling.LANCZOS).convert("RGB").save(os.path.join(ASSETS_DIR, "intro_2_surprise_bg.png"))

    # --- INTRO 3: LET'S START! Sparkle Pink Background ---
    im = make_gradient(W * S, H * S, [
        (0.0, (255, 138, 212)),
        (0.5, (255, 182, 228)),
        (1.0, (230, 155, 238)),
    ]).convert("RGBA")
    bokeh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    db = ImageDraw.Draw(bokeh)
    rng = random.Random(2026)
    for _ in range(42):
        bx = rng.randint(0, W * S)
        by = rng.randint(0, H * S)
        br = rng.randint(18 * S, 62 * S)
        db.ellipse([bx - br, by - br, bx + br, by + br], fill=(255, 255, 255, rng.randint(28, 72)))
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(4 * S))
    im.alpha_composite(bokeh)

    hearts_ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    dh = ImageDraw.Draw(hearts_ov)
    for _ in range(20):
        hx = rng.randint(50 * S, (W - 50) * S)
        hy = rng.randint(40 * S, (H - 40) * S)
        draw_heart_shape(dh, hx, hy, rng.randint(14 * S, 28 * S), fill=(255, 255, 255, 95))
    im.alpha_composite(hearts_ov)

    d = ImageDraw.Draw(im)
    f_ls = ImageFont.truetype(FONT_SHOW, 102 * S)
    d.text((390 * S, 270 * S), "LET'S START!", fill=(255, 45, 130), stroke_width=8 * S, stroke_fill=(65, 45, 180), font=f_ls, anchor="mm")
    im.resize((W, H), Image.Resampling.LANCZOS).convert("RGB").save(os.path.join(ASSETS_DIR, "intro_3_letsstart_bg.png"))

    # --- OUTRO: GREAT JOB! ---
    im = make_gradient(W * S, H * S, [
        (0.0, (120, 215, 245)),
        (0.5, (235, 190, 245)),
        (1.0, (255, 235, 210)),
    ]).convert("RGBA")
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    do = ImageDraw.Draw(ov)
    rcx, rcy = (W // 2) * S, 470 * S
    rb_cols = [(255, 105, 125, 140), (255, 185, 90, 140), (255, 240, 110, 140), (145, 225, 155, 140), (135, 195, 255, 140)]
    for idx, col in enumerate(rb_cols):
        rad = (520 - idx * 26) * S
        do.arc([rcx - rad, rcy - rad, rcx + rad, rcy + rad], 180, 360, fill=col, width=24 * S)
    im.alpha_composite(ov)
    draw_perspective_mat(im, (W // 2) * S, 545 * S, 730 * S, 880 * S, 125 * S,
                         (219, 166, 246, 245), (196, 134, 235, 255), (182, 118, 220, 255))
    im.resize((W, H), Image.Resampling.LANCZOS).convert("RGB").save(os.path.join(ASSETS_DIR, "outro_bg.png"))


def build_previews():
    """Render composite preview frames so we verify placement & aesthetics before full render."""
    # Preview scene 1 with Namaste + Timer + Mascots
    sc1 = Image.open(os.path.join(ASSETS_DIR, "scene1_bg.png")).convert("RGBA")
    cloud = Image.open(os.path.join(ASSETS_DIR, "timer_cloud.png")).convert("RGBA")
    moon = Image.open(os.path.join(ASSETS_DIR, "moon_sticker.png")).convert("RGBA")
    hl = Image.open(os.path.join(ASSETS_DIR, "heart_left.png")).convert("RGBA")
    hr = Image.open(os.path.join(ASSETS_DIR, "heart_right.png")).convert("RGBA")
    pose = Image.open(os.path.join(POSES_DIR, "01_namaste.png")).convert("RGBA")
    pose.thumbnail((480, 460), Image.Resampling.LANCZOS)

    sc1.alpha_composite(cloud, (32, 24))
    f_num = ImageFont.truetype(FONT_GEORG, 108)
    d = ImageDraw.Draw(sc1)
    d.text((32 + cloud.width // 2, 24 + cloud.height // 2 - 8), "25", fill=(255, 232, 95),
           stroke_width=4, stroke_fill=(85, 35, 65), font=f_num, anchor="mm")

    sc1.alpha_composite(moon, (1035, 25))
    sc1.alpha_composite(hl, (45, 550))
    sc1.alpha_composite(hr, (1085, 515))

    # Pose centered on mat (mat bottom around y=625)
    px = (W - pose.width) // 2
    py = 615 - pose.height
    sc1.alpha_composite(pose, (px, py))

    # Pose label pill
    f_pill = ImageFont.truetype(FONT_COMIC, 26)
    d = ImageDraw.Draw(sc1)
    d.rounded_rectangle([460, 26, 820, 74], radius=24, fill=(255, 255, 255, 215), outline=(255, 110, 180, 255), width=3)
    d.text((640, 50), "Namaste Balance", fill=(165, 35, 115), font=f_pill, anchor="mm")

    sc1.convert("RGB").save(os.path.join(ASSETS_DIR, "preview_scene1.png"))

    # Preview scene 2 with Dancer Pose
    sc2 = Image.open(os.path.join(ASSETS_DIR, "scene2_bg.png")).convert("RGBA")
    pose2 = Image.open(os.path.join(POSES_DIR, "03_dancer.png")).convert("RGBA")
    pose2.thumbnail((480, 460), Image.Resampling.LANCZOS)
    sc2.alpha_composite(cloud, (32, 24))
    d2 = ImageDraw.Draw(sc2)
    d2.text((32 + cloud.width // 2, 24 + cloud.height // 2 - 8), "18", fill=(255, 232, 95),
            stroke_width=4, stroke_fill=(85, 35, 65), font=f_num, anchor="mm")
    sc2.alpha_composite(pose2, ((W - pose2.width) // 2, 615 - pose2.height))
    d2.rounded_rectangle([420, 26, 860, 74], radius=24, fill=(255, 255, 255, 220), outline=(255, 60, 155, 255), width=3)
    d2.text((640, 50), "Round 2 • Dancer Pose", fill=(185, 20, 105), font=f_pill, anchor="mm")
    sc2.convert("RGB").save(os.path.join(ASSETS_DIR, "preview_scene2.png"))

    # Preview intro 2
    i2 = Image.open(os.path.join(ASSETS_DIR, "intro_2_surprise_bg.png")).convert("RGBA")
    gb = Image.open(os.path.join(ASSETS_DIR, "gift_box.png")).convert("RGBA")
    i2.alpha_composite(gb, ((W - gb.width) // 2, 130))
    i2.convert("RGB").save(os.path.join(ASSETS_DIR, "preview_intro2.png"))


if __name__ == "__main__":
    build_scene1_bg()
    build_scene2_bg()
    build_sprites()
    build_intro_screens()
    build_previews()
    print("All assets and previews created in", ASSETS_DIR)
