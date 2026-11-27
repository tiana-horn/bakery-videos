"""Download the chosen Mixkit instrumentals into music/ and list them in music/tracks.json.

Runs on GitHub Actions before rendering (the workspace these files are edited in can't reach Mixkit).
music/wanted.json names the tracks by title and the Mixkit pages that list them. For each track that
isn't in music/ yet, the script reads those pages, takes the track's own mp3 link from the page
(only links on assets.mixkit.co are used), downloads it, and picks the liveliest 7-second stretch
as the start point so the video doesn't open on a quiet intro.

Licence: Mixkit Stock Music Free License. Its summary says the music "can be used in your commercial
and non-commercial projects for free" and allows "Social Media video posts" and "Online marketing ads".
No credit is required. Not allowed: CDs/DVDs, TV/radio, video games, remixing into a music-only
track, or registering the music with a rights service such as Content ID.
"""
import array
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MUSIC = ROOT / "music"
UA = {"User-Agent": "Mozilla/5.0 (video-pipeline)"}
MP3 = re.compile(r"https://assets\.mixkit\.co/[A-Za-z0-9_./-]+\.mp3")


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower().replace("'", "")).strip("-")


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def find_mp3(title, pages):
    """The track's mp3 link from the listing pages, preferring a download link over a preview.

    Older Mixkit links carry the track's name (mixkit-walking-in-the-park-...mp3); newer ones are
    numbered (music/565/565.mp3). For those, the link closest to the track's title in the page is used.
    """
    s = slug(title)
    names = {title.lower(), title.lower().replace("'", "&#39;"), title.lower().replace("'", "&#x27;"),
             title.lower().replace("'", "\u2019"), title.lower().replace("'", "&rsquo;")}
    by_name, by_place = [], []
    for page in pages:
        if not page.startswith("https://mixkit.co/"):
            continue
        html = get(page).decode("utf-8", "replace")
        links = [(m.start(), m.group(0)) for m in MP3.finditer(html)]
        by_name += [u for _, u in links if f"mixkit-{s}-" in u or u.removesuffix(".mp3").endswith(f"mixkit-{s}")]
        low = html.lower()
        spots = [m.start() for n in names for m in re.finditer(re.escape(n), low)]
        for spot in spots:
            near = [(abs(pos - spot), u) for pos, u in links if abs(pos - spot) < 3000]
            if near:
                by_place.append(min(near)[1])
    found = list(dict.fromkeys(by_name or by_place))
    found.sort(key=lambda u: "/preview/" in u)
    return found[0] if found else None


def best_start(path, window=7.0, search=60.0):
    """Start (seconds) of the loudest `window`-second stretch in the first `search` seconds."""
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-t", str(search),
                          "-ac", "1", "-ar", "8000", "-f", "s16le", "-"], capture_output=True).stdout
    a = array.array("h")
    a.frombytes(raw[: len(raw) // 2 * 2])
    per = [0.0]
    for i in range(0, len(a), 8000):          # loudness of each second
        chunk = a[i:i + 8000]
        per.append((sum(x * x for x in chunk) / max(1, len(chunk))) ** 0.5)
    per = per[1:]
    w = int(window)
    if len(per) <= w + 2:
        return 0.0
    # skip the first 2 seconds of intro; keep the window inside the track
    best = max(range(2, len(per) - w), key=lambda i: sum(per[i:i + w]))
    return float(best)


def main():
    wanted = json.loads((MUSIC / "wanted.json").read_text())
    listing_file = MUSIC / "tracks.json"
    listing = json.loads(listing_file.read_text())
    have = {t["file"] for t in listing["tracks"] if (MUSIC / t["file"]).exists()}
    listing["tracks"] = [t for t in listing["tracks"] if t["file"] in have]
    missing = []
    used = set()
    for w in wanted["tracks"]:
        fname = slug(w["title"]) + ".mp3"
        if fname in have:
            continue
        url = find_mp3(w["title"], w.get("pages") or wanted["pages"])
        if not url or url in used:      # no link, or the same link as another title: don't guess
            missing.append(w["title"])
            continue
        used.add(url)
        (MUSIC / fname).write_bytes(get(url))
        listing["tracks"].append({
            "file": fname, "title": w["title"], "artist": w.get("artist", ""), "source": "Mixkit",
            "licence": "Mixkit Stock Music Free License", "start": best_start(MUSIC / fname),
            "volume": w.get("volume", 0.55)})
        print(f"added {w['title']} from {url}")
    listing_file.write_text(json.dumps(listing, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(listing['tracks'])} tracks ready")
    if missing:
        print("could not find an mp3 link for: " + ", ".join(missing))
    if not listing["tracks"]:
        sys.exit("no music tracks available")


if __name__ == "__main__":
    main()
