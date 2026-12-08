import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUT_DIR = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_GUI_V3_20"
ART_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279"
POSES_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\poses"
POSES_20 = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_20_More_Poses"
os.makedirs(OUT_DIR, exist_ok=True)

W, H, S = 1280, 720, 2
F_SHOW = r"C:\Windows\Fonts\SHOWG.TTF"
F_COMIC = r"C:\Windows\Fonts\comicbd.ttf"
F_GEORG = r"C:\Windows\Fonts\georgiab.ttf"
F_SEGOE = r"C:\Windows\Fonts\segoeuib.ttf"
F_IMP = r"C:\Windows\Fonts\impact.ttf"

P_MAIN = os.path.join(POSES_DIR, "03_dancer.png")
P_PREV = os.path.join(POSES_20, "01_cobra_pose.png")
P_NEXT = os.path.join(POSES_20, "15_warrior_two.png")
P_STAR = os.path.join(POSES_20, "17_star_pose.png")
P_BUTT = os.path.join(POSES_DIR, "02_butterfly.png")
P_TREE = os.path.join(POSES_20, "19_chair_pose.png")


def ft(path, sz):
    return ImageFont.truetype(path, sz * S)


def add_bokeh(c, seed=1, col=(255, 255, 255, 65), n=28):
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    rng = random.Random(seed)
    for _ in range(n):
        x, y, r = rng.randint(40 * S, (W - 40) * S), rng.randint(30 * S, 470 * S), rng.randint(8 * S, 24 * S)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    c.alpha_composite(ov.filter(ImageFilter.GaussianBlur(3 * S)))


def make_grad(stops):
    y = np.linspace(0, 1, H * S)[:, None]
    out = np.zeros((H * S, W * S, 3), dtype=np.float32)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]; p1, c1 = stops[i + 1]
        m = (y >= p0) & (y <= p1)
        t = np.clip((y - p0) / max(p1 - p0, 1e-6), 0, 1)
        for ch in range(3):
            out[:, :, ch] = np.where(m, c0[ch] * (1 - t) + c1[ch] * t, out[:, :, ch])
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def draw_mat(c, top_c, bot_c, brd_c, cx=640, y_top=510, tw=650, bw=790, h=124):
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    pad = 10 * S
    ImageDraw.Draw(sh).polygon([
        ((cx - tw / 2) * S - pad, (y_top + 10) * S), ((cx + tw / 2) * S + pad, (y_top + 10) * S),
        ((cx + bw / 2) * S + pad, (y_top + h + 15) * S), ((cx - bw / 2) * S - pad, (y_top + h + 15) * S),
    ], fill=(30, 15, 50, 65))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9 * S)))
    m = Image.new("RGBA", c.size, (0, 0, 0, 0))
    dm = ImageDraw.Draw(m)
    pts = [((cx - tw / 2) * S, y_top * S), ((cx + tw / 2) * S, y_top * S),
           ((cx + bw / 2) * S, (y_top + h) * S), ((cx - bw / 2) * S, (y_top + h) * S)]
    dm.polygon(pts, fill=top_c)
    dm.line([pts[3], pts[2]], fill=bot_c, width=7 * S)
    dm.line(pts + [pts[0]], fill=brd_c, width=4 * S)
    c.alpha_composite(m)


def place_char(c, pose_path, cx=640, by=596, mh=395):
    im = Image.open(pose_path).convert("RGBA")
    r = im.height / max(1, im.width)
    th = mh if r >= 1.25 else (325 if r >= 0.85 else 255)
    im.thumbnail((470, th), Image.Resampling.LANCZOS)
    im2 = im.resize((im.width * S, im.height * S), Image.Resampling.LANCZOS)
    sh = Image.new("RGBA", (int(im2.width * 0.7), 28 * S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([4, 4, sh.width - 4, sh.height - 4], fill=(40, 18, 60, 70))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7 * S)), (cx * S - sh.width // 2, (by + 3) * S - sh.height // 2))
    c.alpha_composite(im2, (cx * S - im2.width // 2, by * S - im2.height))


def paste_thumb(canvas, pose_path, cx_px, cy_px, max_w, max_h):
    im = Image.open(pose_path).convert("RGBA")
    im.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    im2 = im.resize((im.width * S, im.height * S), Image.Resampling.LANCZOS)
    canvas.alpha_composite(im2, (int(cx_px * S - im2.width // 2), int(cy_px * S - im2.height // 2)))


def draw_star(d, cx, cy, ro, ri, fill, n=5, rot=0.0):
    pts = [(cx + (ro if i % 2 == 0 else ri) * math.cos(rot + i * math.pi / n - math.pi / 2),
            cy + (ro if i % 2 == 0 else ri) * math.sin(rot + i * math.pi / n - math.pi / 2)) for i in range(n * 2)]
    d.polygon(pts, fill=fill)


def draw_heart(d, cx, cy, sz, fill, outline=None):
    pts = [(cx + 16 * (math.sin(math.radians(g)) ** 3) * sz / 16.0,
            cy - (13 * math.cos(math.radians(g)) - 5 * math.cos(2 * math.radians(g)) - 2 * math.cos(3 * math.radians(g)) - math.cos(4 * math.radians(g))) * sz / 16.0)
           for g in range(0, 360, 8)]
    d.polygon(pts, fill=fill, outline=outline)


def draw_poly_hex(d, cx, cy, r, fill, outline, w=4):
    pts = [(cx + r * math.cos(math.radians(60 * i - 30)), cy + r * math.sin(math.radians(60 * i - 30))) for i in range(6)]
    d.polygon(pts, fill=fill, outline=outline, width=w * S)


def draw_cloud(d, cx, cy, sc, fill, outline=None, ow=4):
    blobs = [(-0.55, 0.12, 0.36), (-0.22, -0.18, 0.44), (0.22, -0.14, 0.42), (0.56, 0.14, 0.34), (0.0, 0.22, 0.45)]
    if outline:
        for dx, dy, r in blobs:
            d.ellipse([cx + dx * sc - r * sc - ow * S, cy + dy * sc - r * sc - ow * S,
                       cx + dx * sc + r * sc + ow * S, cy + dy * sc + r * sc + ow * S], fill=outline)
    for dx, dy, r in blobs:
        d.ellipse([cx + dx * sc - r * sc, cy + dy * sc - r * sc,
                   cx + dx * sc + r * sc, cy + dy * sc + r * sc], fill=fill)


# ------------------------------------------------------------------------------
# 20 GENUINELY DISTINCT ARCHITECTURES
# ------------------------------------------------------------------------------

def v3_01_vertical_conveyor():
    """01: Left Vertical Conveyor Rail (Prev -> Timer -> Next) + Top-Right Star Health + Wide Stage."""
    c = make_grad([(0.0, (130, 225, 225)), (0.55, (215, 232, 255)), (1.0, (255, 235, 248))])
    draw_mat(c, (215, 160, 245, 245), (185, 125, 228, 255), (255, 255, 255, 255), cx=765, tw=610, bw=740)
    place_char(c, P_MAIN, cx=765)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    # Left conveyor rail
    d.rounded_rectangle([20 * S, 20 * S, 245 * S, 700 * S], radius=28 * S, fill=(255, 255, 255, 225), outline=(170, 120, 235), width=4 * S)
    # Prev pod top of rail
    d.rounded_rectangle([38 * S, 38 * S, 227 * S, 205 * S], radius=18 * S, fill=(238, 252, 242), outline=(85, 195, 125), width=3 * S)
    d.text((132 * S, 55 * S), "DONE: Cobra", fill=(45, 140, 80), font=ft(F_SEGOE, 14), anchor="mm")
    paste_thumb(ov, P_PREV, 132, 132, 125, 95)
    # Arrow down + Active Cloud Stopwatch middle of rail
    draw_cloud(d, 132 * S, 315 * S, 108 * S, fill=(255, 85, 165), outline=(55, 20, 75), ow=3)
    d.text((132 * S, 312 * S), "18", fill=(255, 238, 95), font=ft(F_SHOW, 52), anchor="mm")
    d.rounded_rectangle([54 * S, 392 * S, 210 * S, 424 * S], radius=14 * S, fill=(95, 210, 195))
    d.text((132 * S, 408 * S), "Breathe In...", fill=(255, 255, 255), font=ft(F_SEGOE, 14), anchor="mm")
    # Next pod bottom of rail
    d.rounded_rectangle([38 * S, 448 * S, 227 * S, 682 * S], radius=18 * S, fill=(255, 240, 248), outline=(255, 75, 155), width=4 * S)
    d.text((132 * S, 468 * S), "UP NEXT", fill=(235, 45, 135), font=ft(F_SEGOE, 15), anchor="mm")
    paste_thumb(ov, P_NEXT, 132, 565, 135, 115)
    d.text((132 * S, 656 * S), "Warrior II", fill=(155, 30, 105), font=ft(F_COMIC, 18), anchor="mm")

    # Top-center Pose & Benefit header (shifted right over stage)
    d.rounded_rectangle([290 * S, 22 * S, 820 * S, 96 * S], radius=22 * S, fill=(255, 255, 255, 230), outline=(255, 95, 170), width=3 * S)
    d.text((555 * S, 45 * S), "Dancer Pose  •  Balance & Focus", fill=(165, 25, 110), font=ft(F_COMIC, 22), anchor="mm")
    d.text((555 * S, 76 * S), "Tip: Fix your eyes on one steady spot!", fill=(85, 70, 145), font=ft(F_SEGOE, 15), anchor="mm")

    # Top-right Segmented Star Health Meter
    d.rounded_rectangle([850 * S, 22 * S, 1254 * S, 96 * S], radius=22 * S, fill=(255, 255, 255, 230), outline=(145, 95, 225), width=3 * S)
    d.text((1052 * S, 42 * S), "HEALTH & ENERGY (4/20)", fill=(125, 55, 205), font=ft(F_SEGOE, 13), anchor="mm")
    for k in range(5):
        col = (255, 205, 55) if k < 3 else (225, 220, 238)
        draw_star(d, (925 + k * 63) * S, 70 * S, 17 * S, 8 * S, fill=col)
    c.alpha_composite(ov)
    return c


def v3_02_bottom_carousel_dock():
    """02: Full-Width Bottom Carousel Strip Dock (Clean Sky Stage Above!)."""
    c = make_grad([(0.0, (255, 205, 230)), (0.55, (255, 232, 244)), (1.0, (255, 248, 238))])
    add_bokeh(c, seed=2, col=(255, 255, 255, 85))
    draw_mat(c, (255, 55, 155, 245), (218, 25, 125, 255), (255, 255, 255, 255), y_top=465, h=110)
    place_char(c, P_STAR, by=548, mh=375)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Floating bottom dock
    d.rounded_rectangle([24 * S, 578 * S, 1256 * S, 704 * S], radius=30 * S, fill=(255, 255, 255, 238), outline=(255, 95, 170), width=4 * S)
    # Prev Circle in dock
    d.ellipse([44 * S, 592 * S, 144 * S, 692 * S], fill=(235, 252, 240), outline=(80, 195, 120), width=4 * S)
    paste_thumb(ov, P_PREV, 94, 642, 74, 62)
    d.text((160 * S, 618 * S), "PREVIOUS", fill=(70, 175, 105), font=ft(F_SEGOE, 12), anchor="lm")
    d.text((160 * S, 645 * S), "Cobra Pose", fill=(45, 95, 65), font=ft(F_COMIC, 18), anchor="lm")

    # Center Active Pose + Heart Health Meter + Stopwatch Ring
    d.text((480 * S, 608 * S), "Star Pose (4/20) • Confidence", fill=(175, 25, 110), font=ft(F_COMIC, 22), anchor="mm")
    d.text((480 * S, 636 * S), "Tip: Stretch wide from fingertips to toes!", fill=(115, 70, 145), font=ft(F_SEGOE, 14), anchor="mm")
    for k in range(6):
        draw_heart(d, (380 + k * 38) * S, 672 * S, 12 * S, fill=(255, 70, 145) if k < 4 else (235, 225, 235))

    # Stopwatch Ring inside dock
    sx, sy = 760 * S, 641 * S
    d.ellipse([sx - 48 * S, sy - 48 * S, sx + 48 * S, sy + 48 * S], fill=(255, 240, 248), outline=(255, 80, 160), width=4 * S)
    d.arc([sx - 40 * S, sy - 40 * S, sx + 40 * S, sy + 40 * S], -90, 170, fill=(255, 65, 145), width=8 * S)
    d.text((sx, sy), "18", fill=(165, 25, 110), font=ft(F_SEGOE, 36), anchor="mm")

    # Right: Breath & UP NEXT Circle
    d.rounded_rectangle([835 * S, 616 * S, 985 * S, 666 * S], radius=22 * S, fill=(115, 215, 200))
    d.text((910 * S, 641 * S), "Breathe In...", fill=(255, 255, 255), font=ft(F_SEGOE, 15), anchor="mm")
    d.text((1115 * S, 618 * S), "UP NEXT", fill=(235, 50, 140), font=ft(F_SEGOE, 12), anchor="rm")
    d.text((1115 * S, 645 * S), "Warrior II", fill=(125, 30, 105), font=ft(F_COMIC, 18), anchor="rm")
    d.ellipse([1132 * S, 592 * S, 1232 * S, 692 * S], fill=(255, 242, 250), outline=(255, 75, 160), width=4 * S)
    paste_thumb(ov, P_NEXT, 1182, 642, 74, 62)
    c.alpha_composite(ov)
    return c


def v3_03_arcade_command_hex():
    """03: Arcade Top Command Bar + Right Vertical Rainbow Fuel + Hexagon Prev/Next Pods."""
    c = make_grad([(0.0, (115, 170, 255)), (0.55, (190, 222, 255)), (1.0, (240, 242, 255))])
    draw_mat(c, (255, 202, 68, 250), (225, 165, 35, 255), (55, 35, 105, 255))
    place_char(c, P_NEXT)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top Dark Arcade Command Header
    d.rounded_rectangle([24 * S, 16 * S, 1256 * S, 96 * S], radius=20 * S, fill=(45, 30, 95, 238), outline=(255, 225, 85), width=4 * S)
    for k in range(5):
        draw_heart(d, (62 + k * 34) * S, 56 * S, 13 * S, fill=(255, 70, 135) if k < 3 else (95, 75, 145))
    d.text((480 * S, 42 * S), "WARRIOR II  •  STRONG LEGS", fill=(255, 238, 105), font=ft(F_SHOW, 24), anchor="mm")
    d.text((480 * S, 74 * S), "Breathe Steady  |  Bend front knee gently!", fill=(185, 235, 255), font=ft(F_SEGOE, 14), anchor="mm")
    # Digital flip timer in arcade header
    d.rounded_rectangle([940 * S, 26 * S, 1105 * S, 86 * S], radius=14 * S, fill=(255, 65, 145), outline=(255, 235, 95), width=3 * S)
    d.text((1022 * S, 56 * S), "00:18", fill=(255, 255, 255), font=ft(F_IMP, 34), anchor="mm")
    d.text((1180 * S, 56 * S), "LVL 4/20", fill=(125, 245, 255), font=ft(F_SHOW, 22), anchor="mm")

    # Hexagon PREV (bottom-left) and NEXT (mid-right)
    draw_poly_hex(d, 115 * S, 540 * S, 84 * S, (255, 255, 255, 235), (75, 200, 125), 5)
    paste_thumb(ov, P_PREV, 115, 535, 108, 86)
    d.text((115 * S, 594 * S), "DONE", fill=(45, 150, 80), font=ft(F_SHOW, 15), anchor="mm")

    draw_poly_hex(d, 1075 * S, 540 * S, 84 * S, (255, 255, 255, 235), (255, 75, 160), 5)
    paste_thumb(ov, P_STAR, 1075, 535, 108, 86)
    d.text((1075 * S, 594 * S), "NEXT: Star", fill=(215, 35, 125), font=ft(F_SHOW, 14), anchor="mm")

    # Right-Edge Vertical Rainbow Energy Bar
    d.rounded_rectangle([1202 * S, 140 * S, 1246 * S, 620 * S], radius=20 * S, fill=(45, 30, 95, 220), outline=(255, 225, 85), width=3 * S)
    cols = [(255, 85, 145), (255, 185, 65), (255, 235, 85), (105, 225, 145), (95, 215, 255)]
    for idx, col in enumerate(cols):
        y0 = 540 - idx * 75
        if idx < 3:
            d.rounded_rectangle([1210 * S, y0 * S, 1238 * S, (y0 + 62) * S], radius=8 * S, fill=col)
    c.alpha_composite(ov)
    return c


def v3_04_scrapbook_polaroid():
    """04: Tilted Polaroid Photos + Washi Tape Header + Sticker Health + Pocket Watch."""
    c = make_grad([(0.0, (248, 240, 225)), (0.55, (238, 248, 240)), (1.0, (255, 236, 232))])
    draw_mat(c, (245, 145, 165, 245), (215, 110, 135, 255), (255, 250, 242, 255))
    place_char(c, P_MAIN)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Tilted Polaroids via separate mini-canvases
    def make_polaroid(pose_p, label, tag_col, angle):
        pw, ph = 185 * S, 215 * S
        p = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        dp = ImageDraw.Draw(p)
        dp.rounded_rectangle([4, 4, pw - 4, ph - 4], radius=10 * S, fill=(255, 255, 255), outline=(210, 195, 200), width=3 * S)
        dp.rectangle([16 * S, 18 * S, pw - 16 * S, 155 * S], fill=(246, 238, 250))
        im = Image.open(pose_p).convert("RGBA"); im.thumbnail((140, 120), Image.Resampling.LANCZOS)
        im2 = im.resize((im.width * S, im.height * S), Image.Resampling.LANCZOS)
        p.alpha_composite(im2, (pw // 2 - im2.width // 2, 86 * S - im2.height // 2))
        dp.text((pw // 2, 184 * S), label, fill=tag_col, font=ft(F_COMIC, 17), anchor="mm")
        return p.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)

    pol_l = make_polaroid(P_PREV, "Done: Cobra", (65, 155, 95), 7)
    pol_r = make_polaroid(P_NEXT, "Next: Warrior II", (215, 55, 125), -7)
    ov.alpha_composite(pol_l, (24 * S, 36 * S))
    ov.alpha_composite(pol_r, (1045 * S, 36 * S))

    # Washi-tape banner top-center
    d.rectangle([420 * S, 28 * S, 860 * S, 102 * S], fill=(255, 245, 185, 245), outline=(235, 165, 130), width=3 * S)
    d.text((640 * S, 52 * S), "Dancer Pose  •  Balance", fill=(165, 45, 95), font=ft(F_COMIC, 24), anchor="mm")
    d.text((640 * S, 82 * S), "Breathe Slow • Eyes Steady!", fill=(110, 95, 75), font=ft(F_SEGOE, 15), anchor="mm")

    # Sticker Health Bar bottom-left
    d.rounded_rectangle([28 * S, 610 * S, 315 * S, 692 * S], radius=18 * S, fill=(255, 255, 255, 230), outline=(95, 185, 145), width=3 * S)
    d.text((171 * S, 632 * S), "HEALTH STICKERS", fill=(65, 145, 105), font=ft(F_SEGOE, 13), anchor="mm")
    for k in range(5):
        draw_star(d, (72 + k * 48) * S, 666 * S, 15 * S, 7 * S, fill=(255, 195, 65) if k < 3 else (225, 225, 225))

    # Pocket Watch bottom-right
    wx, wy = 1155 * S, 608 * S
    d.ellipse([wx - 68 * S, wy - 68 * S, wx + 68 * S, wy + 68 * S], fill=(255, 252, 235), outline=(215, 155, 65), width=6 * S)
    d.arc([wx - 56 * S, wy - 56 * S, wx + 56 * S, wy + 56 * S], -90, 170, fill=(235, 95, 135), width=10 * S)
    d.text((wx, wy), "18", fill=(165, 55, 85), font=ft(F_GEORG, 48), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_05_galaxy_cockpit():
    """05: Sci-Fi Galaxy Cockpit (Holo-Rings Prev/Next + Segmented Arc Reactor Energy + Cockpit Chrono)."""
    c = make_grad([(0.0, (24, 18, 68)), (0.55, (58, 36, 118)), (1.0, (118, 62, 165))])
    add_bokeh(c, seed=5, col=(145, 245, 255, 75), n=35)
    draw_mat(c, (55, 195, 255, 225), (35, 145, 220, 255), (145, 248, 255, 255))
    place_char(c, P_STAR)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top-center Cockpit Chronograph
    d.polygon([(470 * S, 16 * S), (810 * S, 16 * S), (770 * S, 98 * S), (510 * S, 98 * S)], fill=(25, 20, 65, 235), outline=(95, 245, 255), width=4 * S)
    d.text((640 * S, 42 * S), "STAR POSE  •  00:18", fill=(255, 240, 105), font=ft(F_SHOW, 28), anchor="mm")
    d.text((640 * S, 76 * S), "Confidence & Full-Body Stretch", fill=(135, 245, 255), font=ft(F_SEGOE, 14), anchor="mm")

    # Mid-left & Mid-right Hologram Pods
    for px, p_im, lbl, col in [(135, P_PREV, "DONE: Cobra", (105, 245, 175)), (1145, P_NEXT, "NEXT: Warrior", (255, 95, 205))]:
        d.ellipse([(px - 92) * S, 240 * S, (px + 92) * S, 424 * S], fill=(28, 20, 72, 210), outline=col, width=4 * S)
        d.ellipse([(px - 80) * S, 252 * S, (px + 80) * S, 412 * S], outline=(255, 255, 255, 95), width=2 * S)
        paste_thumb(ov, p_im, px, 326, 118, 96)
        d.rounded_rectangle([(px - 75) * S, 418 * S, (px + 75) * S, 450 * S], radius=12 * S, fill=col)
        d.text((px * S, 434 * S), lbl, fill=(25, 18, 55), font=ft(F_SEGOE, 14), anchor="mm")

    # Top-right Arc Reactor Fuel Meter
    d.rounded_rectangle([995 * S, 22 * S, 1254 * S, 102 * S], radius=18 * S, fill=(25, 20, 65, 225), outline=(255, 95, 205), width=3 * S)
    d.text((1124 * S, 42 * S), "GALAXY POWER", fill=(255, 240, 120), font=ft(F_SEGOE, 13), anchor="mm")
    for k in range(8):
        col = (95, 245, 255) if k < 5 else (65, 55, 110)
        d.rounded_rectangle([(1018 + k * 27) * S, 60 * S, (1039 + k * 27) * S, 86 * S], radius=4 * S, fill=col)

    # Breath pulse bottom-left
    d.rounded_rectangle([32 * S, 646 * S, 275 * S, 694 * S], radius=22 * S, fill=(25, 20, 65, 220), outline=(95, 245, 255), width=3 * S)
    d.text((153 * S, 670 * S), "Breathe In... Glow Bright!", fill=(135, 245, 255), font=ft(F_SEGOE, 15), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_06_floating_bubbles():
    """06: 100% Bubble/Circle Aesthetic (Zero Rectangles! Floating Bubble HUD)."""
    c = make_grad([(0.0, (145, 232, 250)), (0.55, (215, 244, 255)), (1.0, (255, 232, 248))])
    add_bokeh(c, seed=6, col=(255, 255, 255, 95), n=32)
    draw_mat(c, (255, 120, 185, 245), (225, 85, 155, 255), (255, 255, 255, 255))
    place_char(c, P_MAIN)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Big Pink Cloud Bubble Timer Top-Left
    draw_cloud(d, 135 * S, 96 * S, 132 * S, fill=(255, 90, 165, 245), outline=(255, 255, 255), ow=4)
    d.text((135 * S, 92 * S), "18", fill=(255, 242, 100), font=ft(F_SHOW, 58), anchor="mm")

    # Bubble Health Hearts Top-Right (individual floating circles!)
    for k in range(5):
        bx = (945 + k * 64) * S
        d.ellipse([bx - 26 * S, 36 * S, bx + 26 * S, 88 * S], fill=(255, 255, 255, 220), outline=(255, 105, 175), width=3 * S)
        draw_heart(d, bx, 62 * S, 13 * S, fill=(255, 70, 145) if k < 3 else (225, 215, 230))

    # Top-Center Oval Pose Cloud
    d.ellipse([415 * S, 18 * S, 865 * S, 106 * S], fill=(255, 255, 255, 230), outline=(95, 195, 245), width=4 * S)
    d.text((640 * S, 50 * S), "Dancer Pose", fill=(215, 45, 135), font=ft(F_COMIC, 25), anchor="mm")
    d.text((640 * S, 80 * S), "Balance & Focus • Medium", fill=(55, 145, 195), font=ft(F_SEGOE, 14), anchor="mm")

    # Circular Floating Prev & Next Portrait Bubbles (mid-sides)
    for cx, p_im, lbl, brd, bg in [(120, P_PREV, "Cobra Done", (85, 200, 130), (238, 252, 244)),
                                    (1160, P_NEXT, "Next: Warrior", (255, 80, 160), (255, 240, 248))]:
        d.ellipse([(cx - 86) * S, 320 * S, (cx + 86) * S, 492 * S], fill=bg, outline=brd, width=5 * S)
        paste_thumb(ov, p_im, cx, 398, 118, 95)
        d.ellipse([(cx - 72) * S, 480 * S, (cx + 72) * S, 520 * S], fill=brd)
        d.text((cx * S, 500 * S), lbl, fill=(255, 255, 255), font=ft(F_SEGOE, 14), anchor="mm")

    # Bottom Oval Breath + Tip
    d.ellipse([330 * S, 648 * S, 950 * S, 708 * S], fill=(255, 255, 255, 225), outline=(145, 195, 245), width=3 * S)
    d.text((640 * S, 678 * S), "Breathe In Slow • Keep your standing leg strong!", fill=(75, 115, 185), font=ft(F_COMIC, 17), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_07_meadow_signpost():
    """07: Storybook Meadow Wood-Signboards + Sun Dial + Leaf Vine Health Meter."""
    c = make_grad([(0.0, (115, 212, 255)), (0.62, (205, 245, 255)), (0.66, (145, 225, 125)), (1.0, (105, 190, 95))])
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.ellipse([-180 * S, 460 * S, 1460 * S, 920 * S], fill=(132, 215, 118, 255))
    c.alpha_composite(ov)
    draw_mat(c, (255, 185, 75, 250), (225, 145, 40, 255), (145, 85, 35, 255))
    place_char(c, P_STAR)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Wooden Signboard top-center
    d.rounded_rectangle([390 * S, 20 * S, 890 * S, 102 * S], radius=16 * S, fill=(215, 145, 75), outline=(120, 70, 30), width=5 * S)
    d.text((640 * S, 46 * S), "STAR POSE  •  CONFIDENCE", fill=(255, 250, 215), font=ft(F_SHOW, 25), anchor="mm")
    d.text((640 * S, 78 * S), "Stretch tall like a sunny tree!", fill=(255, 235, 165), font=ft(F_COMIC, 15), anchor="mm")

    # Sunburst Stopwatch Top-Right
    draw_star(d, 1158 * S, 98 * S, 74 * S, 54 * S, fill=(255, 210, 45), n=14)
    d.ellipse([1110 * S, 50 * S, 1206 * S, 146 * S], fill=(255, 248, 175), outline=(235, 135, 20), width=4 * S)
    d.text((1158 * S, 98 * S), "18", fill=(180, 65, 15), font=ft(F_SHOW, 42), anchor="mm")

    # Leaf-Vine Health Progress Top-Left
    d.line([(40 * S, 64 * S), (320 * S, 64 * S)], fill=(75, 155, 65), width=6 * S)
    for k in range(6):
        lx = (55 + k * 50) * S
        col = (85, 205, 85) if k < 4 else (195, 220, 185)
        d.ellipse([lx - 14 * S, 42 * S, lx + 14 * S, 84 * S], fill=col, outline=(55, 135, 55), width=2 * S)
    d.text((180 * S, 104 * S), "NATURE ENERGY 4/6", fill=(45, 120, 45), font=ft(F_SEGOE, 14), anchor="mm")

    # Hanging Ribbon Scrolls for Prev & Next (bottom-left & bottom-right)
    for x0, p_im, lbl, col in [(30, P_PREV, "Done: Cobra", (95, 185, 95)), (1065, P_NEXT, "Next: Warrior II", (235, 115, 45))]:
        d.rounded_rectangle([x0 * S, 445 * S, (x0 + 185) * S, 645 * S], radius=16 * S, fill=(255, 248, 225), outline=(145, 85, 35), width=4 * S)
        d.rounded_rectangle([(x0 + 14) * S, 430 * S, (x0 + 171) * S, 462 * S], radius=10 * S, fill=col)
        d.text(((x0 + 92) * S, 446 * S), lbl, fill=(255, 255, 255), font=ft(F_SEGOE, 13), anchor="mm")
        paste_thumb(ov, p_im, x0 + 92, 550, 125, 110)
    c.alpha_composite(ov)
    return c


def v3_08_dual_sidebars():
    """08: Dual Translucent Side Panels (Left: Health+Prev, Right: Stopwatch+Next)."""
    c = make_grad([(0.0, (195, 225, 255)), (0.55, (235, 232, 255)), (1.0, (255, 228, 245))])
    draw_mat(c, (175, 130, 245, 245), (145, 98, 220, 255), (255, 255, 255, 255), tw=560, bw=680)
    place_char(c, P_MAIN)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Left Sidebar: Brand + Breath + Health + Prev
    d.rounded_rectangle([18 * S, 18 * S, 240 * S, 702 * S], radius=24 * S, fill=(255, 255, 255, 225), outline=(145, 105, 230), width=4 * S)
    d.text((129 * S, 46 * S), "LITTLE YOGIS", fill=(135, 55, 215), font=ft(F_SHOW, 19), anchor="mm")
    d.text((129 * S, 70 * S), "WORLD", fill=(255, 70, 155), font=ft(F_SHOW, 19), anchor="mm")
    # Vertical Thermometer Health Bar
    d.rounded_rectangle([104 * S, 110 * S, 154 * S, 315 * S], radius=24 * S, fill=(235, 225, 248), outline=(145, 95, 225), width=3 * S)
    d.rounded_rectangle([112 * S, 195 * S, 146 * S, 308 * S], radius=16 * S, fill=(85, 210, 140))
    d.text((129 * S, 336 * S), "ENERGY 60%", fill=(75, 155, 95), font=ft(F_SEGOE, 14), anchor="mm")
    d.rounded_rectangle([38 * S, 375 * S, 220 * S, 412 * S], radius=16 * S, fill=(105, 215, 195))
    d.text((129 * S, 393 * S), "Breathe In...", fill=(255, 255, 255), font=ft(F_SEGOE, 15), anchor="mm")
    # Prev inside left bar
    d.rounded_rectangle([36 * S, 445 * S, 222 * S, 682 * S], radius=18 * S, fill=(242, 252, 245), outline=(85, 195, 125), width=3 * S)
    d.text((129 * S, 465 * S), "PREVIOUS", fill=(65, 165, 100), font=ft(F_SEGOE, 14), anchor="mm")
    paste_thumb(ov, P_PREV, 129, 560, 130, 110)
    d.text((129 * S, 658 * S), "Cobra Pose", fill=(45, 115, 70), font=ft(F_COMIC, 16), anchor="mm")

    # Right Sidebar: Stopwatch + Pose Benefit + Next
    d.rounded_rectangle([1040 * S, 18 * S, 1262 * S, 702 * S], radius=24 * S, fill=(255, 255, 255, 225), outline=(255, 95, 170), width=4 * S)
    sx, sy = 1151 * S, 115 * S
    d.ellipse([sx - 64 * S, sy - 64 * S, sx + 64 * S, sy + 64 * S], fill=(255, 245, 252), outline=(255, 85, 165), width=4 * S)
    d.arc([sx - 54 * S, sy - 54 * S, sx + 54 * S, sy + 54 * S], -90, 170, fill=(255, 65, 145), width=10 * S)
    d.text((sx, sy), "18", fill=(165, 25, 110), font=ft(F_SEGOE, 46), anchor="mm")
    d.text((1151 * S, 215 * S), "Dancer Pose", fill=(165, 25, 110), font=ft(F_COMIC, 20), anchor="mm")
    d.text((1151 * S, 244 * S), "Balance & Focus", fill=(115, 70, 175), font=ft(F_SEGOE, 14), anchor="mm")
    d.text((1151 * S, 272 * S), "Pose 4 of 20", fill=(155, 95, 175), font=ft(F_SEGOE, 14), anchor="mm")
    d.rounded_rectangle([1058 * S, 445 * S, 1244 * S, 682 * S], radius=18 * S, fill=(255, 242, 248), outline=(255, 75, 155), width=4 * S)
    d.text((1151 * S, 465 * S), "UP NEXT", fill=(235, 45, 135), font=ft(F_SEGOE, 14), anchor="mm")
    paste_thumb(ov, P_NEXT, 1151, 560, 130, 110)
    d.text((1151 * S, 658 * S), "Warrior II", fill=(155, 25, 100), font=ft(F_COMIC, 16), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_09_timeline_journey():
    """09: Bottom Timeline Journey Track ([Prev] --- [Current + 18s] --- [Next])."""
    c = make_grad([(0.0, (165, 232, 255)), (0.55, (225, 245, 255)), (1.0, (255, 238, 246))])
    draw_mat(c, (255, 115, 175, 245), (225, 75, 145, 255), (255, 255, 255, 255), y_top=445, h=105)
    place_char(c, P_TREE, by=528, mh=365)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top minimal health & benefit strip
    d.rounded_rectangle([32 * S, 20 * S, 420 * S, 76 * S], radius=24 * S, fill=(255, 255, 255, 225), outline=(95, 195, 235), width=3 * S)
    d.text((226 * S, 48 * S), "Benefit: Strong Legs & Core", fill=(35, 125, 175), font=ft(F_COMIC, 18), anchor="mm")
    d.rounded_rectangle([940 * S, 20 * S, 1248 * S, 76 * S], radius=24 * S, fill=(255, 255, 255, 225), outline=(85, 205, 140), width=3 * S)
    d.text((1030 * S, 48 * S), "POWER:", fill=(55, 145, 95), font=ft(F_SEGOE, 14), anchor="mm")
    d.rounded_rectangle([1085 * S, 36 * S, 1230 * S, 60 * S], radius=10 * S, fill=(225, 242, 230))
    d.rounded_rectangle([1085 * S, 36 * S, 1175 * S, 60 * S], radius=10 * S, fill=(75, 205, 125))

    # Bottom 3-Node Timeline Track
    d.line([(160 * S, 636 * S), (1120 * S, 636 * S)], fill=(255, 255, 255), width=14 * S)
    d.line([(160 * S, 636 * S), (640 * S, 636 * S)], fill=(85, 205, 130), width=14 * S)
    # Prev Node
    d.ellipse([105 * S, 578 * S, 225 * S, 698 * S], fill=(238, 252, 242), outline=(80, 195, 125), width=5 * S)
    paste_thumb(ov, P_PREV, 165, 634, 82, 70)
    d.text((165 * S, 560 * S), "DONE: Cobra", fill=(45, 135, 75), font=ft(F_SEGOE, 14), anchor="mm")
    # Center Active Stopwatch Node
    d.rounded_rectangle([490 * S, 568 * S, 790 * S, 704 * S], radius=28 * S, fill=(255, 85, 160), outline=(255, 255, 255), width=5 * S)
    d.text((575 * S, 636 * S), "18s", fill=(255, 238, 95), font=ft(F_SHOW, 44), anchor="mm")
    d.text((695 * S, 616 * S), "Chair Pose", fill=(255, 255, 255), font=ft(F_COMIC, 20), anchor="mm")
    d.text((695 * S, 648 * S), "Breathe In...", fill=(255, 235, 245), font=ft(F_SEGOE, 15), anchor="mm")
    # Next Node
    d.ellipse([1055 * S, 578 * S, 1175 * S, 698 * S], fill=(255, 242, 248), outline=(255, 75, 155), width=5 * S)
    paste_thumb(ov, P_NEXT, 1115, 634, 82, 70)
    d.text((1115 * S, 560 * S), "NEXT: Warrior II", fill=(215, 35, 120), font=ft(F_SEGOE, 14), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_10_comic_starburst():
    """10: Dynamic Comic-Book / Manga Panels (Starburst Timer + Speech Bubble Tip + Lightning Meter)."""
    c = make_grad([(0.0, (255, 235, 145)), (0.55, (255, 215, 225)), (1.0, (215, 235, 255))])
    draw_mat(c, (85, 185, 255, 250), (55, 145, 220, 255), (35, 25, 55, 255))
    place_char(c, P_STAR)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Starburst POW Stopwatch Top-Right
    draw_star(d, 1145 * S, 112 * S, 94 * S, 62 * S, fill=(255, 65, 135), n=11, rot=0.2)
    d.text((1145 * S, 112 * S), "18!", fill=(255, 245, 85), stroke_width=4 * S, stroke_fill=(45, 20, 65), font=ft(F_SHOW, 52), anchor="mm")

    # Comic Speech Bubble Top-Left (Title + Tip)
    d.rounded_rectangle([28 * S, 24 * S, 490 * S, 128 * S], radius=22 * S, fill=(255, 255, 255), outline=(40, 25, 60), width=5 * S)
    d.text((259 * S, 56 * S), "STAR POSE! (4/20)", fill=(235, 45, 125), font=ft(F_SHOW, 28), anchor="mm")
    d.text((259 * S, 94 * S), "Reach wide! Power: Strong Core!", fill=(55, 45, 95), font=ft(F_COMIC, 16), anchor="mm")

    # Lightning Power Meter top-center-right
    d.rounded_rectangle([540 * S, 30 * S, 930 * S, 84 * S], radius=14 * S, fill=(45, 30, 85), outline=(255, 230, 75), width=4 * S)
    d.text((625 * S, 57 * S), "POWER", fill=(255, 235, 85), font=ft(F_SHOW, 20), anchor="mm")
    for k in range(5):
        d.rectangle([(700 + k * 42) * S, 42 * S, (732 + k * 42) * S, 72 * S], fill=(95, 240, 145) if k < 3 else (90, 75, 135))

    # Comic Panel Cards (sharp bold outlines + shadow)
    for px, p_im, lbl, bg in [(28, P_PREV, "DONE: Cobra", (225, 252, 235)), (1065, P_NEXT, "NEXT: Warrior II", (255, 230, 242))]:
        d.rectangle([(px + 6) * S, 426 * S, (px + 190) * S, 616 * S], fill=(40, 25, 60))
        d.rectangle([px * S, 420 * S, (px + 184) * S, 610 * S], fill=bg, outline=(40, 25, 60), width=5 * S)
        paste_thumb(ov, p_im, px + 92, 505, 125, 100)
        d.rectangle([px * S, 572 * S, (px + 184) * S, 610 * S], fill=(40, 25, 60))
        d.text(((px + 92) * S, 591 * S), lbl, fill=(255, 238, 95), font=ft(F_SHOW, 15), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_11_bedtime_nightstand():
    """11: Cozy Bedtime Nightstand (Crescent Moon Timer + 5 Star-Lights Health + Pillow Cards)."""
    c = make_grad([(0.0, (42, 36, 98)), (0.55, (82, 68, 148)), (1.0, (148, 118, 188))])
    add_bokeh(c, seed=11, col=(255, 245, 175, 80), n=40)
    draw_mat(c, (165, 135, 225, 240), (132, 102, 195, 255), (255, 235, 165, 255))
    place_char(c, P_BUTT)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Glowing Moon Clock Top-Right
    mx, my = 1145 * S, 108 * S
    d.ellipse([mx - 74 * S, my - 74 * S, mx + 74 * S, my + 74 * S], fill=(255, 235, 125), outline=(255, 255, 225), width=4 * S)
    d.arc([mx - 62 * S, my - 62 * S, mx + 62 * S, my + 62 * S], -90, 170, fill=(105, 65, 185), width=10 * S)
    d.text((mx, my), "18", fill=(65, 38, 120), font=ft(F_GEORG, 50), anchor="mm")

    # 5 Star-Light Health Row Top-Center
    for k in range(5):
        draw_star(d, (520 + k * 60) * S, 52 * S, 20 * S, 9 * S, fill=(255, 235, 115) if k < 4 else (95, 85, 145))
    d.text((640 * S, 94 * S), "Butterfly Pose • Calm Mind & Deep Breath", fill=(255, 245, 225), font=ft(F_COMIC, 22), anchor="mm")

    # Soft Pillow Prev & Next Cards (bottom corners)
    for px, p_im, lbl, brd in [(32, P_PREV, "Previous: Cobra", (145, 225, 185)), (1060, P_NEXT, "Next: Warrior II", (255, 195, 125))]:
        d.rounded_rectangle([px * S, 435 * S, (px + 188) * S, 615 * S], radius=45 * S, fill=(58, 45, 118, 225), outline=brd, width=4 * S)
        paste_thumb(ov, p_im, px + 94, 512, 120, 95)
        d.text(((px + 94) * S, 588 * S), lbl, fill=(255, 245, 225), font=ft(F_SEGOE, 14), anchor="mm")

    # Dream-cloud breath pill bottom-center
    d.rounded_rectangle([420 * S, 648 * S, 860 * S, 696 * S], radius=24 * S, fill=(255, 255, 255, 210))
    d.text((640 * S, 672 * S), "Breathe In Softly... Relax Your Shoulders", fill=(75, 45, 135), font=ft(F_COMIC, 17), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_12_stadium_scoreboard():
    """12: Sports Jumbotron Scoreboard Top ([Prev] | [00:18 + Pose] | [Next]) + Bottom Stamina Meter."""
    c = make_grad([(0.0, (255, 228, 95)), (0.5, (255, 246, 195)), (1.0, (220, 248, 255))])
    draw_mat(c, (55, 185, 245, 250), (30, 145, 210, 255), (255, 255, 255, 255))
    place_char(c, P_NEXT)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Full-width Stadium Jumbotron Scoreboard
    d.rounded_rectangle([24 * S, 16 * S, 1256 * S, 134 * S], radius=20 * S, fill=(32, 44, 82, 242), outline=(255, 215, 55), width=5 * S)
    # Prev slot left of scoreboard
    d.rounded_rectangle([42 * S, 28 * S, 250 * S, 122 * S], radius=14 * S, fill=(48, 65, 115), outline=(95, 225, 145), width=3 * S)
    paste_thumb(ov, P_PREV, 95, 75, 78, 68)
    d.text((190 * S, 55 * S), "DONE", fill=(95, 235, 145), font=ft(F_SEGOE, 13), anchor="mm")
    d.text((190 * S, 85 * S), "Cobra", fill=(255, 255, 255), font=ft(F_COMIC, 16), anchor="mm")
    # Center Clock + Pose
    d.rounded_rectangle([490 * S, 28 * S, 790 * S, 122 * S], radius=16 * S, fill=(235, 55, 95), outline=(255, 235, 85), width=3 * S)
    d.text((640 * S, 62 * S), "00:18", fill=(255, 255, 255), font=ft(F_IMP, 46), anchor="mm")
    d.text((640 * S, 104 * S), "WARRIOR II  •  STRONG LEGS", fill=(255, 238, 120), font=ft(F_SEGOE, 13), anchor="mm")
    # Next slot right of scoreboard
    d.rounded_rectangle([1030 * S, 28 * S, 1238 * S, 122 * S], radius=14 * S, fill=(48, 65, 115), outline=(255, 110, 185), width=3 * S)
    paste_thumb(ov, P_STAR, 1185, 75, 78, 68)
    d.text((1095 * S, 55 * S), "UP NEXT", fill=(255, 125, 195), font=ft(F_SEGOE, 13), anchor="mm")
    d.text((1095 * S, 85 * S), "Star Pose", fill=(255, 255, 255), font=ft(F_COMIC, 16), anchor="mm")

    # Bottom 10-Bar Stamina Meter + Coach Tip
    d.rounded_rectangle([32 * S, 648 * S, 520 * S, 700 * S], radius=16 * S, fill=(32, 44, 82, 230), outline=(255, 215, 55), width=3 * S)
    d.text((105 * S, 674 * S), "STAMINA:", fill=(255, 225, 85), font=ft(F_SEGOE, 15), anchor="mm")
    for k in range(10):
        d.rectangle([(180 + k * 31) * S, 660 * S, (204 + k * 31) * S, 688 * S], fill=(95, 235, 140) if k < 6 else (70, 85, 125))
    d.rounded_rectangle([555 * S, 648 * S, 1248 * S, 700 * S], radius=16 * S, fill=(255, 255, 255, 235), outline=(45, 95, 185), width=3 * S)
    d.text((901 * S, 674 * S), "Coach Cue: Keep front knee stacked right over ankle!", fill=(35, 55, 115), font=ft(F_COMIC, 17), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_13_magic_potion_jar():
    """13: Fairy Potion Flask Health Meter + Star-Jar Timer + Diamond Crystal Prev/Next."""
    c = make_grad([(0.0, (145, 105, 215)), (0.55, (212, 168, 240)), (1.0, (255, 222, 238))])
    add_bokeh(c, seed=13, col=(255, 242, 145, 85), n=32)
    draw_mat(c, (255, 195, 85, 245), (225, 155, 45, 255), (255, 250, 210, 255))
    place_char(c, P_STAR)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Left Magic Potion Flask (Energy Meter!)
    d.rounded_rectangle([42 * S, 70 * S, 138 * S, 245 * S], radius=38 * S, fill=(255, 255, 255, 200), outline=(255, 215, 85), width=5 * S)
    d.rounded_rectangle([50 * S, 135 * S, 130 * S, 237 * S], radius=30 * S, fill=(255, 95, 195, 225))
    d.rounded_rectangle([68 * S, 42 * S, 112 * S, 74 * S], radius=6 * S, fill=(255, 215, 85))
    d.text((90 * S, 266 * S), "MAGIC 60%", fill=(255, 245, 130), font=ft(F_SHOW, 15), anchor="mm")

    # Right Magic Star-Jar Stopwatch
    jx, jy = 1165 * S, 120 * S
    d.rounded_rectangle([jx - 50 * S, jy - 64 * S, jx + 50 * S, jy + 64 * S], radius=20 * S, fill=(255, 255, 255, 225), outline=(255, 215, 85), width=5 * S)
    d.rounded_rectangle([jx - 42 * S, jy - 4 * S, jx + 42 * S, jy + 56 * S], radius=14 * S, fill=(255, 228, 95))
    d.text((jx, jy + 16 * S), "18", fill=(135, 45, 165), font=ft(F_SHOW, 44), anchor="mm")

    # Crystal Diamond Frames for Prev & Next (bottom-left & bottom-right)
    for cx, p_im, lbl, col in [(135, P_PREV, "Done: Cobra", (105, 235, 175)), (1145, P_NEXT, "Next: Warrior", (255, 115, 205))]:
        pts = [(cx * S, 425 * S), ((cx + 100) * S, 525 * S), (cx * S, 625 * S), ((cx - 100) * S, 525 * S)]
        d.polygon(pts, fill=(255, 255, 255, 225), outline=col, width=5 * S)
        paste_thumb(ov, p_im, cx, 520, 115, 92)
        d.rounded_rectangle([(cx - 72) * S, 622 * S, (cx + 72) * S, 654 * S], radius=12 * S, fill=col)
        d.text((cx * S, 638 * S), lbl, fill=(45, 20, 75), font=ft(F_SEGOE, 14), anchor="mm")

    # Scroll Banner bottom-center & top-center
    d.rounded_rectangle([400 * S, 22 * S, 880 * S, 96 * S], radius=28 * S, fill=(255, 255, 255, 225), outline=(255, 210, 85), width=4 * S)
    d.text((640 * S, 46 * S), "Magic Star Pose • Balance", fill=(135, 45, 165), font=ft(F_COMIC, 24), anchor="mm")
    d.text((640 * S, 76 * S), "Breathe In Deep & Shine!", fill=(185, 85, 165), font=ft(F_SEGOE, 15), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_14_candy_lollipop():
    """14: Candy Shop (Lollipop Clock + Cupcake Hearts Health + Cookie Scalloped Prev/Next)."""
    c = make_grad([(0.0, (165, 248, 224)), (0.55, (225, 252, 244)), (1.0, (255, 228, 232))])
    draw_mat(c, (255, 120, 148, 245), (230, 80, 115, 255), (255, 255, 255, 255))
    place_char(c, P_MAIN)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Lollipop Stopwatch Top-Left
    lx, ly = 115 * S, 95 * S
    d.line([(lx, ly + 52 * S), (lx, ly + 108 * S)], fill=(255, 255, 255), width=12 * S)
    d.ellipse([lx - 58 * S, ly - 58 * S, lx + 58 * S, ly + 58 * S], fill=(255, 85, 145), outline=(255, 255, 255), width=5 * S)
    d.arc([lx - 46 * S, ly - 46 * S, lx + 46 * S, ly + 46 * S], -90, 165, fill=(255, 238, 95), width=10 * S)
    d.text((lx, ly), "18", fill=(255, 255, 255), font=ft(F_SHOW, 46), anchor="mm")

    #Dripping Candy Header Top-Center
    d.rounded_rectangle([395 * S, 20 * S, 885 * S, 96 * S], radius=30 * S, fill=(255, 105, 150), outline=(255, 255, 255), width=5 * S)
    d.text((640 * S, 46 * S), "Dancer Pose  •  Balance", fill=(255, 255, 255), font=ft(F_COMIC, 24), anchor="mm")
    d.text((640 * S, 76 * S), "Tip: Hold ankle steady & smile!", fill=(255, 240, 145), font=ft(F_SEGOE, 14), anchor="mm")

    # Candy Hearts Row Top-Right
    for k in range(5):
        draw_heart(d, (975 + k * 54) * S, 58 * S, 18 * S, fill=(255, 75, 135) if k < 3 else (225, 215, 225), outline=(255, 255, 255))

    # Scalloped Cookie Circles for Prev & Next (mid-bottom corners)
    for cx, p_im, lbl, col in [(115, P_PREV, "Done: Cobra", (95, 205, 155)), (1165, P_NEXT, "Next: Warrior", (255, 95, 145))]:
        for k in range(12):
            a = k * (2 * math.pi / 12)
            d.ellipse([cx * S + 76 * S * math.cos(a) - 18 * S, 500 * S + 76 * S * math.sin(a) - 18 * S,
                       cx * S + 76 * S * math.cos(a) + 18 * S, 500 * S + 76 * S * math.sin(a) + 18 * S], fill=col)
        d.ellipse([(cx - 72) * S, 428 * S, (cx + 72) * S, 572 * S], fill=(255, 252, 248))
        paste_thumb(ov, p_im, cx, 496, 108, 86)
        d.rounded_rectangle([(cx - 72) * S, 585 * S, (cx + 72) * S, 616 * S], radius=14 * S, fill=col)
        d.text((cx * S, 600 * S), lbl, fill=(255, 255, 255), font=ft(F_SEGOE, 14), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_15_fitness_rings():
    """15: Clean Modern Fitness Rings (3 Concentric Health Rings + Minimal Corner Pill Chips)."""
    c = make_grad([(0.0, (240, 246, 255)), (0.55, (235, 242, 255)), (1.0, (248, 238, 252))])
    draw_mat(c, (125, 210, 245, 245), (90, 175, 215, 255), (255, 255, 255, 255))
    place_char(c, P_TREE)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top-Left 3 Concentric Fitness Rings (Balance / Flexibility / Breath!)
    rx, ry = 100 * S, 92 * S
    d.ellipse([rx - 66 * S, ry - 66 * S, rx + 66 * S, ry + 66 * S], fill=(255, 255, 255, 235))
    for rad, col, end_a in [(56, (255, 65, 130), 210), (42, (95, 215, 115), 140), (28, (65, 185, 245), 250)]:
        d.arc([rx - rad * S, ry - rad * S, rx + rad * S, ry + rad * S], 0, 360, fill=(235, 235, 242), width=10 * S)
        d.arc([rx - rad * S, ry - rad * S, rx + rad * S, ry + rad * S], -90, -90 + end_a, fill=col, width=10 * S)
    d.text((100 * S, 176 * S), "MOVE • BREATH • FLEX", fill=(75, 85, 125), font=ft(F_SEGOE, 12), anchor="mm")

    # Top-Center Minimal Typography
    d.text((640 * S, 46 * S), "Chair Pose  •  Pose 4 / 20", fill=(45, 55, 95), font=ft(F_SEGOE, 30), anchor="mm")
    d.text((640 * S, 80 * S), "Strong Thighs & Tall Back  |  Breathe In...", fill=(95, 115, 165), font=ft(F_SEGOE, 17), anchor="mm")

    # Top-Right Sleek Chrono Ring
    cx, cy = 1170 * S, 92 * S
    d.ellipse([cx - 60 * S, cy - 60 * S, cx + 60 * S, cy + 60 * S], fill=(255, 255, 255, 235))
    d.arc([cx - 50 * S, cy - 50 * S, cx + 50 * S, cy + 50 * S], -90, 170, fill=(255, 70, 145), width=10 * S)
    d.text((cx, cy), "18", fill=(45, 55, 95), font=ft(F_SEGOE, 44), anchor="mm")

    # Compact Horizontal Pill Chips at Bottom-Left & Bottom-Right (with inline thumbnails!)
    for x0, p_im, tag, name, col in [(28, P_PREV, "PREV", "Cobra", (75, 190, 120)), (960, P_NEXT, "NEXT", "Warrior II", (245, 75, 150))]:
        d.rounded_rectangle([x0 * S, 614 * S, (x0 + 290) * S, 696 * S], radius=40 * S, fill=(255, 255, 255, 235), outline=col, width=4 * S)
        paste_thumb(ov, p_im, x0 + 52, 655, 68, 62)
        d.text(((x0 + 104) * S, 638 * S), tag, fill=col, font=ft(F_SEGOE, 13), anchor="lm")
        d.text(((x0 + 104) * S, 666 * S), name, fill=(45, 55, 95), font=ft(F_COMIC, 20), anchor="lm")
    c.alpha_composite(ov)
    return c


def v3_16_ocean_portholes():
    """16: Ocean Submarine Portholes (Prev/Next Brass Portholes + Shell Clock + Bubble Depth Meter)."""
    c = make_grad([(0.0, (55, 195, 235)), (0.55, (145, 232, 248)), (1.0, (220, 248, 255))])
    add_bokeh(c, seed=16, col=(255, 255, 255, 110), n=38)
    draw_mat(c, (255, 135, 175, 245), (225, 95, 140, 255), (255, 255, 255, 255))
    place_char(c, P_MAIN)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top-Center Pearl Shell Stopwatch
    d.ellipse([545 * S, 18 * S, 735 * S, 138 * S], fill=(255, 215, 232), outline=(195, 85, 145), width=4 * S)
    d.ellipse([585 * S, 28 * S, 695 * S, 128 * S], fill=(255, 252, 250), outline=(55, 185, 225), width=4 * S)
    d.text((640 * S, 78 * S), "18", fill=(25, 125, 175), font=ft(F_SHOW, 46), anchor="mm")

    # Top-Left Pose Info Bubble
    d.rounded_rectangle([28 * S, 24 * S, 455 * S, 102 * S], radius=24 * S, fill=(255, 255, 255, 225), outline=(45, 175, 225), width=4 * S)
    d.text((241 * S, 48 * S), "Dancer Pose • Balance", fill=(25, 125, 175), font=ft(F_COMIC, 22), anchor="mm")
    d.text((241 * S, 80 * S), "Breathe Calmly Under the Sea!", fill=(65, 145, 185), font=ft(F_SEGOE, 14), anchor="mm")

    # Left & Right Submarine Brass Portholes for Prev & Next
    for cx, p_im, lbl, rim in [(125, P_PREV, "Done: Cobra", (75, 200, 145)), (1155, P_NEXT, "Next: Warrior", (255, 185, 65))]:
        d.ellipse([(cx - 88) * S, 355 * S, (cx + 88) * S, 531 * S], fill=(255, 205, 85), outline=(155, 95, 35), width=5 * S)
        d.ellipse([(cx - 72) * S, 371 * S, (cx + 72) * S, 515 * S], fill=(225, 248, 255), outline=rim, width=4 * S)
        paste_thumb(ov, p_im, cx, 443, 108, 88)
        d.rounded_rectangle([(cx - 72) * S, 540 * S, (cx + 72) * S, 572 * S], radius=14 * S, fill=(25, 125, 175))
        d.text((cx * S, 556 * S), lbl, fill=(255, 255, 255), font=ft(F_SEGOE, 14), anchor="mm")

    # Top-Right Rising Bubble Depth Health Gauge
    d.rounded_rectangle([1015 * S, 24 * S, 1252 * S, 96 * S], radius=22 * S, fill=(255, 255, 255, 225), outline=(45, 175, 225), width=4 * S)
    d.text((1133 * S, 42 * S), "OCEAN POWER", fill=(25, 125, 175), font=ft(F_SEGOE, 13), anchor="mm")
    for k in range(6):
        d.ellipse([(1040 + k * 34) * S, 58 * S, (1064 + k * 34) * S, 82 * S], fill=(55, 205, 235) if k < 4 else (220, 238, 248))
    c.alpha_composite(ov)
    return c


def v3_17_origami_ribbons():
    """17: Origami Paper-Craft (Angular Folded Banners + Diamond Cards + Paper Fan Health)."""
    c = make_grad([(0.0, (255, 245, 225)), (0.55, (255, 232, 215)), (1.0, (245, 218, 205))])
    draw_mat(c, (240, 125, 110, 245), (205, 90, 80, 255), (255, 248, 235, 255))
    place_char(c, P_BUTT)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top-Left Origami Fan Health Gauge
    d.pieslice([30 * S, 24 * S, 190 * S, 184 * S], 180, 360, fill=(255, 250, 240), outline=(85, 165, 135), width=4 * S)
    d.pieslice([42 * S, 36 * S, 178 * S, 172 * S], 180, 290, fill=(95, 195, 145))
    d.text((110 * S, 122 * S), "HEALTH 65%", fill=(55, 125, 95), font=ft(F_SEGOE, 14), anchor="mm")

    # Top-Center Angular Folded Ribbon
    d.polygon([(380 * S, 24 * S), (900 * S, 24 * S), (875 * S, 96 * S), (405 * S, 96 * S)], fill=(255, 250, 240), outline=(225, 105, 90), width=4 * S)
    d.text((640 * S, 48 * S), "Butterfly Pose  •  Hip Mobility", fill=(205, 75, 65), font=ft(F_COMIC, 22), anchor="mm")
    d.text((640 * S, 78 * S), "Breathe Slow & Gently Flap Knees", fill=(85, 145, 115), font=ft(F_SEGOE, 14), anchor="mm")

    # Top-Right Origami Square Tag Clock
    d.rounded_rectangle([1115 * S, 22 * S, 1248 * S, 148 * S], radius=12 * S, fill=(255, 250, 240), outline=(225, 105, 90), width=5 * S)
    d.text((1181 * S, 86 * S), "18s", fill=(215, 75, 65), font=ft(F_SHOW, 46), anchor="mm")

    # Bottom-Left & Right Origami Cards
    for x0, p_im, lbl, col in [(28, P_PREV, "DONE: Cobra", (85, 165, 135)), (1062, P_NEXT, "NEXT: Warrior", (225, 105, 90))]:
        d.polygon([(x0 * S, 460 * S), ((x0 + 190) * S, 440 * S), ((x0 + 190) * S, 645 * S), (x0 * S, 645 * S)], fill=(255, 250, 240), outline=col, width=4 * S)
        paste_thumb(ov, p_im, x0 + 95, 530, 120, 95)
        d.rectangle([x0 * S, 610 * S, (x0 + 190) * S, 648 * S], fill=col)
        d.text(((x0 + 95) * S, 629 * S), lbl, fill=(255, 255, 255), font=ft(F_SEGOE, 14), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_18_adventure_route_map():
    """18: Adventure Route Journey Map Across Top + Battery Health + Bottom-Right Stopwatch."""
    c = make_grad([(0.0, (190, 242, 232)), (0.55, (232, 252, 245)), (1.0, (255, 245, 235))])
    draw_mat(c, (255, 155, 185, 245), (225, 115, 148, 255), (255, 255, 255, 255))
    place_char(c, P_MAIN)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top Adventure Route Map Bar (Prev Stop -> Current Station -> Next Stop)
    d.rounded_rectangle([28 * S, 16 * S, 1252 * S, 148 * S], radius=24 * S, fill=(255, 255, 255, 235), outline=(85, 185, 165), width=4 * S)
    d.line([(210 * S, 82 * S), (1070 * S, 82 * S)], fill=(215, 235, 230), width=10 * S)
    d.line([(210 * S, 82 * S), (640 * S, 82 * S)], fill=(85, 200, 145), width=10 * S)
    # Station 1: Prev
    d.ellipse([60 * S, 26 * S, 160 * S, 126 * S], fill=(235, 252, 242), outline=(80, 195, 125), width=4 * S)
    paste_thumb(ov, P_PREV, 110, 74, 72, 62)
    d.text((225 * S, 55 * S), "DONE", fill=(65, 165, 100), font=ft(F_SEGOE, 13), anchor="mm")
    d.text((225 * S, 108 * S), "Cobra", fill=(55, 95, 75), font=ft(F_COMIC, 16), anchor="mm")
    # Station 2: Current Active Station Ticket
    d.rounded_rectangle([465 * S, 28 * S, 815 * S, 134 * S], radius=20 * S, fill=(255, 95, 160), outline=(255, 235, 95), width=4 * S)
    d.text((640 * S, 58 * S), "STATION 4: DANCER POSE", fill=(255, 255, 255), font=ft(F_COMIC, 20), anchor="mm")
    d.text((640 * S, 96 * S), "Balance & Focus  •  Breathe In...", fill=(255, 240, 145), font=ft(F_SEGOE, 14), anchor="mm")
    # Station 3: Next
    d.text((1055 * S, 55 * S), "NEXT STOP", fill=(235, 55, 135), font=ft(F_SEGOE, 13), anchor="mm")
    d.text((1055 * S, 108 * S), "Warrior II", fill=(145, 35, 95), font=ft(F_COMIC, 16), anchor="mm")
    d.ellipse([1120 * S, 26 * S, 1220 * S, 126 * S], fill=(255, 242, 248), outline=(255, 80, 160), width=4 * S)
    paste_thumb(ov, P_NEXT, 1170, 74, 72, 62)

    # Bottom-Left Battery Health Widget + Bottom-Right Stopwatch
    d.rounded_rectangle([32 * S, 616 * S, 260 * S, 692 * S], radius=16 * S, fill=(255, 255, 255, 230), outline=(85, 185, 165), width=4 * S)
    d.rectangle([260 * S, 640 * S, 274 * S, 668 * S], fill=(85, 185, 165))
    for k in range(4):
        d.rounded_rectangle([(46 + k * 52) * S, 628 * S, (88 + k * 52) * S, 680 * S], radius=6 * S, fill=(95, 210, 140) if k < 3 else (225, 235, 232))

    d.ellipse([1105 * S, 575 * S, 1245 * S, 700 * S], fill=(255, 255, 255, 238), outline=(255, 85, 155), width=5 * S)
    d.text((1175 * S, 636 * S), "18s", fill=(225, 45, 125), font=ft(F_SHOW, 44), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_19_flower_terrarium():
    """19: Flower Garden (5 Blooming Flowers Health Meter + Butterfly Clock + Petal Prev/Next)."""
    c = make_grad([(0.0, (175, 242, 198)), (0.55, (228, 252, 228)), (1.0, (255, 245, 232))])
    draw_mat(c, (115, 210, 170, 245), (75, 175, 135, 255), (255, 255, 255, 255))
    place_char(c, P_BUTT)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # 5 Blooming Flowers (Health Meter) Top-Left
    for k in range(5):
        fx, fy = (62 + k * 56) * S, 58 * S
        col = (255, 135, 180) if k < 3 else (215, 225, 215)
        for p in range(6):
            a = p * math.pi / 3
            d.ellipse([fx + 14 * S * math.cos(a) - 9 * S, fy + 14 * S * math.sin(a) - 9 * S,
                       fx + 14 * S * math.cos(a) + 9 * S, fy + 14 * S * math.sin(a) + 9 * S], fill=col)
        d.ellipse([fx - 9 * S, fy - 9 * S, fx + 9 * S, fy + 9 * S], fill=(255, 230, 85))
    d.text((174 * S, 96 * S), "BLOOM ENERGY 3/5", fill=(55, 135, 75), font=ft(F_SEGOE, 13), anchor="mm")

    # Butterfly Clock Top-Right
    bx, by = 1152 * S, 94 * S
    d.ellipse([bx - 80 * S, by - 52 * S, bx, by + 16 * S], fill=(255, 145, 195), outline=(95, 40, 95), width=3 * S)
    d.ellipse([bx, by - 52 * S, bx + 80 * S, by + 16 * S], fill=(255, 145, 195), outline=(95, 40, 95), width=3 * S)
    d.ellipse([bx - 36 * S, by - 36 * S, bx + 36 * S, by + 36 * S], fill=(255, 255, 255), outline=(95, 40, 95), width=3 * S)
    d.text((bx, by), "18", fill=(65, 155, 85), font=ft(F_SHOW, 38), anchor="mm")

    # Top-Center Pose Pill + Bottom Grass Tip
    d.rounded_rectangle([420 * S, 24 * S, 860 * S, 96 * S], radius=26 * S, fill=(255, 255, 255, 235), outline=(85, 185, 115), width=4 * S)
    d.text((640 * S, 48 * S), "Butterfly Pose • Happy Hips", fill=(55, 145, 75), font=ft(F_COMIC, 22), anchor="mm")
    d.text((640 * S, 78 * S), "Breathe In Gentle & Flap Wings!", fill=(115, 165, 95), font=ft(F_SEGOE, 14), anchor="mm")

    for px, p_im, lbl, col in [(28, P_PREV, "Done: Cobra", (85, 185, 115)), (1065, P_NEXT, "Next: Warrior II", (255, 115, 175))]:
        d.rounded_rectangle([px * S, 430 * S, (px + 185) * S, 610 * S], radius=32 * S, fill=(255, 255, 255, 230), outline=col, width=4 * S)
        paste_thumb(ov, p_im, px + 92, 505, 120, 95)
        d.text(((px + 92) * S, 586 * S), lbl, fill=col, font=ft(F_SEGOE, 14), anchor="mm")
    c.alpha_composite(ov)
    return c


def v3_20_neon_rhythm_stage():
    """20: Electric Neon Rhythm Stage (Equalizer Health Bars + Double Neon Ring + Octagon Pods)."""
    c = make_grad([(0.0, (42, 20, 92)), (0.55, (76, 36, 142)), (1.0, (122, 50, 172))])
    add_bokeh(c, seed=20, col=(95, 245, 255, 65), n=30)
    draw_mat(c, (175, 55, 235, 235), (135, 30, 195, 255), (95, 245, 255, 255))
    place_char(c, P_NEXT)
    ov = Image.new("RGBA", c.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)

    # Top-Left Equalizer Health Bars
    d.rounded_rectangle([26 * S, 22 * S, 330 * S, 102 * S], radius=18 * S, fill=(32, 16, 72, 225), outline=(95, 245, 255), width=3 * S)
    d.text((178 * S, 40 * S), "ENERGY EQUALIZER", fill=(95, 245, 255), font=ft(F_SEGOE, 13), anchor="mm")
    for k in range(10):
        bh = 16 + (k % 3) * 8
        col = (255, 85, 195) if k < 6 else (75, 55, 125)
        d.rectangle([(48 + k * 26) * S, (90 - bh) * S, (66 + k * 26) * S, 90 * S], fill=col)

    # Top-Center Glowing Neon Bar
    d.rounded_rectangle([395 * S, 22 * S, 885 * S, 98 * S], radius=20 * S, fill=(32, 16, 72, 225), outline=(255, 85, 195), width=4 * S)
    d.text((640 * S, 46 * S), "WARRIOR II  •  BALANCE", fill=(255, 255, 255), font=ft(F_SHOW, 24), anchor="mm")
    d.text((640 * S, 78 * S), "Tip: Strong arms & calm breathing!", fill=(95, 245, 255), font=ft(F_SEGOE, 14), anchor="mm")

    # Top-Right Double Neon Halo Stopwatch
    cx, cy = 1175 * S, 88 * S
    d.ellipse([cx - 60 * S, cy - 60 * S, cx + 60 * S, cy + 60 * S], fill=(32, 16, 72, 225), outline=(95, 245, 255), width=4 * S)
    d.arc([cx - 48 * S, cy - 48 * S, cx + 48 * S, cy + 48 * S], -90, 170, fill=(255, 75, 195), width=10 * S)
    d.text((cx, cy), "18", fill=(255, 255, 255), font=ft(F_SEGOE, 42), anchor="mm")

    # Octagon Glowing Pods at mid-bottom left & right
    for cx_p, p_im, lbl, brd in [(125, P_PREV, "DONE: Cobra", (95, 245, 255)), (1155, P_STAR, "NEXT: Star", (255, 85, 195))]:
        pts = [(cx_p * S + 84 * S * math.cos(math.radians(45 * i + 22.5)),
                510 * S + 84 * S * math.sin(math.radians(45 * i + 22.5))) for i in range(8)]
        d.polygon(pts, fill=(32, 16, 72, 225), outline=brd, width=4 * S)
        paste_thumb(ov, p_im, cx_p, 500, 108, 86)
        d.rounded_rectangle([(cx_p - 75) * S, 594 * S, (cx_p + 75) * S, 626 * S], radius=12 * S, fill=brd)
        d.text((cx_p * S, 610 * S), lbl, fill=(32, 16, 72), font=ft(F_SEGOE, 14), anchor="mm")
    c.alpha_composite(ov)
    return c


BUILDERS = [
    (1,  "v3_01_vertical_conveyor.png",  "01: Left Vertical Conveyor + Star Health",    v3_01_vertical_conveyor),
    (2,  "v3_02_bottom_carousel.png",    "02: Bottom Carousel Dock + Heart Row",        v3_02_bottom_carousel_dock),
    (3,  "v3_03_arcade_hex.png",         "03: Arcade Command + Hex Pods + Side Fuel",   v3_03_arcade_command_hex),
    (4,  "v3_04_scrapbook_polaroid.png", "04: Tilted Polaroids + Washi + Pocket Watch", v3_04_scrapbook_polaroid),
    (5,  "v3_05_galaxy_cockpit.png",     "05: Galaxy Cockpit + Holo Pods + Reactor",    v3_05_galaxy_cockpit),
    (6,  "v3_06_floating_bubbles.png",   "06: 100% Bubble Circles + Cloud Timer",       v3_06_floating_bubbles),
    (7,  "v3_07_meadow_signpost.png",    "07: Meadow Wood Signs + Vine Health",         v3_07_meadow_signpost),
    (8,  "v3_08_dual_sidebars.png",      "08: Dual Sidebars + Vertical Thermometer",    v3_08_dual_sidebars),
    (9,  "v3_09_timeline_journey.png",   "09: Bottom 3-Node Timeline Journey",          v3_09_timeline_journey),
    (10, "v3_10_comic_starburst.png",    "10: Comic Panels + Starburst Timer",          v3_10_comic_starburst),
    (11, "v3_11_bedtime_nightstand.png", "11: Bedtime Pillows + Star-Lights + Moon",    v3_11_bedtime_nightstand),
    (12, "v3_12_stadium_scoreboard.png", "12: Stadium Jumbotron + Stamina Meter",       v3_12_stadium_scoreboard),
    (13, "v3_13_magic_potion.png",       "13: Fairy Potion Flask + Crystal Diamonds",   v3_13_magic_potion_jar),
    (14, "v3_14_candy_lollipop.png",     "14: Candy Shop Lollipop + Cookie Scallops",   v3_14_candy_lollipop),
    (15, "v3_15_fitness_rings.png",      "15: Modern Fitness Rings + Pill Chips",       v3_15_fitness_rings),
    (16, "v3_16_ocean_portholes.png",    "16: Submarine Portholes + Bubble Depth",      v3_16_ocean_portholes),
    (17, "v3_17_origami_ribbons.png",    "17: Origami Paper Folds + Fan Gauge",         v3_17_origami_ribbons),
    (18, "v3_18_adventure_route.png",    "18: Top Train Route Map + Battery Health",    v3_18_adventure_route_map),
    (19, "v3_19_flower_terrarium.png",   "19: Blooming Flowers Health + Butterfly",     v3_19_flower_terrarium),
    (20, "v3_20_neon_rhythm_stage.png",  "20: Neon Equalizer + Octagon Rhythm Pods",    v3_20_neon_rhythm_stage),
]

rendered = []
for num, fname, title, fn in BUILDERS:
    im = fn().resize((W, H), Image.Resampling.LANCZOS).convert("RGB")
    im.save(os.path.join(OUT_DIR, fname))
    im.save(os.path.join(ART_DIR, fname))
    rendered.append((im, title))
    print("Saved", fname, flush=True)

f_t = ImageFont.truetype(F_SEGOE, 17)
cw, ch = 640, 405
for si, chunk in [(1, rendered[:10]), (2, rendered[10:])]:
    grid = Image.new("RGB", (cw * 2, ch * 5), (22, 16, 34))
    dg = ImageDraw.Draw(grid)
    for k, (im, ttl) in enumerate(chunk):
        col, row = k % 2, k // 2
        ox, oy = col * cw, row * ch
        grid.paste(im.resize((cw - 16, 351), Image.Resampling.LANCZOS), (ox + 8, oy + 8))
        dg.text((ox + 16, oy + 368), ttl, fill=(255, 235, 115), font=f_t)
    sn = f"v3_sheet_{'01_10' if si==1 else '11_20'}.jpg"
    grid.save(os.path.join(OUT_DIR, sn), quality=90)
    grid.save(os.path.join(ART_DIR, sn), quality=90)
    print("Saved", sn)
