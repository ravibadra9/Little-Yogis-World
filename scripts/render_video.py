import os
import math
import random
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ASSETS_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\assets"
POSES_DIR = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\poses"
AUDIO_PATH = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch\full_audio_480s.mp3"
OUT_VIDEO = r"C:\Users\admin\Documents\Yoga Kids\04_Masha_Yoga_For_Balance\🌈🦄8-Minute Yoga for Balance with Masha - Kids Balance & Coordination🌸.mp4"

W, H = 1280, 720
FPS = 30
TOTAL_SECONDS = 480.0
TOTAL_FRAMES = int(TOTAL_SECONDS * FPS)  # 14400

FONT_SHOW = r"C:\Windows\Fonts\SHOWG.TTF"
FONT_COMIC = r"C:\Windows\Fonts\comicbd.ttf"
FONT_GEORG = r"C:\Windows\Fonts\georgiab.ttf"

POSE_SEQUENCE = [
    ("01_namaste",         False, "Namaste Balance"),
    ("02_butterfly",       False, "Butterfly Pose"),
    ("03_dancer",          False, "Dancer Pose"),
    ("04_handstand_split", False, "Handstand Split"),
    ("05_shoulder_stand",  False, "Shoulder Stand"),
    ("06_seated_compass",  False, "Leg Stretch Balance"),
    ("07_chin_stand",      False, "Scorpion Balance"),
    ("08_wheel_bridge",    False, "Wheel Bridge Pose"),
    ("09_crow_balance",    False, "Crow Balance Pose"),
    ("01_namaste",         False, "Round 2 • Namaste"),
    ("02_butterfly",       False, "Round 2 • Butterfly"),
    ("03_dancer",          True,  "Dancer • Other Side"),
    ("04_handstand_split", True,  "Handstand • Other Side"),
    ("05_shoulder_stand",  True,  "Candle • Other Side"),
    ("06_seated_compass",  True,  "Leg Stretch • Other Side"),
    ("07_chin_stand",      True,  "Scorpion • Other Side"),
    ("08_wheel_bridge",    False, "Round 2 • Wheel Bridge"),
    ("09_crow_balance",    True,  "Crow • Other Side"),
]


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * ((t - 1) ** 3) + c1 * ((t - 1) ** 2)


def make_shadow(width, height=28):
    sh = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.ellipse([6, 4, width - 6, height - 4], fill=(95, 35, 115, 65))
    return sh.filter(ImageFilter.GaussianBlur(7))


def load_poses():
    cache = {}
    for key, mirror, _ in POSE_SEQUENCE:
        if (key, mirror) in cache:
            continue
        im = Image.open(os.path.join(POSES_DIR, f"{key}.png")).convert("RGBA")
        if mirror:
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        # Fit comfortably above the yoga mat (max 520x440)
        im.thumbnail((520, 440), Image.Resampling.LANCZOS)
        # Pre-render ground shadow proportional to pose width
        sh_w = max(160, int(im.width * 0.72))
        shadow = make_shadow(sh_w, 30)
        cache[(key, mirror)] = (im, shadow)
    return cache


def build_timer_clouds():
    base = Image.open(os.path.join(ASSETS_DIR, "timer_cloud.png")).convert("RGBA")
    f_num = ImageFont.truetype(FONT_GEORG, 112)
    clouds = {}
    for n in range(1, 26):
        im = base.copy()
        d = ImageDraw.Draw(im)
        d.text(
            (im.width // 2, im.height // 2 - 8),
            str(n),
            fill=(255, 235, 95),
            stroke_width=4,
            stroke_fill=(85, 30, 65),
            font=f_num,
            anchor="mm",
        )
        clouds[n] = im
    return clouds


def build_label_pills(round2_color=False):
    f_pill = ImageFont.truetype(FONT_COMIC, 26)
    pills = []
    for idx, (_, _, title) in enumerate(POSE_SEQUENCE):
        pw, ph = 420, 56
        im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        border = (255, 55, 150, 255) if idx >= 9 else (255, 110, 185, 255)
        txt_col = (185, 20, 105) if idx >= 9 else (155, 35, 120)
        d.rounded_rectangle([4, 4, pw - 4, ph - 4], radius=24, fill=(255, 255, 255, 225), outline=border, width=3)
        d.text((pw // 2, ph // 2), title, fill=txt_col, font=f_pill, anchor="mm")
        pills.append(im)
    return pills


def composite_scaled_center(canvas, sprite, cx, bottom_y, scale_x=1.0, scale_y=1.0, angle=0.0):
    if abs(scale_x - 1.0) > 0.002 or abs(scale_y - 1.0) > 0.002:
        nw = max(2, int(sprite.width * scale_x))
        nh = max(2, int(sprite.height * scale_y))
        sp = sprite.resize((nw, nh), Image.Resampling.BILINEAR)
    else:
        sp = sprite
    if abs(angle) > 0.15:
        sp = sp.rotate(angle, resample=Image.Resampling.BILINEAR, expand=True)
    x = int(cx - sp.width / 2)
    y = int(bottom_y - sp.height)
    canvas.alpha_composite(sp, (x, y))


def blend_frames(a_img, b_img, alpha):
    if alpha <= 0.0:
        return a_img
    if alpha >= 1.0:
        return b_img
    return Image.blend(a_img, b_img, alpha)


def main():
    os.makedirs(os.path.dirname(OUT_VIDEO), exist_ok=True)

    # Load static backgrounds & sprites
    intro1 = Image.open(os.path.join(ASSETS_DIR, "intro_1_welcome.png")).convert("RGBA")
    intro2_bg = Image.open(os.path.join(ASSETS_DIR, "intro_2_surprise_bg.png")).convert("RGBA")
    gift_box = Image.open(os.path.join(ASSETS_DIR, "gift_box.png")).convert("RGBA")
    intro3_bg = Image.open(os.path.join(ASSETS_DIR, "intro_3_letsstart_bg.png")).convert("RGBA")
    outro_bg = Image.open(os.path.join(ASSETS_DIR, "outro_bg.png")).convert("RGBA")

    scene1_bg = Image.open(os.path.join(ASSETS_DIR, "scene1_bg.png")).convert("RGBA")
    scene2_bg = Image.open(os.path.join(ASSETS_DIR, "scene2_bg.png")).convert("RGBA")

    moon = Image.open(os.path.join(ASSETS_DIR, "moon_sticker.png")).convert("RGBA")
    heart_l = Image.open(os.path.join(ASSETS_DIR, "heart_left.png")).convert("RGBA")
    heart_r = Image.open(os.path.join(ASSETS_DIR, "heart_right.png")).convert("RGBA")
    bubbles = [
        Image.open(os.path.join(ASSETS_DIR, "bubble_heart.png")).convert("RGBA"),
        Image.open(os.path.join(ASSETS_DIR, "bubble_like.png")).convert("RGBA"),
        Image.open(os.path.join(ASSETS_DIR, "bubble_star.png")).convert("RGBA"),
    ]

    poses = load_poses()
    timer_clouds = build_timer_clouds()
    label_pills = build_label_pills()

    # Pre-render countdown pop sprites for Intro 3 ("3", "2", "1", "HERE WE GO!")
    f_cd = ImageFont.truetype(FONT_SHOW, 130)
    f_go = ImageFont.truetype(FONT_SHOW, 78)
    intro3_pops = {}
    for label, fnt, col in [
        ("3", f_cd, (255, 240, 80)),
        ("2", f_cd, (125, 245, 255)),
        ("1", f_cd, (255, 110, 180)),
        ("HERE WE GO!", f_go, (255, 240, 80)),
    ]:
        sp = Image.new("RGBA", (620, 180), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sp)
        ds.text((310, 90), label, fill=col, stroke_width=7, stroke_fill=(65, 35, 150), font=fnt, anchor="mm")
        intro3_pops[label] = sp

    # Pre-render outro banner + confetti particles
    outro_banner = Image.new("RGBA", (860, 150), (0, 0, 0, 0))
    do = ImageDraw.Draw(outro_banner)
    do.text((430, 52), "GREAT JOB!", fill=(255, 60, 145), stroke_width=6, stroke_fill=(255, 255, 255),
            font=ImageFont.truetype(FONT_SHOW, 82), anchor="mm")
    do.text((430, 118), "SEE YOU NEXT TIME, LITTLE YOGIS!", fill=(85, 35, 145), stroke_width=3, stroke_fill=(255, 255, 255),
            font=ImageFont.truetype(FONT_COMIC, 28), anchor="mm")

    rng = random.Random(777)
    confetti = [
        (rng.randint(40, W - 40), rng.randint(-H, 0), rng.uniform(140, 260),
         rng.choice([(255, 85, 145), (255, 205, 65), (90, 210, 240), (165, 125, 250), (115, 225, 145)]),
         rng.randint(8, 15))
        for _ in range(55)
    ]

    # Floating reaction bubble tracks on left side (x_base, speed, phase, kind_idx)
    bubble_tracks = [
        (135, 78.0, 0.0, 0),
        (172, 92.0, 1.4, 1),
        (115, 68.0, 2.8, 0),
        (158, 84.0, 4.1, 2),
        (145, 74.0, 5.2, 1),
    ]

    # Dancer pose for Intro 3
    intro_dancer, _ = poses[("03_dancer", False)]
    outro_namaste, outro_shadow = poses[("01_namaste", False)]

    # Start FFmpeg encoding pipeline
    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", AUDIO_PATH,
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-ac", "2",
        "-shortest",
        "-movflags", "+faststart",
        OUT_VIDEO,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    # Timeline boundaries (in seconds)
    T_INTRO1_END = 8.0
    T_INTRO2_END = 15.5
    T_INTRO3_END = 23.48
    T_POSE_DUR = 25.0
    T_YOGA_END = T_INTRO3_END + len(POSE_SEQUENCE) * T_POSE_DUR  # 473.48s

    for f in range(TOTAL_FRAMES):
        t = f / FPS

        if t < T_INTRO1_END:
            # Intro 1: subtle zoom + sparkle
            zoom = 1.0 + 0.035 * (t / T_INTRO1_END)
            nw, nh = int(W * zoom), int(H * zoom)
            frame = intro1.resize((nw, nh), Image.Resampling.BILINEAR)
            lx, ty = (nw - W) // 2, (nh - H) // 2
            frame = frame.crop((lx, ty, lx + W, ty + H))
            if t < 0.6:
                black = Image.new("RGBA", (W, H), (255, 255, 255, 255))
                frame = blend_frames(black, frame, t / 0.6)
            elif t > T_INTRO1_END - 0.5:
                # Crossfade slightly into intro2
                nxt = intro2_bg.copy()
                gb_s = 0.96
                gb = gift_box.resize((int(gift_box.width * gb_s), int(gift_box.height * gb_s)), Image.Resampling.BILINEAR)
                nxt.alpha_composite(gb, ((W - gb.width) // 2, 145))
                frame = blend_frames(frame, nxt, (t - (T_INTRO1_END - 0.5)) / 0.5)

        elif t < T_INTRO2_END:
            # Intro 2: SURPRISE! Bouncing gift box
            lt = t - T_INTRO1_END
            frame = intro2_bg.copy()
            bounce = 1.0 + 0.045 * abs(math.sin(lt * math.pi / 0.484))
            tilt = 3.2 * math.sin(lt * 4.5)
            composite_scaled_center(frame, gift_box, W // 2, 625 - int(12 * abs(math.sin(lt * 4.0))),
                                    scale_x=bounce, scale_y=2.0 - bounce * 0.98 if bounce > 1.02 else bounce, angle=tilt)
            if t > T_INTRO2_END - 0.5:
                nxt = intro3_bg.copy()
                composite_scaled_center(nxt, intro_dancer, 950, 615, scale_x=1.0, scale_y=1.0)
                frame = blend_frames(frame, nxt, (t - (T_INTRO2_END - 0.5)) / 0.5)

        elif t < T_INTRO3_END:
            # Intro 3: LET'S START! + character + 3, 2, 1, HERE WE GO!
            lt = t - T_INTRO2_END
            frame = intro3_bg.copy()
            enter_t = min(1.0, lt / 0.6)
            e = ease_out_back(enter_t)
            cx = int(1200 - 250 * e)
            bob = math.sin(lt * 3.5) * 0.015
            composite_scaled_center(frame, intro_dancer, cx, 615, scale_x=1.0 - bob * 0.4, scale_y=1.0 + bob)

            # Synced countdown pop with song vocals around 20.8s..23.48s
            pop_key = None
            pop_lt = 0.0
            if 20.6 <= t < 21.35:
                pop_key, pop_lt = "3", t - 20.6
            elif 21.35 <= t < 22.0:
                pop_key, pop_lt = "2", t - 21.35
            elif 22.0 <= t < 22.65:
                pop_key, pop_lt = "1", t - 22.0
            elif 22.65 <= t < T_INTRO3_END:
                pop_key, pop_lt = "HERE WE GO!", t - 22.65
            if pop_key:
                sc = ease_out_back(min(1.0, pop_lt / 0.25))
                composite_scaled_center(frame, intro3_pops[pop_key], 395, 560, scale_x=sc, scale_y=sc)

        elif t < T_YOGA_END:
            # Main Yoga Routine (18 poses x 25s)
            yoga_t = t - T_INTRO3_END
            seg_idx = min(len(POSE_SEQUENCE) - 1, int(yoga_t // T_POSE_DUR))
            seg_t = yoga_t - seg_idx * T_POSE_DUR  # 0..25.0s

            pose_key, mirror, _ = POSE_SEQUENCE[seg_idx]
            pose_img, shadow_img = poses[(pose_key, mirror)]

            # Scene 1 for Round 1 (idx 0..8), Scene 2 for Round 2 (idx 9..17)
            frame = (scene1_bg if seg_idx < 9 else scene2_bg).copy()

            # Swaying moon in Scene 1
            if seg_idx < 9:
                moon_y = 25 + int(7 * math.sin(t * 1.4))
                frame.alpha_composite(moon, (1035, moon_y))

            # Floating reaction bubbles rising on left side
            for bx_base, spd, phase, kind_idx in bubble_tracks:
                y_pos = 540 - ((t * spd + phase * 85.0) % 340.0)
                prog = (540 - y_pos) / 340.0  # 0 at bottom -> 1 at top
                bx = int(bx_base + 18 * math.sin(t * 2.5 + phase))
                bub = bubbles[kind_idx]
                if prog > 0.72:
                    # Gentle fade at top
                    alpha_mul = max(0.0, (1.0 - prog) / 0.28)
                    b_copy = bub.copy()
                    a_ch = b_copy.getchannel("A").point(lambda v: int(v * alpha_mul))
                    b_copy.putalpha(a_ch)
                    frame.alpha_composite(b_copy, (bx, int(y_pos)))
                else:
                    frame.alpha_composite(bub, (bx, int(y_pos)))

            # Dancing heart mascots synced roughly to 124 BPM
            beat_phase = t * (124.0 / 60.0) * math.pi
            hl_y = 550 - int(8 * abs(math.sin(beat_phase)))
            hr_y = 515 - int(9 * abs(math.cos(beat_phase)))
            composite_scaled_center(frame, heart_l, 45 + heart_l.width // 2, hl_y + heart_l.height,
                                    angle=4.0 * math.sin(beat_phase))
            composite_scaled_center(frame, heart_r, 1085 + heart_r.width // 2, hr_y + heart_r.height,
                                    angle=-4.0 * math.sin(beat_phase))

            # Pose entrance / exit + gentle breathing motion
            enter_scale = ease_out_back(min(1.0, seg_t / 0.45)) if seg_t < 0.45 else 1.0
            exit_scale = max(0.0, (T_POSE_DUR - seg_t) / 0.22) if seg_t > T_POSE_DUR - 0.22 else 1.0
            breath = 1.0 + 0.013 * math.sin(seg_t * 2.2)
            sway_ang = 1.1 * math.sin(seg_t * 1.4) if seg_idx % 2 == 0 else 0.0

            sx = enter_scale * exit_scale * (1.0 - (breath - 1.0) * 0.35)
            sy = enter_scale * exit_scale * breath

            # Ground shadow on yoga mat (mat surface around y=618)
            sh_sc = max(0.2, enter_scale * exit_scale)
            composite_scaled_center(frame, shadow_img, W // 2, 628, scale_x=sh_sc, scale_y=sh_sc)
            composite_scaled_center(frame, pose_img, W // 2, 616, scale_x=sx, scale_y=sy, angle=sway_ang)

            # Countdown cloud top-left (25 -> 1)
            sec_left = max(1, min(25, int(math.ceil(T_POSE_DUR - seg_t))))
            frac = (T_POSE_DUR - seg_t) % 1.0
            pop_c = 1.0 + 0.04 * max(0.0, (frac - 0.78) / 0.22)
            composite_scaled_center(frame, timer_clouds[sec_left], 178, 228, scale_x=pop_c, scale_y=pop_c)

            # Pose label pill top-center
            pill = label_pills[seg_idx]
            frame.alpha_composite(pill, ((W - pill.width) // 2, 22))

            # Crossfade briefly into Scene 2 at Round 2 boundary (seg_idx 8 -> 9)
            if seg_idx == 8 and seg_t > T_POSE_DUR - 0.5:
                alpha_r2 = (seg_t - (T_POSE_DUR - 0.5)) / 0.5
                frame = blend_frames(frame, scene2_bg, alpha_r2 * 0.5)

        else:
            # Outro (7:53.48 -> 8:00.0): GREAT JOB + confetti + smooth fade out
            lt = t - T_YOGA_END
            frame = outro_bg.copy()
            # Falling confetti
            dc = ImageDraw.Draw(frame)
            for cx0, cy0, spd, col, sz in confetti:
                cy = (cy0 + lt * spd) % (H + 40) - 20
                cx = cx0 + 18 * math.sin(lt * 3.0 + cy0)
                dc.rectangle([cx, cy, cx + sz, cy + sz * 0.6], fill=col)

            composite_scaled_center(frame, outro_shadow, W // 2, 628)
            breath = 1.0 + 0.015 * math.sin(lt * 3.0)
            composite_scaled_center(frame, outro_namaste, W // 2, 616, scale_x=1.0, scale_y=breath)
            pop_b = ease_out_back(min(1.0, lt / 0.5))
            composite_scaled_center(frame, outro_banner, W // 2, 215, scale_x=pop_b, scale_y=pop_b)

            if t > TOTAL_SECONDS - 2.0:
                fade_alpha = (t - (TOTAL_SECONDS - 2.0)) / 2.0
                black = Image.new("RGBA", (W, H), (255, 255, 255, 255))
                frame = blend_frames(frame, black, fade_alpha)

        proc.stdin.write(frame.convert("RGB").tobytes())

        if f % 1800 == 0 and f > 0:
            print(f"Rendered {f}/{TOTAL_FRAMES} frames ({f * 100 // TOTAL_FRAMES}%)", flush=True)

    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace")
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed with code {ret}:\n{err}")
    print("DONE! Video saved to:", OUT_VIDEO)


if __name__ == "__main__":
    main()
