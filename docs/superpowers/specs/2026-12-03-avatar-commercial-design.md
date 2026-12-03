# Design: "Viral Clip Agent" avatar commercial (Termux-rendered)

Date: Dec 3, 2026 · Owner: D.P. (@viralclipppps31) · Status: final draft, waiting for D.P.'s approval

## 1. Why we're making this

D.P. wants podcasters and streamers to **DM him** so he can clip their streams with his Viral Clip
Agent: free clips first, then a monthly plan. This video is the first post that asks for those DMs. It goes
out free (not a paid ad) as a Reel/Short on his own TikTok, Instagram and YouTube pages, all
@viralclipppps31.

Success = creators DM him the word **CLIPS**. Views are nice, but DMs are the goal.

## 2. Goals, non-goals, anti-goals

**Goals**
- A grade-A, 1080x1920 vertical video, about 30 seconds long, starring D.P.'s cartoon avatar speaking D.P.'s own new voice-over.
- The avatar's mouth moves with his words; the body sways, breathes and bounces; the forearms bend at the elbow
  and make cued gestures on key words.
- The video renders on D.P.'s phone in **Termux** with one command, using free tools (Python, Pillow, ffmpeg).
- D.P. can re-record or rewrite later (podcaster-only or streamer-only versions) **without anyone re-timing things by hand**.

**Non-goals (for this version)**
- Separate podcaster and streamer versions. They come later, made by D.P. with the same tool.
- Background music. D.P. adds a trending sound inside each app at low volume (this helps reach, and baked-in music can get muted for copyright).
- Real finger movement (the index finger actually pointing) and the head turning on its own. The avatar picture only has relaxed hands,
  and the locs hang over the shoulders, so neither can be rigged from it.
- Paid avatar services (HeyGen and similar).

**Anti-goals (it fails if any of these happen, even if it "works")**
- Any claim we didn't fact-check (see section 4). No view promises, no price, no test count, no "any platform".
- Any real person's likeness (the old rapper look-alike posters are gone).
- Any typo or garbled AI text on screen.
- Captions or key art hidden under TikTok/Instagram/YouTube buttons.
- Captions that misspell the script (for example "Viral Clip Agent" or "CLIPS" written wrong).

## 3. Constraints

- Renders on an Android phone in Termux: `pkg install python python-pillow ffmpeg`. No GPU, no paid APIs
  except Groq. D.P.'s key is already saved in Termux as GROQ_API_KEY from his agent runs (confirmed Dec 3), and the tool reads it from there.
- Target render time on the phone: about 15 minutes at most for 30 seconds of video.
- The avatar's moving parts are measured for **this exact avatar picture** (grey tracksuit, 765x1024). A different picture needs new measurements.
- Fonts: TikTok Sans (SIL Open Font License), already in D.P.'s agent at `assets/fonts/`.

## 4. The script (final, approved by D.P.)

> Podcasters, streamers: hours of content and zero clips posted? Stop editing by hand.
> My Viral Clip Agent takes your Twitch or YouTube stream, finds the best moments, and cuts right on the punchline, with captions and your logo already on.
> Within 24 hours, they're sitting in your Google Drive, ready to post.
> DM me "CLIPS" and I'll clip your latest stream for free. Three clips. First ten creators only.

Fact-check notes (from D.P.'s agent code, Dec 3):
- "Cuts right on the punchline": true when the agent's Claude key is set (the smart-cut step).
- "Captions and your logo": true. The watermark step uses whatever logo file is loaded, so for a client it's swapped to their logo.
- "Twitch or YouTube": true. Kick is turned off by default.
- "Within 24 hours": D.P.'s choice. The agent takes 2–3 hours per stream, so this leaves room for a queue of 10.
- **Before posting**, D.P. does one test run of the agent on a client-style link (a podcast on YouTube) with the direct-link setting (`--sources`).
  It isn't proven on a client's link yet.
- Not in the video: the test count (now 172, with 1 outdated test failing), the price, any view numbers.

## 5. What the viewer sees (timeline)

Times are approximate. **Every change is tied to a word in the recording, not to a clock time**, so a new recording lines up on its own.

| Starts on the word… | Scene | Avatar | Gestures |
|---|---|---|---|
| (start) "Podcasters" | Bedroom (frustrated kid, crown poster) | Full body, standing right of center (so the frustrated kid stays visible) | both arms "out" on "Podcasters", right "raise" on "zero clips" |
| "Stop" | Cut to the monitor scene | **Inside the monitor screen**, waist-up, talking | none visible in-monitor (hands are below the frame); body sway only |
| "Stop" → "punchline" | Monitor, camera pushes in slowly until the screen fills most of the frame | inside monitor | — |
| "Within" | Monitor; the **"3 clips ready"** box glows/pulses | inside monitor | — |
| "DM" | Closing look: the monitor scene, zoomed out and softly blurred, as a backdrop | Full body again, standing in front | right "across" on "DM me", **both "raise" on "free"**, left "point" on "First ten" |
| end of audio + 0.7 s | hold the last frame | — | arms come back to rest |

**Captions** run through the whole video: big word-by-word captions in TikTok Sans ExtraBold, white with a black outline;
the word being spoken turns yellow (#FFD600, from the logo). Shown 2–4 words at a time. "CLIPS" and "free" always in yellow, all caps.

**Safe zones** (all three apps): nothing important in the top 10%, the bottom 22%, or the right 14% of the frame.
Captions sit in the middle band, around 58–66% down the screen. The full-body avatar stands with its feet just above the bottom 22% line and its body clear of the right edge.

## 6. Pictures (assets)

All fixed pictures are made once (here, in the cloud session) and committed to the repo under `termux/assets/`. D.P. downloads them; the phone never redoes this step.

- `scene1_bedroom.png`: the frustrated-kid bedroom, with the poster replaced by D.P.'s crown logo + "@viralclipppps31" + a red/yellow/green stripe. Tape redrawn.
- `scene2_monitor.png`: the agent monitor, with the poster replaced (logo with the handle on top); typos fixed:
  title "Viral Clip Agent", "Clipping your stream… 64%", "Finding the best moments", "3 clips ready".
  **The drawn avatar inside the monitor's preview window is painted out**, so the live one can go there.
- `avatar.jpg`: the full-body avatar (unchanged).
- The draft version of these fixes was shown to D.P. and accepted (spike, Dec 3).

## 7. How the avatar moves

Same rig as the current `termux/avatar_animate.py` (D.P. saw it working):
- **Mouth**: opens with how loud the voice is (teeth showing from medium, tongue when wide), and the chin drops a little.
- **Body**: slow sway, breathing, a small bounce on loud words.
- **Arms**: forearms bend at the elbow; small "talking hands" on their own; big poses (`out`, `raise`, `point`, `across`, `rest`) from the cue list.
- **Inside the monitor**: the same rigged avatar, cut off at the waist, fitted into the preview window
  (window corners in the scene picture: about (217,320)–(495,497)), with a faint screen glow and scan-line tint so it looks like it's on the display.
  Placed centered, the head near the top third of the window.

## 8. How it runs (one command)

```
python make_commercial.py --voice my_voice.m4a
```
The tool:
1. **Gets word timings** from D.P.'s recording through Groq's speech-to-text (whisper-large-v3-turbo), using his GROQ_API_KEY. It saves them to `words.json` next to the recording,
   so a re-render doesn't call Groq again. **Corrects the words to the script's spelling** (matches the transcribed words to `script.txt`),
   so captions never show a transcription mistake.
2. Reads `plan.txt`: the scene changes, gestures and caption highlights, each tied to a word ("on 'Stop': scene monitor").
3. Draws every frame (scene, camera move, avatar, captions) and hands them to ffmpeg, plus the audio.
4. Writes `commercial.mp4` and prints where it is.

Options: `--preview 8` (first 8 seconds only, for a quick look), `--size 720x1280` (faster).
If there's no Groq key, it stops with a plain message saying how to set one.

## 9. D.P.'s recording guidance

- Quiet room, phone about 6 inches away, any voice recorder app (m4a is fine).
- One second of silence before speaking and after the last word.
- Normal, confident pace: the whole script in about 28–32 seconds. Punch "Stop", "free" and "CLIPS".
- If one take has a stumble, record it again rather than editing.

## 10. Approaches considered

- **A. All on the phone in Termux (chosen by D.P.).** Free, D.P. owns it, and he can make new versions alone. Costs: about 10–15 minutes per render on the phone, plus a Groq call for word timings.
- B. D.P. records, the cloud session renders. Fastest, with a frame-by-frame check, but not Termux, and D.P. would need help for every version.
- C. A paid avatar service. Better lip sync, but it costs money, can change the cartoon style, and gives no control over exact gestures.

## 11. How we know it's done

- A full render in the cloud session with a **stand-in voice** (Groq text-to-speech reading the script), checked frame by frame at every scene change,
  caption change and gesture, and sent to D.P. to watch.
- No caption covers the avatar's face; nothing important sits in the safe-zone margins; no typos.
- The same command runs on D.P.'s phone with his real recording and finishes in about 15 minutes or less.
- Step-by-step Termux instructions in plain English (install, download, record, run, find the video).

## 12. Left to the builder

- Exact caption chunking (which 2–4 words show together), font size and outline thickness, within the rules above.
- The exact camera push-in curve and how far it zooms, as long as the avatar's face in the monitor ends up at least about 15% of the frame width.
- How the in-monitor avatar is matched to the screen's colors (glow, tint).
- The format of `plan.txt`, as long as every entry is tied to a word of the script.
- The ending backdrop's exact look (blurred, zoomed-out monitor scene is the proposal).
