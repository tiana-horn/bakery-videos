#!/usr/bin/env python3
"""Make faceless 9:16 stock-clip videos with one brand-coloured text block.

Usage:
  python make_videos.py ../content/black-friday-2026.json            # real run, needs PEXELS_API_KEY or local clips
  python make_videos.py ../content/black-friday-2026.json --preview  # no clip: brand-coloured stand-in background

For each post in the content file it:
  1. gets one stock clip (a local file in clips/ if "clip_file" is set, else a Pexels search)
  2. crops it to 1080x1920, trims it to ~7 seconds, warms the colour slightly
  3. lays one text block on it in brand colours (mode "long" = the whole message on screen,
     mode "hook" = a short line that sends people to the caption)
  4. writes the .mp4, a cover .jpg, and the Instagram and TikTok captions
  5. adds the post to a batch file in queue/ with status "pending" so nothing is posted
     until it is approved (see approve.py)

Nothing here posts anywhere.
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BRAND = json.loads((HERE / "brand.json").read_text())
W, H = BRAND["video"]["width"], BRAND["video"]["height"]
FPS = BRAND["video"]["fps"]
C = BRAND["colors"]

# Instagram and TikTok cover the bottom ~20% and the right edge with buttons and the caption,
# and the top ~10% with the header, so text stays inside this box.
SAFE_LEFT, SAFE_RIGHT, SAFE_TOP, SAFE_BOTTOM = 90, W - 150, 260, H - 420
TIKTOK_CAPTION_MAX = 150   # Buffer's limit for TikTok descriptions
INSTAGRAM_CAPTION_MAX = 2200


def hex_rgba(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def font(kind, size):
    return ImageFont.truetype(str(HERE / BRAND["fonts"][kind]), size)


def wrap_to_width(draw, text, fnt, max_w):
    """Greedy word wrap that respects explicit line breaks."""
    lines = []
    for para in text.split("\n"):
        words, cur = para.split(), ""
        if not words:
            lines.append("")
            continue
        for w in words:
            trial = (cur + " " + w).strip()
            if draw.textlength(trial, font=fnt) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def fit_text(draw, text, kind, start_size, min_size, max_w, max_h, spacing=1.25):
    size = start_size
    while size >= min_size:
        fnt = font(kind, size)
        lines = wrap_to_width(draw, text, fnt, max_w)
        line_h = int(size * spacing)
        if line_h * len(lines) <= max_h:
            return fnt, lines, line_h
        size -= 2
    fnt = font(kind, min_size)
    return fnt, wrap_to_width(draw, text, fnt, max_w), int(min_size * spacing)


def pill(draw, cx, y, text, fnt, fill, color, pad_x=34, pad_y=18):
    tw = draw.textlength(text, font=fnt)
    asc, desc = fnt.getmetrics()
    h = asc + desc + pad_y * 2
    x0 = cx - tw / 2 - pad_x
    draw.rounded_rectangle([x0, y, x0 + tw + pad_x * 2, y + h], radius=h // 2, fill=fill)
    draw.text((cx - tw / 2, y + pad_y), text, font=fnt, fill=color)
    return h


def make_plain_overlay(post, out_png, preview=False):
    """Plain white text straight on the clip, no box, like the faceless trend.

    mode "list": a list hook ("6 things I did to...") in a serif, upper third; the list lives in the caption.
    mode "line": one short line in a clean sans, centre; the clip and the line say it all.
    A soft shadow and a thin dark edge keep white text readable on light footage.
    """
    mode = post.get("mode", "list")
    max_w = int(W * 0.78)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    if mode == "line":
        fnt, lines, lh = fit_text(probe, post["on_screen"], "body", 64, 46, max_w, 420, 1.28)
        center_y = int(H * 0.44)
    else:
        fnt, lines, lh = fit_text(probe, post["on_screen"], "serif", 84, 58, max_w, 620, 1.08)
        center_y = int(H * 0.27)
    top = max(SAFE_TOP, center_y - (lh * len(lines)) // 2)

    text_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td, sd = ImageDraw.Draw(text_layer), ImageDraw.Draw(shadow)
    y = top
    for ln in lines:
        x = (W - td.textlength(ln, font=fnt)) / 2
        sd.text((x + 2, y + 3), ln, font=fnt, fill=(0, 0, 0, 150))
        td.text((x, y), ln, font=fnt, fill=(255, 255, 255, 255), stroke_width=2, stroke_fill=(40, 30, 25, 140))
        y += lh
    img = Image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)), text_layer)
    if preview:
        d = ImageDraw.Draw(img)
        lf = font("body", 28)
        label = "STYLE PREVIEW  ·  stock clip goes here  ·  not for posting"
        d.text(((W - d.textlength(label, font=lf)) / 2, H - 300), label, font=lf, fill=(255, 255, 255, 170))
    img.save(out_png)


def make_overlay(post, out_png, preview=False):
    if post.get("style", BRAND.get("default_style", "plain")) == "plain":
        return make_plain_overlay(post, out_png, preview)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    mode = post.get("mode", "long")
    box_w = SAFE_RIGHT - SAFE_LEFT
    pad = 56
    if mode == "hook":
        fnt, lines, lh = fit_text(d, post["on_screen"], "bold", 84, 60, box_w - pad * 2, 520, 1.18)
    else:
        fnt, lines, lh = fit_text(d, post["on_screen"], "headline", 60, 40, box_w - pad * 2, 860, 1.3)
    text_h = lh * len(lines)
    box_h = text_h + pad * 2
    # sit the block a little above centre, inside the safe area
    cx = SAFE_LEFT + box_w / 2
    top = max(SAFE_TOP, int(H * 0.40 - box_h / 2))
    d.rounded_rectangle([SAFE_LEFT, top, SAFE_RIGHT, top + box_h], radius=44,
                        fill=hex_rgba(C["cream"], 238))
    # thin blush accent bar on the left edge of a long block
    if mode != "hook":
        d.rounded_rectangle([SAFE_LEFT + 22, top + pad, SAFE_LEFT + 30, top + box_h - pad], radius=4,
                            fill=hex_rgba(C["blush"]))
    y = top + pad
    for ln in lines:
        tw = d.textlength(ln, font=fnt)
        x = cx - tw / 2 if mode == "hook" else SAFE_LEFT + pad + 14
        d.text((x, y), ln, font=fnt, fill=hex_rgba(C["cocoa"]))
        y += lh
    y = top + box_h + 34
    if post.get("pointer"):          # e.g. "read the caption" under a hook
        y += pill(d, cx, y, post["pointer"], font("bold", 40), hex_rgba(C["sage"]), hex_rgba(C["cream"])) + 22
    if post.get("cta"):
        pill(d, cx, y, post["cta"], font("body", 36), hex_rgba(C["blush"]), hex_rgba(C["cocoa"]))
    # brand line near the top
    tag = BRAND["handle_line"]
    tf = font("body", 30)
    d.text((cx - d.textlength(tag, font=tf) / 2, SAFE_TOP - 90), tag, font=tf, fill=hex_rgba(C["cream"], 230))
    if preview:
        lf = font("body", 28)
        label = "STYLE PREVIEW  ·  stock clip goes here  ·  not for posting"
        d.text((cx - d.textlength(label, font=lf) / 2, H - 300), label, font=lf, fill=hex_rgba(C["cream"], 200))
    img.save(out_png)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"ffmpeg failed:\n{' '.join(cmd)}\n{r.stderr[-2000:]}")


def preview_background(seconds, out_mp4):
    """Moving cocoa/blush/cream gradient used only when no stock clip is available."""
    src = (f"gradients=s={W}x{H}:r={FPS}:d={seconds}:speed=0.008:n=3:"
           f"c0=0x{C['cocoa'][1:]}:c1=0xC89B6D:c2=0x{C['cream'][1:]},"
           f"vignette=PI/5,noise=alls=6:allf=t,format=yuv420p")
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", src, "-t", str(seconds), "-c:v", "libx264", "-crf", "20", out_mp4])


def render(clip, overlay_png, seconds, out_mp4, start=0.0, warm=True):
    grade = ",eq=saturation=1.08:gamma=1.02,colorbalance=rs=0.04:bs=-0.04" if warm else ""
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}{grade},setsar=1[bg];"
          f"[1:v]format=rgba,fade=in:st=0.25:d=0.45:alpha=1[ov];"
          f"[bg][ov]overlay=0:0:format=auto,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-stream_loop", "-1", "-ss", str(start), "-i", clip,
         "-loop", "1", "-framerate", str(FPS), "-i", overlay_png,
         "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
         "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-t", str(seconds),
         "-c:v", "libx264", "-profile:v", "high", "-crf", "19", "-maxrate", "12M", "-bufsize", "24M",
         "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", out_mp4])
    run(["ffmpeg", "-y", "-ss", "1.5", "-i", out_mp4, "-frames:v", "1", "-q:v", "3",
         str(Path(out_mp4).with_suffix(".jpg"))])


def build_captions(post, credit_name=None):
    tags = " ".join("#" + t.lstrip("#") for t in post.get("hashtags", [])[:BRAND.get("max_hashtags", 5)])
    credit = f"🎥 Video: {credit_name} on Pexels" if credit_name and BRAND.get("credit_in_caption") else ""
    ig = "\n\n".join(p for p in [post["caption"].strip(), credit, tags] if p)
    if len(ig) > INSTAGRAM_CAPTION_MAX:
        raise ValueError(f"{post['id']}: Instagram caption is {len(ig)} characters, over {INSTAGRAM_CAPTION_MAX}")
    tt_tags = " ".join("#" + t.lstrip("#") for t in post.get("tiktok_hashtags", post.get("hashtags", [])[:4])[:BRAND.get("max_hashtags", 5)])
    tt = f"{post['tiktok_caption'].strip()} {tt_tags}".strip()
    if credit and len(tt) + len(credit) + 1 <= TIKTOK_CAPTION_MAX:
        tt = f"{tt}\n{credit}"
    if len(tt) > TIKTOK_CAPTION_MAX:
        raise ValueError(f"{post['id']}: TikTok caption is {len(tt)} characters, over Buffer's {TIKTOK_CAPTION_MAX}")
    return ig, tt


def build_pinterest(post, credit_name=None):
    """Title, description, link and board for a Pinterest video pin (links straight to the product)."""
    title = (post.get("pinterest_title") or post["on_screen"].replace("\n", " "))[:100]
    desc = post.get("pinterest_description") or post.get("tiktok_caption") or ""
    if credit_name and BRAND.get("credit_in_caption"):
        desc = f"{desc}\nVideo: {credit_name} on Pexels"
    board_name = post.get("pinterest_board", "Home Bakery Business Tips")
    return {"title": title, "description": desc[:500], "link": post.get("product_url"),
            "board": board_name, "board_service_id": BRAND["pinterest_boards"].get(board_name)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("content", help="content JSON file")
    ap.add_argument("--out", default=str(ROOT / "output"))
    ap.add_argument("--preview", action="store_true", help="use a brand gradient instead of a stock clip")
    ap.add_argument("--only", nargs="*", help="post ids to render")
    args = ap.parse_args()

    spec = json.loads(Path(args.content).read_text())
    batch_id = spec.get("batch_id") or dt.date.today().isoformat()
    out_dir = Path(args.out) / batch_id
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_work"
    tmp.mkdir(exist_ok=True)
    queue = []

    for post in spec["posts"]:
        if args.only and post["id"] not in args.only:
            continue
        seconds = post.get("seconds", BRAND["video"]["default_seconds"])
        credit = None
        if args.preview:
            clip = str(tmp / f"{post['id']}_bg.mp4")
            preview_background(seconds, clip)
            source = {"type": "preview_gradient"}
        elif post.get("clip_file"):
            clip = str((ROOT / post["clip_file"]).resolve())
            source = {"type": "local", "file": post["clip_file"], "credit_name": post.get("credit_name")}
            credit = post.get("credit_name")
        else:
            from pexels import find_clip
            info = find_clip([post["clip_query"], *post.get("clip_backup_queries", [])], ROOT / "clips",
                             min_seconds=seconds, exclude=post.get("clip_exclude", []),
                             start=post.get("clip_start", 0.0), avoid=post.get("clip_avoid", []))
            clip, credit = info["path"], info["credit_name"]
            source = {"type": "pexels", **info}

        overlay = str(tmp / f"{post['id']}_overlay.png")
        make_overlay(post, overlay, preview=args.preview)
        name = post["id"] + ("_style-preview" if args.preview else "")
        mp4 = str(out_dir / f"{name}.mp4")
        render(clip, overlay, seconds, mp4, start=post.get("clip_start", 0.0), warm=BRAND["video"]["warm_grade"])

        ig, tt = build_captions(post, credit)
        (out_dir / f"{name}_instagram.txt").write_text(ig)
        (out_dir / f"{name}_tiktok.txt").write_text(tt)
        queue.append({
            "id": post["id"], "status": "pending", "preview_only": args.preview,
            "video": mp4, "cover": str(Path(mp4).with_suffix(".jpg")),
            "channels": post.get("channels", ["instagram", "tiktok", "pinterest"]),
            "instagram_caption": ig, "tiktok_caption": tt, "pinterest": build_pinterest(post, credit),
            "kind": post.get("kind", "promo"), "product": post.get("product"), "product_url": post.get("product_url"),
            "clip_source": source, "slot": post.get("slot"), "suggested_day": post.get("suggested_day"),
        })
        print(f"made {mp4}")

    shutil.rmtree(tmp, ignore_errors=True)
    qfile = ROOT / "queue" / f"{batch_id}{'_preview' if args.preview else ''}.json"
    if args.only and qfile.exists():
        # re-render of single videos: keep the rest of the batch, put the new versions back as pending
        new_ids = {q["id"] for q in queue}
        old = json.loads(qfile.read_text())["posts"]
        fresh = {q["id"]: q for q in queue}
        queue = [fresh.pop(o["id"]) if o["id"] in new_ids else o for o in old] + list(fresh.values())
    qfile.write_text(json.dumps({"batch_id": batch_id, "created": dt.datetime.now().isoformat(timespec="seconds"),
                                 "approval": spec.get("approval", "per_post"), "posts": queue}, indent=2, ensure_ascii=False))
    print(f"queued {len(queue)} post(s) for approval in {qfile}")


if __name__ == "__main__":
    main()
