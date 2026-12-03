# Agent dashboard: "Mission Control" (design + build plan)

Date: Thu Dec 3, 2026. All choices below were made by D.P. in chat unless they're marked **(Claude's call)**.
Code: the Viral Clip Agent (`viral_clip_agent_code.zip` on Drive, "3 - Agent Code"), not this repo's `termux/` kit.
Follows the hook-writer design, which listed this as "problem C, parked".

**Status: built and shipped Thu Dec 3, 2026.** The new `viral_clip_agent_code.zip` (254 tests pass, plus the 1 old
test_classics failure) is on Drive in "3 - Agent Code"; the previous zip is kept as "OLD - Dec 3, before dashboard".
Look: "the forge" (steel-mill black and gold). The START HERE guide has a new Part 7 on running it.

## Context (why)
D.P. wants one good-looking screen, just for himself, that shows exactly what the agent is doing, how many
tokens it uses, and similar stats. It's also a way to show off the agent: he'll screen-record it and post it,
so people can watch the agent work. Today the only view is plain log lines scrolling by in Termux, and token
usage isn't recorded anywhere. Each Claude reply includes a usage count, and the agent throws it away.

## Goals
1. **Live view** in the phone's browser while `python -m agent.run` runs in Termux (same phone, tall 9:16 layout).
2. Four panels (D.P. picked all four):
   - **Live step tracker** (big, at the top): Scout → Listen → Pick → Safety → Write hook → Render → Done, with a
     pulsing light on the active step, plus "Clip 3 of 10: Druski · Hot Ones".
   - **Tokens & cost**: Claude tokens for each job (judge/picker, smart cut, hook writer), Groq transcription
     minutes, and a running dollar total for the batch. The numbers tick up.
   - **Agent's thinking feed**: plain-English lines scrolling in, e.g. "Moment 2 scored 8/10", "Blocked by safety".
   - **Finished clips wall**: thumbnails with the hook; tap one to play the clip.
3. **Replay**: pick a finished batch, and the page replays it in about 60 seconds, with every event in order and
   squeezed in time. It's built for screen recording.
4. **Recording mode** switch: hides dollar amounts and private details but keeps tokens and the action.
5. **Look: Mission control.** Dark background, Steelers black & gold glowing accents, numbers that tick up.

## Non-goals
- No changes to how the agent picks, scores, writes or renders clips.
- No posting, no internet hosting, no accounts. Everything stays on the phone.
- Not a control panel: the dashboard can't start, stop or edit runs (it only watches).

## Anti-goals (a failure even if it works)
- A dashboard problem that slows down or crashes a run. Writing events must never raise an error inside the agent.
- New heavy packages, or a big memory cost on the phone.
- Recording mode leaking dollar amounts, API keys or file paths onto the screen.

## Approaches (D.P. handed over the how; Claude picked 1)
1. **Event diary + tiny local web page (picked).** The agent appends one JSON line per event to
   `output/batch_<date>/events.jsonl`. A small server built into Python (`http.server`, nothing to install) serves
   one HTML page. The page polls the diary every second and animates the changes. Replay reads the same file faster.
2. A text dashboard inside Termux (rich/curses). Ruled out: no thumbnails or video, and it doesn't look worth posting.
3. Push events to a hosted web page. Ruled out: needs an account and a constant connection, and the data leaves the phone.

## Design

### 1. Event diary: new `agent/events.py` (Claude's call on the format)
- `emit(kind: str, **data)` appends `{"t": <unix time>, "kind": ..., ...}` as one line to the current batch's
  `events.jsonl`. `start(out_dir)` sets the file. Everything is wrapped in try/except, so it never raises. It's
  thread-safe with a lock, and it writes and flushes each line so the page sees it right away.
- Event kinds: `batch_start {count, lanes}`, `clip_start {num, streamer, title, lane}`,
  `step {num, step}` (scout | listen | pick | safety | write | render | done), `note {text, level}`,
  `usage {job, model, input_tokens, output_tokens, cache_read, cache_write}` (job = judge | smartcut | writer),
  `stt {seconds_audio}`, `clip_done {num, hook, video, thumb}`, `clip_skip {name, reason}`, `batch_done {made, count}`.
- **Feed lines come free:** a `logging.Handler` attached in `run.main()` turns every existing `log.info/warning`
  from the agent into a `note` event. That means no rewording of 40+ log lines. The feed then shows them, cleaned
  up a little (e.g. "INFO run:" is dropped).

### 2. Where the agent emits (small edits)
- `agent/run.py`: `events.start(args.out)` plus `batch_start` in `main()`; `clip_start` / `step` calls at the
  existing log points in `make_clip` (downloading → listen, finding moments → pick, safety screen → safety,
  writer → write, rendering → render, "clip N done" → done + `clip_done`); `clip_skip` where sources are skipped
  or blocked; `batch_done` at the end.
- `agent/hooks.py`, `agent/smartcut.py`, `agent/writer.py`: right after each `messages.create`, call
  `events.usage(job, resp)`. It reads `resp.usage` defensively and never fails.
- `agent/groq_stt.py`: after a successful transcription, emit `stt` with the audio length.
- **Thumbnail (Claude's call):** after render, one `ffmpeg` frame grab at 1 s →
  `clip_0N/thumb.jpg` (ffmpeg is already installed; on failure, no thumbnail, and the wall shows the hook text).

### 3. Cost (Claude's call)
- `agent/config.py`: `PRICES = {model: {"in": $/MTok, "out": ..., "cache_read": ..., "cache_write": ...}}` and
  `GROQ_PER_HOUR = 0.04` (already noted in config). The builder fills Claude prices from the claude-api skill's
  pricing reference at build time, never from memory. The cost math happens in the page, so a price change
  also fixes old batches' totals.

### 4. Server + page: new `dashboard/` folder
- `dashboard/serve.py`: `python -m dashboard.serve` → `http.server` on `127.0.0.1:8765` (phone-only).
  It serves `index.html`, `/api/batches` (list of `output/batch_*` that have an `events.jsonl`),
  `/api/events?batch=<name>&from=<line>` (new lines since the last poll), and the clip files `clip_0N/*.mp4|thumb.jpg`.
  It only serves files inside `output/` (path checked, no `..`). It prints "Open http://127.0.0.1:8765 in Chrome".
- `dashboard/index.html`: one file with inline CSS and JS, no internet fonts or libraries (works offline).
  - Layout at 9:16, top to bottom: header (agent name + @viralclipppps31 + LIVE/REPLAY badge) → step tracker →
    "Clip 3 of 10" card → tokens & cost (3 job bars + total, count-up animation) → thinking feed (last ~8
    lines, type-in effect) → clips wall (2-column grid; tap → full-screen video).
  - Colors: background #0B0B0B, gold #FFB612 (glow on the active step and the numbers), white text, muted grey #8A8A8A.
  - Live mode by default: it opens the newest batch and polls every 1 s.
  - **Replay** button: pick a batch → it plays all its events with their time gaps squeezed so the whole batch
    lasts ~60 s (long quiet gaps are capped, so the action is even). Start/restart button for clean recordings.
  - **Recording mode** toggle (remembered in the browser): hides every $ figure, file paths and the error
    details text; keeps tokens, steps, feed and clips.
- Start guide (plain English, added to the README and the START HERE guide): open a 2nd Termux session
  (swipe from the left → New session), `proot-distro login ubuntu`, `cd ~/vca && python -m dashboard.serve`,
  then open the link in Chrome. To record: Android's screen recorder from quick settings.

### 5. Tests (pytest, like the rest of the agent)
- `events.emit` writes valid JSON lines, never raises on a bad path, and is safe from two threads.
- `events.usage` handles a missing or partial `usage` object.
- The log handler turns a `log.info` into a `note`.
- Server: `/api/events?from=` returns only new lines; a path outside `output/` → 404; `/api/batches` lists only
  folders that have a diary.
- A fake run (a fixture `events.jsonl`) loads in headless Chromium (Playwright is in this cloud session only):
  the steps light up, the token total is right, recording mode hides "$". Screenshot at 9:16 for D.P.

## Critical files
New: `agent/events.py`, `dashboard/serve.py`, `dashboard/index.html`, `tests/test_events.py`, `tests/test_dashboard.py`.
Edited: `agent/run.py`, `agent/hooks.py`, `agent/smartcut.py`, `agent/writer.py`, `agent/groq_stt.py`,
`agent/config.py`, `README.md`, the START HERE guide on Drive.

## Build steps (after approval)
1. Save this design as `docs/superpowers/specs/2026-12-03-agent-dashboard-design.md` in this repo, commit, and
   push to `claude/termux-video-rendering-h6mc34` (same as the earlier designs).
2. Write the step-by-step build plan (writing-plans) in `docs/superpowers/plans/`.
3. Build in a working copy of the Drive zip: events → emit points → server → page → tests.
4. Make a **demo batch diary** from fake events so D.P. can see the replay before any real run.

## Verification (show D.P. before shipping)
- `python -m pytest -q` (all old tests + new ones pass).
- Run the server here against the demo diary, open it in headless Chromium at 1080x1920, and send D.P.
  screenshots (live, replay, recording mode on) plus a short screen-capture of the 60 s replay.
- Once D.P. likes it: upload the new zip to Drive (rename the current one "OLD - Dec 3, before dashboard",
  as before). The first real run on the phone is the live test: D.P. opens the page while a batch runs.

## Left to the builder
Exact animations, the feed's wording cleanup, the thumbnail frame time, the replay's gap cap, and the price numbers
(from the claude-api skill).
