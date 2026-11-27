# Music for the videos

Every video gets a free instrumental from Mixkit (Mixkit Stock Music Free License: commercial social
media posts and marketing allowed, no credit needed; not allowed on CDs/DVDs, TV/radio, games, or
registered with Content ID).

- `wanted.json` lists the tracks by their Mixkit title. `pipeline/fetch_music.py` downloads any that are
  missing (on GitHub Actions, before rendering), picks the liveliest 7 seconds as the start point, and
  lists them in `tracks.json`.
- Videos rotate through the tracks. A post can pick one with `"music": "walking-in-the-park.mp3"` or stay
  silent with `"music": "none"`.
- `volume` in tracks.json is 0 to 1 (default 0.55 from brand.json); `start` skips into the track (seconds).
- Instagram's own music library can't be set through Buffer's API, so Instagram gets the same Mixkit
  track. To use an Instagram sound instead, swap it in the Buffer composer or the Instagram app.
