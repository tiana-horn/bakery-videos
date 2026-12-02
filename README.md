# Home Bakery Studio: faceless stock video pipeline

Short vertical videos for Instagram Reels, TikTok and Pinterest, made from Pexels stock clips (no AI video),
in the style that works for you: one ~7 second clip of a simple baking action and one text block.

## The text styles
Fonts and colours follow the brand template (`/mnt/project-files/brand/`): Bricolage Grotesque and
Instrument Serif, both open font licence, in `pipeline/fonts/`. Accent colours come from `accents` in
`pipeline/brand.json`, so a new palette only means changing those two values.

**Plain text, no box (the default, used for most videos):**
- **list**: a list hook like "6 things to sort out before you sell your first cookie box" in white
  Instrument Serif in the upper third. The list itself lives in the caption.
- **line**: one short line in white Bricolage Grotesque, centred. The line plus the clip says it all.
The text stays up for the whole video.
On a bright clip (a white wall, a bowl of flour) the pipeline measures how bright the clip is behind the text and adds a soft, edgeless shade so white text stays readable. Settings: `readability` in brand.json.

**Cream text box** (`"style": "card"`, like the "Pricing 101" template): the box shows only for the
first 4 seconds so the clip can be seen. If the video explains in the caption, the rest of the video
shows only a "Read the caption ↓" pill. Put `[[word]]` around one or two words to set them in the
serif italic with the accent marker behind them.

**Call to action (no "link in bio" anywhere).** Each post in the content file has a `cta_group`:
- `product` (directly about something for sale): 'Comment "Baker" for a link' shows in the last 3 seconds, and the caption ends with the same ask.
- `tip` (helpful tips): "Read the caption ↓" shows from 4 seconds to the end. The caption is detailed and numbered and ends with "Comment Baker for more helpful tips".
- `statement` (says it all, like "a 30% markup is not a 30% profit"): no call to action. The caption still goes deeper in a paragraph or two.
The on-screen lines are `cta_lines` in brand.json. Someone has to answer "Baker" comments with the link, by hand or with an auto-DM tool.
Timings are in `timing` in `pipeline/brand.json`.

## Music
Royalty-free instrumentals in `music/`, listed in `music/tracks.json`, are mixed in quietly and rotated
across videos. Only add tracks whose licence allows commercial social media videos. With no tracks,
videos keep a silent audio track so a sound can be added in the Instagram or TikTok app.
Trending in-app sounds can't be put in the file: they are licensed inside the apps.

## Re-rendering
A re-render keeps each video's already-checked clip (from `queue/<batch>.json`). Add `"new_clip": true`
to a post to get a fresh clip for it.

## Folders
- `content/` one file per batch: on-screen text, captions, hashtags, clip search, product link
- `pipeline/` the scripts and fonts (Inter, open font licence)
- `clips/` downloaded Pexels clips, plus `used_clips.json` so no clip is reused
- `output/<batch>/` finished videos: `.mp4`, cover `.jpg`, `_instagram.txt`, `_tiktok.txt`
- `queue/<batch>.json` the approval list. Every video starts as `pending`
- `samples/` style previews (a warm gradient where the clip will go)
- `clips/blocked_clips.json` clips that showed a face, so they are never picked again

## Setup on GitHub (one time, about 10 minutes)
The weekly render runs on GitHub's free servers, because they can reach Pexels.
1. Make a free account at github.com, then a new repository called `bakery-videos`.
   Make it **public**: Buffer needs to download each video from a public link.
   Nothing secret goes in it; your Pexels key stays in GitHub's locked secrets.
2. In the repository open **Settings > Secrets and variables > Actions > New repository secret**.
   Name it `PEXELS_API_KEY` and paste your key. Only GitHub can read it after that.
3. Connect GitHub to Claude so the pipeline files and each week's posts can be added for you.

## How a week works on the free Buffer plan
1. Each week the 14 videos (text, captions, clip searches) are written into `content/week-YYYY-MM-DD.json`.
2. Pushing that file starts the **Weekly videos** workflow. It renders all 14 videos and puts them
   in a GitHub Release marked "pending approval".
3. You get the batch to review, and approve it all at once (or swap single videos).
4. Buffer's free plan holds 10 scheduled posts per channel. Instagram and TikTok each get 2 Reels and
   1 carousel a day, so the approved week goes into Buffer about 3 days at a time, each top-up
   checked with you first. Pinterest gets the same 2 videos a day, with pins cut back so it stays at 10.
5. To swap one video (say its clip isn't right), run **Weekly videos** by hand with the content file and
   the video's id in "only". Just that video is re-rendered and replaced in the release.

## Weekly run by hand (14 videos, 2 a day)
1. Write the week's 14 videos into `content/week-YYYY-MM-DD.json` (same shape as `content/week-2026-11-30.json`).
2. `python pipeline/plan_week.py content/week-....json --start YYYY-MM-DD` gives each a slot
   (9:00 and 19:30 ET by default; the carousel goes out between them) and flags repeats.
3. `PEXELS_API_KEY=... python pipeline/make_videos.py content/week-....json` renders all 14.
4. Review the batch, then `python pipeline/approve.py queue/week-....json --all`
   (or `--ids` / `--reject` for single videos).
5. Only approved videos are scheduled. Nothing in the pipeline posts by itself.

Needs Python 3, Pillow (with libraqm for the variable font), ffmpeg and `opencv-python-headless==4.10.0.84` (for the face check).

## Real photos (for Pinterest)
Push a `content/photos-NAME.json` file like `{"batch_id": "pins-test", "searches": ["frosted sugar cookies flat lay"]}`.
The **Fetch photos** workflow downloads real Pexels photos and posts them, with photographer credits,
in a GitHub Release for review. Same Pexels key, nothing posted.

## Pexels licence rules built in
- Clips are always cropped, trimmed and overlaid, never shared or sold as they are.
- The brand is faceless. The clip picker searches for hands-only close-ups first, skips clips whose
  Pexels title names a person (woman, man, girl, chef and so on), and checks each clip's preview frames
  and the 7 seconds it will use for faces (`pipeline/faces.py`). A clip with a face is skipped and
  added to `clips/blocked_clips.json`. The check can miss a small or turned-away face, so every video
  is still looked at before approval. Reject any that shows a face.
- No Pexels credit in captions (owner decision 2026-12-02; the Pexels licence does not require attribution). Set `credit_in_caption` in brand.json to turn it back on.

## Built in from your guides
- 4 to 7 second loops with a long caption keep people watching (Faceless Wealth Guide).
- 3 to 5 hashtags per caption (the pipeline caps it at 5).
- Not every post sells: `plan_week.py` flags a day with no value post.

## Posting rules worth knowing (from Buffer's help pages, Nov 2026)
- Instagram Reels auto-publish only from a Business or Creator account linked to a Facebook Page.
  Adding music, stickers or collaborators turns it into a reminder you post by hand.
- TikTok captions through Buffer max out at 150 characters.
- Pinterest pins need a board, a title and a link; each video carries its product link and board.
- Buffer needs each video at a public download link, not a file on a computer.
