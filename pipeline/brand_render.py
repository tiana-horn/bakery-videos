"""Brand helpers for carousels and pins (Pillow): cream/cocoa/flour/peach/lilac, Bricolage Grotesque,
Instrument Serif Italic on a peach highlighter via [[word]]. Owner 2026-12-02: image pins use a real
Pexels photo on top (from the Fetch photos workflow, faces checked by eye) and a cream text panel below.
See photo_pins_example.py for the 12-02 layouts."""
import re, sys
from PIL import Image, ImageDraw, ImageFont
import os
F=os.path.join(os.path.dirname(os.path.abspath(__file__)),'fonts')+'/'
CREAM=(0xF7,0xEF,0xE3); COCOA=(0x4A,0x33,0x2C); FLOUR=(0xEA,0xDB,0xC8); PEACH=(0xF7,0xC6,0xA8); LILAC=(0xCD,0xBD,0xE6)
def bric(size, wght=600):
    f=ImageFont.truetype(F+'BricolageGrotesque-Variable.ttf', size)
    try: f.set_variation_by_axes([min(96,max(12,size)), wght, 100])
    except Exception as e: pass
    return f
def serif(size): return ImageFont.truetype(F+'InstrumentSerif-Italic.ttf', size)
def tokens(text):
    # [[word]] = emphasis
    out=[]
    for part in re.split(r'(\[\[.*?\]\])', text):
        if not part: continue
        if part.startswith('[['):
            out.append((part[2:-2], True))
        else:
            for w in re.split(r'(\s+)', part):
                if w and not w.isspace(): out.append((w, False))
    return out
def draw_rich(d, x, y, w, text, size, wght=650, lh=1.22, align='left'):
    fb=bric(size,wght); fs=serif(int(size*1.18))
    toks=tokens(text); lines=[]; cur=[]; cw=0; sp=d.textlength(' ',font=fb)
    for t,em in toks:
        f=fs if em else fb; tw=d.textlength(t,font=f)
        if cur and cw+sp+tw>w: lines.append((cur,cw)); cur=[]; cw=0
        cw += (sp if cur else 0)+tw; cur.append((t,em,tw))
    if cur: lines.append((cur,cw))
    for line,lw in lines:
        cx = x if align=='left' else x+(w-lw)/2
        for i,(t,em,tw) in enumerate(line):
            if i: cx+=sp
            if em:
                d.rounded_rectangle([cx-8, y+size*0.35, cx+tw+8, y+size*1.15], radius=10, fill=PEACH)
                d.text((cx, y-size*0.08), t, font=fs, fill=COCOA)
            else:
                d.text((cx, y), t, font=fb, fill=COCOA)
            cx+=tw
        y+=size*lh
    return y
def wordmark(d, W, H, pos='bottom'):
    f=bric(30,500); t='home bakery studio'; tw=d.textlength(t,font=f)
    d.text(((W-tw)/2, H-70), t, font=f, fill=COCOA)
def label(d, x, y, text, fill=LILAC, size=30):
    f=bric(size,700); tw=d.textlength(text,font=f)
    d.rounded_rectangle([x, y, x+tw+40, y+size+28], radius=(size+28)//2, fill=fill)
    d.text((x+20, y+12), text, font=f, fill=COCOA)
    return y+size+28
