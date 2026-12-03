# Banner yellow highlight = the person the hook names (short design)

Date: Thu Dec 3, 2026 (approved by D.P. in chat, Wed Dec 2 ~11:40 PM ET)
Code: the Viral Clip Agent (`viral_clip_agent_code.zip` on Drive, "3 - Agent Code"), not this repo's `termux/` kit.

## Intent
The yellow name marker on the hook banner stopped showing on interview clips (Clips 15-18).
Confirmed cause (test, Dec 2): `agent/run.py` passes the CHANNEL name as `--hook-highlight`
("First We Feast" -> 0 yellow pixels), but interview hooks name the GUEST ("Druski" -> marker shows).
`render_clip.make_hook_banner` itself works.

## Goal / non-goals
- Goal: the marker lands on the person the hook is about, whenever that name is in the hook.
- Non-goals: no change to the banner look, the hook wording, or the scoring (that's problem A, next).
- Anti-goal: a marker on the wrong word, or a crash/blank banner when no name matches.

## Approaches
1. **Claude's hook writer also returns `name` (who the hook is about); use it if it's in the hook,
   else fall back to the channel name.** Picked (D.P. approved). Uses the call we already make; no extra cost.
2. Guess the guest from the video title with a regex. Rejected: titles vary too much ("ft.", "|", "on").
3. Highlight every capitalised word. Rejected: would mark random words.

## Design
- `agent/hooks.py`: add `name` (string, may be empty) to the Claude JSON schema + prompt; return it as `auto["name"]`.
  Built-in writer returns `name = display_name(streamer)`.
- `agent/hooks.py`: new `pick_highlight(hook, candidates)` -> the first candidate whose words appear in the hook
  (same matching as the banner: case-insensitive, "Druski's" counts); if none match, the last candidate (the channel name,
  same as today).
- `agent/run.py`: highlight = `edit["highlight"]` if D.P. set one, else `pick_highlight(hook, [auto name, channel name])`.
- Tests: `pick_highlight` picks the guest over the channel; falls back to channel; possessive works.

## Left to the builder
Wording of the prompt line for `name`.
