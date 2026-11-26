"""Find and download vertical stock clips and photos from Pexels (real stock only, no AI images or video).

Needs a free Pexels API key in the PEXELS_API_KEY environment variable.
Get one at https://www.pexels.com/api/ (free, sign in with a Pexels account).

Pexels license notes the pipeline follows:
  * clips are always cropped, trimmed and overlaid with text, never re-sold or shared unaltered
  * people shown in a clip must not look like they endorse a product, so search queries
    favour "hands" shots (faceless content) and every video still waits for a human approval
  * credit is appreciated, so the photographer's name is written into each caption
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.pexels.com/videos/search"
PHOTO_API = "https://api.pexels.com/v1/search"
USED_FILE = "used_clips.json"


def _get(url, key):
    req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "bakery-video-pipeline/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _load_used(cache_dir: Path):
    f = cache_dir / USED_FILE
    return set(json.loads(f.read_text())) if f.exists() else set()


def _save_used(cache_dir: Path, used):
    (cache_dir / USED_FILE).write_text(json.dumps(sorted(used), indent=1))


def pick_file(video, target_h=1920):
    """Choose the smallest portrait mp4 that is at least ~1080p tall, else the tallest."""
    files = [f for f in video.get("video_files", [])
             if f.get("file_type") == "video/mp4" and f.get("height") and f.get("width")]
    portrait = [f for f in files if f["height"] > f["width"]] or files
    good = sorted([f for f in portrait if f["height"] >= target_h * 0.9], key=lambda f: f["height"])
    return good[0] if good else max(portrait, key=lambda f: f["height"])


def find_clip(query, cache_dir, min_seconds=6, key=None, allow_reuse=False):
    """Return dict(path, credit_name, credit_url, pexels_id, duration) for a fresh clip."""
    key = key or os.environ.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY is not set. Add your free Pexels API key, or put a clip in clips/.")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    used = _load_used(cache_dir)
    params = urllib.parse.urlencode({"query": query, "orientation": "portrait", "size": "medium", "per_page": 30})
    data = _get(f"{API}?{params}", key)
    for v in data.get("videos", []):
        if v.get("duration", 0) < min_seconds:
            continue
        if not allow_reuse and str(v["id"]) in used:
            continue
        f = pick_file(v)
        dest = cache_dir / f"pexels_{v['id']}.mp4"
        if not dest.exists():
            req = urllib.request.Request(f["link"], headers={"User-Agent": "bakery-video-pipeline/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as out:
                out.write(r.read())
        used.add(str(v["id"]))
        _save_used(cache_dir, used)
        return {
            "path": str(dest),
            "pexels_id": v["id"],
            "pexels_page": v.get("url"),
            "credit_name": (v.get("user") or {}).get("name", "Pexels"),
            "credit_url": (v.get("user") or {}).get("url"),
            "duration": v.get("duration"),
        }
    raise RuntimeError(f"No unused portrait clip of {min_seconds}s+ found for '{query}'. Try another query.")


def find_photo(query, cache_dir, key=None, orientation="portrait", allow_reuse=False):
    """Return dict(path, credit_name, credit_url, pexels_id, alt) for a fresh real photo (e.g. for Pinterest pins)."""
    key = key or os.environ.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY is not set.")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    used = _load_used(cache_dir)
    params = urllib.parse.urlencode({"query": query, "orientation": orientation, "per_page": 30})
    data = _get(f"{PHOTO_API}?{params}", key)
    for ph in data.get("photos", []):
        pid = f"photo_{ph['id']}"
        if not allow_reuse and pid in used:
            continue
        dest = cache_dir / f"pexels_{ph['id']}.jpg"
        if not dest.exists():
            req = urllib.request.Request(ph["src"]["large2x"], headers={"User-Agent": "bakery-video-pipeline/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as out:
                out.write(r.read())
        used.add(pid)
        _save_used(cache_dir, used)
        return {"path": str(dest), "pexels_id": ph["id"], "pexels_page": ph.get("url"),
                "credit_name": ph.get("photographer", "Pexels"), "credit_url": ph.get("photographer_url"),
                "alt": ph.get("alt", "")}
    raise RuntimeError(f"No unused photo found for '{query}'.")


if __name__ == "__main__":
    # python pexels.py video pouring flour hands
    # python pexels.py photo frosted sugar cookies flat lay
    kind = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("video", "photo") else "video"
    q = " ".join(a for a in sys.argv[1:] if a not in ("video", "photo")) or "pouring flour hands"
    root = Path(__file__).resolve().parent.parent
    if kind == "photo":
        print(json.dumps(find_photo(q, root / "photos"), indent=2))
    else:
        print(json.dumps(find_clip(q, root / "clips"), indent=2))
