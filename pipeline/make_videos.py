#!/usr/bin/env python3
"""Make faceless 9:16 stock-clip videos with one brand-coloured text block.

Usage:
  python make_videos.py ../content/black-friday-2026.json            # real run, needs PEXELS_API_KEY or local clips
  python make_videos.py ../content/black-friday-2026.json --preview  # no clip: brand-coloured stand-in background

For each post in the content file it:
  1. gets one stock clip (a local file in clips/ if "clip_file" is set, else a Pexels search)
  2. crops it to 1080x1920, trims it to ~7 seconds, warms the colour slightly
  3. lays the text on it in the brand fonts, timed (see make_layers):
     plain style (default, no box): mode "list" = list hook, the list is in the caption;
     mode "line" = one short line that says it all. Text stays up the whole video.
     card style (cream box): the box shows for the first 4 seconds, then "Read the caption".
     the call to action (Comment "Baker" for a link / Read the caption / none) depends on the post; see make_layers.
     An optional royalty-free instrumental from music/ is mixed in (music/tracks.json).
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
    """Brand fonts from brand.json. A kind can be a plain file or {"file", "axes"} for a variable font."""
    spec = BRAND["fonts"][kind]
    if isinstance(spec, str):
        return ImageFont.truetype(str(HERE / spec), size)
    f = ImageFont.truetype(str(HERE / spec["file"]), size)
    if spec.get("axes"):
        f.set_variation_by_axes(spec["axes"])
    return f


def accents():
    """accent1 (marker, link pill) and accent2 (tags, "Read the caption" pill), read from brand.json."""
    a = BRAND["accents"]
    return hex_rgba(a["accent1"]), hex_rgba(a["accent2"])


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


EMPH_OPEN, EMPH_CLOSE = "[[", "]]"
TEXT_ON_VIDEO = hex_rgba(C["text_on_video"])


def strip_emph(text):
    return text.replace(EMPH_OPEN, "").replace(EMPH_CLOSE, "")


def _blank():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def _shadowed(text_layer, shadow_layer, blur):
    return Image.alpha_composite(shadow_layer.filter(ImageFilter.GaussianBlur(blur)), text_layer)


def area_brightness(clip, box, start=0.0, seconds=7.0, samples=3):
    """Mean brightness (0-255) of the part of the clip behind the text, as it will be framed.

    box is (left, top, right, bottom) on the 1080x1920 frame. Returns None if no frame can be read.
    """
    import tempfile
    vals = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(samples):
            t = start + seconds * (i + 0.5) / samples
            out = Path(td) / f"b{i}.png"
            try:
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(clip),
                                "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                                "-frames:v", "1", str(out)], check=False, timeout=60)
            except subprocess.TimeoutExpired:
                continue
            if out.exists():
                vals.append(sum(Image.open(out).convert("L").crop(box).getdata()) /
                            ((box[2] - box[0]) * (box[3] - box[1])))
    return sum(vals) / len(vals) if vals else None


def _plain_layout(post):
    mode = post.get("mode", "list")
    text = strip_emph(post["on_screen"])
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    if mode == "line":
        fnt, lines, lh = fit_text(probe, text, "line", 56, 44, 740, 420, 1.22)
        top = 620
    else:
        fnt, lines, lh = fit_text(probe, text, "list", 88, 64, 800, 640, 1.06)
        top = 330
    width = max(probe.textlength(ln, font=fnt) for ln in lines)
    box = (int((W - width) / 2), top, int((W + width) / 2), int(top + lh * len(lines)))
    return mode, fnt, lines, lh, box


def plain_text_box(post):
    """Where the plain text sits on the frame, as (left, top, right, bottom)."""
    return _plain_layout(post)[4]


def plain_text_layer(post, brightness=None):
    """Plain text straight on the clip, no box (brand templates Reel-Plain-List / Reel-Plain-Line).

    mode "list": list hook in Instrument Serif, upper third; the list lives in the caption.
    mode "line": one short line in Bricolage Grotesque, centre; the clip and the line say it all.
    brightness: how bright the clip is behind the text (0-255). On a bright clip (a white wall, a
    bowl of flour) a soft, edgeless shade goes behind the text so it stays readable. It is blurred
    so far that it reads as shadow, not as a box.
    Returns the image and the y where the text ends.
    """
    mode, fnt, lines, lh, box = _plain_layout(post)
    if mode == "line":
        stroke, blur, shadow_a = 0, 10, 150
    else:
        stroke, blur, shadow_a = 3, 12, 170
    cfg = BRAND.get("readability", {})
    bright_from = cfg.get("bright_from", 140)
    shade = 0
    if brightness is not None and brightness >= bright_from:
        # 0 at bright_from, up to max_shade on a white frame
        frac = min(1.0, (brightness - bright_from) / max(1, 235 - bright_from))
        shade = int(cfg.get("min_shade", 90) + frac * (cfg.get("max_shade", 165) - cfg.get("min_shade", 90)))
        stroke += 1 if mode == "list" else 0
        shadow_a = min(230, shadow_a + 50)
    out = _blank()
    if shade:
        sc = _blank()
        pad_x, pad_y = 110, 80
        ImageDraw.Draw(sc).rounded_rectangle(
            (max(0, box[0] - pad_x), max(0, box[1] - pad_y), min(W, box[2] + pad_x), box[3] + pad_y),
            radius=120, fill=(46, 31, 26, shade))
        out = sc.filter(ImageFilter.GaussianBlur(70))
    txt, sh = _blank(), _blank()
    td, sd = ImageDraw.Draw(txt), ImageDraw.Draw(sh)
    y = box[1]
    for ln in lines:
        x = (W - td.textlength(ln, font=fnt)) / 2
        sd.text((x, y + 3), ln, font=fnt, fill=(46, 31, 26, shadow_a), stroke_width=stroke + 3, stroke_fill=(46, 31, 26, shadow_a))
        td.text((x, y), ln, font=fnt, fill=TEXT_ON_VIDEO, stroke_width=stroke, stroke_fill=(46, 31, 26, 255))
        y += lh
    return Image.alpha_composite(out, _shadowed(txt, sh, blur)), y


def _runs(text):
    """Split 'What to [[charge]] for cookies' into (word, emphasised) pairs, keeping line breaks."""
    out = []
    for para in text.split("\n"):
        emph = False
        for chunk in para.replace(EMPH_OPEN, f" {EMPH_OPEN} ").replace(EMPH_CLOSE, f" {EMPH_CLOSE} ").split():
            if chunk == EMPH_OPEN:
                emph = True
            elif chunk == EMPH_CLOSE:
                emph = False
            else:
                out.append((chunk, emph))
        out.append(("\n", False))
    return out[:-1]


def card_layer(post):
    """The cream text box (brand template Reel-Overlay): Bricolage headline, [[emphasis]] in
    Instrument Serif Italic with an accent marker. Returns the image and the card's (top, bottom)."""
    a1, _ = accents()
    x0, top, cw, pad_x, pad_y = 72, 560, 820, 48, 44
    max_w = cw - pad_x * 2
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    words = _runs(post["on_screen"])
    for size in range(70, 46, -2):
        reg, emf = font("card", size), font("emphasis", int(size * 1.06))
        space = probe.textlength(" ", font=reg)
        lines, cur, cur_w = [], [], 0
        for w, e in words:
            if w == "\n":
                lines.append(cur); cur, cur_w = [], 0
                continue
            ww = probe.textlength(w, font=emf if e else reg)
            add = ww + (space if cur else 0)
            if cur and cur_w + add > max_w:
                lines.append(cur); cur, cur_w, add = [], 0, ww
            cur.append((w, e, ww)); cur_w += add
        lines.append(cur)
        lh = int(size * 1.08)
        if lh * len(lines) <= 520:
            break
    box_h = lh * len(lines) + pad_y * 2
    img = _blank()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x0, top, x0 + cw, top + box_h], radius=34, fill=hex_rgba(C["cream"]))
    y = top + pad_y
    for ln in lines:
        x = x0 + pad_x
        for i, (w, e, ww) in enumerate(ln):
            if i:
                x += space
            if e:
                d.rectangle([x - 6, y + lh * 0.50, x + ww + 6, y + lh * 0.94], fill=a1)
                d.text((x, y - size * 0.04), w, font=emf, fill=hex_rgba(C["cocoa"]))
            else:
                d.text((x, y), w, font=reg, fill=hex_rgba(C["cocoa"]))
            x += ww
        y += lh
    return img, (top, top + box_h)


def pill_layer(items, x=None, y=0):
    """Pills stacked from y. items: [(text, fill)]. Left-aligned at x, or centred when x is None."""
    img = _blank()
    d = ImageDraw.Draw(img)
    fnt = font("pill", 34)
    asc, desc = fnt.getmetrics()
    h = asc + desc + 28
    for text, fill in items:
        tw = d.textlength(text, font=fnt)
        left = x if x is not None else (W - tw) / 2 - 28
        d.rounded_rectangle([left, y, left + tw + 56, y + h], radius=h // 2, fill=fill)
        d.text((left + 28, y + 14), text, font=fnt, fill=hex_rgba(C["cocoa"]))
        y += h + 22
    return img


def cta_group(post):
    """Which call to action a post gets (Tiana, Nov 27):

    product   - directly about something she sells: 'Comment "Baker" for a link' in the last 3 s
    tip       - helpful tips explained in a numbered caption: "Read the caption" on screen
    statement - says it all by itself (e.g. "a 30% markup is not a 30% profit"): no call to action
    """
    g = post.get("cta_group")
    if g in ("product", "tip", "statement"):
        return g
    return "tip" if post.get("mode") in ("list", "hook") else "product"


def make_layers(post, tmp, seconds, preview=False, brightness=None):
    """Text layers with when each shows, as [(png, start, end)].

    Tiana's rules (Nov 27):
      * a text box with a background shows only for the first 4 seconds
      * no "link in bio" anywhere. The end text depends on the post's call to action:
        product   -> 'Comment "Baker" for a link' in the last 3 seconds
        tip       -> "Read the caption" from 4 seconds to the end
        statement -> nothing
    Plain text (no box) is the default style and stays on for the whole video.
    """
    a1, a2 = accents()
    T = float(seconds)
    lines = BRAND["cta_lines"]
    box_end = min(BRAND["timing"]["box_seconds"], T)
    link_start = max(0.0, T - BRAND["timing"]["link_last_seconds"])
    group = cta_group(post)
    end_text = {"product": (post.get("cta") or lines["product"], a1, link_start),
                "tip": (post.get("pointer") or lines["tip"], a2, box_end),
                "statement": None}[group]
    layers = []

    def save(img, name, start, end):
        path = str(tmp / f"{post['id']}_{name}.png")
        img.save(path)
        layers.append((path, start, end))

    if post.get("style", BRAND.get("default_style", "plain")) == "plain":
        img, bottom = plain_text_layer(post, brightness)
        save(img, "text", 0.0, T)
        if end_text:
            text, colour, start = end_text
            save(pill_layer([(text, colour)], None, min(bottom + 48, SAFE_BOTTOM - 80)), "cta", start, T)
    else:
        img, (top, bottom) = card_layer(post)
        save(img, "box", 0.0, box_end)
        if end_text:
            text, colour, start = end_text
            save(pill_layer([(text, colour)], 72, top), "cta", max(start, box_end), T)
    if preview:
        img = _blank()
        d = ImageDraw.Draw(img)
        lf = font("pill", 28)
        label = "STYLE PREVIEW  ·  stock clip goes here  ·  not for posting"
        d.text(((W - d.textlength(label, font=lf)) / 2, H - 300), label, font=lf, fill=(255, 255, 255, 170))
        save(img, "label", 0.0, T)
    return layers


def run(cmd, timeout=300):
    """Run ffmpeg; give up after `timeout` seconds so a stuck call can't use up the whole job."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        sys.exit(f"ffmpeg took over {timeout} s and was stopped:\n{' '.join(cmd)}")
    if r.returncode != 0:
        sys.exit(f"ffmpeg failed:\n{' '.join(cmd)}\n{r.stderr[-2000:]}")


def preview_background(seconds, out_mp4):
    """Moving cocoa/blush/cream gradient used only when no stock clip is available."""
    src = (f"gradients=s={W}x{H}:r={FPS}:d={seconds}:speed=0.008:n=3:"
           f"c0=0x{C['cocoa'][1:]}:c1=0xC89B6D:c2=0x{C['cream'][1:]},"
           f"vignette=PI/5,noise=alls=6:allf=t,format=yuv420p")
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", src, "-t", str(seconds), "-c:v", "libx264", "-crf", "20", out_mp4])


def blocked_ids():
    f = ROOT / "clips" / "blocked_clips.json"
    return set(json.loads(f.read_text())) if f.exists() else set()


def music_for(post):
    """A royalty-free instrumental for this video, or None for a silent track.

    Tracks live in music/ and are listed in music/tracks.json with their licence, so every song is
    one that may be used in commercial social videos. A post can name one with "music"; otherwise the
    tracks are rotated by post id. "music": "none" keeps a video silent (e.g. to add a sound in the app).
    """
    choice = post.get("music")
    if choice == "none":
        return None
    listing = ROOT / "music" / "tracks.json"
    tracks = [t for t in (json.loads(listing.read_text()).get("tracks", []) if listing.exists() else [])
              if (ROOT / "music" / t["file"]).exists()]
    if choice:
        match = [t for t in tracks if t["file"] == choice]
        return match[0] if match else None
    if not tracks:
        return None
    return tracks[sum(map(ord, post["id"])) % len(tracks)]


def render(clip, layers, seconds, out_mp4, start=0.0, warm=True, music=None):
    """Clip + timed text layers (+ optional music) -> mp4 and a cover jpg."""
    grade = ",eq=saturation=1.08:gamma=1.02,colorbalance=rs=0.04:bs=-0.04" if warm else ""
    T = float(seconds)
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-ss", str(start), "-i", clip]
    parts = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}{grade},setsar=1[v0]"]
    for i, (png, s0, s1) in enumerate(layers, start=1):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-i", png]
        fade = f"fade=in:st={max(s0, 0.25 if s0 == 0 else s0):.2f}:d=0.35:alpha=1"
        if s1 < T - 0.01:
            fade += f",fade=out:st={s1 - 0.35:.2f}:d=0.35:alpha=1"
        parts.append(f"[{i}:v]format=rgba,{fade}[o{i}]")
        parts.append(f"[v{i - 1}][o{i}]overlay=0:0:format=auto:enable='between(t,{s0:.2f},{s1:.2f})'[v{i}]")
    n = len(layers)
    parts.append(f"[v{n}]format=yuv420p[v]")
    a_in = n + 1
    if music:
        vol = music.get("volume", BRAND.get("music_volume", 0.55))
        cmd += ["-stream_loop", "-1", "-ss", str(music.get("start", 0)), "-i", str(ROOT / "music" / music["file"])]
        parts.append(f"[{a_in}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={vol},"
                     f"afade=in:st=0:d=0.3,afade=out:st={T - 0.8:.2f}:d=0.8[a]")
        amap = "[a]"
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        amap = f"{a_in}:a"
    cmd += ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", amap, "-t", str(T),
            "-c:v", "libx264", "-profile:v", "high", "-crf", "19", "-maxrate", "12M", "-bufsize", "24M",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out_mp4]
    run(cmd)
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

    qpath = ROOT / "queue" / f"{batch_id}.json"
    kept = {}
    if qpath.exists() and not args.preview:
        for q in json.loads(qpath.read_text()).get("posts", []):
            src = q.get("clip_source") or {}
            if src.get("type") == "pexels" and src.get("pexels_id"):
                kept[q["id"]] = src["pexels_id"]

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
        elif (post["id"] in kept and not post.get("new_clip")
              and str(kept[post["id"]]) not in blocked_ids()):
            # re-render keeps the clip that was already checked; set "new_clip": true to swap it
            from pexels import get_clip
            info = get_clip(kept[post["id"]], ROOT / "clips")
            clip, credit = info["path"], info["credit_name"]
            source = {"type": "pexels", **info}
        else:
            from pexels import find_clip
            try:
                info = find_clip([post["clip_query"], *post.get("clip_backup_queries", [])], ROOT / "clips",
                                 min_seconds=seconds, exclude=post.get("clip_exclude", []),
                                 start=post.get("clip_start", 0.0), avoid=post.get("clip_avoid", []),
                                 require=post.get("clip_require", []),
                                 orientations=tuple(post.get("clip_orientations", ["portrait"])))
            except RuntimeError as e:
                # one post without a clip no longer stops the rest of the batch
                print(f"SKIPPED {post['id']}: {e}")
                continue
            clip, credit = info["path"], info["credit_name"]
            source = {"type": "pexels", **info}

        brightness = None
        if post.get("style", BRAND.get("default_style", "plain")) == "plain" and not args.preview:
            brightness = area_brightness(clip, plain_text_box(post), post.get("clip_start", 0.0), seconds)
        layers = make_layers(post, tmp, seconds, preview=args.preview, brightness=brightness)
        name = post["id"] + ("_style-preview" if args.preview else "")
        mp4 = str(out_dir / f"{name}.mp4")
        track = music_for(post)
        render(clip, layers, seconds, mp4, start=post.get("clip_start", 0.0),
               warm=BRAND["video"]["warm_grade"], music=track)

        ig, tt = build_captions(post, credit)
        (out_dir / f"{name}_instagram.txt").write_text(ig)
        (out_dir / f"{name}_tiktok.txt").write_text(tt)
        queue.append({
            "id": post["id"], "status": "pending", "preview_only": args.preview,
            "video": mp4, "cover": str(Path(mp4).with_suffix(".jpg")),
            "channels": post.get("channels", ["instagram", "tiktok", "pinterest"]),
            "instagram_caption": ig, "tiktok_caption": tt, "pinterest": build_pinterest(post, credit),
            "kind": post.get("kind", "promo"), "product": post.get("product"), "product_url": post.get("product_url"),
            "clip_source": source, "music": track, "slot": post.get("slot"), "suggested_day": post.get("suggested_day"),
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
