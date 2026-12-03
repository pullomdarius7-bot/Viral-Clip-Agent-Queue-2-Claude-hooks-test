# Avatar Commercial Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One Termux command turns D.P.'s voice recording into the ~30 s, 1080x1920 "Viral Clip Agent" commercial described in the spec.

**Architecture:** Fixed pictures are prepared once in the cloud (`build_assets.py`) and shipped. On the phone, `make_commercial.py` gets word timings (Groq, cached), snaps them to the script's spelling, resolves a word-anchored `plan.txt` into a timeline, then draws each frame (scene + camera + rigged avatar + captions) and pipes it to ffmpeg. The avatar rig is reused from the existing `termux/avatar_animate.py`.

**Tech Stack:** Python 3 stdlib, Pillow, ffmpeg; Groq whisper-large-v3-turbo (word timestamps); numpy only in `build_assets.py` (cloud-only); pytest for tests.

**Spec:** `docs/superpowers/specs/2026-12-03-avatar-commercial-design.md`

## Global Constraints

- Output: 1080x1920, H.264 + AAC, 24 fps, `commercial.mp4`.
- Phone dependencies only: `python`, `python-pillow`, `ffmpeg` (no numpy, no pip installs).
- Groq key read from env `GROQ_API_KEY`; model `whisper-large-v3-turbo`; endpoint `https://api.groq.com/openai/v1/audio/transcriptions`, `timestamp_granularities[]=word`.
- Script text is exactly spec §4. Captions must use the script's spelling, never the transcript's.
- Safe zones: nothing important in top 10%, bottom 22%, right 14%. Captions centred around 58–66% of height.
- Caption style: TikTok Sans ExtraBold, white, black outline; spoken word `#FFD600`; "CLIPS" and "free" always `#FFD600` and upper-case.
- Every timeline event is anchored to a script word, never a clock time.
- Hold the last frame 0.7 s after the audio ends.
- No music in the output.

## Review Focus

1. D.P. skips, adds or repeats a word, so an anchor phrase isn't found → warn by name and skip that one event; the render still finishes.
2. A word appears several times ("clips" ×3, "stream" ×2) → anchors resolve in script order, each after the previous anchor.
3. No `GROQ_API_KEY`, or the network fails → one plain-English message naming the fix; no traceback. A cached `words.json` works offline.
4. A recording much longer or shorter than 30 s (or with long silences) → video length follows the audio; captions never show during long silence.
5. File names with spaces or in another folder (`~/storage/downloads/My Voice.m4a`) → work; cache written next to the recording.

---

### Task 1: Fixed scene pictures

**Files:**
- Create: `termux/build_assets.py` (cloud-only; based on the accepted spike `fix_scenes.py`)
- Create: `termux/assets/scene1_bedroom.png`, `termux/assets/scene2_monitor.png`, `termux/assets/avatar.jpg`, `termux/assets/TikTokSans-ExtraBold.ttf`, `termux/assets/LICENSE-TikTokSans.txt`
- Test: `termux/tests/test_assets.py`

**Interfaces:**
- Produces: `termux/assets/*` files (scenes 572x1024 RGB). Constant used later: `MONITOR_WINDOW = (217, 320, 495, 497)` (preview-window box in scene2 pixels), defined in `termux/commercial/layout.py` (created here).

- [ ] **Step 1: Write failing tests** `test_scenes_exist_and_sized` (both 572x1024), `test_monitor_window_is_empty` (inside `MONITOR_WINDOW` shrunk by 6 px, fewer than 2% of pixels have luminance < 60, so the drawn avatar is gone), `test_posters_replaced` (mean abs difference vs original > 40 inside poster quads: scene1 `(232,178)-(411,440)`, scene2 `(160,144)-(346,260)`).
- [ ] **Step 2: Run** `python -m pytest termux/tests/test_assets.py -v`. Expect FAIL (files missing).
- [ ] **Step 3: Implement** `build_assets.py main(originals_dir: str, logo: str, out_dir: str) -> None`: spike posters, tape, labels, plus paint out the drawn avatar by filling `MONITOR_WINDOW` with a vertical gradient sampled from the window's top and bottom edge colours, then redraw the four corner brackets in their original colours (sampled). Copy avatar and font.
- [ ] **Step 4: Run** the build, then the tests. Expect PASS. Look at both pictures by eye.
- [ ] **Step 5: Commit** `feat: fixed scene assets for commercial`.

### Task 2: Word timings (Groq, cache, snap to script)

**Files:**
- Create: `termux/commercial/words.py`, `termux/commercial/__init__.py`
- Test: `termux/tests/test_words.py`

**Interfaces:**
- Produces: `Word = namedtuple("Word", "text start end")`; `get_words(audio_path: str, script: str) -> list[Word]` (script-spelled, one per script word, each timed); `snap_to_script(heard: list[Word], script: str) -> list[Word]`; `class SetupError(Exception)` (message shown to D.P. as-is).

- [ ] **Step 1: Failing tests:**
  - `test_snap_fixes_spelling`: heard `["dm","me","clips"]` → texts `["DM","me","\"CLIPS\""]` matching the script tokens.
  - `test_snap_handles_skipped_word`: script `"a b c d"`, heard `a b d` → 4 words; `c` timed between `b.end` and `d.start`.
  - `test_snap_handles_extra_word`: heard `a uh b c d` → 4 words, no "uh".
  - `test_cache_used_offline`: `words.json` beside the audio → no HTTP call (monkeypatch `urllib.request.urlopen` to raise).
  - `test_missing_key_message`: no env key, no cache → `SetupError` whose text contains `GROQ_API_KEY`.
- [ ] **Step 2: Run** `python -m pytest termux/tests/test_words.py -v`. Expect FAIL.
- [ ] **Step 3: Implement.** Alignment uses `difflib.SequenceMatcher` on lower-cased, punctuation-stripped tokens. Unmatched script words get times interpolated between neighbours. The HTTP call uses `urllib` multipart (no `requests`). Cache path: `<audio stem>.words.json` in the audio's folder. Network errors raise `SetupError("Couldn't reach Groq … check internet")`.
- [ ] **Step 4: Run tests.** Expect PASS.
- [ ] **Step 5: Commit** `feat: word timings with script snapping`.

### Task 3: Word-anchored plan → timeline

**Files:**
- Create: `termux/commercial/timeline.py`, `termux/plan.txt`, `termux/script.txt`
- Test: `termux/tests/test_timeline.py`

**Interfaces:**
- Consumes: `Word` (Task 2).
- Produces: `Event = namedtuple("Event", "t kind args")`; `load_plan(text: str, words: list[Word]) -> tuple[list[Event], list[str]]` (events sorted by `t`, plus warnings); kinds `scene` (args `name`: `bedroom|monitor|closing`), `gesture` (`arm, pose, hold`), `glow` (`hold`), `push_until` (no args; ends the monitor camera push-in).
- `plan.txt` line format: `on "<phrase>": <kind> <args…>`; `#` comments. Its content is spec §5's table.

- [ ] **Step 1: Failing tests:**
  - `test_anchor_resolves_in_order`: words for `"zero clips … CLIPS … Three clips"`; plan anchors `"zero clips"`, `"CLIPS"`, `"Three clips"` → three distinct, increasing times.
  - `test_missing_anchor_warns_and_skips`: anchor `"banana"` → no event; one warning containing `banana`.
  - `test_bad_line_reports_line_number`: `on "Stop" scene` (no colon) → warning containing `line 1`.
  - `test_shipped_plan_resolves_fully`: shipped `plan.txt` + words from `script.txt` (evenly spaced fake times) → zero warnings.
- [ ] **Step 2: Run tests.** Expect FAIL.
- [ ] **Step 3: Implement.** Phrase match: consecutive normalised tokens, searched from the index after the previous anchor's match. Event `t` = first matched word's `start`.
- [ ] **Step 4: Run tests.** Expect PASS.
- [ ] **Step 5: Commit** `feat: word-anchored plan timeline`.

### Task 4: Captions

**Files:**
- Create: `termux/commercial/captions.py`
- Test: `termux/tests/test_captions.py`

**Interfaces:**
- Consumes: `Word`.
- Produces: `chunk(words: list[Word]) -> list[list[Word]]`; `draw_captions(frame: Image, words_chunks, t: float, font_path: str) -> None` (draws in place).

- [ ] **Step 1: Failing tests:**
  - `test_chunks_2_to_4_words`: every chunk is 2–4 words; a chunk breaks after `. ? :` punctuation (a 1-word chunk is allowed only at a sentence end).
  - `test_no_caption_in_silence`: gap > 0.8 s after a chunk's last word → nothing drawn at mid-gap (frame unchanged).
  - `test_caption_inside_safe_band`: bbox of non-background pixels on a 1080x1920 blank frame lies within x ∈ [54, 928], y ∈ [0.50H, 0.72H].
  - `test_always_yellow_words`: frame at a time when "free" is *not* spoken still has `#FFD600` pixels where "FREE" is drawn.
- [ ] **Step 2: Run tests.** Expect FAIL.
- [ ] **Step 3: Implement.** Font size starts at 96 px and shrinks until the line fits 874 px. Outline width 8. Line centred at 0.62H. A chunk shows from its first word's start to its last word's end + 0.25 s.
- [ ] **Step 4: Run tests.** Expect PASS.
- [ ] **Step 5: Commit** `feat: word-by-word captions`.

### Task 5: Frame composer (scenes, camera, avatar, glow)

**Files:**
- Create: `termux/commercial/compose.py`, `termux/commercial/layout.py` (already holds `MONITOR_WINDOW`)
- Test: `termux/tests/test_compose.py`

**Interfaces:**
- Consumes: from `termux/avatar_animate.py`: `cut_out`, `build_rig`, `draw_frame`, `POSES`, `ease`, `RIG`, `PAD`; `Event` (Task 3).
- Produces: `class Composer(assets_dir: str, W=1080, H=1920)` with `frame(t: float, level: float, events: list[Event]) -> Image.Image` (RGB, W×H).

- [ ] **Step 1: Failing tests:**
  - `test_scene_follows_events`: events bedroom@0, monitor@2, closing@5 → frames at 1, 3 and 6 s differ in a 40x40 sample of the top-left background, and match the expected scene's colours.
  - `test_fullbody_clear_of_safe_zones`: bedroom frame with only the avatar (mock background black) → avatar bbox x ≤ 0.86W, bottom ≤ 0.78H.
  - `test_monitor_avatar_inside_window`: monitor frame at end of push-in → avatar pixels (diff vs avatar-less frame) all lie inside the projected window; face width ≥ 0.15W.
  - `test_glow_visible`: glow event active → mean brightness of the "3 clips ready" box region up ≥ 15 vs no glow.
  - `test_gesture_moves_arm`: `gesture both raise` active vs none → frames differ in the forearm regions.
- [ ] **Step 2: Run tests.** Expect FAIL.
- [ ] **Step 3: Implement.**
  - Bedroom: scene cover-fit with slow drift. Full-body avatar feet at (0.64W, 0.775H), body height 0.50H.
  - Monitor: zoom eases from 1.0 to the zoom where the window fills 0.92W, over the span from the `monitor` event to `"punchline"`'s anchor (the `push_until` event in `plan.txt`). The avatar is rendered via `draw_frame`, cropped at original y=600, fitted to the window height with its head at the top third, then a light tint toward the window colour (20%), 1 px scan lines at 8% opacity and a soft edge glow; the composite is clipped to the window.
  - Closing: monitor scene at zoom 1.0, Gaussian blur 6, darkened 25%, with the full-body avatar centred at x 0.5W.
  - Glow: pulse of the "3 clips ready" box (scene2 box `(427,520,535,570)`) with additive light, sine 2 Hz.
  - Gestures: the same angle logic as `avatar_animate.gesture_angle` plus small idle talking hands.
- [ ] **Step 4: Run tests.** Expect PASS.
- [ ] **Step 5: Commit** `feat: commercial frame composer`.

### Task 6: One command, end-to-end render, stand-in voice check

**Files:**
- Create: `termux/make_commercial.py`
- Test: `termux/tests/test_end_to_end.py`

**Interfaces:**
- Consumes: Tasks 2–5. `avatar_animate.loudness(audio, fps)` for mouth levels.
- Produces: CLI `python make_commercial.py --voice FILE [--out commercial.mp4] [--preview SECONDS] [--size WxH]`. Exit code 0 on success; 1 with a plain message on `SetupError` or a missing file.

- [ ] **Step 1: Failing test** `test_renders_short_video`: 3 s sine-wave audio + hand-written cached `words.json` for the first 6 script words, `--preview 3 --size 270x480` → file exists; ffprobe shows h264 + aac; duration within 0.2 s of audio + 0.7 s hold (or of the preview).
- [ ] **Step 2: Run.** Expect FAIL.
- [ ] **Step 3: Implement** the CLI. Print steps `1/4 … 4/4` with % progress every 2 s of video, like `avatar_animate.py`. Print warnings from Task 3 before rendering.
- [ ] **Step 4: Run the test.** Expect PASS. Run the whole suite: `python -m pytest termux/tests -q` → all pass.
- [ ] **Step 5: Stand-in voice full render (cloud).** Make the stand-in voice with Groq TTS `canopylabs/orpheus-v1-english` reading `script.txt`, then `python termux/make_commercial.py --voice standin.wav`. Extract a frame at every event time + 0.3 s and at 3 caption times. Check by eye against spec §5 and §11 (safe zones, no typos, face visible in the monitor, both hands up on "free"). Fix and re-render until it passes. Send the video to D.P.
- [ ] **Step 6: Commit** `feat: make_commercial one-command render`.

### Task 7: Phone kit and instructions

**Files:**
- Create: `termux/COMMERCIAL_README.md` (plain-English Termux steps: install, get the kit, record per spec §9, run, preview, find the video, how to edit `plan.txt` and `script.txt`)
- Create: `commercial_kit.zip` (scratchpad, not committed): `make_commercial.py`, `avatar_animate.py`, `commercial/`, `assets/`, `plan.txt`, `script.txt`, `COMMERCIAL_README.md`

- [ ] **Step 1: Verify the kit runs from a clean folder:** unzip into an empty temp dir, run `python make_commercial.py --voice standin.wav --preview 4 --size 540x960` from there → success.
- [ ] **Step 2: Upload `commercial_kit.zip` to D.P.'s Drive** "Viral Clip Agent" folder (Drive connector). If it's over the connector's size limit, put the kit on the GitHub branch instead and say so.
- [ ] **Step 3: Commit and push** `docs: Termux steps for the commercial`.
