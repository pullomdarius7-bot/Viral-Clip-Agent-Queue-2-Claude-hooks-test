# Hook Writer with D.P.'s Voice Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A second Claude step writes each finished clip's hook, caption, title and hashtags in D.P.'s voice from the transcript + frames; emoji show on the banner.

**Architecture:** The judge (`hooks.claude_hook`) keeps scoring and drafting. A new `agent/writer.py` runs once per winning clip after the safety screen, reads `VOICE_GUIDE.md` + `TASTE_GUIDE.md` + `work/safety_sheet.jpg`, caches its result in `work/post_copy.json`, and falls back to the (banned-phrase-checked) draft. `render_clip.py` draws colour emoji with Noto Color Emoji or strips them when the font is missing. `postkit.py` uses the new caption alone and clip-specific hashtags.

**Tech Stack:** Python 3, Pillow, anthropic SDK, pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-hook-writer-voice-design.md`

**Execution (D.P., Thu Dec 3):** subagent-driven; every helper agent on model `sonnet` (Sonnet 5.5), effort `medium`.

**STATUS (Thu Dec 3, ~1:15 AM ET): BUILT + SHIPPED.** Tasks 1-4 done with helper agents (each reviewed), whole-branch review +
one fix wave, 224 tests pass (+1 old classics failure). D.P. approved the banner preview (small emoji fine) and Claude's examples
("ship it"). New zip on Drive, old one renamed "(OLD - Dec 3, before hook writer)"; CLAUDE.md + profile updated the same way.
Changes after the plan, with D.P.: hashtags YES in captions, NO in the hook (his correction; Claude had first removed them from
captions too); emoji never sit alone on a banner line; Claude's examples rewritten with no real names; writer max_tokens 16000;
a tag already in the caption isn't repeated in the hashtag line. OPEN: the emoji-font line is in README + CLAUDE.md but NOT in the
START HERE Google Doc (no Google Docs connector in this chat).

**Where the code is:** Drive "3 - Agent Code" > `viral_clip_agent_code.zip` (uploaded Thu Dec 3 ~12:45 AM ET, already has the
highlight fix). Unzip into its own scratch folder, `git init` it so each task commits locally; it ships back as a new zip (Task 5).

## Global Constraints
- Banner: max 60 characters (emoji count as 1), max 3 lines, **max 2 emoji** (extra dropped).
- Emoji font lookup order: `assets/fonts/NotoColorEmoji.ttf`, then `/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf`. CBDT font: load at size **109**, draw with `embedded_color=True`, scale. Not shipped in the zip.
- No emoji font found -> strip emoji (today's behaviour), warn once.
- Judge prompt `hooks._SYSTEM` and scoring are NOT changed.
- Writer: model `config.HOOK_MODEL`, effort `"high"`, JSON schema output, one call per clip; any failure -> the draft.
- Caption on TikTok/Instagram = writer caption only (no hook first). Hook and caption must say different things.
- Hashtag order: writer tags (max 3, replace the channel-name default) -> lane tags -> platform tag; platform tag always kept (#shorts YT cap 6, #fyp TikTok cap 5, #reels Instagram cap 5). Non-gaming lanes drop `streamer`/`twitch`. `edit.json` `tags` replace writer tags.
- `edit.json` hook/title/caption/tags win field by field; both hook+title set -> no writer call.
- Runs on D.P.'s phone: no new packages.
- Banned phrases (minimum): "NOT ready for this", "Nobody expected this", "broke the internet", "you won't believe", "wait for it", "chat lost it", "this is crazy", "insane moment". Match case-insensitively.

## Review Focus
- Hook with 3+ emoji or emoji-only words -> max 2 drawn, no empty boxes, text still centred.
- Writer returns a hook over 60 chars or with a banned phrase -> trimmed / retried once / draft.
- `safety_sheet.jpg` missing (safety override) -> writer runs text-only, no crash.
- Re-run with the same cut -> `post_copy.json` reused, no API call; different cut -> new call.
- Old `edit.json` with only `hook` -> writer still fills caption/title/tags, hook stays D.P.'s.

---

### Task 1: Colour emoji on the banner

**Files:** Modify `skill_scripts/render_clip.py` (`make_hook_banner`, `_wrap_px`, new helpers) · Test: create `tests/test_banner_emoji.py`

**Interfaces:** Produces `emoji_font_path() -> Path | None`; `make_hook_banner(text, out_png, highlight=None, width=1080)` unchanged signature, now emoji-aware.

- [ ] **Step 1: Failing tests**
```python
def test_banner_draws_colour_emoji(tmp_path):  # skip if emoji_font_path() is None
    p = rc.make_hook_banner("druski had the WHOLE bus 😭🤣", tmp_path / "b.png")
    # count pixels that are neither white/black/grey nor yellow: > 500
def test_emoji_widen_the_box(tmp_path):  # box width with emoji > same text without
def test_max_two_emoji_on_banner(tmp_path):  # "a 😭😭😭😭" -> colour px ≈ same as "a 😭😭" (within 10%)
def test_no_emoji_font_strips_them(tmp_path, monkeypatch):
    monkeypatch.setattr(rc, "emoji_font_path", lambda: None)
    rc.make_hook_banner("funny af 😭", tmp_path / "b.png")  # no exception; output == banner of "funny af"
def test_highlight_still_works_with_emoji(tmp_path):  # "Druski funny af 😭", highlight "Druski" -> yellow px > 0
```
- [ ] **Step 2:** `python -m pytest tests/test_banner_emoji.py -q` -> FAIL.
- [ ] **Step 3: Implement.** Split each word into text/emoji runs (reuse the emoji regex from `agent/hooks._EMOJI`, copied, since render_clip is standalone). Width of an emoji = scaled glyph width at the line's cap height; `_wrap_px` and box widths use that measure. Drop emoji after the 2nd. No font -> strip before layout.
- [ ] **Step 4:** tests PASS; full suite `python -m pytest -q` -> only the known `test_classics::test_shipped_classics_file_has_no_real_entries_yet` failure.
- [ ] **Step 5:** commit "banner: colour emoji".

### Task 2: Voice guide, banned phrases, clean fallbacks

**Files:** Create `VOICE_GUIDE.md` · Modify `agent/taste.py`, `agent/hooks.py` (`banner_safe`, `_TEMPLATES`, `write_hook`) · Test: `tests/test_hooks.py`

**Interfaces:** Produces `taste.voice() -> str`; `taste.banned_phrases() -> list[str]`; `hooks.has_banned(text: str) -> bool`; `banner_safe` keeps up to 2 emoji.

- [ ] **Step 1: Failing tests**
```python
def test_banned_phrases_load_from_voice_guide():
    assert "not ready for this" in [b.lower() for b in taste.banned_phrases()]
def test_has_banned_is_case_insensitive():
    assert hooks.has_banned("Kai was not READY for this") and not hooks.has_banned("Druski funny af")
def test_templates_never_use_banned_phrases():
    assert not any(hooks.has_banned(t.format(name="X", what="Y")) for t in hooks._TEMPLATES)
def test_banner_safe_keeps_two_emoji():
    assert hooks.banner_safe("funny af 😭🤣🔥") == "funny af 😭🤣"
def test_judge_draft_with_banned_phrase_falls_back(monkeypatch):
    # monkeypatch claude_hook -> {"hook": "Kai was NOT ready for this", ...score 8}; write_hook(...)["hook"] has no banned phrase, score 8 kept
```
- [ ] **Step 2:** FAIL. **Step 3:** `VOICE_GUIDE.md` sections: `## D.P.'s examples` (the 3 from the spec, verbatim), `## Rules`, `## Claude's examples` (5-8, marked as Claude's, mix of hooks/captions/side-picking questions), `## Banned phrases` (one per `- ` line; `banned_phrases()` parses only that section), `## Slang notes`. `voice()` cached like `guide()`. `write_hook`: if the Claude draft's hook `has_banned`, swap in `quote_hook`'s hook (keep score/note). Update existing tests that assert the old emoji-stripping of `banner_safe` (`test_banner_never_contains_emoji`) to the 2-emoji rule.
- [ ] **Step 4:** PASS + full suite. **Step 5:** commit "voice guide + banned phrases".

### Task 3: The writer

**Files:** Create `agent/writer.py` · Modify `agent/config.py` (`WRITER_EFFORT = "high"`) · Test: create `tests/test_writer.py`

**Interfaces:** Consumes `taste.guide()`, `taste.voice()`, `hooks.has_banned`, `hooks.window_lines`, `hooks.display_name`. Produces `write_post_copy(segments: list[dict], start: float, end: float, src: dict, work: Path, draft: dict) -> dict` with keys `hook, title, caption, tags (list[str]), name, by` (`by="Claude writer"` on success; draft's `by` on fallback).

- [ ] **Step 1: Failing tests** (fake client via monkeypatch of `writer._call`; no network)
```python
def test_writer_returns_its_copy(tmp_path):  # _call -> valid JSON; out["by"] == "Claude writer", tags == ["Tupac","FaithEvans"]
def test_writer_falls_back_on_error(tmp_path):  # _call raises -> out == draft fields
def test_writer_retries_banned_once_then_draft(tmp_path):  # _call returns banned hook twice -> draft; called exactly 2 times
def test_writer_trims_limits(tmp_path):  # 90-char hook -> len <= 60; title <= 80; tags[:3]; '#' stripped
def test_writer_cache_reused_for_same_cut(tmp_path):  # 2nd call same start/end -> _call not called; other cut -> called
def test_writer_text_only_without_sheet(tmp_path):  # no safety_sheet.jpg -> message has no image block, still returns copy
def test_no_key_means_draft(tmp_path, monkeypatch):  # hooks.claude_available() False -> draft, _call not called
```
- [ ] **Step 2:** FAIL. **Step 3:** `_call(system: str, content: list) -> dict` wraps `anthropic.Anthropic().beta.messages.create` like `hooks.claude_hook` (same betas/fallbacks), `output_config={"effort": config.WRITER_EFFORT, "format": {...schema...}}`. Content = text (channel, guest hint from video title, lane, clip length, judge's note, timed transcript) + the sheet as a base64 JPEG image block if present. Prompt states: react like a fan, use one concrete detail from transcript/frames, hook ≤ 60 chars ≤ 2 emoji, caption different from hook (question that picks sides when two sides exist), never quote the final punchline line verbatim, star swears, no slurs, never invent events, `name` = person the hook names. Cache file `work/post_copy.json` = `{"start", "end", "copy"}`; reuse when start/end match to 0.01 s.
- [ ] **Step 4:** PASS + full suite. **Step 5:** commit "writer step".

### Task 4: Wire into the run + post sheet

**Files:** Modify `agent/run.py:~268-345`, `agent/postkit.py:50-120` · Test: `tests/test_postkit.py`, `tests/test_run.py`

**Interfaces:** Consumes `write_post_copy`. Post meta gains `tags` from writer.

- [ ] **Step 1: Failing tests**
```python
def test_caption_is_writer_caption_only(tmp_path):
    # meta hook "Druski funny af", caption "Who's cappin 🧢?" -> TikTok + Instagram blocks contain caption, NOT the hook line
def test_hashtags_order_and_platform_tag_kept(tmp_path):
    # interviews lane, tags ["Tupac","FaithEvans","DJVlad"] -> TikTok line starts "#tupac #faithevans #djvlad" and contains "#fyp", no "#twitch"/"#streamer"; IG contains "#reels"; YT contains "#shorts"; counts 5/5/6 max
def test_gaming_keeps_stream_tags(tmp_path):  # gaming lane -> "#twitch" present
```
plus a `test_run.py` check that a source with `edit.json` hook+title never calls `write_post_copy` (monkeypatch to raise).
- [ ] **Step 2:** FAIL. **Step 3:** run.py: after the safety screen passes (or is overridden) call `write_post_copy(heard["segments"], start, end, src, work, auto)` unless edit has hook+title; then `hook = banner_safe(edit.get("hook", copy["hook"]))`, title/caption/tags from edit else copy; highlight via `pick_highlight(hook, [copy["name"], channel])`; `hook_by` reflects `copy["by"]`. postkit: drop `hook_caption`; platform base lists = lane-aware; reserve the platform tag before the cap. Fix the existing postkit test that expected the hook in the caption.
- [ ] **Step 4:** PASS + full suite. **Step 5:** commit "run + post sheet use the writer".

### Task 5: Preview, then ship (D.P. approves first)

- [ ] Render one banner with emoji from a VOICE_GUIDE example; send D.P. the PNG + the "Claude's examples" section. **Wait for his OK.**
- [ ] Add to the START HERE phone guide: `apt install fonts-noto-color-emoji` (one line, "type as one line").
- [ ] Re-zip; on Drive rename old zip "(OLD - Dec 3, before hook writer)", upload new; CLAUDE.md UPDATE (rename OLD + upload). Commit plan status to this repo and push.
