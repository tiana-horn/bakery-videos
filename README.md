# Home Bakery Studio: faceless stock video pipeline

Short vertical videos for Instagram Reels and TikTok, made from Pexels stock clips (no AI video),
in the style that works for you: one ~7 second clip of a simple baking action and one text block.

## The two text modes
- **long**: the whole message sits on screen in one cream block (good for TikTok, where Buffer
  limits the caption to 150 characters).
- **hook**: a short line plus a sage "read the caption ↓" pill. The longer caption does the
  selling (best on Instagram, captions up to 2,200 characters).

Both add a blush "Product · link in bio" pill. Colours: cream, blush, cocoa, sage (`pipeline/brand.json`).

## Folders
- `content/` one file per batch: on-screen text, captions, hashtags, clip search, product link
- `pipeline/` the scripts and fonts (Inter, open font licence)
- `clips/` downloaded Pexels clips, plus `used_clips.json` so no clip is reused
- `output/<batch>/` finished videos: `.mp4`, cover `.jpg`, `_instagram.txt`, `_tiktok.txt`
- `queue/<batch>.json` the approval list. Every video starts as `pending`
- `samples/black-friday-2026/` three style previews (brand gradient where the clip will go)

## Setup on GitHub (one time, about 10 minutes)
The weekly render runs on GitHub's free servers, because they can reach Pexels.
1. Make a free account at github.com, then a new repository called `bakery-videos`.
   Make it **public**: Buffer needs to download each video from a public link.
   Nothing secret goes in it; your Pexels key stays in GitHub's locked secrets.
2. In the repository open **Settings > Secrets and variables > Actions > New repository secret**.
   Name it `PEXELS_API_KEY` and paste your key. Only GitHub can read it after that.
3. Connect GitHub to Claude so the pipeline files and each week's posts can be added for you.

## How a week works on the free Buffer plan
1. Each week the 21 posts (text, captions, clip searches) are written into `content/week-YYYY-MM-DD.json`.
2. Pushing that file starts the **Weekly videos** workflow. It renders all 21 videos and puts them
   in a GitHub Release marked "pending approval".
3. You get the batch to review, and approve it all at once (or swap single videos).
4. Buffer's free plan holds 10 scheduled posts per channel, so the approved week goes into
   Buffer about 3 days at a time, twice a week, each top-up checked with you first.

## Weekly run by hand (21 videos, 3 a day)
1. Write the week's 21 posts into `content/week-YYYY-MM-DD.json` (same shape as the Black Friday file).
2. `python pipeline/plan_week.py content/week-....json --start YYYY-MM-DD` gives each a slot
   (9:00, 13:00, 19:30 ET by default) and flags repeats.
3. `PEXELS_API_KEY=... python pipeline/make_videos.py content/week-....json` renders all 21.
4. Review the batch, then `python pipeline/approve.py queue/week-....json --all`
   (or `--ids` / `--reject` for single videos).
5. Only approved videos are scheduled. Nothing in the pipeline posts by itself.

Needs Python 3, Pillow and ffmpeg.

## Real photos (for Pinterest)
Push a `content/photos-NAME.json` file like `{"batch_id": "pins-test", "searches": ["frosted sugar cookies flat lay"]}`.
The **Fetch photos** workflow downloads real Pexels photos and posts them, with photographer credits,
in a GitHub Release for review. Same Pexels key, nothing posted.

## Pexels licence rules built in
- Clips are always cropped, trimmed and overlaid, never shared or sold as they are.
- Searches ask for hands-only shots, and every video is approved by a person, so nobody shown
  in a clip appears to endorse a product. Reject any clip that shows a face.
- The clip's creator is credited in each caption ("Video: Name on Pexels").

## Built in from your guides
- 4 to 7 second loops with a long caption keep people watching (Faceless Wealth Guide).
- 3 to 5 hashtags per caption (the pipeline caps it at 5).
- Not every post sells: `plan_week.py` flags a day with no value post.

## Posting rules worth knowing (from Buffer's help pages, Nov 2026)
- Instagram Reels auto-publish only from a Business or Creator account linked to a Facebook Page.
  Adding music, stickers or collaborators turns it into a reminder you post by hand.
- TikTok captions through Buffer max out at 150 characters.
- Buffer needs each video at a public download link, not a file on a computer.
