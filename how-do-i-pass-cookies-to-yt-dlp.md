# How do I pass cookies to yt-dlp? (getting past "Sign in to confirm your age")

Plain-English guide for D.P.'s Viral Clip Agent. Written Fri Nov 27, 2026, ~11:30 PM ET.
Sources (official yt-dlp pages on GitHub):
- FAQ: https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp (this is the link yt-dlp prints)
- YouTube notes: https://github.com/yt-dlp/yt-dlp/wiki/Extractors
- yt-dlp's own code (version 2026.11.23), checked by Claude, for where it looks for settings files.

---

## 1. What the error means

YouTube marks some videos as **age-restricted**. You have to be logged in to watch them.
yt-dlp isn't logged in, so YouTube answers "Sign in to confirm your age", and yt-dlp prints the GitHub link above.

The fix is **cookies**. A cookie is a small file your browser keeps after you log in. It's how YouTube knows "this
is a logged-in person". If you give yt-dlp a copy of those cookies, yt-dlp counts as logged in.

**A cookies file works like a password.** Anyone who has it can use that Google account. Treat it like an API key:
- never upload it to Drive, never put it in a screenshot, never paste it into a chat;
- never let it get into `viral_clip_agent_code.zip`.

## 2. Read this before doing it (the risks)

1. **The account can get banned.** yt-dlp's own docs say: "By using your account with yt-dlp, you run the risk of it
   being banned (temporarily or permanently)... consider using a throwaway account."
   → **Use a brand-new spare Google account.** Never use your @viralclipppps account or your personal Gmail.
   The spare account must be set to 18+ (its birthday), or YouTube still blocks age-restricted videos.
2. **Age-restricted means YouTube flagged the video as adult.** Your agent's safety rules (no sexual talk, no nudity,
   no hard-R) still apply, and the safety check will block a lot of these clips anyway. The agent only gets more
   *chances*, not more safe clips. Claude still checks every clip by hand.
3. **Cookies stop working.** YouTube changes ("rotates") them. If yt-dlp starts failing again weeks later, export a
   fresh file (section 3).
4. **Don't download too much.** yt-dlp's docs: a logged-in account gets about 2,000 videos an hour, and they suggest
   waiting 5-10 seconds between downloads. Your agent makes about 10 clips per batch, so it's far below that.

## 3. Make the cookies file (the right way for YouTube)

YouTube changes cookies in any open YouTube tab. So yt-dlp's docs say to export them from a **private window** you then
close for good:

1. Open a **new private / incognito window**. That should be the only private tab open.
2. Log into YouTube with the **spare** account.
3. In that same tab, go to `https://www.youtube.com/robots.txt`.
4. Export the **youtube.com** cookies with a cookies extension (step 5 below).
5. Close the private window. Never open that login again in a browser.

Extensions the yt-dlp FAQ recommends:
- Chrome: **"Get cookies.txt LOCALLY"**. ⚠ Not the one called just "Get cookies.txt": the FAQ says that one
  "has been reported as malware". If you have it, uninstall it.
- Firefox: **"cookies.txt"**.

The extension saves a text file. Name it `cookies.txt`. Its first line must be `# Netscape HTTP Cookie File` or
`# HTTP Cookie File`. If yt-dlp later says `HTTP Error 400: Bad Request`, the file's line endings are wrong (the FAQ's
explanation). Export it again.

**Phone vs computer (NOT confirmed yet):** the steps above need a browser that runs extensions. That's easy on a
computer. Whether your Android phone's browser can run these extensions hasn't been checked. If you have a computer,
make the file there, then move it to the phone's Download folder (a USB cable, or email it **to yourself** and delete
the email right after).

(yt-dlp also has `--cookies-from-browser chrome`, which reads the browser directly. The docs say not to use it for
YouTube, because it grabs the normal cookies (the ones that rotate) instead of the private-window ones. It doesn't
work inside Termux anyway, because Termux can't see the phone's browser.)

## 4. Put it on the phone (inside Ubuntu, type each as ONE line)

```
cp /sdcard/Download/cookies.txt ~/vca/cookies.txt
chmod 600 ~/vca/cookies.txt
rm /sdcard/Download/cookies.txt
```
Line 1 copies it into the agent folder. Line 2 makes it readable only by you. Line 3 deletes the copy in Downloads
(other phone apps can read that folder).

## 5. Test it on ONE video first

Use an age-restricted video link from your `run_log.txt` (the one that said "confirm your age"). Type as one line:

```
yt-dlp --cookies ~/vca/cookies.txt --skip-download --print title "PASTE-THE-VIDEO-LINK-HERE"
```
- If it prints the video's **title**, the cookies work.
- If it still says "confirm your age", the spare account isn't 18+, or the export went wrong. Redo section 3.

## 6. Make the agent use it (needs a small code change, NOT done yet)

What Claude found in the code:
- yt-dlp reads a settings file at `~/.config/yt-dlp/config`, but only when it runs as a **command**. The agent does
  its downloads that way, so that file would cover them.
- The agent's **scout** (finding videos) and its "Most replayed" check use yt-dlp **from inside Python**.
  That way of running yt-dlp skips the settings file. The scout would still drop age-restricted videos before they
  ever reach a download.

So a settings file alone **only half works**. The proper fix is a small code change: "if `~/vca/cookies.txt`
exists, use it for every YouTube call" (`--cookies` for the commands, `cookiefile` in Python). Also add
`cookies.txt` to the list of things the zip leaves out. That's about 30 minutes of work for Claude, plus tests.
**It goes into THE QUEUE after step 5 (the phone test run) finishes.** D.P. decides if and when.

## 7. Quick check list for next time
- [ ] Spare Google account made, birthday 18+
- [ ] cookies.txt exported from a private window (section 3), only youtube.com
- [ ] File copied to `~/vca/cookies.txt`, `chmod 600`, Downloads copy deleted
- [ ] One-video test printed the title (section 5)
- [ ] Claude made the code change (section 6) and tests pass
