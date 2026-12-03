# Make the Viral Clip Agent commercial on your phone (Termux)

You record your voice, run one command, and get `commercial.mp4`: a 1080x1920 Reel/Short with your talking
avatar, the two scenes, the camera push-in on the monitor, and big captions.

---

## Phase 1: Install the tools (one time only)

Open Termux. Type each line and press Enter after each one:

```
pkg update -y && pkg upgrade -y
pkg install -y python python-pillow ffmpeg unzip
termux-setup-storage
```
- Line 1 updates Termux.
- Line 2 installs Python (runs the tool), Pillow (draws the pictures), ffmpeg (builds the video) and unzip.
- Line 3 lets Termux see your phone's files. Tap **Allow** when Android asks.

## Phase 2: Download the commercial kit (one time; repeat to get updates)

Copy and paste this whole block. It downloads the kit from GitHub and puts it in a folder called `commercial`.
If you already have the kit and edited `plan.txt` or `script.txt`, the first line saves copies of them in your
home folder (`~/my_plan.txt`, `~/my_script.txt`) before the old kit is replaced.

```
cd ~ && [ -d ~/commercial ] && cp ~/commercial/plan.txt ~/my_plan.txt && cp ~/commercial/script.txt ~/my_script.txt
rm -rf ~/commercial kit.zip Viral-Clip-*
curl -L -o kit.zip https://github.com/pullomdarius7-bot/Viral-Clip-Agent-Queue-2-Claude-hooks-test/archive/refs/heads/claude/termux-video-rendering-h6mc34.zip
unzip -q kit.zip && mv Viral-Clip-*/termux ~/commercial && rm -rf kit.zip Viral-Clip-*
cd ~/commercial && ls
```
You should see `make_commercial.py`, `plan.txt`, `script.txt` and an `assets` folder.

## Phase 3: Check your Groq key is still there

```
echo ${GROQ_API_KEY:0:4}
```
It should print the first 4 characters of your key (for example `gsk_`). If it prints nothing, run
`export GROQ_API_KEY=your_key_here` (and never paste your key anywhere public).

## Phase 4: Record your voice

Read the script in `script.txt` (also below) with your phone's voice recorder app:

> Podcasters, streamers: hours of content and zero clips posted? Stop editing by hand.
> My Viral Clip Agent takes your Twitch and YouTube stream, finds the best moments, and cuts right on the punchline, with captions and your logo already on.
> Within 24 hours, they'll be sitting in your Google Drive, ready to post.
> DM me "CLIPS" and I'll clip your latest stream for free. Three clips. First ten creators only.

- Quiet room, phone about 6 inches from your mouth.
- Wait 1 second before you start talking, and 1 second after the last word.
- Aim for 28–32 seconds. Punch the words **"Stop"**, **"free"** and **"CLIPS"**.
- If you stumble, record the whole thing again. Don't edit it.
- Save or rename the file as **`my_voice.m4a`** and make sure it's in your phone's **Downloads** folder.

## Phase 5: Quick 8-second test

```
cd ~/commercial
python make_commercial.py --voice ~/storage/downloads/my_voice.m4a --preview 8 --out test.mp4
cp test.mp4 ~/storage/movies/
```
Open **Movies** in your gallery and watch `test.mp4`. You should see the bedroom scene, the avatar talking with
your voice, captions, and the cut to the monitor on "Stop".

Before anything else, the tool **cleans up your voice** and saves the result next to your recording as
`my_voice.clean.wav`:
- trims the dead air (and the record-button tap) before your first word and after your last,
- cuts low rumble and hum, and reduces steady background noise,
- EQ: less "boxy" sound, a bit more clarity,
- evens out quiet and loud words, and sets the loudness to -14 LUFS, the level TikTok, Reels and Shorts play at.

The video's length follows your cleaned voice, so it always fits. If you'd ever rather use the recording exactly as
it is, add `--raw-voice` to the command.

The first run sends your recording to Groq to get the word timings and saves them as `my_voice.words.json`
next to it. Later runs use that file and don't need the internet. If you re-record under the same name, the tool notices
and gets fresh timings automatically.

## Phase 6: Render the full commercial

```
python make_commercial.py --voice ~/storage/downloads/my_voice.m4a
cp commercial.mp4 ~/storage/movies/
```
It shows a percentage as it works. On a phone it takes roughly **10–15 minutes**. Keep Termux open and the
screen on. When it says **Done!**, the video is in **Movies**.

---

## If something looks off

| What you see | What to do |
|---|---|
| `NOTE: … the words "…" aren't in script.txt` | `plan.txt` mentions words that aren't in `script.txt` (usually after you edit the script). That one gesture or scene change is skipped; the video still renders. Fix the words in `plan.txt` to match `script.txt`. (Stumbling or skipping a word while recording is fine: the tool fills it in.) |
| `PROBLEM: No Groq key found` | Do Phase 3. |
| `PROBLEM: Couldn't reach Groq` | Check your internet and run the command again. |
| `PROBLEM: Can't find your recording` | Type `ls ~/storage/downloads` and copy the file name exactly (capitals matter). If the name has spaces, put just the name in quotes: `--voice ~/storage/downloads/"My Voice.m4a"`. |
| The voice sounds worse after clean-up | Run it again with `--raw-voice` at the end of the command to use the recording untouched. |
| Captions are out of sync | Delete the saved timings with `rm ~/storage/downloads/my_voice.words.json` and run again. |
| It's too slow | Add `--size 720x1280` to the command. |

## Changing things yourself

- **The words:** edit `script.txt` (`nano script.txt`, save with Ctrl+O, Enter, exit with Ctrl+X). Then record the new script.
  Captions always show the script's spelling.
- **Gestures and scene changes:** edit `plan.txt`. Each line is tied to words you say, for example:
  ```
  on "free": gesture both raise 1.0
  ```
  Arms: `left`, `right`, `both` ("left" = the arm on *your* left as you watch).
  Poses: `out`, `raise`, `point`, `across`, `rest`. The number is how many seconds to hold it.

## Before you post

- Add a trending sound **inside each app** at low volume. There's no music baked into the video, on purpose.
- Run your clip agent once on a podcast link to prove it handles client links before the DMs come in.
