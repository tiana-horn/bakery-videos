import os
import sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from brand_render import *
from PIL import ImageOps
P='/tmp/claude-0/ph/'; out='/tmp/claude-0/cc/out2/'; import os; os.makedirs(out,exist_ok=True)
W,H=1000,1500
def base(photo, ph):
    im=Image.new('RGB',(W,H),CREAM)
    p=ImageOps.fit(Image.open(P+photo).convert('RGB'),(W,ph),centering=(0.5,0.5))
    im.paste(p,(0,0)); d=ImageDraw.Draw(im); return im,d
def items(d,y,lst,size=40,gap=26,x=80,w=840):
    for i,t in enumerate(lst,1):
        r=size+16
        d.ellipse([x,y,x+r,y+r],fill=LILAC); f=bric(int(size*0.85),750); tw=d.textlength(str(i),font=f)
        d.text((x+r/2-tw/2,y+r*0.12),str(i),font=f,fill=COCOA)
        y=max(draw_rich(d,x+r+24,y+4,w-r-24,t,size,550,1.2),y+r)+gap
    return y
def tag(d,text,y,fill=PEACH,size=30): return label(d,80,y,text,fill,size)
def save(im,d,name): wordmark(d,W,H); im.save(out+name+'.png')

# Thu state rules
im,d=base('pexels_39632184.jpg',750)
label(d,60,680,'before you sell',PEACH,30)
y=draw_rich(d,80,790,840,'Selling cookies from home? Find your [[state’s rules]] first',62,750,1.15)
y=items(d,y+30,['Search “[your state] cottage food law” and open the official .gov page','Note what you may sell, where, and what the label needs','Ask your city or county too'],38,22)
draw_rich(d,80,y+6,840,'This is not legal advice. Check your state and local rules.',30,500)
save(im,d,'pin-2026-12-03-state-rules-photo')

# Fri price increase
im,d=base('pexels_20509471.jpg',790)
label(d,60,720,'raising your prices?',PEACH,30)
y=draw_rich(d,80,830,840,'Say it [[calmly,]] once',72,750,1.15)
y=items(d,y+30,['Tell customers before the new menu goes out','Give one short reason','Skip the long apology','Thank them for ordering again'],40,22)
save(im,d,'pin-2026-12-04-price-increase-photo')

# Fri box label
im,d=base('pexels_5702698.jpg',770)
label(d,60,700,'cookie box label',PEACH,30)
y=draw_rich(d,80,810,840,'What to put on your [[label]]',68,750,1.15)
y=items(d,y+26,['The cookie’s name','Ingredients, with allergens easy to spot','The day it was baked','How to store it','Your bakery name and how to reach you'],36,16)
draw_rich(d,80,y+4,840,'Labeling rules differ by state, so check yours.',30,500)
save(im,d,'pin-2026-12-04-box-label-photo')

# Sat card fee
im,d=base('pexels_31116121.jpg',640)
label(d,60,570,'EXAMPLE NUMBERS',LILAC,30)
y=draw_rich(d,80,680,840,'Is the card fee in your [[cookie price?]]',64,750,1.15)
y+=20; d.rounded_rectangle([60,y,940,y+400],radius=32,fill=FLOUR)
yy=y+30; f=bric(40,500); fb=bric(40,750)
for a,b in [('You want to keep','30.00'),('Card fee 3% taken off','− 0.90'),('You actually keep','29.10')]:
    d.text((110,yy),a,font=f,fill=COCOA); tw=d.textlength(b,font=fb); d.text((890-tw,yy),b,font=fb,fill=COCOA); yy+=66
d.line([110,yy+4,890,yy+4],fill=COCOA,width=3); yy+=22
yy=draw_rich(d,110,yy,780,'Fix: 30.00 ÷ 0.97 = 30.93',40,650,1.25); draw_rich(d,110,yy,780,'Round up and charge [[31]]',40,650,1.25)
draw_rich(d,80,y+425,840,'Divide by (1 − fee). Fee rates vary: check your payment app.',30,500)
save(im,d,'pin-2026-12-05-card-fee-photo')

# Sat packaging
im,d=base('pexels_35225786.jpg',700)
label(d,60,630,'holiday cookie boxes',PEACH,30)
y=draw_rich(d,80,740,840,'6 cookie packaging ideas that look [[gift-ready]]',60,750,1.15)
items(d,y+22,['Kraft window box lined with parchment','Clear bag + ribbon for neighbor gifts','A tin for cookie exchange boxes','Stack of 4 in a glassine sleeve','Flavor card tucked inside the lid','Twine and a handwritten gift tag'],36,14)
save(im,d,'pin-2026-12-05-packaging-photo')
