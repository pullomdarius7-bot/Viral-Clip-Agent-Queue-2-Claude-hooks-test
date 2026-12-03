# Banner Highlight = Guest Name Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The yellow marker on the hook banner lands on the person the hook names (the guest), not the channel.

**Architecture:** Claude's hook writer also returns `name`; a new `hooks.pick_highlight()` picks the first candidate name that appears in the hook (guest, then channel); `run.py` passes that to `render_clip.py --hook-highlight`.

**Tech Stack:** Python 3, pytest. Code lives in the unzipped `viral_clip_agent_code.zip` (scratch folder), shipped back to Drive as a new zip.

**Spec:** `docs/superpowers/specs/2026-12-03-banner-highlight-guest-name-design.md`

## Global Constraints
- No change to banner look, hook wording rules, or scoring.
- A hand-set `edit.json` `"highlight"` always wins.
- If no candidate is in the hook, fall back to the channel display name (today's behaviour).
- Name matching must agree with `render_clip._name_spans` (case-insensitive, trailing `'s`/`’s` and punctuation ignored).

## Review Focus
- Hook says "Druski's" (possessive) -> still highlights "Druski".
- Claude returns `name` = "" or a name not in the hook -> channel fallback, no crash.
- Multi-word guest ("Post Malone") -> both words matched as one name.
- Old Claude reply without `name` key (schema mismatch) -> `.get` default, no KeyError.
- Built-in writer (no API key) -> name = channel display name.

---

### Task 1: `name` from the hook writer + `pick_highlight`

**Files:**
- Modify: `agent/hooks.py` (`_SYSTEM`, `_SCHEMA`, `quote_hook`, `claude_hook`, new `pick_highlight`)
- Test: `tests/test_hooks.py`

**Interfaces:**
- Produces: `pick_highlight(hook: str, candidates: list[str | None]) -> str | None`; hook dicts gain key `"name": str`.

- [ ] **Step 1: Failing tests**
```python
def test_highlight_prefers_the_guest_named_in_the_hook():
    assert hooks.pick_highlight("Druski roasts the WHOLE Atlanta bus", ["Druski", "First We Feast"]) == "Druski"
    assert hooks.pick_highlight("Druski's bus roast went too far", ["Druski", "First We Feast"]) == "Druski"
    assert hooks.pick_highlight("Post Malone was SO awkward here", ["Post Malone", "Breakfast Club"]) == "Post Malone"

def test_highlight_falls_back_to_the_channel():
    assert hooks.pick_highlight("Nobody saw this coming", ["", "First We Feast"]) == "First We Feast"
    assert hooks.pick_highlight("Nobody saw this coming", [None, "Kai Cenat"]) == "Kai Cenat"

def test_built_in_writer_names_the_streamer(monkeypatch):
    monkeypatch.setenv("AGENT_HOOKS", "builtin")
    assert hooks.write_hook([], 0, 20, {"streamer": "kaicenat"})["name"] == "Kai Cenat"
```
- [ ] **Step 2:** `python -m pytest tests/test_hooks.py -q` -> FAIL (`pick_highlight` missing).
- [ ] **Step 3:** Implement. Schema adds `"name": {"type": "string"}` (required). Prompt adds a `- name:` line: the person the hook is about, spelled exactly as in the hook, empty if the hook names nobody. `claude_hook` returns `"name": data.get("name", "")`; `quote_hook` returns `"name": name`. `pick_highlight` uses the same word-cleaning regex as `render_clip._name_spans`; returns the last non-empty candidate when none match.
- [ ] **Step 4:** `python -m pytest tests/test_hooks.py -q` -> PASS.

### Task 2: wire it into `run.py`

**Files:**
- Modify: `agent/run.py:33` (import), `agent/run.py:319`
- Test: `tests/test_hooks.py` (banner check)

**Interfaces:** Consumes `pick_highlight`, `auto["name"]`.

- [ ] **Step 1:** Replace the `--hook-highlight` value with `edit.get("highlight") or pick_highlight(hook, [auto.get("name"), display_name(src["streamer"])])`.
- [ ] **Step 2:** Full suite `python -m pytest -q` -> all pass (count noted).
- [ ] **Step 3: Real check.** Render the Clip 15 banner via `render_clip.make_hook_banner(hook, out, highlight=pick_highlight(hook, ["Druski", "First We Feast"]))` -> yellow pixels > 0; show D.P. the PNG.

### Task 3: ship

- [ ] Re-zip the code; on Drive rename the old zip "viral_clip_agent_code (OLD - Dec 3, before highlight fix).zip", upload the new one; add an UPDATE to CLAUDE.md (project memory) the same way (rename OLD + upload).
- [ ] Commit spec + plan to this repo's branch `claude/termux-video-rendering-h6mc34` and push.
