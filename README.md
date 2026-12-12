# Little Yogis World 🌈🧘‍♀️✨

Complete production workspace, brand assets, modular voiceover library, BGM loops, 20 next-level animated GUI architectures, pose prompt library, and competitive channel study (`@yogagalaxykids`) for **Little Yogis World**.

---

## 📁 Repository Structure

- **[Little_Yogis_World_Brand/](Little_Yogis_World_Brand)**
  - `little_yogis_world_logo.png` — Full-opacity emblem logo
  - `little_yogis_world_watermark_50.png` — 50%-opacity background watermark logo designed to blend behind characters
  - `preview_logo_behind_character.png` — Live composite preview
- **[Little_Yogis_World_GUI_V3_20/](Little_Yogis_World_GUI_V3_20)**
  - `20` structurally distinct `1280×720` GUI designs (`v3_01` – `v3_20`) featuring unique Stopwatches/Clocks, Health & Energy Meters, Breath Sync pills, Workout Tips, and animated `PREVIOUS (DONE)` & `UP NEXT` pose blocks
  - `v3_sheet_01_10.jpg` & `v3_sheet_11_20.jpg` comparison grids
- **[Little_Yogis_World_VoicePack/](Little_Yogis_World_VoicePack)** (`111` normalized `-16 LUFS` MP3 clips)
  - `01_Intros/` (`4`), `02_Cues/` (`10`), `03_Transitions/` (`4`), `04_Outros/` (`2`), `05_Pose_Callouts/` (`20`)
  - `06_Form_Coaching/` (`16`), `07_Breathing_Pace/` (`12`), `08_Pose_Instructions/` (`25`), `09_Duo_Directions/` (`10`), `10_Milestones_Cooldown/` (`8`)
  - `master_workout_directions_script.txt` & `generate_voicepack_api.py` (reads `TTS_API_KEY` from env)
- **[Little_Yogis_World_BGM/](Little_Yogis_World_BGM)**
  - `BGM_01_Energetic/` — Original track + seamless `8:00.0` crossfade-looped instrumental (`bgm01_8min_loop.mp3`)
- **[Little_Yogis_World_20_More_Poses/](Little_Yogis_World_20_More_Poses)**
  - `20` additional crisp, non-repeating Masha pose PNG cutouts + `20_more_poses_sheet.jpg`
- **[04_Masha_Yoga_For_Balance/](04_Masha_Yoga_For_Balance)** & **`Little_Yogis_World_Transitions_Emojis_Demo.mp4`**
  - Full `8:00.0` HD episode render + 47s transitions & floating emojis demo preview
- **[01_Masha_Balance_Yoga/](01_Masha_Balance_Yoga)**, **[02_Barbie_Rumi_Partner_Yoga/](02_Barbie_Rumi_Partner_Yoga)**, **[03_Macha_Yoga_Routine/](03_Macha_Yoga_Routine)**
  - Reference videos, audio splits (`01_intro`, `02_song_one_full_loop`, `03_song_loop2_to_end`), and `timestamps.txt`
- **[YogaGalaxyKids_Dataset/](YogaGalaxyKids_Dataset)**
  - Complete channel study across `91` videos (`72.4M+` views): `characters/` (`14` character/duo groups), `unique_poses_by_character/` (`1,689` cutouts), `unique_poses_master/` (`806` cross-character unique poses), `sheets/` (`18` contact sheets), `meta/`, `raw_poses/`, `analysis/channel_study_report.md`, and `all_yoga_pose_prompts.txt` (`99` pose prompts).
- **[scripts/](scripts)**
  - Clean automation scripts for logo generation, V3 GUI rendering, demo video rendering, and pose curation.
- **[app/](app)** & **[docs/ELEVENLABS_AND_MUSE_SETUP.md](docs/ELEVENLABS_AND_MUSE_SETUP.md)**
  - Production multi-channel FastAPI + SQLite Master Engine ("Aatma" for `muse.ai`) and secure server-side ElevenLabsOfficial Developer API integration (`ELEVENLABSOFFICIAL_BASE_URL`, `ELEVENLABSOFFICIAL_API_KEY`), zero-repeat V3 preset ledger, non-repeating dialogue scripts, sidechain BGM ducking specs, and unit/contract tests in **[tests/](tests)**.
