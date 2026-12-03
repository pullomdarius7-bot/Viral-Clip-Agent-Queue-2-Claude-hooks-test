# Hook writer with D.P.'s voice (design)

Date: Thu Dec 3, 2026 (D.P. picked approach 1 and emoji option 1 in chat, ~12:30 AM ET)
Code: the Viral Clip Agent (`viral_clip_agent_code.zip` on Drive, "3 - Agent Code"), not this repo's `termux/` kit.
Follows: `2026-12-03-banner-highlight-guest-name-design.md` (already built: `pick_highlight`, hook JSON `name`).

## Intent (D.P.'s words)
"I like the hooks and captions Claude writes in chat better than the agent's." The agent's are generic: "they can be
written just from reading the title of the video. There is no personalized style." Good ones "show that I actually
watched, and understand what's going on in the clip."

D.P.'s examples (the reference set; keep them verbatim in the voice guide):
- Clip 15 (Druski, Hot Ones) hook: `This dude druski funny af 😭🤣`
- Clip 16 (DJ Vlad, Tupac / Faith Evans) caption: `Who's cappin 🧢? #Tupac or #FaithEvans ?`
- Clip 14 (Rainwater) hook: `That boy rainwater sound shook lmfao`
What they share: a viewer reacting in a casual texting voice; a detail you only get by watching; questions that pick
sides to start comment arguments. Claude's addition (D.P. didn't object): pair the voice with ONE concrete detail from the
clip so "funny af" isn't generic, e.g. `Druski had the WHOLE bus crying 😭🤣`.

## Goals
1. Hooks and captions in D.P.'s voice: casual, reacting, slang where it fits naturally (af, lmfao, cappin, shook, no cap…),
   built on a specific detail from the clip's words or pictures.
2. Emoji show on the burned-in banner (real colour emoji, not a broken box).
3. Captions: short reaction or a side-picking question when the clip has two sides (beef, he-said/she-said), with
   hashtags for the people/topic in it (#Tupac #FaithEvans), not fixed stream tags.

## Non-goals
- Scoring / which moments get picked (stays as is; that's the motivation-lane queue item).
- The agent UI (problem C, parked).
- The post sheet's "Full stream" / category text for interviews (separate queue item), except the hashtags below.

## Anti-goals (a failure even if it runs)
- Forced or stale slang ("fellow kids" voice), slang in every line, made-up events, a punchline spelled out so nobody
  needs to watch, slurs, unstarred swears, any banned stale phrase.
- A clip lost because the new writer failed (it must always fall back).

## Constraints
- Banner: max 60 characters, max 3 lines (existing). Emoji count as 1 character each; max 2 emoji on the banner.
- Emoji font: Noto Color Emoji (`NotoColorEmoji.ttf`, 10.8 MB, CBDT bitmap: Pillow draws it only at size 109 with
  `embedded_color=True`, then it is scaled). Too big for the Drive zip (~3 MB connector limit): NOT shipped in the zip.
  Phone: `apt install fonts-noto-color-emoji` (add to the START HERE guide). Lookup order: `assets/fonts/NotoColorEmoji.ttf`,
  then `/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf`. If no emoji font is found, strip emoji as today (log a warning once).
- Must run on D.P.'s phone (Termux + Ubuntu, low memory): no new heavy packages; Pillow only.
- Never post for D.P.; he posts by hand from the post sheet.
- Model: `config.HOOK_MODEL` (claude-opus-5-5). Same API key handling as `hooks.claude_hook`.

## Approaches (D.P. picked 1)
1. **Split judge and writer.** Today's single call keeps scoring each candidate moment (and still drafts a hook, used
   only as a fallback). Once a moment wins, a NEW writer call runs once per clip, at higher effort, with the voice guide,
   D.P.'s examples, banned phrases, the timed transcript and a picture of the clip's frames. Picked: best quality, the only
   option that "sees" reactions; costs one extra call per finished clip.
2. One call, better prompt, no frames. Cheapest to build; writing stays rushed and blind. Rejected.
3. Option 1 + 2 backup hooks in the post sheet. Offered as an add-on; D.P. didn't ask for it. Not built.

## Design (decided)
- **New file `VOICE_GUIDE.md`** (repo root, next to TASTE_GUIDE.md): D.P.'s examples verbatim, the voice rules above,
  Claude-written examples in the same style (marked as Claude's), a banned-phrases list (at least: "NOT ready for this",
  "Nobody expected this", "broke the internet", "you won't believe", "wait for it", "chat lost it", "this is crazy",
  "insane moment"), and slang notes (use only where a real fan would; never more than one slang term per line).
  Loaded like `taste.guide()`. D.P. edits it to change the voice.
- **New `agent/writer.py`**: `write_post_copy(segments, start, end, src, frames_jpg: Path | None, draft: dict) -> dict`
  returns `{hook, title, caption, tags, name, by}`. Input: taste guide + voice guide (system), timed transcript, video
  title, channel/guest, lane, clip length, the scorer's note, and the frame sheet image. Effort "high". JSON schema output.
  On any failure returns `draft` (the judge's hook/title/caption) unchanged, `by` kept.
  `tags`: 1-4 hashtags for the people/topic (no `#`), e.g. ["Tupac", "FaithEvans"].
- **Frames:** reuse `work/safety_sheet.jpg` (the safety screen's 8-frame sheet, already made before render). If it's
  missing (safety override), the writer goes text-only.
- **run.py:** after the safety screen passes and before render: `auto = write_post_copy(...)` unless `edit.json` has
  both `hook` and `title`. Hand-written `hook`/`title`/`caption`/`tags` in edit.json still win field by field. Then
  `hook = banner_safe_or_emoji(...)` and `pick_highlight` as today.
- **The judge prompt (`hooks._SYSTEM`) is NOT changed** (Claude's call: changing it could shift scoring). The judge keeps
  "no emoji" and the curiosity rule; only the WRITER's prompt drops "don't give away the punchline". The writer may react to
  the moment but must not quote the final punchline line word for word.
- **Fallbacks are clean too (Claude's call):** the built-in `_TEMPLATES` that are on the banned list get rewritten; the
  judge's draft is checked against the banned list and, if it hits, replaced by the built-in quote hook.
- **Writer output is saved (Claude's call):** `work/post_copy.json` keyed by the cut's start/end; a re-run with the same cut
  reuses it (no new call, same hook, no forced re-render). Delete the file to get a fresh write.
- **Banner emoji (`skill_scripts/render_clip.py`):** `make_hook_banner` measures and draws emoji runs with the emoji font
  (scaled to the text's cap height), so box widths include them. `banner_safe` keeps emoji when an emoji font is
  available, else strips them. Max 2 emoji on the banner (extra ones dropped).
- **Post sheet hashtags (`postkit.py`) (Claude's call):** order = writer tags (max 3, replace the channel-name default) ->
  lane tags -> platform tag, and the platform tag (#fyp TikTok, #reels Instagram, #shorts YouTube) always survives the cap
  (YouTube 6, TikTok 5, Instagram 5). Interviews/entertainer/motivation drop `streamer`/`twitch`; gaming keeps them.
  `edit.json` `tags` still replace the writer's tags. **Caption layout (D.P., Thu Dec 3):** the TikTok/Instagram caption is the writer's caption ONLY (no hook
  repeated first). "The hook and the caption don't have to be the same": the writer must make them say different things.
- **Tests:** emoji banner draws coloured pixels and wider box; no-emoji-font fallback strips; writer falls back to draft
  on API error / bad JSON; writer output trimmed to limits; banned phrase in output -> fallback to draft? (see below);
  postkit tags per lane.
- **Banned-phrase check in code too:** if the writer's hook contains a banned phrase, retry once; if still there, use it
  anyway? -> decided: retry once, then fall back to the judge's draft.

## Left to the builder
Exact prompt wording; Claude-written voice examples (5-8, D.P. reviews them in the preview); emoji vertical alignment;
how the banned list is parsed out of VOICE_GUIDE.md.

## Verification (show D.P. before shipping)
D.P. (Thu Dec 3, approving the design): no re-writing of clips already rendered; the new process starts with the NEXT batch.
So before the zip ships, D.P. sees: (1) VOICE_GUIDE.md's Claude-written examples, and (2) one rendered banner with emoji.
The next batch's post sheets are the real test (D.P. reviews every sheet before posting anyway).
