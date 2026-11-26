#!/usr/bin/env python3
"""Download real Pexels photos for a list of searches, e.g. for Pinterest pins.

Usage:  python fetch_photos.py ../content/photos-pinterest-test.json
The file holds {"batch_id": "...", "searches": ["frosted sugar cookies flat lay", ...]}.
Photos land in photos/<batch_id>/ with credits.json (photographer names, Pexels pages, alt text).
Pexels licence: edit the photos (crop, add text) before posting, credit is appreciated,
and nobody shown may appear to endorse a product.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pexels import find_photo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
spec = json.loads(Path(sys.argv[1]).read_text())
out = ROOT / "photos" / spec["batch_id"]
out.mkdir(parents=True, exist_ok=True)
credits = []
for q in spec["searches"]:
    info = find_photo(q, ROOT / "photos")
    dest = out / Path(info["path"]).name
    shutil.copy(info["path"], dest)
    credits.append({"search": q, "file": dest.name, **{k: v for k, v in info.items() if k != "path"}})
    print(f"{q}: {dest.name} by {info['credit_name']}")
(out / "credits.json").write_text(json.dumps(credits, indent=2, ensure_ascii=False))
