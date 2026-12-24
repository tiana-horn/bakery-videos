"""Find and download vertical stock clips and photos from Pexels (real stock only, no AI images or video).

Needs a free Pexels API key in the PEXELS_API_KEY environment variable.
Get one at https://www.pexels.com/api/ (free, sign in with a Pexels account).

Pexels license notes the pipeline follows:
  * clips are always cropped, trimmed and overlaid with text, never re-sold or shared unaltered
  * the brand is faceless and nobody shown may look like they endorse a product, so searches
    favour hands-only close-ups, clips with a person in the title or a detected face are skipped
    (see faces.py), and every video still waits for a human approval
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


# Words Pexels puts in a clip's page address (its title). People words mean a face is likely.
PERSON_WORDS = {"woman", "women", "man", "men", "girl", "girls", "boy", "boys", "person", "people",
                "lady", "guy", "child", "children", "kid", "kids", "couple", "family", "mother",
                "father", "daughter", "son", "friends", "smiling", "smile", "portrait", "face",
                "selfie", "talking", "laughing", "chef", "baker", "female", "male", "teenager"}
HANDS_WORDS = {"hand", "hands", "close", "closeup", "overhead", "above", "top", "detail", "macro"}
# Food that isn't home baking; a clip titled with one of these is skipped (posts can add more with "clip_avoid")
OFF_TOPIC = {"pasta", "spaghetti", "noodles", "noodle", "pizza", "dumpling", "dumplings", "meat", "steak",
             "chicken", "fish", "sushi", "salad", "soup", "burger", "vegetables", "lava", "cocktail"}
STOP = {"a", "an", "the", "on", "in", "into", "of", "with", "and", "for", "to", "up", "close", "hands", "hand"}
BLOCKED_FILE = "blocked_clips.json"


def _slug_words(video):
    slug = (video.get("url") or "").rstrip("/").rsplit("/", 1)[-1]
    return set(slug.lower().split("-"))


def _score(video, topic=frozenset()):
    """Higher is better: titles that match the search first, then hands/close-up, people last."""
    w = _slug_words(video)
    return 3 * len(w & topic) + 2 * len(w & HANDS_WORDS) - 5 * len(w & PERSON_WORDS)


def _thumbs_have_face(video, tmp_dir):
    import faces
    pics = [p.get("picture") for p in video.get("video_pictures", []) if p.get("picture")]
    for i, url in enumerate(pics[:8]):
        dest = Path(tmp_dir) / f"thumb_{video['id']}_{i}.jpg"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "bakery-video-pipeline/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as out:
                out.write(r.read())
        except Exception:
            continue
        if faces.image_has_face(dest):
            return True
    return False


def find_clip(queries, cache_dir, min_seconds=6, key=None, allow_reuse=False, exclude=(), start=0.0, avoid=(), require=(), orientations=("portrait",)):
    """Return dict(path, credit_name, credit_url, pexels_id, duration, face_check) for a fresh, faceless clip.

    queries: one search, or a list tried in order (e.g. the post's clip_query then its backups).
    Each search is also tried with "hands close up" added, and results are ranked so hands-only,
    close-up footage comes first. Clips whose title names a person are skipped, and when OpenCV is
    installed every candidate's preview frames, then the part of the clip the video uses, are
    checked for faces. A clip with a face goes on clips/blocked_clips.json so it is never picked again.
    """
    import tempfile
    import faces
    key = key or os.environ.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY is not set. Add your free Pexels API key, or put a clip in clips/.")
    if isinstance(queries, str):
        queries = [queries]
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    used = _load_used(cache_dir)
    bf = cache_dir / BLOCKED_FILE
    blocked = json.loads(bf.read_text()) if bf.exists() else {}
    skip = set(blocked) | {str(x) for x in exclude}
    check = faces.available()
    if not check:
        print("warning: OpenCV is not installed, so clips are not checked for faces")

    def block(vid, why):
        blocked[str(vid)] = why
        bf.write_text(json.dumps(blocked, indent=1, sort_keys=True))

    seen, candidates = set(), []
    for q in queries:
        searches = [q] if "hand" in q.lower() else [f"{q} hands close up", q]
        for sq, ori in [(a, o) for o in orientations for a in searches]:
            # landscape clips are centre-cropped to 9:16 by make_videos.py (scale ... increase, crop)
            params = urllib.parse.urlencode({"query": sq, "orientation": ori, "size": "medium", "per_page": 80})
            for v in _get(f"{API}?{params}", key).get("videos", []):
                if v["id"] not in seen:
                    seen.add(v["id"])
                    candidates.append(v)
    topic = frozenset(x for q in queries for x in q.lower().split() if x not in STOP)
    avoid_words = OFF_TOPIC | {a.lower() for a in avoid}
    require_words = {r.lower() for r in require}
    candidates.sort(key=lambda v: _score(v, topic), reverse=True)   # stable: keeps Pexels' order within a score

    with tempfile.TemporaryDirectory() as tmp:
        for v in candidates:
            vid = str(v["id"])
            if v.get("duration", 0) < max(min_seconds, start + min_seconds):
                continue
            if vid in skip or (not allow_reuse and vid in used):
                continue
            if _slug_words(v) & (PERSON_WORDS | avoid_words):
                continue
            if require_words and not (_slug_words(v) & require_words):
                continue   # post asked for an on-topic title word (e.g. cookie, dough, chocolate)
            if check and _thumbs_have_face(v, tmp):
                block(vid, "face in preview frames")
                continue
            f = pick_file(v)
            dest = cache_dir / f"pexels_{v['id']}.mp4"
            if not dest.exists():
                req = urllib.request.Request(f["link"], headers={"User-Agent": "bakery-video-pipeline/1.0"})
                with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as out:
                    out.write(r.read())
            if check and faces.video_has_face(dest, start=start, seconds=min_seconds):
                block(vid, "face in the frames used")
                dest.unlink(missing_ok=True)
                continue
            if check and faces.video_is_poor(dest, start=start, seconds=min_seconds):
                block(vid, "too dark or blurry")
                dest.unlink(missing_ok=True)
                continue
            used.add(vid)
            _save_used(cache_dir, used)
            return {
                "path": str(dest),
                "pexels_id": v["id"],
                "pexels_page": v.get("url"),
                "credit_name": (v.get("user") or {}).get("name", "Pexels"),
                "credit_url": (v.get("user") or {}).get("url"),
                "duration": v.get("duration"),
                "face_check": "passed" if check else "not run",
            }
    raise RuntimeError(f"No unused faceless portrait clip of {min_seconds}s+ found for {queries}. Try another search.")


def get_clip(pexels_id, cache_dir, key=None):
    """Download one clip by its Pexels id (used to keep an already-checked clip when a video is re-rendered)."""
    key = key or os.environ.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY is not set.")
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    v = _get(f"https://api.pexels.com/videos/videos/{int(pexels_id)}", key)
    dest = cache_dir / f"pexels_{v['id']}.mp4"
    if not dest.exists():
        req = urllib.request.Request(pick_file(v)["link"], headers={"User-Agent": "bakery-video-pipeline/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as out:
            out.write(r.read())
    return {"path": str(dest), "pexels_id": v["id"], "pexels_page": v.get("url"),
            "credit_name": (v.get("user") or {}).get("name", "Pexels"),
            "credit_url": (v.get("user") or {}).get("url"), "duration": v.get("duration"),
            "face_check": "kept from the last render"}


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
