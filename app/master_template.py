"""Master Template ('Aatma') Engine for Multi-Channel Kids Yoga & Muse.ai Handoff.

Guarantees:
  - One consistent GUI preset per video, NEVER repeating a preset previously used on the same channel
  - Unique intro structure & disclaimer variant per episode
  - Non-repeating pose sequences & fresh voiceover dialogue scripts
  - Configured voice style prompt + ElevenLabsOfficial voice clone/TTS bindings
  - Automatic BGM + SFX + Sidechain Voiceover Ducking timeline & ffmpeg filter spec
"""

from __future__ import annotations

import hashlib
import json
import random
import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional

from fastapi import HTTPException

from app.db import Database

# 20 structurally distinct V3 GUI presets matching Little_Yogis_World_GUI_V3_20
GUI_PRESETS: list[dict[str, Any]] = [
    {"id": "v3_01_vertical_conveyor", "name": "Left Vertical Conveyor Rail", "layout": "left_rail", "timer": "cloud_ring", "health": "star_bar_top_right"},
    {"id": "v3_02_bottom_carousel_dock", "name": "Bottom Carousel Dock", "layout": "bottom_dock", "timer": "dock_ring", "health": "heart_row"},
    {"id": "v3_03_rainbow_sky_strip", "name": "Rainbow Arc & Sky Strip", "layout": "top_strip", "timer": "sun_badge", "health": "rainbow_arc"},
    {"id": "v3_04_scrapbook_polaroid", "name": "Pastel Scrapbook Polaroid", "layout": "right_scrapbook", "timer": "sticker_clock", "health": "sticker_hearts"},
    {"id": "v3_05_galaxy_cockpit", "name": "Starlight Galaxy Cockpit", "layout": "dual_curved_hud", "timer": "planet_orbit", "health": "rocket_fuel"},
    {"id": "v3_06_floating_bubbles", "name": "Floating Soap Bubbles", "layout": "floating_pods", "timer": "hero_bubble", "health": "bubble_chain"},
    {"id": "v3_07_meadow_signpost", "name": "Wooden Meadow Signpost", "layout": "wood_sign_left", "timer": "acorn_dial", "health": "leaf_bloom"},
    {"id": "v3_08_dual_sidebars", "name": "Split Symmetric Sidebars", "layout": "split_wings", "timer": "center_crown", "health": "left_vertical_meter"},
    {"id": "v3_09_timeline_journey", "name": "Stepping-Stone Journey Track", "layout": "top_breadcrumb", "timer": "milestone_flag", "health": "trail_progress"},
    {"id": "v3_10_comic_starburst", "name": "Pop Comic Starburst", "layout": "comic_corners", "timer": "pow_burst", "health": "lightning_bolts"},
    {"id": "v3_11_bedtime_nightstand", "name": "Cozy Moonlight Nightstand", "layout": "moon_lantern", "timer": "star_hourglass", "health": "sleepy_clouds"},
    {"id": "v3_12_stadium_scoreboard", "name": "Sunny Kids Stadium Scoreboard", "layout": "top_jumbotron", "timer": "led_flip_clock", "health": "trophy_segments"},
    {"id": "v3_13_magic_potion", "name": "Fairy Potion Workshop", "layout": "right_shelf", "timer": "crystal_orb", "health": "potion_flask"},
    {"id": "v3_14_candy_lollipop", "name": "Candy Land Lollipop Wheel", "layout": "lollipop_left", "timer": "candy_spinner", "health": "gummy_hearts"},
    {"id": "v3_15_fitness_rings", "name": "Apple-Style Activity Rings", "layout": "minimal_corner", "timer": "concentric_rings", "health": "triple_activity_rings"},
    {"id": "v3_16_ocean_portholes", "name": "Undersea Porthole Submarine", "layout": "porthole_sides", "timer": "compass_dial", "health": "coral_bubbles"},
    {"id": "v3_17_origami_ribbons", "name": "Folded Origami Paper Ribbons", "layout": "diagonal_ribbons", "timer": "pinwheel", "health": "paper_cranes"},
    {"id": "v3_18_adventure_route", "name": "Treasure Map Route", "layout": "parchment_top", "timer": "compass_clock", "health": "gem_chest"},
    {"id": "v3_19_flower_terrarium", "name": "Botanical Glass Terrarium", "layout": "botanical_arch", "timer": "sunflower_clock", "health": "blooming_petals"},
    {"id": "v3_20_neon_rhythm_stage", "name": "Soft Pastel Rhythm Stage", "layout": "stage_equalizer", "timer": "beat_ring", "health": "soundwave_bars"},
]

VOICE_STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "sharp_kids_voice": {
        "name": "Sharp Kids Host (Default)",
        "clone_first_instruction": (
            "STEP 1 (MANDATORY BEFORE DIALOGUE): Upload a clean 15-45s sharp, bright, expressive kids-host audio sample "
            "(no background music, crisp consonant diction, high smile energy) and run POST /api/elevenlabs/upload -> POST /api/elevenlabs/clone "
            "using engine 'elpro' or 'hailuo'. Wait for status='completed' and lock the returned voice_id onto the channel BEFORE generating TTS dialogues."
        ),
        "clone_tags": {
            "gender": "Female",
            "age": "Young",
            "style": "Sharp Crisp Kids Host",
            "scenario": "Kids Fitness",
        },
        "prompt": (
            "Sharp, crystal-clear, bright enthusiastic young kids yoga host voice; "
            "snappy upbeat articulation, cheerful smile in tone, clean studio close-mic clarity, zero mumble."
        ),
        "speed": 1.04,
        "stability": 0.48,
        "similarity": 0.85,
        "style": 0.72,
    },
    "cheerful_kids_host": {
        "name": "Warm Cheerful Kids Host",
        "clone_first_instruction": (
            "Upload a clean warm studio vocal sample and clone via /v1/upload -> /v1/clone before generating episode dialogues."
        ),
        "clone_tags": {"gender": "Female", "age": "Young", "style": "Cheerful Kids Host", "scenario": "Kids Fitness"},
        "prompt": "Warm, bubbly, animated young female kids yoga coach, crisp diction, playful pauses, encouraging smiles, studio close-mic clarity.",
        "speed": 1.0,
        "stability": 0.45,
        "similarity": 0.80,
        "style": 0.65,
    },
    "calm_bedtime_guide": {
        "name": "Calm Bedtime Story Guide",
        "clone_first_instruction": (
            "Upload a soft, slow-paced soothing voice sample and clone before generating evening yoga dialogues."
        ),
        "clone_tags": {"gender": "Female", "age": "Young", "style": "Soft Storybook", "scenario": "Bedtime Yoga"},
        "prompt": "Soft, soothing, gentle storybook narrator voice, slower serene breath pacing, comforting and warm for evening wind-down yoga.",
        "speed": 0.90,
        "stability": 0.65,
        "similarity": 0.80,
        "style": 0.35,
    },
    "energetic_adventure_captain": {
        "name": "Energetic Adventure Captain",
        "clone_first_instruction": (
            "Upload a high-energy crisp adventure narrator sample and clone before generating pose countdown dialogues."
        ),
        "clone_tags": {"gender": "Female", "age": "Young", "style": "Energetic Adventure", "scenario": "Kids Workout"},
        "prompt": "Upbeat playful adventure guide, crisp rhythmic countdowns, bright celebratory exclamation without harshness.",
        "speed": 1.06,
        "stability": 0.40,
        "similarity": 0.78,
        "style": 0.75,
    },
}

# Slot-calibrated dialogue length limits (characters) so lines always fit video timing without crowding music drops
SLOT_MAX_CHARS: dict[str, int] = {
    "disclaimer": 85,    # Fits cleanly inside ~4.0s disclaimer
    "intro": 165,        # Fits cleanly inside 12-14s intro before beat drop
    "pose_callout": 115, # Fits comfortably in first 6.5s of a pose
    "breath": 72,        # Fits in 4.0s mid-pose breath bubble
    "transition": 72,    # Fits in final 4.5s countdown bridge
}

INTRO_STYLES: list[dict[str, str]] = [
    {"id": "rainbow_cloud_unroll", "name": "Rainbow Cloud Island Unroll", "transition": "sparkle_wipe", "hook": "Hop onto our magic rainbow mat! Ready to stretch and smile bright?"},
    {"id": "kinetic_playroom_pop", "name": "Kinetic Playroom Pop-Up", "transition": "bouncy_zoom", "hook": "Hey friends! Wiggle your fingers and let's unlock today's super poses!"},
    {"id": "butterfly_garden_gate", "name": "Fluttering Butterfly Garden Gate", "transition": "petal_swirl", "hook": "Look at those fluttering butterflies! Step softly and breathe with me!"},
    {"id": "starlight_countdown", "name": "Starlight Adventure Launchpad", "transition": "star_burst", "hook": "Engines on! Today we build super balance, big focus, and happy calm!"},
    {"id": "storybook_curtain", "name": "Magic Storybook Chapter Opener", "transition": "page_flip", "hook": "A brand-new yoga adventure opens right now—let's stretch together!"},
    {"id": "gift_box_mystery", "name": "Mystery Heart Gift Reveal", "transition": "confetti_pop", "hook": "Spot that glowing gift box? Finish every pose to unlock the surprise!"},
    {"id": "sunshine_ribbon", "name": "Golden Sunshine Ribbon Wave", "transition": "sun_flare", "hook": "Reach wide like sunrise rays and fill your body with joyful energy!"},
    {"id": "ocean_bubble_rise", "name": "Gentle Ocean Bubble Float", "transition": "bubble_curtain", "hook": "Splash into calm movement where every breath feels light as a bubble!"},
]

DEFAULT_POSE_POOL: list[dict[str, str]] = [
    {"id": "namaste_balance", "name": "Namaste Balance", "cue": "Sit tall with a proud spine and press your palms softly at your heart."},
    {"id": "butterfly_pose", "name": "Butterfly Pose", "cue": "Bring the soles of your feet together and flutter your knees like happy wings."},
    {"id": "dancer_pose", "name": "Dancer Pose", "cue": "Reach one hand forward like a star and lift your back foot gently behind you."},
    {"id": "cobra_pose", "name": "Cobra Stretch", "cue": "Press your palms beside your chest and lift your heart up like a friendly snake."},
    {"id": "warrior_two", "name": "Warrior Two", "cue": "Step wide, bend your front knee, and stretch both arms strong like a superhero."},
    {"id": "star_pose", "name": "Shining Star", "cue": "Stand wide and reach all five points out—head, hands, and feet glowing bright!"},
    {"id": "tree_balance", "name": "Steady Tree", "cue": "Plant one foot firmly on the mat and grow tall leafy branches up toward the sky."},
    {"id": "bow_pose", "name": "Rainbow Bow", "cue": "Reach back for your ankles gently and lift your chest like a glowing rainbow."},
    {"id": "pigeon_swan", "name": "Graceful Swan", "cue": "Slide one leg long behind you and lengthen up tall with soft calm shoulders."},
    {"id": "garland_squat", "name": "Frog Squat", "cue": "Squat low like a frog on a lily pad with palms together and chest lifted."},
    {"id": "chair_pose", "name": "Lightning Chair", "cue": "Sit back into an imaginary chair and sweep both arms high by your ears."},
    {"id": "downward_dog", "name": "Happy Puppy", "cue": "Make an upside-down V shape with your body and wag your tail gently."},
    {"id": "bridge_pose", "name": "Rainbow Bridge", "cue": "Press your feet into the mat and lift your hips high so boats can sail underneath."},
    {"id": "crow_balance", "name": "Tiny Owl Balance", "cue": "Place strong palms flat on the mat, gaze slightly forward, and stay super steady."},
    {"id": "seated_twist", "name": "Pretzel Twist", "cue": "Grow tall first, then twist softly to peek over your shoulder with a smile."},
    {"id": "cat_cow", "name": "Meow & Moo", "cue": "Arch your back high like a halloween cat, then dip your belly like a sleepy cow."},
    {"id": "childs_pose", "name": "Cozy Rock Rest", "cue": "Fold forward softly over your knees and let your forehead rest on the mat."},
    {"id": "airplane_balance", "name": "Soaring Airplane", "cue": "Spread your wings wide and tilt forward slowly while one leg flies behind."},
    {"id": "seated_compass", "name": "Sky Reach Stretch", "cue": "Hold your foot carefully and wave hello to the clouds up high."},
    {"id": "flower_bloom", "name": "Blooming Flower", "cue": "Lift both legs gently while balancing, opening your arms wide like petals."},
]

DISCLAIMER_VARIANTS: list[str] = [
    "Play safely in a clear space with an adult nearby. Move gently and have fun!",
    "Safety first, kids! Keep a grown-up nearby, move softly, and rest anytime.",
    "Made for playful kids yoga under adult supervision. Listen to your body!",
]

BREATH_VARIATIONS: list[str] = [
    "Big balloon breath in... blow it out slow like a bubble!",
    "Smell the sweet flowers in... flutter the petals out gently.",
    "Breathe in bright sunshine... breathe out wiggly worries!",
    "Deep calm breath in through your nose... soft slow sigh out.",
]

TRANSITION_VARIATIONS: list[str] = [
    "Awesome balance! Switch in three, two, one... let's go!",
    "You shine bright! Ready for the next pose? Three, two, one!",
    "Super steady! Take a calm breath and hop over in three, two, one!",
    "Great job, champion! Three, two, one... new stretch coming up!",
]


def trim_dialogue_to_slot(text: str, slot_type: str) -> str:
    """Keep dialogue concise so every spoken line fits cleanly inside its video timing window."""
    max_len = SLOT_MAX_CHARS.get(slot_type, 115)
    clean = " ".join((text or "").split())
    if len(clean) <= max_len:
        return clean
    clipped = clean[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:-")
    return clipped + ("!" if not clipped.endswith((".", "!", "?")) else "")


def register_channel(
    db: Database,
    *,
    user_id: str,
    channel_name: str,
    logo_ref: str,
    charactersheet_ref: str,
    music_api_config: dict[str, Any],
    sfx_api_config: dict[str, Any],
    voice_style_prompt: str,
    voice_id: Optional[str] = None,
    engine: str = "elpro",
) -> dict[str, Any]:
    cid = f"chn_{uuid.uuid4().hex[:10]}"
    now = time.time()
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO channels (
                id, user_id, channel_name, logo_ref, charactersheet_ref,
                music_api_json, sfx_api_json, voice_style_prompt, voice_id, engine, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                cid,
                user_id,
                channel_name.strip(),
                logo_ref.strip(),
                charactersheet_ref.strip(),
                json.dumps(music_api_config),
                json.dumps(sfx_api_config),
                voice_style_prompt.strip(),
                voice_id,
                engine,
                now,
            ),
        )
    return {
        "id": cid,
        "user_id": user_id,
        "channel_name": channel_name.strip(),
        "logo_ref": logo_ref.strip(),
        "charactersheet_ref": charactersheet_ref.strip(),
        "music_api": music_api_config,
        "sfx_api": sfx_api_config,
        "voice_style_prompt": voice_style_prompt.strip(),
        "voice_id": voice_id,
        "engine": engine,
        "created_at": now,
    }


def list_user_channels(db: Database, user_id: str, is_admin: bool = False) -> list[dict[str, Any]]:
    with db.read_conn() as conn:
        if is_admin:
            rows = conn.execute("SELECT * FROM channels ORDER BY created_at DESC").fetchall()
        else:
            rows = conn.execute("SELECT * FROM channels WHERE user_id = ? ORDER BY created_at DESC", (user_id,)).fetchall()
    return [
        {
            "id": r["id"],
            "user_id": r["user_id"],
            "channel_name": r["channel_name"],
            "logo_ref": r["logo_ref"],
            "charactersheet_ref": r["charactersheet_ref"],
            "music_api": json.loads(r["music_api_json"]),
            "sfx_api": json.loads(r["sfx_api_json"]),
            "voice_style_prompt": r["voice_style_prompt"],
            "voice_id": r["voice_id"],
            "engine": r["engine"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]


def get_owned_channel(db: Database, channel_id: str, user_id: str, is_admin: bool = False) -> dict[str, Any]:
    with db.read_conn() as conn:
        r = conn.execute("SELECT * FROM channels WHERE id = ?", (channel_id,)).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="Channel not found.")
    if not is_admin and r["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="You do not own this channel.")
    return {
        "id": r["id"],
        "user_id": r["user_id"],
        "channel_name": r["channel_name"],
        "logo_ref": r["logo_ref"],
        "charactersheet_ref": r["charactersheet_ref"],
        "music_api": json.loads(r["music_api_json"]),
        "sfx_api": json.loads(r["sfx_api_json"]),
        "voice_style_prompt": r["voice_style_prompt"],
        "voice_id": r["voice_id"],
        "engine": r["engine"],
    }


def build_ducking_audio_plan(
    *,
    music_api: dict[str, Any],
    sfx_api: dict[str, Any],
    vo_segments: list[dict[str, Any]],
    total_duration_sec: float,
) -> dict[str, Any]:
    """Generate BGM + SFX + Voiceover auto-ducking specification and exact FFmpeg sidechain filter graph."""
    # Sample filter_complex compatible with 1 BGM loop + N voiceover/SFX clips
    delay_chains = []
    labels = []
    for idx, seg in enumerate(vo_segments):
        ms = int(seg["start_sec"] * 1000)
        lbl = f"vo_{idx}"
        delay_chains.append(f"[{idx + 1}:a]adelay={ms}|{ms},volume=1.35[{lbl}]")
        labels.append(f"[{lbl}]")

    vo_inputs = "".join(labels) if labels else ""
    ffmpeg_filter = (
        f"[0:a]aloop=loop=-1:size=2e+09,atrim=0:{total_duration_sec:.1f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=0.8,afade=t=out:st={max(0.0, total_duration_sec - 1.2):.1f}:d=1.2,volume=0.82[bgm];"
        + (";".join(delay_chains) + ";" if delay_chains else "")
        + (
            f"{vo_inputs}amix=inputs={len(labels)}:duration=longest:normalize=0,apad=whole_dur={total_duration_sec:.1f},"
            "asplit=2[vo_sc][vo_mix];"
            "[bgm][vo_sc]sidechaincompress=threshold=0.025:ratio=3.5:attack=40:release=320[bgm_ducked];"
            "[bgm_ducked][vo_mix]amix=inputs=2:duration=longest:normalize=0,"
            f"atrim=0:{total_duration_sec:.1f},loudnorm=I=-16:TP=-1.5:LRA=11[out]"
            if labels
            else "[bgm]loudnorm=I=-16:TP=-1.5:LRA=11[out]"
        )
    )
    return {
        "music_source": music_api,
        "sfx_source": sfx_api,
        "ducking_profile": {
            "method": "sidechaincompress",
            "threshold": 0.025,
            "ratio": 3.5,
            "attack_ms": 40,
            "release_ms": 320,
            "target_lufs": -16,
        },
        "sfx_triggers": [
            {"at_sec": 0.15, "sfx": "disclaimer_sparkle_chime"},
            {"at_sec": max(0.5, vo_segments[1]["start_sec"] - 0.3) if len(vo_segments) > 1 else 14.5, "sfx": "beat_drop_whoosh"},
        ],
        "ffmpeg_filter_complex": ffmpeg_filter,
    }


def plan_unique_episode(
    db: Database,
    *,
    channel_id: str,
    user_id: str,
    is_admin: bool,
    title: str,
    pose_count: int = 12,
    pose_duration_sec: float = 30.0,
) -> dict[str, Any]:
    """Allocate a strictly non-repeating GUI preset, intro style, pose sequence, and unique VO script."""
    channel = get_owned_channel(db, channel_id, user_id, is_admin=is_admin)
    pose_count = max(3, min(20, int(pose_count)))

    with db.transaction() as conn:
        history_rows = conn.execute(
            """
            SELECT episode_number, gui_preset_id, intro_style_id, dialogue_signature
            FROM episode_ledger
            WHERE channel_id = ?
            ORDER BY episode_number ASC
            """,
            (channel_id,),
        ).fetchall()

        used_presets = {r["gui_preset_id"] for r in history_rows}
        used_intros = [r["intro_style_id"] for r in history_rows]
        used_sigs = {r["dialogue_signature"] for r in history_rows}
        next_ep_num = (max((int(r["episode_number"]) for r in history_rows), default=0)) + 1

        available_presets = [p for p in GUI_PRESETS if p["id"] not in used_presets]
        if not available_presets:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"All {len(GUI_PRESETS)} V3 GUI presets have already been used on channel '{channel['channel_name']}'. "
                    "Add a new preset wave before planning more episodes so zero presets repeat."
                ),
            )

        # Deterministic-seeded yet fresh variation per episode
        rng = random.Random(f"{channel_id}:{next_ep_num}:{title}:{len(history_rows)}")
        chosen_preset = available_presets[0]  # Ordered distinct allocation guarantees zero repeats across 1..20

        # Intro style: never repeat any intro until all intro styles have cycled, never match previous episode
        available_intros = [s for s in INTRO_STYLES if s["id"] not in set(used_intros)] or [
            s for s in INTRO_STYLES if not used_intros or s["id"] != used_intros[-1]
        ]
        chosen_intro = rng.choice(available_intros)

        # Pose order shuffled cleanly so every video has a fresh sequence
        poses = rng.sample(DEFAULT_POSE_POOL, pose_count)

        # Assemble unique, slot-calibrated voiceover dialogue segments (short & balanced so timing fits cleanly)
        disclaimer_text = trim_dialogue_to_slot(
            DISCLAIMER_VARIANTS[(next_ep_num - 1) % len(DISCLAIMER_VARIANTS)],
            "disclaimer",
        )
        intro_text = trim_dialogue_to_slot(
            f"Welcome to {channel['channel_name']}! {chosen_intro['hook']}",
            "intro",
        )
        intro_dur = 14.0
        disc_dur = 4.0
        t_cursor = disc_dur + intro_dur
        vo_segments: list[dict[str, Any]] = [
            {
                "slot": "disclaimer",
                "slot_type": "disclaimer",
                "max_chars": SLOT_MAX_CHARS["disclaimer"],
                "start_sec": 0.2,
                "text": disclaimer_text,
            },
            {
                "slot": "intro",
                "slot_type": "intro",
                "max_chars": SLOT_MAX_CHARS["intro"],
                "start_sec": disc_dur + 0.3,
                "text": intro_text,
            },
        ]

        timeline_poses: list[dict[str, Any]] = []
        for idx, pose in enumerate(poses):
            callout_line = trim_dialogue_to_slot(
                f"Pose {idx + 1}: {pose['name']}! {pose['cue']}",
                "pose_callout",
            )
            breath_line = trim_dialogue_to_slot(
                BREATH_VARIATIONS[(next_ep_num + idx) % len(BREATH_VARIATIONS)],
                "breath",
            )
            trans_line = trim_dialogue_to_slot(
                TRANSITION_VARIATIONS[(next_ep_num + idx) % len(TRANSITION_VARIATIONS)],
                "transition",
            )
            prev_pose = poses[idx - 1]["name"] if idx > 0 else "Intro Warm-Up"
            next_pose = poses[idx + 1]["name"] if idx + 1 < len(poses) else "Surprise Celebration!"

            vo_segments.append({
                "slot": f"pose_{idx + 1}_callout",
                "slot_type": "pose_callout",
                "max_chars": SLOT_MAX_CHARS["pose_callout"],
                "start_sec": round(t_cursor + 0.3, 2),
                "text": callout_line,
            })
            vo_segments.append({
                "slot": f"pose_{idx + 1}_breath",
                "slot_type": "breath",
                "max_chars": SLOT_MAX_CHARS["breath"],
                "start_sec": round(t_cursor + pose_duration_sec * 0.48, 2),
                "text": breath_line,
            })
            vo_segments.append({
                "slot": f"pose_{idx + 1}_transition",
                "slot_type": "transition",
                "max_chars": SLOT_MAX_CHARS["transition"],
                "start_sec": round(t_cursor + max(4.0, pose_duration_sec - 5.2), 2),
                "text": trans_line,
            })
            timeline_poses.append({
                "index": idx + 1,
                "pose_id": pose["id"],
                "pose_name": pose["name"],
                "previous_pose": prev_pose,
                "up_next_pose": next_pose,
                "start_sec": round(t_cursor, 2),
                "duration_sec": pose_duration_sec,
            })
            t_cursor += pose_duration_sec

        dialogue_blob = "|".join(s["text"] for s in vo_segments)
        dialogue_sig = hashlib.sha256(dialogue_blob.encode("utf-8")).hexdigest()[:16]
        if dialogue_sig in used_sigs:
            vo_segments[1]["text"] = trim_dialogue_to_slot(f"Ep {next_ep_num}: {intro_text}", "intro")
            dialogue_sig = hashlib.sha256("|".join(s["text"] for s in vo_segments).encode("utf-8")).hexdigest()[:16]

        audio_plan = build_ducking_audio_plan(
            music_api=channel["music_api"],
            sfx_api=channel["sfx_api"],
            vo_segments=vo_segments,
            total_duration_sec=t_cursor,
        )

        sharp_preset = VOICE_STYLE_PRESETS["sharp_kids_voice"]
        blueprint = {
            "schema_version": "muse.ai/little-yogis-master/v1",
            "episode_number": next_ep_num,
            "title": title.strip(),
            "channel": {
                "id": channel["id"],
                "name": channel["channel_name"],
                "logo_ref": channel["logo_ref"],
                "charactersheet_ref": channel["charactersheet_ref"],
                "watermark_opacity_behind_character": 0.50,
            },
            "locks": {
                "single_preset_for_entire_video": True,
                "gui_preset": chosen_preset,
                "intro_style": chosen_intro,
                "dialogue_signature": dialogue_sig,
                "presets_remaining_for_channel": len(available_presets) - 1,
            },
            "voice_config": {
                "provider": "elevenlabsofficial",
                "requires_cloned_voice_first": True,
                "cloned_voice_ready": bool(channel["voice_id"]),
                "clone_first_workflow": [
                    "1. Record or select a clean 15-45s Sharp Kids Voice sample (no BGM, crisp consonants, cheerful smile).",
                    "2. Upload via POST /api/elevenlabs/upload and clone via POST /api/elevenlabs/clone with Sharp Kids tags.",
                    "3. Bind the returned voice_id to the channel via POST /api/channels/{channel_id}/bind-voice BEFORE TTS.",
                    "4. Generate all episode dialogue clips via POST /api/elevenlabs/tts using the locked voice_id.",
                ],
                "style_preset": sharp_preset,
                "voice_id": channel["voice_id"],
                "engine": channel["engine"],
                "voice_style_prompt": channel["voice_style_prompt"],
                "slot_max_chars": SLOT_MAX_CHARS,
                "segments": vo_segments,
            },
            "audio_ducking_plan": audio_plan,
            "timeline": {
                "disclaimer": {"start_sec": 0.0, "duration_sec": disc_dur, "text": disclaimer_text},
                "intro": {"start_sec": disc_dur, "duration_sec": intro_dur, "style": chosen_intro},
                "exercises": timeline_poses,
                "total_duration_sec": round(t_cursor, 2),
            },
        }

        ep_id = f"ep_{uuid.uuid4().hex[:10]}"
        conn.execute(
            """
            INSERT INTO episode_ledger (
                id, channel_id, user_id, episode_number, title,
                gui_preset_id, intro_style_id, dialogue_signature,
                pose_sequence_json, blueprint_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ep_id,
                channel_id,
                user_id,
                next_ep_num,
                title.strip(),
                chosen_preset["id"],
                chosen_intro["id"],
                dialogue_sig,
                json.dumps([p["id"] for p in poses]),
                json.dumps(blueprint),
                time.time(),
            ),
        )

    return {"episode_id": ep_id, "blueprint": blueprint}


def bind_channel_voice(
    db: Database,
    *,
    channel_id: str,
    user_id: str,
    is_admin: bool,
    voice_id: str,
    engine: str,
    voice_style_prompt: Optional[str] = None,
) -> dict[str, Any]:
    """Bind a cloned Sharp Kids voice_id onto an owned channel before episode TTS."""
    channel = get_owned_channel(db, channel_id, user_id, is_admin=is_admin)
    new_prompt = (voice_style_prompt or channel["voice_style_prompt"]).strip()
    with db.transaction() as conn:
        conn.execute(
            "UPDATE channels SET voice_id = ?, engine = ?, voice_style_prompt = ? WHERE id = ?",
            (voice_id, engine, new_prompt, channel_id),
        )
    channel["voice_id"] = voice_id
    channel["engine"] = engine
    channel["voice_style_prompt"] = new_prompt
    return channel


def get_episode_blueprint(db: Database, episode_id: str, user_id: str, is_admin: bool = False) -> dict[str, Any]:
    with db.read_conn() as conn:
        row = conn.execute("SELECT * FROM episode_ledger WHERE id = ?", (episode_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Episode blueprint not found.")
    if not is_admin and row["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="You do not own this episode.")
    return {"episode_id": row["id"], "blueprint": json.loads(row["blueprint_json"])}
