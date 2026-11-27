# What goes in the bakery-videos repository

Push from /mnt/project-files/marketing-video/ :
- README.md, .gitignore
- .github/workflows/weekly-videos.yml   (renders content/week-*.json on push; by hand it takes a content file and optional "only" video ids; needs secret PEXELS_API_KEY)
- .github/workflows/fetch-photos.yml    (downloads content/photos-*.json, same secret)
- pipeline/  (make_videos.py, pexels.py, faces.py, plan_week.py, approve.py, fetch_photos.py, brand.json,
  fonts/ incl. LiberationSerif-Regular.ttf, LICENSE-Inter.txt, LICENSE-Liberation.txt)
- content/black-friday-2026.json        (pushing it does NOT trigger a render, only week-*.json does)
- content/week-2026-11-30.json          (first real week, 14 videos; pushing it DOES trigger the render)
- empty folders kept by .gitkeep: clips/, photos/, queue/; output/ is ignored

Leave out: samples/ (style previews, not for posting), queue/*_preview.json, output/, any .mp4/.jpg.

Secret: PEXELS_API_KEY, added by Tiana herself in Settings > Secrets and variables > Actions. Never in a file.

Changes on 2026-11-26 (after the first test run):
- Faceless clips: pexels.py ranks hands/close-up clips first, skips clips whose Pexels title names a person,
  and checks preview frames and the used 7 seconds for faces with OpenCV (pipeline/faces.py, new file).
  Faced clips go to clips/blocked_clips.json, which the workflow now commits.
- The workflow installs opencv-python-headless==4.10.0.84 (this version ships the face models in the wheel).
- make_videos.py: plain white text style (default), Pinterest fields, clip backups and "only" re-renders
  that keep the rest of the batch in the queue.
- plan_week.py: 2 videos a day (09:00 and 19:30 ET).
- content/black-friday-2026.json: bf-03-holiday-bundle has a hands-only clip search (its first clip showed a face).

To swap the Black Friday holiday bundle clip: Actions > Weekly videos > Run workflow,
content = content/black-friday-2026.json, only = bf-03-holiday-bundle. It re-renders just that video,
picks a new hands-only clip (the old one is already marked used) and replaces its files in the
black-friday-2026 release. bf-01 is due Fri Nov 27, so do this first.

Changes on 2026-11-27 (Tiana's timing, font and music notes):
- New fonts in pipeline/fonts/: BricolageGrotesque-Variable.ttf, InstrumentSerif-Regular.ttf, InstrumentSerif-Italic.ttf,
  OFL-BricolageGrotesque.txt, OFL-InstrumentSerif.txt (copied from the brand template).
- pipeline/brand.json: brand fonts, accents (accent1/accent2), timing (box 4 s, link in bio last 3 s), music volume.
- pipeline/make_videos.py: timed text layers, cream box only for the first 4 s then "Read the caption",
  "link in bio" only in the last 3 s, optional music from music/, re-renders keep each video's checked clip.
- pipeline/pexels.py: get_clip() fetches a kept clip by id.
- music/README.md and music/tracks.json (empty list for now, so videos stay silent).
- content/black-friday-2026.json: bf-01 and bf-03 are plain text now, bf-02 keeps the cream box.
- README.md.
Don't push queue/ or clips/ from this folder: the repo's copies are newer and hold the checked clip ids.
To re-render: Weekly videos by hand, content = content/black-friday-2026.json (no "only"), then
content = content/week-2026-11-30.json (no "only"). Each keeps its current clips.
