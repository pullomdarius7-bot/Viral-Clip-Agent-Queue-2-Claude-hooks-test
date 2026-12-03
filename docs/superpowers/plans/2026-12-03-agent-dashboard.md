# Agent Dashboard ("Mission Control") Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give D.P. a good-looking dashboard in his phone's browser that shows live (or replays) what the Viral Clip Agent is doing: steps, tokens/cost, a thinking feed, and finished clips.

**Architecture:** The agent appends one JSON line per event to `output/batch_<date>/events.jsonl` (new `agent/events.py`, never raises). A standard-library HTTP server (`dashboard/serve.py`) serves one self-contained page (`dashboard/index.html`) plus the diary and clip files; the page polls once a second and animates. Replay re-plays a finished diary squeezed into ~60 s.

**Tech Stack:** Python 3.12 standard library (`json`, `logging`, `threading`, `http.server`), ffmpeg (already installed), plain HTML/CSS/JS (no libraries, no internet), pytest. Verification only: Node Playwright + Chromium in the cloud session.

**Spec:** `docs/superpowers/specs/2026-12-03-agent-dashboard-design.md`

**Where the code lives:** the agent is NOT in this repo. Work in the unpacked Drive zip at
`/tmp/claude-0/-home-user-Viral-Clip-Agent-Queue-2-Claude-hooks-test/1b5d5737-aff1-4d94-bd12-ea56e7c53bcd/scratchpad/agentzip`
(called `AGENT/` below). Before Task 1: `cd AGENT && git init -q && git add -A && git commit -qm baseline`, so each
task can commit locally (this local repo is never pushed). Run tests from `AGENT/` with `python -m pytest -q`.

## Global Constraints
- No new Python packages (requirements.txt unchanged). Standard library + ffmpeg only.
- Writing events must never raise inside the agent and must not slow it down (append + flush, no fsync).
- Server binds `127.0.0.1:8765` only; serves files only inside `config.OUTPUT_DIR` (no `..`, no symlink escape).
- Page: one file, inline CSS/JS, no external URLs (works offline). Colors: background `#0B0B0B`, gold `#FFB612`, text white, muted `#8A8A8A`. Tall 9:16 layout.
- Recording mode hides every `$` figure, file paths, and error details; keeps tokens, steps, feed, clips. Remembered in `localStorage`.
- Claude prices come from the claude-api skill's pricing reference at build time (invoke the `claude-api` skill), never from memory. Groq: `$0.04` per hour of audio (`whisper-large-v3-turbo`).
- No change to how clips are picked, scored, written or rendered. Existing tests must keep passing.
- Plain-English user docs (D.P. is still learning code): every command in the guide gets a one-line "what this does".

## Review Focus
1. **Half-written last line:** the page polls while the agent is mid-write → the server returns only complete lines (ending in `\n`); `from` counts complete lines. Test in Task 3.
2. **Same batch folder run twice in a day** (diary gets a second `batch_start`) → the page shows only events after the LAST `batch_start` in live mode; replay plays from the last `batch_start`. Test in Task 4 (fixture has two runs).
3. **Server started before any batch exists** → `/api/batches` returns `[]`, page shows "Waiting for the agent…" and keeps polling. Test in Task 3 + Task 4.
4. **Emoji / non-ASCII hooks** (`This dude druski funny af 😭🤣`) → diary written with `ensure_ascii=False` in UTF-8; server sends `charset=utf-8`; page shows them. Test in Task 1 and Task 3.
5. **Clip with no thumbnail** (ffmpeg grab failed, or file not finished) → wall card shows the hook text on dark gold card; no broken image. Test in Task 4.

---

### Task 1: Event diary (`agent/events.py`)

**Files:**
- Create: `AGENT/agent/events.py`
- Test: `AGENT/tests/test_events.py`

**Interfaces:**
- Produces:
  - `start(out_dir: Path) -> None` — sets the diary to `out_dir/"events.jsonl"` (creates `out_dir`).
  - `emit(kind: str, **data) -> None` — appends `{"t": time.time(), "kind": kind, **data}`; no-op if `start` wasn't called.
  - `usage(job: str, resp) -> None` — emits `usage {job, model, input_tokens, output_tokens, cache_read, cache_write}` from `resp.usage` / `resp.model` (missing fields → 0 / "").
  - `stt(seconds_audio: float) -> None` — emits `stt {seconds_audio}`.
  - `class DiaryHandler(logging.Handler)` — `emit(record)` → `note {text: record.getMessage().strip(), level: record.levelname.lower()}`.
  - `STEPS = ("scout", "listen", "pick", "safety", "write", "render", "done")`.

- [ ] **Step 1: Write the failing tests**

```python
def test_emit_writes_one_json_line_per_event(tmp_path):
    events.start(tmp_path); events.emit("clip_start", num=1, streamer="Druski")
    events.emit("clip_done", num=1, hook="This dude druski funny af 😭🤣")
    lines = (tmp_path / "events.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(l)["kind"] for l in lines] == ["clip_start", "clip_done"]
    assert "😭" in lines[1]                    # ensure_ascii=False
    assert isinstance(json.loads(lines[0])["t"], float)

def test_emit_never_raises(tmp_path):
    events.start(tmp_path / "file.txt" / "nope")   # parent is not a dir
    (tmp_path / "file.txt").write_text("x")
    events.emit("note", text="hi")                 # must not raise

def test_emit_before_start_is_a_no_op(monkeypatch):
    monkeypatch.setattr(events, "_path", None); events.emit("note", text="hi")

def test_two_threads_never_interleave_lines(tmp_path):
    events.start(tmp_path)
    ts = [threading.Thread(target=lambda: [events.emit("note", text="x" * 500) for _ in range(200)]) for _ in range(2)]
    [t.start() for t in ts]; [t.join() for t in ts]
    lines = (tmp_path / "events.jsonl").read_text().splitlines()
    assert len(lines) == 400 and all(json.loads(l)["kind"] == "note" for l in lines)

def test_usage_reads_tokens_and_tolerates_missing_fields(tmp_path):
    events.start(tmp_path)
    full = SimpleNamespace(model="claude-opus-5-5", usage=SimpleNamespace(input_tokens=1200, output_tokens=300,
                           cache_read_input_tokens=50, cache_creation_input_tokens=0))
    events.usage("judge", full); events.usage("writer", SimpleNamespace()); events.usage("smartcut", None)
    rows = [json.loads(l) for l in (tmp_path / "events.jsonl").read_text().splitlines()]
    assert rows[0] | {"t": 0} == {"t": 0, "kind": "usage", "job": "judge", "model": "claude-opus-5-5",
                                  "input_tokens": 1200, "output_tokens": 300, "cache_read": 50, "cache_write": 0}
    assert rows[1]["input_tokens"] == 0 and rows[2]["job"] == "smartcut"

def test_log_handler_turns_log_lines_into_notes(tmp_path):
    events.start(tmp_path); lg = logging.getLogger("run.test"); lg.addHandler(events.DiaryHandler())
    lg.warning("Druski BLOCKED by safety screen: nudity")
    row = json.loads((tmp_path / "events.jsonl").read_text().splitlines()[-1])
    assert row["kind"] == "note" and row["level"] == "warning" and row["text"].startswith("Druski BLOCKED")
```

- [ ] **Step 2: Run** `python -m pytest tests/test_events.py -q` → FAIL (no module `agent.events`).
- [ ] **Step 3: Implement `agent/events.py`.** Module-level `_path: Path | None` and `_lock = threading.Lock()`; `emit` does `json.dumps(..., ensure_ascii=False) + "\n"`, opens in append mode with `encoding="utf-8"`, writes under the lock, whole body in `try/except Exception: pass`. `DiaryHandler.emit` also swallows everything (never call `handleError`, it prints tracebacks).
- [ ] **Step 4: Run** `python -m pytest tests/test_events.py -q` → 6 passed.
- [ ] **Step 5: Commit** `git add agent/events.py tests/test_events.py && git commit -m "feat: event diary for the dashboard"`

---

### Task 2: The agent writes its diary (emit points, tokens, thumbnails, prices)

**Files:**
- Modify: `AGENT/agent/run.py` (`main()` ~513-602, `make_clip()` ~240-366, `fill_slots` ~436-465 skip/error logs)
- Modify: `AGENT/agent/hooks.py:196` (after `messages.create`), `AGENT/agent/smartcut.py:148`, `AGENT/agent/writer.py:60`
- Modify: `AGENT/agent/groq_stt.py:119` (after a successful transcription)
- Modify: `AGENT/agent/config.py` (add `PRICES`, `GROQ_PER_HOUR`)
- Create: `AGENT/agent/thumb.py`
- Test: `AGENT/tests/test_events.py` (extend), `AGENT/tests/test_thumb.py`

**Interfaces:**
- Consumes: everything from Task 1.
- Produces:
  - `thumb.make_thumb(video: Path, out: Path, at: float = 1.0) -> bool` — `ffmpeg -y -ss {at} -i video -frames:v 1 -vf scale=360:-2 out`; False on any failure (missing ffmpeg, missing file, non-zero exit). Timeout 30 s.
  - `config.PRICES: dict[str, dict[str, float]]` — `{"claude-opus-5-5": {"in": ..., "out": ..., "cache_read": ..., "cache_write": ...}}` in $ per million tokens; `config.GROQ_PER_HOUR = 0.04`.
  - Diary event contract (Task 4's page relies on these exact keys):
    - `batch_start {count: int, lanes: dict[str,int]}`.
    - `clip_start {num, streamer, title, lane}`; `step {num, step}` with `step in events.STEPS`;
    - `clip_done {num, hook, video: "clip_03/clip_03_final.mp4", thumb: "clip_03/thumb.jpg" | null}` (paths relative to the batch folder);
    - `clip_skip {name, reason}`; `batch_done {made, count}`; `usage`, `stt`, `note` as in Task 1.

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_thumb.py
def test_make_thumb_grabs_a_frame(tmp_path):
    vid = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=red:s=320x568:d=2", str(vid)], check=True, capture_output=True)
    assert thumb.make_thumb(vid, tmp_path / "t.jpg") and (tmp_path / "t.jpg").stat().st_size > 0

def test_make_thumb_fails_quietly(tmp_path):
    assert thumb.make_thumb(tmp_path / "missing.mp4", tmp_path / "t.jpg") is False

# tests/test_events.py (add)
def test_hook_judge_reports_its_tokens(tmp_path, monkeypatch):
    events.start(tmp_path); monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    # fake anthropic module whose beta.messages.create returns stop_reason="end_turn", one text block with valid
    # judge JSON ({"hook","title","caption","score","note","name"}), model and usage(input_tokens=900, output_tokens=120)
    install_fake_anthropic(monkeypatch, judge_json, usage_in=900, usage_out=120)
    hooks.claude_hook(SEGMENTS, 0.0, 20.0, SRC)
    row = [json.loads(l) for l in (tmp_path / "events.jsonl").read_text().splitlines() if '"usage"' in l][0]
    assert (row["job"], row["input_tokens"], row["output_tokens"]) == ("judge", 900, 120)

def test_groq_reports_audio_seconds(tmp_path, monkeypatch):
    events.start(tmp_path); monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(groq_stt, "_request", lambda *a, **k: {"duration": 151.5, "segments": [], "words": [], "language": "en"})
    # plus whatever groq_stt needs faked to skip the mp3 conversion (mirror tests/test_groq_stt.py)
    groq_stt.transcribe_groq(AUDIO, tmp_path / "out")
    assert any(json.loads(l) == {**json.loads(l), "kind": "stt", "seconds_audio": 151.5}
               for l in (tmp_path / "events.jsonl").read_text().splitlines())
```
`install_fake_anthropic`, `SEGMENTS`, `SRC`, `AUDIO` are small helpers in the test file; mirror how `tests/test_hooks.py` / `tests/test_groq_stt.py` already build their inputs. Also add one usage test each for `smartcut.claude_cut` (job `"smartcut"`) and `writer._call` (job `"writer"`) using the same fake.

- [ ] **Step 2: Run** `python -m pytest tests/test_thumb.py tests/test_events.py -q` → new tests FAIL.
- [ ] **Step 3: Implement.**
  - `agent/thumb.py` as in Interfaces.
  - `events.usage("judge"|"smartcut"|"writer", resp)` immediately after each `messages.create` returns (before the `stop_reason` check, so tokens are counted even when the answer is thrown away).
  - `events.stt(float(resp.get("duration") or 0))` right after `_write(...)` in `transcribe_groq`.
  - `config.PRICES` / `GROQ_PER_HOUR`: invoke the `claude-api` skill and copy the current per-million-token prices for `config.HOOK_MODEL` (input, output, cache read, cache write). Comment the date you copied them.
  - `run.main()`: after `args.out` is set and before scouting: `events.start(args.out)`; attach `events.DiaryHandler()` to the root logger at INFO; `events.emit("batch_start", count=args.count, lanes=quota)`; `events.emit("step", num=0, step="scout")` before scouting; `events.emit("batch_done", made=len(clips), count=args.count)` at the end. Skip all of this on `--dry-run`.
  - `run.make_clip`: `clip_start` at the top; `step listen` before download/transcribe; `step pick` before the window loop; `step safety` before `screen(...)`; `step write` before `write_post_copy`; `step render` before the render command (emit even when the render is skipped as cached); after `write_post_md`: `ok = thumb.make_thumb(final, clip_dir / "thumb.jpg")`, then `step done` and `clip_done` with paths relative to `out_root`. Every `return None` path emits `clip_skip {name: src["name"], reason: <the same text the log line already says>}`.
- [ ] **Step 4: Run** `python -m pytest -q` → all old tests + new ones pass.
- [ ] **Step 5: Commit** `git commit -am "feat: agent writes steps, tokens and thumbnails to the diary"` (add `agent/thumb.py`, `tests/test_thumb.py` first).

---

### Task 3: Local server (`dashboard/serve.py`)

**Files:**
- Create: `AGENT/dashboard/__init__.py` (empty), `AGENT/dashboard/serve.py`
- Test: `AGENT/tests/test_dashboard.py`

**Interfaces:**
- Consumes: diary files from Task 2 (`output/batch_*/events.jsonl`).
- Produces (HTTP, used by Task 4):
  - `GET /` → `dashboard/index.html` (`text/html; charset=utf-8`).
  - `GET /api/batches` → JSON list of folder names under `OUTPUT_DIR` that contain `events.jsonl`, newest name first: `["batch_2026-12-04", "batch_2026-12-03"]`.
  - `GET /api/events?batch=<name>&from=<n>` → `{"lines": [<event objects>], "next": <int>}`: complete lines with index ≥ n; `next` = number of complete lines so far. Unknown batch → 404.
  - `GET /api/prices` → `{"prices": config.PRICES, "groq_per_hour": config.GROQ_PER_HOUR}` (read at request time, so a price fix also fixes old batches' totals, as the spec says).
  - `GET /files/<batch>/<relative path>` → the file (`video/mp4`, `image/jpeg`), with HTTP Range support for mp4 (phone video players need it). Anything resolving outside `OUTPUT_DIR` → 404.
  - `make_server(output_dir: Path, port: int = 8765) -> http.server.ThreadingHTTPServer` and `main()` (prints `Dashboard ready: open http://127.0.0.1:8765 in Chrome`).

- [ ] **Step 1: Write the failing tests** (start `make_server(tmp_path, port=0)` in a thread, query with `urllib`):

```python
def test_batches_lists_only_folders_with_a_diary(srv):    # srv fixture: (base_url, output_dir)
    (out / "batch_2026-12-03").mkdir(); (out / "batch_2026-12-04").mkdir()
    (out / "batch_2026-12-04" / "events.jsonl").write_text('{"t":1,"kind":"batch_start"}\n')
    assert get_json(base + "/api/batches") == ["batch_2026-12-04"]

def test_no_batches_yet_is_an_empty_list(srv): assert get_json(base + "/api/batches") == []

def test_events_from_returns_only_new_complete_lines(srv):
    f = out / "batch_x" / "events.jsonl"; f.parent.mkdir()
    f.write_text('{"t":1,"kind":"a"}\n{"t":2,"kind":"b"}\n{"t":3,"kind":"c"', encoding="utf-8")  # last line half-written
    r = get_json(base + "/api/events?batch=batch_x&from=1")
    assert [e["kind"] for e in r["lines"]] == ["b"] and r["next"] == 2

def test_emoji_survives(srv):
    (out / "batch_e").mkdir(); (out / "batch_e" / "events.jsonl").write_text(
        json.dumps({"t": 1, "kind": "clip_done", "hook": "funny af 😭🤣"}, ensure_ascii=False) + "\n", encoding="utf-8")
    assert get_json(base + "/api/events?batch=batch_e&from=0")["lines"][0]["hook"] == "funny af 😭🤣"

def test_files_outside_output_are_refused(srv):
    for bad in ["/files/../secret.txt", "/files/batch_x/../../secret.txt", "/files/%2e%2e/secret.txt",
                "/api/events?batch=../x&from=0"]:
        assert status(base + bad) == 404

def test_prices_come_from_config(srv):
    assert set(get_json(base + "/api/prices")) == {"prices", "groq_per_hour"}

def test_video_supports_range_requests(srv):
    # write 1000 bytes to out/batch_x/clip_01/clip_01_final.mp4; GET with "Range: bytes=0-99" -> 206, 100 bytes
```

- [ ] **Step 2: Run** `python -m pytest tests/test_dashboard.py -q` → FAIL.
- [ ] **Step 3: Implement `dashboard/serve.py`** with `BaseHTTPRequestHandler`. Path check: `(output_dir / rel).resolve()` must be relative to `output_dir.resolve()` and batch names must match `^[\w.-]+$`. Read the diary as bytes, split on `b"\n"`, drop the last piece (incomplete or empty). Silence the per-request access log (`log_message` → pass) so Termux isn't flooded every second. `main()` uses `agent.config.OUTPUT_DIR`, port from `--port` (default 8765).
- [ ] **Step 4: Run** `python -m pytest tests/test_dashboard.py -q` → 7 passed.
- [ ] **Step 5: Commit** `git add dashboard tests/test_dashboard.py && git commit -m "feat: local dashboard server"`

---

### Task 4: The page (`dashboard/index.html`) + demo diary

**Files:**
- Create: `AGENT/dashboard/index.html`, `AGENT/dashboard/demo.py`
- Verification script (cloud only, not shipped): `SCRATCH/check_dashboard.js` (Node Playwright)

**Interfaces:**
- Consumes: Task 3's HTTP API; Task 2's event contract.
- Produces: `python -m dashboard.demo [--out output/batch_demo]` → writes a realistic diary for a 6-clip batch that makes 5 (two runs in one file: a short aborted run, then the full one; clip 4 has `thumb: null`; one `clip_skip` "BLOCKED by safety screen"; usage for all 3 jobs; stt events; emoji hooks) spread over ~3 hours of `t`, plus tiny real mp4s and thumbs made with ffmpeg `lavfi` color sources so the wall plays.

- [ ] **Step 1: Implement `dashboard/demo.py`** as above (deterministic: fixed timestamps, no randomness).
- [ ] **Step 2: Implement `dashboard/index.html`.** Required behavior (layout/colors from Global Constraints; animations are the builder's call):
  - State is a pure reducer `apply(state, event)`; the screen re-renders from `state`. `batch_start` resets the state (Review Focus 2).
  - Top to bottom: header (`VIRAL CLIP AGENT`, `@viralclipppps31`, a `LIVE` or `REPLAY` badge) → 7-step tracker (`Scout, Listen, Pick, Safety, Write hook, Render, Done`; done steps gold, active one pulsing gold glow) → "Clip N of COUNT: streamer · title" card → tokens & cost (one bar per job: Judge, Smart cut, Hook writer, with token counts; Groq minutes; total tokens and total `$` counting up) → thinking feed (last 8 `note` texts, newest at the bottom, typed in, `warning` lines in gold) → clips wall (2 columns; thumb or hook-text card; tap → full-screen `<video controls autoplay>` from `/files/<batch>/<video>`).
  - Cost = Σ usage × `prices[model]` / 1e6 (in/out/cache_read/cache_write) + Σ stt seconds / 3600 × `groq_per_hour`, using `/api/prices` (fetched once on load; a model missing from the list costs $0 and its tokens still show). Show 2 decimals.
  - Live: on load, `GET /api/batches`, open the first, poll `/api/events?from=next` every 1000 ms; if no batches, show "Waiting for the agent…" and poll `/api/batches` every 2 s. A `batch_done` stops the pulse and shows "Batch complete: made/count".
  - Replay: a batch picker plus a big `▶ Replay` button. Fetch all lines, start from the last `batch_start`, schedule each event at `min(gap, 4 s)` compressed so the total is 60 s (scale = 60 / Σ capped gaps). `▶ Replay` again restarts from zero.
  - Recording mode: a toggle (🎥) in the header. When on, add `body.rec`; CSS `body.rec .money, body.rec .private { display: none }`. Put every `$` figure in `.money`; feed lines whose level is `error`, and any text containing `/` path segments, get `.private`. Saved in `localStorage["rec"]`.
- [ ] **Step 3: Write `SCRATCH/check_dashboard.js`** (Playwright, viewport 1080×1920, deviceScaleFactor 1): starts against `python -m dashboard.serve --port 8799` with `OUTPUT_DIR` pointing at a temp dir containing only the demo batch, and asserts:
  - after replay finishes (wait 65 s): all 7 steps marked done; wall has 5 cards and the clip-4 card has no `<img>` but shows its hook text; the page shows `Batch complete: 5/6` (the demo makes 5 clips and skips 1);
  - the total tokens shown equals the sum of the demo's usage events (compute it in the script from the diary);
  - with recording mode on, `document.body.innerText` contains no `$`;
  - the aborted first run's clip never appears (Review Focus 2);
  - with an empty output dir, the page shows `Waiting for the agent` (Review Focus 3).
  - saves screenshots `live.png`, `replay_end.png`, `recording_mode.png`, and records a video of the replay (`recordVideo`).
  Add a `--output` flag to `serve.py` if needed for this (default `config.OUTPUT_DIR`).
- [ ] **Step 4: Run** `node SCRATCH/check_dashboard.js` → all asserts pass, screenshots + video written. Look at the screenshots yourself; fix anything ugly or cut off.
- [ ] **Step 5: Commit** `git add dashboard && git commit -m "feat: Mission Control dashboard page + demo diary"`

---

### Task 5: Guide, show D.P., ship

**Files:**
- Modify: `AGENT/README.md` (new section "Watch it work: the dashboard")
- Drive: the START HERE guide (same section), the agent zip

- [ ] **Step 1: README section** in plain English, each command with a one-line explanation: open a 2nd Termux session (swipe in from the left edge → New session), `proot-distro login ubuntu`, `cd ~/vca && . ~/venv/bin/activate`, `python -m dashboard.serve`, open `http://127.0.0.1:8765` in Chrome; then start the agent in the first session as usual. Replay + recording mode + Android screen recorder (Quick Settings → Screen record). `python -m dashboard.demo` to try it without a run.
- [ ] **Step 2: Run** `python -m pytest -q` → everything passes (report the count).
- [ ] **Step 3: Show D.P.** the three screenshots and the replay video (SendUserFile, render). **Wait for his OK**; apply his changes (back to Task 4 steps) before shipping.
- [ ] **Step 4: Ship** (only after his OK): rename the current Drive zip to `viral_clip_agent_code (OLD - Dec 3, before dashboard).zip`; zip `AGENT/` without `.git`, `__pycache__`, `output/batch_demo`, `.pytest_cache` (same contents list as the zip we downloaded plus `dashboard/`, `agent/events.py`, `agent/thumb.py`, new tests); upload as `viral_clip_agent_code.zip` to the same folder; add the dashboard section to the START HERE guide.
- [ ] **Step 5:** Add a short "dashboard built + shipped" status line to the spec in this repo, commit, push to `claude/termux-video-rendering-h6mc34`.
