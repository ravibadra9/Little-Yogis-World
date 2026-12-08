import math
import os
import random
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SCRATCH = r"C:\Users\admin\.gemini\antigravity\brain\9bde179e-1811-4795-9a88-040af7069279\scratch"
ASSETS_DIR = os.path.join(SCRATCH, "assets")
POSES_20 = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_20_More_Poses"
POSES_9 = os.path.join(SCRATCH, "poses")
BGM_LOOP = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_BGM\BGM_01_Energetic\bgm01_8min_loop.mp3"
VO_DIR = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_VoicePack"
OUT_MP4 = r"C:\Users\admin\Documents\Yoga Kids\Little_Yogis_World_GUI_Options\Little_Yogis_World_Transitions_Emojis_Demo.mp4"

W, H = 1280, 720
FPS = 30
S = 2

FONT_SHOW = r"C:\Windows\Fonts\SHOWG.TTF"
FONT_COMIC = r"C:\Windows\Fonts\comicbd.ttf"
FONT_GEORG = r"C:\Windows\Fonts\georgiab.ttf"
FONT_SEGOE = r"C:\Windows\Fonts\segoeuib.ttf"


def build_emoji_sprites():
    """Build crisp glossy floating reaction emojis: smile, heart-eyes, laugh, thumbs-up, pink heart, star."""
    edir = os.path.join(ASSETS_DIR, "emojis")
    os.makedirs(edir, exist_ok=True)
    bw = 58

    def save_sp(im, name):
        im.resize((bw, bw), Image.Resampling.LANCZOS).save(os.path.join(edir, f"{name}.png"))

    # 1. Yellow Smiling Emoji
    im = Image.new("RGBA", (bw * S, bw * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = (bw // 2) * S
    r = 24 * S
    d.ellipse([c - r, c - r, c + r, c + r], fill=(255, 212, 55, 245), outline=(235, 165, 20, 255), width=3 * S)
    d.ellipse([c - 10 * S, c - 9 * S, c - 5 * S, c - 3 * S], fill=(60, 35, 15))
    d.ellipse([c + 5 * S, c - 9 * S, c + 10 * S, c - 3 * S], fill=(60, 35, 15))
    d.arc([c - 12 * S, c - 2 * S, c + 12 * S, c + 15 * S], 15, 165, fill=(60, 35, 15), width=4 * S)
    d.ellipse([c - 16 * S, c + 2 * S, c - 10 * S, c + 7 * S], fill=(255, 120, 120, 175))
    d.ellipse([c + 10 * S, c + 2 * S, c + 16 * S, c + 7 * S], fill=(255, 120, 120, 175))
    save_sp(im, "emoji_smile")

    # 2. Yellow Laughing / Grinning Emoji
    im = Image.new("RGBA", (bw * S, bw * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([c - r, c - r, c + r, c + r], fill=(255, 212, 55, 245), outline=(235, 165, 20, 255), width=3 * S)
    d.arc([c - 13 * S, c - 11 * S, c - 4 * S, c - 3 * S], 190, 350, fill=(60, 35, 15), width=3 * S)
    d.arc([c + 4 * S, c - 11 * S, c + 13 * S, c - 3 * S], 190, 350, fill=(60, 35, 15), width=3 * S)
    d.chord([c - 13 * S, c - 1 * S, c + 13 * S, c + 16 * S], 0, 180, fill=(255, 255, 255), outline=(60, 35, 15), width=2 * S)
    save_sp(im, "emoji_laugh")

    # 3. Yellow Heart-Eyes Emoji
    im = Image.new("RGBA", (bw * S, bw * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([c - r, c - r, c + r, c + r], fill=(255, 212, 55, 245), outline=(235, 165, 20, 255), width=3 * S)
    for ex in [c - 9 * S, c + 9 * S]:
        d.ellipse([ex - 5 * S, c - 10 * S, ex + 1 * S, c - 4 * S], fill=(240, 45, 95))
        d.ellipse([ex - 1 * S, c - 10 * S, ex + 5 * S, c - 4 * S], fill=(240, 45, 95))
        d.polygon([(ex - 5 * S, c - 6 * S), (ex + 5 * S, c - 6 * S), (ex, c + 1 * S)], fill=(240, 45, 95))
    d.arc([c - 11 * S, c + 1 * S, c + 11 * S, c + 15 * S], 15, 165, fill=(60, 35, 15), width=3 * S)
    save_sp(im, "emoji_heart_eyes")

    # Load existing heart, like, star bubbles too
    return [
        Image.open(os.path.join(edir, "emoji_smile.png")).convert("RGBA"),
        Image.open(os.path.join(edir, "emoji_laugh.png")).convert("RGBA"),
        Image.open(os.path.join(edir, "emoji_heart_eyes.png")).convert("RGBA"),
        Image.open(os.path.join(ASSETS_DIR, "bubble_heart.png")).convert("RGBA"),
        Image.open(os.path.join(ASSETS_DIR, "bubble_like.png")).convert("RGBA"),
        Image.open(os.path.join(ASSETS_DIR, "bubble_star.png")).convert("RGBA"),
    ]


def ground_pose_on_mat(pose_path, mat_cx=640, mat_y=612):
    """Smart Mat Grounding: body-proportion scale + bottom contact X-centroid + contact-shape shadow."""
    im = Image.open(pose_path).convert("RGBA")
    w, h = im.size
    ratio = h / max(1, w)
    if ratio >= 1.25:
        # Standing / Tall
        max_h, max_w = 420, 420
    elif ratio >= 0.85:
        # Seated / Kneeling
        max_h, max_w = 345, 420
    else:
        # Horizontal / Floor / Wide Split
        max_h, max_w = 275, 510

    im.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
    arr = np.array(im)
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 40)
    if len(ys) == 0:
        return im, Image.new("RGBA", (180, 30), (0, 0, 0, 0)), im.width // 2, im.height

    y_max = int(ys.max())
    # Bottom 10% contact pixels -> X centroid + contact shadow silhouette
    bot_thresh = y_max - max(12, int(im.height * 0.10))
    bot_mask = (alpha > 40) & (np.arange(im.height)[:, None] >= bot_thresh)
    bys, bxs = np.where(bot_mask)
    contact_cx = int(np.mean(bxs)) if len(bxs) > 0 else im.width // 2

    # Build contact-shape shadow
    sh_w = max(140, int((bxs.max() - bxs.min() + 70) if len(bxs) > 0 else im.width * 0.7))
    sh = Image.new("RGBA", (sh_w, 34), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([6, 4, sh_w - 6, 30], fill=(90, 30, 115, 72))
    sh = sh.filter(ImageFilter.GaussianBlur(7))

    return im, sh, contact_cx, y_max


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * ((t - 1) ** 3) + c1 * ((t - 1) ** 2)


def ease_in_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return c3 * (t ** 3) - c1 * (t ** 2)


def apply_pose_transition(seg_t, dur, enter_kind, exit_kind):
    """Return (dx, dy, scale_x, scale_y, angle, alpha_mul, sparkle_ring_r)."""
    enter_d = 0.65
    exit_d = 0.50
    dx, dy, sx, sy, ang, amul, ring_r = 0, 0, 1.0, 1.0, 0.0, 1.0, 0.0

    if seg_t < enter_d:
        p = seg_t / enter_d
        eb = ease_out_back(p)
        if enter_kind == "slide_left":
            dx = int(-520 * (1.0 - eb))
            ang = 8.0 * (1.0 - p)
            amul = min(1.0, p * 2.2)
        elif enter_kind == "slide_right":
            dx = int(520 * (1.0 - eb))
            ang = -8.0 * (1.0 - p)
            amul = min(1.0, p * 2.2)
        elif enter_kind == "drop_bounce":
            dy = int(-380 * (1.0 - eb))
            sx = 1.0 + 0.12 * math.sin(p * math.pi)
            sy = 1.0 - 0.10 * math.sin(p * math.pi)
            amul = min(1.0, p * 2.5)
        elif enter_kind == "zoom_sparkle":
            sx = sy = max(0.08, eb)
            ring_r = 260 * p
            amul = min(1.0, p * 2.5)
        elif enter_kind == "spin_pop":
            sx = sy = max(0.08, eb)
            ang = -18.0 * (1.0 - p)
            amul = min(1.0, p * 2.5)
        else:  # pop
            sx = sy = max(0.08, eb)
            amul = min(1.0, p * 2.5)

    elif seg_t > dur - exit_d:
        p = (seg_t - (dur - exit_d)) / exit_d  # 0 -> 1
        ei = max(0.0, ease_in_back(p))
        if exit_kind == "slide_right":
            dx = int(560 * (p ** 2))
            ang = -9.0 * p
            amul = max(0.0, 1.0 - p * 1.1)
        elif exit_kind == "slide_left":
            dx = int(-560 * (p ** 2))
            ang = 9.0 * p
            amul = max(0.0, 1.0 - p * 1.1)
        elif exit_kind == "float_up":
            dy = int(-320 * (p ** 2))
            amul = max(0.0, 1.0 - p * 1.15)
        elif exit_kind == "spin_shrink":
            sx = sy = max(0.05, 1.0 - p * 0.92)
            ang = 20.0 * p
            amul = max(0.0, 1.0 - p)
        else:  # shrink_pop
            sx = sy = max(0.05, 1.0 - max(0.0, ei))
            amul = max(0.0, 1.0 - p)

    return dx, dy, sx, sy, ang, amul, ring_r


def main():
    os.makedirs(os.path.dirname(OUT_MP4), exist_ok=True)
    emoji_sprites = build_emoji_sprites()

    # Build 47-second ducked audio (Intro 0..18.8s + Cue + Pose Callouts over BGM_01)
    audio_mix = os.path.join(SCRATCH, "demo_47s_mix.mp3")
    intro_vo = os.path.join(VO_DIR, "01_Intros", "INTRO_01_Main_Energy.mp3")
    p1_vo = os.path.join(VO_DIR, "05_Pose_Callouts", "POSE_09_Cobra.mp3")
    p2_vo = os.path.join(VO_DIR, "05_Pose_Callouts", "POSE_15_Wheel.mp3")  # Wait let's use Warrior!
    p2_vo = os.path.join(VO_DIR, "05_Pose_Callouts", "POSE_05_Warrior.mp3")
    p3_vo = os.path.join(VO_DIR, "05_Pose_Callouts", "POSE_07_Star.mp3")
    cue_vo = os.path.join(VO_DIR, "02_Cues", "CUE_04_Nice_Balance.mp3")
    trans_vo = os.path.join(VO_DIR, "03_Transitions", "TRANS_02_321_Next_Pose.mp3")

    subprocess.run([
        "ffmpeg", "-y",
        "-i", BGM_LOOP,
        "-i", intro_vo,
        "-i", p1_vo,
        "-i", cue_vo,
        "-i", p2_vo,
        "-i", trans_vo,
        "-i", p3_vo,
        "-filter_complex",
        "[0:a]atrim=0:47.0,asetpts=PTS-STARTPTS,volume=0.80[bgm];"
        "[1:a]adelay=800|800[v1];"
        "[2:a]adelay=19200|19200[v2];"
        "[3:a]adelay=23500|23500[v3];"
        "[4:a]adelay=28700|28700[v4];"
        "[5:a]adelay=33000|33000[v5];"
        "[6:a]adelay=38500|38500[v6];"
        "[v1][v2][v3][v4][v5][v6]amix=inputs=6:duration=longest:normalize=0,apad=whole_dur=47.0[vo];"
        "[vo]asplit=2[vo_sc][vo_mix];"
        "[bgm][vo_sc]sidechaincompress=threshold=0.02:ratio=4:attack=30:release=350[bgmd];"
        "[bgmd][vo_mix]amix=inputs=2:duration=first:normalize=0,afade=t=out:st=44.5:d=2.5[out]",
        "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "192k", audio_mix, "-loglevel", "error"
    ], check=True)

    # Load backgrounds & UI
    intro1 = Image.open(os.path.join(ASSETS_DIR, "intro_1_welcome.png")).convert("RGBA")
    intro2_bg = Image.open(os.path.join(ASSETS_DIR, "intro_2_surprise_bg.png")).convert("RGBA")
    gift_box = Image.open(os.path.join(ASSETS_DIR, "gift_box.png")).convert("RGBA")
    intro3_bg = Image.open(os.path.join(ASSETS_DIR, "intro_3_letsstart_bg.png")).convert("RGBA")
    scene1_bg = Image.open(os.path.join(ASSETS_DIR, "scene1_bg.png")).convert("RGBA")
    moon = Image.open(os.path.join(ASSETS_DIR, "moon_sticker.png")).convert("RGBA")
    heart_l = Image.open(os.path.join(ASSETS_DIR, "heart_left.png")).convert("RGBA")
    heart_r = Image.open(os.path.join(ASSETS_DIR, "heart_right.png")).convert("RGBA")
    cloud_base = Image.open(os.path.join(ASSETS_DIR, "timer_cloud.png")).convert("RGBA")

    # Pre-render countdown clouds 1..9
    f_num = ImageFont.truetype(FONT_GEORG, 112)
    clouds = {}
    for n in range(1, 10):
        c = cloud_base.copy()
        ImageDraw.Draw(c).text((c.width // 2, c.height // 2 - 8), str(n), fill=(255, 235, 95),
                               stroke_width=4, stroke_fill=(85, 30, 65), font=f_num, anchor="mm")
        clouds[n] = c

    # Demo 3 showcase poses from the 20 new poses (all grounded on mat!)
    demo_poses = [
        ("Cobra Pose",      os.path.join(POSES_20, "01_cobra_pose.png"),   "drop_bounce",  "slide_right"),
        ("Warrior II Pose", os.path.join(POSES_20, "15_warrior_two.png"),  "slide_left",   "spin_shrink"),
        ("Star Pose",       os.path.join(POSES_20, "17_star_pose.png"),    "zoom_sparkle", "float_up"),
    ]
    grounded = []
    for title, path, en, ex in demo_poses:
        p_im, sh_im, cx_off, y_bot = ground_pose_on_mat(path)
        pill = Image.new("RGBA", (420, 56), (0, 0, 0, 0))
        dp = ImageDraw.Draw(pill)
        dp.rounded_rectangle([4, 4, 416, 52], radius=24, fill=(255, 255, 255, 230), outline=(255, 95, 170, 255), width=3)
        dp.text((210, 28), title, fill=(165, 25, 110), font=ImageFont.truetype(FONT_COMIC, 26), anchor="mm")
        grounded.append((title, p_im, sh_im, cx_off, y_bot, pill, en, ex))

    # Intro 3 pops
    f_cd, f_go = ImageFont.truetype(FONT_SHOW, 130), ImageFont.truetype(FONT_SHOW, 78)
    pops = {}
    for lbl, fnt, col in [("3", f_cd, (255, 240, 80)), ("2", f_cd, (125, 245, 255)), ("1", f_cd, (255, 110, 180)), ("LET'S GO!", f_go, (255, 240, 80))]:
        sp = Image.new("RGBA", (540, 180), (0, 0, 0, 0))
        ImageDraw.Draw(sp).text((270, 90), lbl, fill=col, stroke_width=7, stroke_fill=(65, 35, 150), font=fnt, anchor="mm")
        pops[lbl] = sp

    dancer_intro, _, _, _ = ground_pose_on_mat(os.path.join(POSES_9, "03_dancer.png"))

    # Floating emoji streams on BOTH left and right sides!
    rng = random.Random(321)
    emoji_streams = []
    for side_x in [78, 118, 155, 1105, 1148, 1190]:
        for k in range(2):
            emoji_streams.append((
                side_x,
                rng.uniform(68.0, 108.0),
                rng.uniform(0.0, 5.0),
                rng.randrange(len(emoji_sprites)),
                rng.uniform(0.75, 1.05),
            ))

    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", audio_mix,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", "-shortest", OUT_MP4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    total_frames = int(47.0 * FPS)
    T_I1, T_I2, T_I3 = 6.5, 12.5, 18.8
    SEG_DUR = 9.4  # 3 x 9.4s = 28.2s -> 47.0s

    for f in range(total_frames):
        t = f / FPS
        if t < T_I1:
            zoom = 1.0 + 0.03 * (t / T_I1)
            nw, nh = int(W * zoom), int(H * zoom)
            frame = intro1.resize((nw, nh), Image.Resampling.BILINEAR).crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))
        elif t < T_I2:
            lt = t - T_I1
            frame = intro2_bg.copy()
            b = 1.0 + 0.045 * abs(math.sin(lt * math.pi / 0.48))
            gb = gift_box.resize((int(gift_box.width * b), int(gift_box.height * b)), Image.Resampling.BILINEAR)
            gb = gb.rotate(3.0 * math.sin(lt * 4.5), resample=Image.Resampling.BILINEAR, expand=True)
            frame.alpha_composite(gb, (W // 2 - gb.width // 2, 625 - int(12 * abs(math.sin(lt * 4.0))) - gb.height))
        elif t < T_I3:
            lt = t - T_I2
            frame = intro3_bg.copy()
            e = ease_out_back(min(1.0, lt / 0.55))
            frame.alpha_composite(dancer_intro, (int(1180 - 230 * e) - dancer_intro.width // 2, 615 - dancer_intro.height))
            pk = None
            if 15.2 <= t < 16.0: pk, pl = "3", t - 15.2
            elif 16.0 <= t < 16.8: pk, pl = "2", t - 16.0
            elif 16.8 <= t < 17.6: pk, pl = "1", t - 16.8
            elif 17.6 <= t < T_I3: pk, pl = "LET'S GO!", t - 17.6
            if pk:
                sc = max(0.1, ease_out_back(min(1.0, pl / 0.25)))
                sp = pops[pk].resize((max(2, int(pops[pk].width * sc)), max(2, int(pops[pk].height * sc))), Image.Resampling.BILINEAR)
                frame.alpha_composite(sp, (395 - sp.width // 2, 490 - sp.height // 2))
        else:
            yt = t - T_I3
            sidx = min(2, int(yt // SEG_DUR))
            st = yt - sidx * SEG_DUR
            title, p_im, sh_im, cx_off, y_bot, pill, en_k, ex_k = grounded[sidx]

            frame = scene1_bg.copy()
            frame.alpha_composite(moon, (1035, 25 + int(7 * math.sin(t * 1.4))))

            # Floating competitor-style emojis (left & right streams)
            for bx0, spd, ph, kidx, sc in emoji_streams:
                y_pos = 560 - ((t * spd + ph * 95.0) % 410.0)
                prog = (560 - y_pos) / 410.0
                bx = int(bx0 + 18 * math.sin(t * 2.4 + ph))
                sp = emoji_sprites[kidx]
                if abs(sc - 1.0) > 0.03:
                    sp = sp.resize((int(sp.width * sc), int(sp.height * sc)), Image.Resampling.BILINEAR)
                else:
                    sp = sp.copy()
                if prog > 0.72:
                    mul = max(0.0, (1.0 - prog) / 0.28)
                    sp.putalpha(sp.getchannel("A").point(lambda v: int(v * mul)))
                if 0 <= bx < W - sp.width and 0 <= int(y_pos) < H - sp.height:
                    frame.alpha_composite(sp, (bx, int(y_pos)))

            # Dancing heart mascots
            bp = t * (124.0 / 60.0) * math.pi
            frame.alpha_composite(heart_l, (45, 550 - int(8 * abs(math.sin(bp)))))
            frame.alpha_composite(heart_r, (1085, 515 - int(9 * abs(math.cos(bp)))))

            # Random Enter & Exit Transition + Live Breathing
            dx, dy, sx, sy, ang, amul, ring_r = apply_pose_transition(st, SEG_DUR, en_k, ex_k)
            breath = 1.0 + 0.013 * math.sin(st * 2.3)
            sx_f = sx * (1.0 - (breath - 1.0) * 0.35)
            sy_f = sy * breath

            # Sparkle burst ring during zoom_sparkle enter!
            if ring_r > 5:
                ov = Image.new("RGBA", frame.size, (0, 0, 0, 0))
                alpha_r = int(200 * max(0.0, 1.0 - ring_r / 260.0))
                ImageDraw.Draw(ov).ellipse([640 - ring_r, 450 - ring_r, 640 + ring_r, 450 + ring_r],
                                           outline=(255, 240, 110, alpha_r), width=8)
                frame.alpha_composite(ov)

            # Contact shadow anchored on mat
            sh_sc = max(0.2, min(1.1, sx))
            sh_r = sh_im.resize((max(4, int(sh_im.width * sh_sc)), max(4, int(sh_im.height * sh_sc))), Image.Resampling.BILINEAR)
            if amul < 0.99:
                sh_r.putalpha(sh_r.getchannel("A").point(lambda v: int(v * amul)))
            sh_x = max(0, min(W - sh_r.width, 640 + dx - sh_r.width // 2))
            frame.alpha_composite(sh_r, (sh_x, 616 - sh_r.height // 2))

            # Pose transform + smart mat contact placement
            pw, ph = max(4, int(p_im.width * sx_f)), max(4, int(p_im.height * sy_f))
            p_cur = p_im.resize((pw, ph), Image.Resampling.BILINEAR)
            if abs(ang) > 0.2:
                p_cur = p_cur.rotate(ang, resample=Image.Resampling.BILINEAR, expand=True)
            if amul < 0.99:
                p_cur.putalpha(p_cur.getchannel("A").point(lambda v: int(v * amul)))

            # Anchor bottom-contact point cleanly on mat (640 + dx, 614 + dy)
            px = int(640 + dx - (cx_off / p_im.width) * p_cur.width)
            py = int(614 + dy - p_cur.height * (y_bot / p_im.height))
            # Safe paste allowing partial off-screen during slide-in/out!
            frame.paste(p_cur, (px, py), p_cur)

            sec_left = max(1, min(9, int(math.ceil(SEG_DUR - st))))
            frame.alpha_composite(clouds[sec_left], (25, 22))
            frame.alpha_composite(pill, ((W - pill.width) // 2, 22))

        proc.stdin.write(frame.convert("RGB").tobytes())

    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace")
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg failed: {err}")
    print("Demo rendered successfully:", OUT_MP4)


if __name__ == "__main__":
    main()
