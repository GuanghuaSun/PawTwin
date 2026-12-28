"""Draw the three keepsakes in memory, with per-photo provenance."""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from time import monotonic
from io import BytesIO
from math import cos, pi, sin
import unicodedata

from PIL import Image, ImageDraw, ImageOps

from .competition_card import NAME_LIMIT, _east_asian_font, _font, _supports


SIZES = {"postcard": (3000, 2160), "poster": (3000, 4000), "wallpaper": (1440, 3200)}
MESSAGE_LIMIT = 48
DEFAULT_MESSAGE = "Two little faces, one lovely coincidence."
DEFAULT_ZH = "两张小脸，一场刚刚好的相遇。"


@dataclass(frozen=True)
class Palette:
    paper: str
    ink: str
    pop: str
    sun: str
    ridge: str
    hill: str
    dark: str
    gold: str


EDITION = {
    "forest": Palette("#fff8df","#113f37","#c14b24","#ffbc67","#bdd6b1","#679e7b",
                      "#134e41","#ffdc83"),
    "peach": Palette("#fff0df","#731932","#bb3348","#ffa372","#f8b3a6","#e67476",
                     "#85213d","#ffd27b"),
    "night": Palette("#162946","#fff4ce","#ffbf5b","#f7d187","#465881","#273f6a",
                     "#0f203b","#ffcc71"),
}
VANILLA = "#fffdf3"


def _caption(raw, default, limit):
    if not isinstance(raw, str) or len(raw) > limit or any(unicodedata.category(c).startswith("C") for c in raw):
        raise ValueError("Invalid personalization")
    return unicodedata.normalize("NFC", " ".join(raw.split())) or default


def _face(style, size, text):
    face = _font(style, size)
    if not text.isascii() and not _supports(face, text):
        face = _east_asian_font(size)
        if not face or not _supports(face, text):
            raise ValueError("A required character is unavailable on this host")
    return face


def _typeset(draw, at, text, color, style, size, width, *, minimum=20):
    face = _face(style, size, text)
    l, t, r, b = draw.textbbox((0,0), text, font=face)
    if r-l > width:
        n = int(size*width/(r-l))
        if n < minimum:
            raise ValueError("Text does not fit")
        face = face.font_variant(size=n)
        l, t, r, b = draw.textbbox((0,0), text, font=face)
    x, y = at
    draw.text((x-(l+r)/2, y-(t+b)/2), text, fill=color, font=face)


def _pair(draw, x, y, width, size, name, twin, ink, accent):
    items = (name,"&",twin)
    faces = [_face("brand",size,name),_font("caption",size),_face("brand",size,twin)]
    widths = [draw.textlength(s, font=f) for s,f in zip(items,faces)]
    scale = min(1.,width/(sum(widths)+size*.75))
    left = x-(sum(widths)+size*.75)*scale/2
    for text,face,length,tone in zip(items,faces,widths,[ink,accent,ink]):
        font = face.font_variant(size=max(1,int(size*scale)))
        l, t, r, b = draw.textbbox((0,0),text,font=font)
        draw.text((left-l,y-(b+t)/2),text,fill=tone,font=font)
        left += (length+size*.375)*scale


def _stamp_text(draw, x, y, s, size, color):
    _typeset(draw,(x,y)," ".join(s),color,"label",size,16*size)


def _circle(draw, x, y, r, color):
    draw.ellipse((x-r,y-r,x+r,y+r), fill=color)


def _heart(draw, x, y, r, color):
    points = []
    for i in range(120):
        t = i*pi/60
        points.append((x+r*sin(t)**3, y-r*(13*cos(t)-5*cos(2*t)-2*cos(3*t)-cos(4*t)+2)/16))
    draw.polygon(points, fill=color)


def _star(draw,x,y,r,color):
    pts = []
    for i in range(8):
        s = r if i%2 == 0 else r*.29
        pts.append((x+cos(i*pi/4)*s*.85,y+sin(i*pi/4)*s))
    draw.polygon(pts,fill=color)


def _paw(draw,x,y,r,color):
    for a,b in ((-.75,-.25),(-.32,-.68),(.32,-.68),(.75,-.25)):
        draw.ellipse((x+(a-.217)*r,y+(b-.295)*r,x+(a+.217)*r,y+(b+.295)*r), fill=color)
    for a,b in ((-.29,.43),(.29,.43),(0,.18)):
        _circle(draw,x+a*r,y+b*r,.4*r,color)


def _flower(draw,x,y,r,color,tip):
    for i in range(7):
        a=i*pi*2/7
        _circle(draw,x+cos(a)*r*.61,y+sin(a)*r*.61,r*.36,color)
    _circle(draw,x,y,r*.35,tip)


def _leaf(draw,x,y,x2,y2,color):
    dx,dy = x2-x,y2-y
    points = []
    for side in (-1,1):
        for i in (range(17) if side < 0 else range(16,-1,-1)):
            u = i/16
            v = side*sin(pi*u)**.82*.196
            points.append((x+dx*u-dy*v,y+dy*u+dx*v))
    draw.polygon(points,fill=color)


def _sprig(draw,x,y,r,sign,color,accent,flower):
    def p(t):
        return x+sign*r*(.73*t+.14*t*t), y-r*(1.3*t-.32*t*t)
    draw.line([p(i/40) for i in range(41)],fill=color,width=max(3,round(.024*r)))
    for i in range(5):
        t = .05+i*.18
        u,v = p(t)
        _leaf(draw,u,v,u-sign*r*.06,v-r*(.4-.13*t),color)
        _leaf(draw,u,v,u+sign*r*(.44-.21*t),v+r*(.03-.06*t),color)
    u,v = p(1)
    _flower(draw,u,v,.2*r,flower,accent)


def _seal(draw,x,y,r,p):
    # A hand-cut sunburst medallion joins the two prints.
    for layer,color in ((1.05,VANILLA),(.99,p.dark)):
        pts=[]
        for i in range(192):
            a=i*pi/96
            d=r*layer*(.96+.04*cos(a*24))
            pts.append((x+cos(a)*d,y+sin(a)*d))
        draw.polygon(pts,fill=color)
    draw.ellipse((x-r*.8,y-r*.8,x+r*.8,y+r*.8),outline=p.gold,width=max(2,round(.022*r)))
    _heart(draw,x,y,r*.47,p.gold)
    for side in (-1,1):
        _star(draw,x+side*r*.55,y-r*.36,r*.095,VANILLA)


def _postmark(draw,x,y,p,theme):
    for shift in (-47,-17,13,43):
        draw.line([(x-470+i,y+shift+12*sin(i/37)) for i in range(373)],fill=p.pop,width=5)
    for r in (112,99):
        draw.ellipse((x-r,y-r,x+r,y+r),fill=p.paper,outline=p.pop,width=5)
    if theme == "peach":
        _flower(draw,x,y,80,p.pop,p.gold)
    elif theme == "night":
        _circle(draw,x-8,y,65,p.pop)
        _circle(draw,x+15,y-22,57,p.paper)
        _star(draw,x+41,y+6,25,p.pop)
    else:
        _paw(draw,x,y,76,p.pop)


def _landscape(draw,w,top,bottom,p,theme):
    """A layered paper-cut scene. Its coordinates are independent of print resolution."""
    h=bottom-top
    for layer, color in enumerate((p.ridge,p.hill,p.dark)):
        pts = [(0,bottom)]
        for i in range(201):
            t = i/200
            crest = .43+.185*layer+.09*sin(t*9+2.3*layer)+.045*sin(12*t+1.4*layer)-.12*abs(2*t-1)
            pts.append((w*t,top+h*crest))
        pts.append((w,bottom))
        draw.polygon(pts,fill=color)
    for i in range(18):
        x=w*(i+.5)/18
        y=bottom-h*(.08+.09*(1+sin(i*4))*.5)
        _star(draw,x,y, w*(.0033+.004*(i%3==1)),p.gold if i%2 else p.ridge)
    for sign in (1,-1):
        x=0 if sign==1 else w
        if theme=="forest":
            for off,scale,color in ((.02,.34,p.hill),(.078,.30,p.dark),(.16,.19,p.dark)):
                cx=x+sign*w*off
                cy=bottom-h*.14
                r=scale*min(h*1.33,w*.8)
                for i in range(4):
                    yy=cy-r+i*r*.18
                    dx=r*(.135+.036*i)
                    draw.polygon([(cx,yy),(cx-dx,yy+r*.39),(cx+dx,yy+r*.39)],fill=color)
        _sprig(draw,x+sign*.022*w,bottom-w*.02,.138*w,sign,p.ridge,p.sun,VANILLA)


# Only isolated, verified gallery plates can be reused. No upload, caption or finished card.
_PLATES = OrderedDict()
_PLATE_LIMIT = 56 * 1024 * 1024
_plate_size = 0
_plate_lock = Lock()


def _reference_plate(asset, spec, profile):
    global _plate_size
    maxw, maxh, border, angle, p, tape = spec
    key = (asset.pixels, maxw, maxh, border, angle, (p.gold,p.sun) if tape else None)
    with _plate_lock:
        found = _PLATES.get(key)
        if found is not None:
            _PLATES.move_to_end(key)
            if profile is not None:
                profile["plateHit"] = 1
            return found
    # Decode solely from the catalog, outside the cache lock. Publish only the complete layer.
    with asset.open() as original:
        layer = _make_layer(original, *spec)
    size = 4 * layer.width * layer.height
    if size <= _PLATE_LIMIT:
        with _plate_lock:
            if key not in _PLATES:
                while _plate_size + size > _PLATE_LIMIT:
                    # Keep a scan of large posters from evicting every small reusable plate.
                    # This preference operates only under pressure, with one shared byte cap.
                    large = [(k, 4*v.width*v.height) for k,v in _PLATES.items()
                             if 4*v.width*v.height > 3584*1024]
                    if large and sum(b for _,b in large) > _PLATE_LIMIT//3:
                        old = _PLATES.pop(large[0][0])
                    else:
                        _, old = _PLATES.popitem(last=False)
                    _plate_size -= 4 * old.width * old.height
                _PLATES[key] = layer
                _plate_size += size
    return layer


def _photo(canvas, photo, cx, cy, maxw, maxh, border, angle, p, tape=True, *, right=False, profile=None):
    spec = (maxw,maxh,border,angle,p,tape)
    asset = getattr(photo,"_pawtwin_reference",None) if right else None
    if asset is None:
        layer = _make_layer(photo,*spec)
    else:
        layer = _reference_plate(asset, spec, profile)
    try:
        canvas.paste(layer,(round(cx-layer.width/2),round(cy-layer.height/2)),layer)
    finally:
        # A verified reference may be shared with the other worker.
        if asset is None:
            layer.close()


def _make_layer(photo, maxw, maxh, border, angle, p, tape):
    # No cover crop. Place an entire tilted print and its shadow in a bounded local layer.
    if photo.getexif().get(274,1) != 1:
        photo=ImageOps.exif_transpose(photo)
    scale=min(maxw/photo.width,maxh/photo.height)
    size=tuple(max(1,round(d*scale)) for d in photo.size)
    pic=photo.resize(size,Image.Resampling.LANCZOS)
    pad=border
    w,h=size[0]+2*pad,size[1]+2*pad
    layer=Image.new("RGBA",(w+pad*2,h+pad*2))
    draw=ImageDraw.Draw(layer)
    draw.rectangle((pad*1.47,pad*1.56,w+pad*1.47,h+pad*1.56),fill=(30,20,25,65))
    draw.rectangle((pad,pad,w+pad,h+pad),fill=VANILLA,outline="#dfd5bd",width=2)
    if "A" in pic.getbands() or "transparency" in pic.info:
        pic=pic.convert("RGBA")
        layer.paste(pic,(pad*2,pad*2),pic.getchannel("A"))
    else:
        layer.paste(pic if pic.mode=="RGB" else pic.convert("RGB"),(pad*2,pad*2))
    # The resized portrait is no longer needed while allocating rotation buffers.
    pic.close()
    if tape:
        x=pad+w/2
        dx=min(3.7*pad,.32*w)
        draw.polygon([(x-dx,pad*.55),(x+dx,pad*.1),(x+dx-5,pad*1.37),(x-dx-5,pad*1.85)],fill=p.gold)
        for n in range(10):
            xt=x-dx+n*.189*dx
            yt=pad*(.59-n*.044)
            draw.line([(xt,yt+pad),(xt+.18*dx,yt)],fill=p.sun,width=max(2,pad//9))
    if angle:
        layer=layer.rotate(angle,resample=Image.Resampling.BICUBIC,expand=True)
    return layer


def _credits(draw,w,y,credits,ink,vertical=False):
    if not 1 <= len(credits) <= 2:
        raise ValueError("Expected one or two licensed photo notices")
    compact=w==1440
    lines=[]
    for byline,notice in credits:
        if vertical:
            byline=byline.replace("Left   ","Top   ",1).replace("Right   ","Bottom   ",1)
        for text in (byline,notice):
            if not text.strip():
                raise ValueError("Missing photo attribution")
            if compact and text == notice:
                # Break before the license, keeping each URL intact.
                first, split, rest = text.partition("    /    ")
                lines.extend([first, rest] if split else [text])
            else:
                lines.append(text)
    if len(lines)>6:
        raise ValueError("Photo credits exceed available height")
    gap=35 if compact else 42
    for i,line in enumerate(lines):
        _typeset(draw,(w//2,y+(i-(len(lines)-1)/2)*gap),line,ink,"label",
                 26 if compact else 33,w-(90 if compact else 225),minimum=17 if compact else 24)


def _postcard(out,q,m,p,theme,name,twin,msg,credits,profile=None):
    d=ImageDraw.Draw(out)
    _paw(d,224,199,69,p.pop)
    _typeset(d,(646,190),"PawTwin",p.ink,"brand",141,663)
    _stamp_text(d,1500,194,"POSTCARD",48,p.ink)
    _postmark(d,2738,192,p,theme)
    _circle(d,1500,894,570,p.sun)
    _landscape(d,3000,370,1472,p,theme)
    _star(d,158,375,49,p.pop)
    _star(d,227,329,23,p.pop)
    _star(d,2834,418,43,p.pop)
    # Keep either portrait visible even for very different camera aspect ratios.
    for side,im in ((-1,q),(1,m)):
        width=min(1230,1020*im.width/im.height)
        _photo(out,im,1500+side*(width/2+114),892,1230,1020,37,-side*2.5,p,
               right=side>0, profile=profile)
    _seal(d,1500,911,102,p)
    _pair(d,1500,1630,2510,198,name,twin,p.ink,p.pop)
    _typeset(d,(1500,1817),msg,p.ink,"caption",80,2680)
    d.line((135,1905,2865,1905),fill=p.ridge,width=3)
    _credits(d,3000,2017,credits,p.ink)
    d.rounded_rectangle((40,40,2959,2119),radius=24,outline=p.hill,width=4)


def _plane(draw,x,y,r,color,highlight):
    # Stitched loop leading to a folded paper plane.
    def project(u,v):
        return x+u*r,y+v*r
    trail=[]
    for i in range(101):
        t=i/100
        trail.append(project(-1.7+.95*t+.48*sin(2*pi*t),1.65-1.1*t-.9*sin(pi*t)))
    for i in range(0,100,5):
        draw.line(trail[i:i+3],fill=color,width=6)
    def face(points,ink):
        draw.polygon([project(*point) for point in points],fill=ink)
    face([(1,-1),(-1,.05),(-.41,.34),(.04,.84)],color)
    face([(-.41,.34),(-.44,.88),(.92,-.94)],highlight)
    face([(-.44,.88),(-.2,.47),(-.04,.66)],color)
    draw.line([project(-.14,.5),project(.87,-.83)],fill=highlight,width=6)


def _poster(out,q,m,p,theme,name,twin,msg,credits,profile=None):
    d=ImageDraw.Draw(out)

    d.rectangle((86,86,2913,3913),outline=p.gold,width=4)
    d.rectangle((107,107,2892,3892),outline=p.hill,width=3)
    _stamp_text(d,1500,249,"PAWTWIN    /    PORTRAIT",49,p.gold)
    _pair(d,1500,548,2550,276,name,twin,VANILLA,p.gold)
    # A double arch, a sun disk and a pair of independently framed photographs.
    d.rounded_rectangle((240,825,2760,3280),radius=1100,fill=p.paper)
    d.ellipse((550,1102,2450,3002),fill=p.sun)
    for i in range(64):
        a=pi*i/32
        d.line([(1500+cos(a)*r,2052+sin(a)*r) for r in (952,1067 if i%2 else 1115)],
               width=7,fill=p.sun)
    for s in (1,-1):
        x=1500+1090*s
        y=1120 if s==1 else 3040
        _sprig(d,x-120*s,y+77,285,s,p.ridge,p.pop,p.gold)
        for i in range(3):
            _star(d,x-s*(307+i*112),y+(-144 if s>0 else 0)+i*67,46-i*6,p.pop)
    _plane(d,2330,1590,146,p.dark if theme!="night" else p.paper,VANILLA)
    for x,y,r in ((525,2460,68),(834,2478,64),(686,2700,56)):
        _paw(d,x,y,r,p.dark if theme!="night" else p.paper)
    for sign,photo in ((-1,q),(1,m)):
        width=min(1810,1000*photo.width/photo.height)
        _photo(out,photo,1500+sign*min(340,1140-width/2),2050+sign*625,1810,1000,48,-3.0*sign,p,tape=False,
               right=sign>0, profile=profile)
    _seal(d,1500,2050,98,p)
    _typeset(d,(1500,3470),msg,VANILLA,"caption",105,2520)
    for x in (225,2775):
        _star(d,x,2060,62,p.gold)
    _credits(d,3000,3738,credits,VANILLA,True)


def _wallpaper(out,q,m,p,theme,name,twin,msg,credits,profile=None):
    d=ImageDraw.Draw(out)
    # Leave the clock and bottom controls free of names, faces and attribution.
    for i in range(4):
        _star(d,100+i*281,720+110*sin(i*1.4),18+8*(i%2),p.pop)
    _circle(d,1080,1015,219,p.sun)
    if theme=="night":
        _circle(d,1027,941,202,p.paper)
        _star(d,1106,856,63,p.pop)
    _landscape(d,1440,1164,2295,p,theme)
    for sign,photo in ((-1,q),(1,m)):
        _photo(out,photo,720+133*sign,1500+sign*406,1000,645,28,-3.4*sign,p,
               right=sign>0, profile=profile)
    _seal(d,720,1500,56,p)
    _pair(d,720,2420,1280,132,name,twin,p.ink,p.pop)
    _typeset(d,(720,2559),msg,p.ink,"caption",57,1320)
    d.line((106,2651,1334,2651),fill=p.ridge,width=3)
    _credits(d,1440,2802,credits,p.ink,True)
    _paw(d,569,3010,33,p.pop)
    _typeset(d,(760,3010),"PawTwin",p.ink,"brand",61,295)


def render_print(query, match, name, twin, theme, kind, message, *, credits, language="en", profile=None) -> bytes:
    """Render a single keepsake. No personal data or photos enter a shared cache."""
    if theme not in EDITION or kind not in SIZES:
        raise ValueError("Unknown print style")
    if language not in ("zh", "en"):
        raise ValueError("Unknown print language")
    name=_caption(name,"你" if language == "zh" else "You",NAME_LIMIT)
    twin=_caption(twin,"相似伙伴" if language == "zh" else "Your Twin",NAME_LIMIT)
    message=_caption(message,DEFAULT_ZH if language == "zh" else DEFAULT_MESSAGE,MESSAGE_LIMIT)
    p=EDITION[theme]
    layout={"postcard":_postcard,"poster":_poster,"wallpaper":_wallpaper}[kind]
    out=Image.new("RGB",SIZES[kind],p.dark if kind=="poster" else p.paper)
    try:
        layout(out,query,match,p,theme,name,twin,message,credits,profile)
        if profile is not None:
            profile["encoding"]=monotonic()
        with BytesIO() as output:
            out.save(output,format="JPEG",quality=93,subsampling=0,dpi=(300,300))
            return output.getvalue()
    finally:
        out.close()
