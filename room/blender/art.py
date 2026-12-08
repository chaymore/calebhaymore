"""Draws the small artwork in the room with Pillow: book spines, covers, posters, notes.

Every function returns the path of a PNG in the cache directory. Sizes are in metres; PX is pixels per metre.
The typefaces in fonts/ are open (SIL Open Font License), taken from the Fontsource packages.
"""
import os, math, hashlib, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("ROOM_ART_CACHE", "/tmp/room-art")
PX = 3600

FONTS = {
    "gothic": "league-gothic-400", "bebas": "bebas-neue-400", "oswald": "oswald-400", "oswald-b": "oswald-600",
    "playfair": "playfair-display-400", "playfair-b": "playfair-display-700", "playfair-i": "playfair-display-400i",
    "garamond": "eb-garamond-400", "garamond-b": "eb-garamond-600", "garamond-i": "eb-garamond-400i",
    "baskerville": "libre-baskerville-400", "baskerville-b": "libre-baskerville-700",
    "cinzel": "cinzel-400", "cinzel-b": "cinzel-700", "script": "yellowtail-400",
}


def font(name, size):
    return ImageFont.truetype(os.path.join(HERE, "fonts", FONTS[name] + ".woff"), max(4, int(size)))


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(max(0, min(1, v)) * 255) for v in c)


def lin(c):
    """sRGB colour (hex or 0-1 tuple) to the linear values Blender materials take."""
    r = [v / 255 for v in rgb(c)]
    return tuple(((v + 0.055) / 1.055) ** 2.4 if v > 0.04045 else v / 12.92 for v in r)


def _save(img, key):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, hashlib.md5(key.encode()).hexdigest()[:16] + ".png")
    img.convert("RGB").save(p)
    return p


def _fit(draw, text, fname, max_w, max_h, spacing=0):
    """Largest font size at which `text` fits in max_w x max_h."""
    size = int(max_h * 1.3)
    while size > 5:
        f = font(fname, size)
        l, t, r, b = draw.textbbox((0, 0), text, font=f)
        w = r - l + spacing * max(0, len(text) - 1)
        if w <= max_w and b - t <= max_h:
            return f
        size = int(size * 0.94)
    return font(fname, 5)


def _text(draw, xy, text, f, fill, anchor="lm", spacing=0):
    if not spacing:
        draw.text(xy, text, font=f, fill=fill, anchor=anchor)
        return
    x, y = xy
    total = sum(draw.textlength(ch, font=f) for ch in text) + spacing * (len(text) - 1)
    if anchor[0] == "m":
        x -= total / 2
    elif anchor[0] == "r":
        x -= total
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor[1])
        x += draw.textlength(ch, font=f) + spacing


def _wear(img, seed, amount=1.0):
    """A little noise and edge darkening, so flat colour reads as a printed, handled object."""
    r = random.Random(seed)
    w, h = img.size
    noise = Image.effect_noise((w, h), 14 * amount).convert("L")
    img = Image.blend(img, Image.merge("RGB", [noise] * 3), 0.045 * amount)
    shade = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(shade)
    edge = max(2, int(min(w, h) * 0.07))
    d.rectangle([edge, 0, w - edge, h], fill=255)
    shade = shade.filter(ImageFilter.GaussianBlur(edge * 0.8))
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(img, Image.blend(img, dark, 0.22 * amount), shade)


def spine(spec, thick, height):
    """Book spine. The text reads from the top of the spine to the bottom.

    spec keys: title, author, bg, fg, title_font, author_font, title_fg, author_fg,
    bands [(from, to, colour)] as fractions from the top, author_first, title_span (from, to), author_span,
    title_scale, author_scale (fraction of the spine width used by the text), upright (author set across the spine).
    """
    key = "spine" + repr(sorted(spec.items())) + f"{thick:.4f}{height:.4f}"
    L, T = int(height * PX), max(24, int(thick * PX))
    img = Image.new("RGB", (L, T), rgb(spec.get("bg", "#222222")))     # drawn lying down: x runs top to bottom
    d = ImageDraw.Draw(img)
    for a, b, c in spec.get("bands", []):
        d.rectangle([int(a * L), 0, int(b * L), T], fill=rgb(c))
    fg = spec.get("fg", "#f2efe6")
    title, author = spec.get("title", ""), spec.get("author", "")
    ts = spec.get("title_span", (0.07, 0.62) if author else (0.08, 0.92))
    as_ = spec.get("author_span", (0.68, 0.93))
    if spec.get("author_first"):
        ts, as_ = spec.get("title_span", (0.36, 0.93)), spec.get("author_span", (0.06, 0.30))
    if title:
        box_w, box_h = (ts[1] - ts[0]) * L, T * spec.get("title_scale", 0.62)
        sp = spec.get("title_spacing", 0) * T
        f = _fit(d, title, spec.get("title_font", "garamond-b"), box_w, box_h, sp)
        _text(d, (ts[0] * L if spec.get("title_align", "l") == "l" else (ts[0] + ts[1]) / 2 * L, T / 2), title, f,
              rgb(spec.get("title_fg", fg)), anchor=("l" if spec.get("title_align", "l") == "l" else "m") + "m", spacing=sp)
    if author and not spec.get("upright"):
        box_w, box_h = (as_[1] - as_[0]) * L, T * spec.get("author_scale", 0.42)
        sp = spec.get("author_spacing", 0) * T
        f = _fit(d, author, spec.get("author_font", "garamond"), box_w, box_h, sp)
        _text(d, (as_[1] * L if spec.get("author_align", "r") == "r" else as_[0] * L, T / 2), author, f,
              rgb(spec.get("author_fg", fg)), anchor=("r" if spec.get("author_align", "r") == "r" else "l") + "m", spacing=sp)
    img = img.rotate(-90, expand=True)                                    # stand it up: reads top to bottom
    if author and spec.get("upright"):
        d = ImageDraw.Draw(img)
        lines = author.split("|")
        f = min((_fit(d, ln, spec.get("author_font", "gothic"), T * 0.84, height * PX * 0.06) for ln in lines), key=lambda x: x.size)
        y = (as_[0] + as_[1]) / 2 * L - (len(lines) - 1) * f.size * 0.55
        for ln in lines:
            d.text((T / 2, y), ln, font=f, fill=rgb(spec.get("author_fg", fg)), anchor="mm")
            y += f.size * 1.1
    for a, b, c in spec.get("rules", []):                                  # thin lines across the spine
        ImageDraw.Draw(img).rectangle([int(T * 0.1), int(a * L), int(T * 0.9), int(b * L)], fill=rgb(c))
    return _save(_wear(img, key), key)


def big_short_cover(w, h):
    key = f"bigshort{w}{h}"
    W, H = int(w * PX), int(h * PX)
    img = Image.new("RGB", (W, H), (26, 26, 25))
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.15, H * 0.12, W * 0.85, H * 0.62], fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(W * 0.16))
    img = Image.composite(Image.new("RGB", (W, H), (88, 86, 80)), img, glow)
    d = ImageDraw.Draw(img)
    # a rolled note on a hook, drawn simply
    cx, cy, r = W * 0.5, H * 0.4, W * 0.12
    d.line([cx, 0, cx, cy - r * 1.5], fill=(60, 110, 60), width=max(1, W // 300))
    d.rounded_rectangle([cx - r * 1.3, cy - r, cx + r * 1.1, cy + r], radius=r * 0.5, fill=(168, 172, 150))
    d.ellipse([cx + r * 0.2, cy - r, cx + r * 1.9, cy + r], fill=(196, 198, 176), outline=(110, 114, 96), width=3)
    for k in (0.75, 0.5, 0.25):
        d.ellipse([cx + r * 1.05 - r * 0.85 * k, cy - r * k, cx + r * 1.05 + r * 0.85 * k, cy + r * k], outline=(120, 124, 104), width=2)
    d.arc([cx - r * 0.5, cy - r * 1.7, cx + r * 0.5, cy + r * 1.25], 60, 270, fill=(200, 200, 196), width=max(2, W // 160))
    f = _fit(d, "MICHAEL", "oswald", W * 0.78, H * 0.085, W * 0.02)
    _text(d, (W / 2, H * 0.685), "MICHAEL", f, (240, 238, 232), "mm", W * 0.02)
    _text(d, (W / 2, H * 0.775), "LEWIS", f, (240, 238, 232), "mm", W * 0.02)
    f2 = _fit(d, "THE BIG SHORT", "oswald-b", W * 0.78, H * 0.06, W * 0.008)
    _text(d, (W / 2, H * 0.862), "THE BIG SHORT", f2, (110, 168, 82), "mm", W * 0.008)
    f3 = _fit(d, "INSIDE THE DOOMSDAY MACHINE", "oswald", W * 0.78, H * 0.022, W * 0.006)
    _text(d, (W / 2, H * 0.915), "INSIDE THE DOOMSDAY MACHINE", f3, (225, 223, 216), "mm", W * 0.006)
    return _save(_wear(img, key, 0.6), key)


def cap_front(w, h, text="Leland"):
    key = f"cap{text}{w}{h}"
    W, H = int(w * PX), int(h * PX)
    img = Image.new("RGB", (W, H), (14, 14, 16))
    d = ImageDraw.Draw(img)
    f = _fit(d, text, "playfair-b", W * 0.92, H * 0.8)
    d.text((W / 2, H / 2), text, font=f, fill=(226, 228, 232), anchor="mm")
    stitch = Image.effect_noise((W, H), 40).convert("L").point(lambda v: 255 if v > 150 else 215)
    img = Image.composite(img, Image.new("RGB", (W, H), (14, 14, 16)), stitch)
    return _save(img, key)


def baseball(text="Kore"):
    """Equirectangular skin for a ball: leather, two red seams, and the name in script."""
    key = "baseball" + text
    W, H = 1536, 768
    img = Image.new("RGB", (W, H), (226, 214, 188))
    d = ImageDraw.Draw(img)
    for phase in (0.0, math.pi):
        pts = [(x, H / 2 + math.sin(x / W * 2 * math.pi + phase) * H * 0.3 + (H * 0.0 if phase == 0 else 0)) for x in range(0, W + 8, 8)]
        if phase == 0:
            continue
    # one seam curve that wraps the ball twice, like the real thing
    def seam(u):
        return H / 2 + H * 0.27 * math.sin(2 * (u / W) * 2 * math.pi)
    for x in range(0, W, 14):
        y = seam(x)
        slope = (seam(x + 1) - y)
        ang = math.atan2(slope, 1)
        nx, ny = -math.sin(ang), math.cos(ang)
        for s in (-1, 1):
            ax, ay = x + nx * 5 * s, y + ny * 5 * s
            bx, by = x + nx * 20 * s + math.cos(ang) * 7, y + ny * 20 * s + math.sin(ang) * 7
            d.line([ax, ay, bx, by], fill=(170, 30, 34), width=4)
    d.line([(x, seam(x)) for x in range(0, W + 4, 4)], fill=(190, 176, 150), width=2)
    f = font("script", 230)
    d.text((W * 0.5, H * 0.5), text, font=f, fill=(24, 44, 92), anchor="mm")
    return _save(_wear(img, key, 0.5), key)


def ridge_poster(w, h, title="UTAH", sub="THE WASATCH RANGE"):
    key = f"ridgeposter{title}{w}{h}"
    W, H = int(w * 1800), int(h * 1800)
    img = Image.new("RGB", (W, H), (233, 218, 184))
    d = ImageDraw.Draw(img)
    m = int(W * 0.07)
    d.rectangle([m, m, W - m, int(H * 0.8)], fill=(226, 150, 78))
    for i in range(int(H * 0.5)):
        t = i / (H * 0.5)
        d.line([m, m + i, W - m, m + i], fill=(int(214 + 26 * t), int(96 + 96 * t), int(60 + 60 * t)))
    d.ellipse([W * 0.56, H * 0.2, W * 0.8, H * 0.2 + W * 0.24], fill=(250, 226, 170))
    r = random.Random(4)
    cols = [(150, 74, 70), (104, 52, 66), (62, 40, 62), (34, 30, 48)]
    for k, c in enumerate(cols):
        base = H * (0.42 + k * 0.09)
        ph = [r.uniform(0, 6.28) for _ in range(3)]
        pts = [(m, int(H * 0.8))]
        for x in range(m, W - m + 6, 6):
            u = x / W * 6.28
            pts.append((x, base - H * (0.06 * math.sin(1.4 * u + ph[0]) + 0.035 * math.sin(3.3 * u + ph[1]) + 0.015 * math.sin(8 * u + ph[2]))))
        pts.append((W - m, int(H * 0.8)))
        d.polygon(pts, fill=c)
    f = _fit(d, title, "gothic", W * 0.8, H * 0.105, W * 0.03)
    _text(d, (W / 2, H * 0.875), title, f, (34, 30, 48), "mm", W * 0.03)
    f2 = _fit(d, sub, "oswald", W * 0.7, H * 0.022, W * 0.012)
    _text(d, (W / 2, H * 0.945), sub, f2, (104, 52, 66), "mm", W * 0.012)
    return _save(_wear(img, key, 0.8), key)


def court_print(w, h):
    key = f"court{w}{h}"
    W, H = int(w * 2400), int(h * 2400)
    img = Image.new("RGB", (W, H), (232, 224, 204))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = W * 0.2, H * 0.12, W * 0.8, H * 0.88
    d.rectangle([x0, y0, x1, y1], fill=(170, 84, 52))
    lw = max(2, W // 110)
    white = (240, 234, 220)
    d.rectangle([x0, y0, x1, y1], outline=white, width=lw)
    sx = (x1 - x0) * 0.125
    d.line([x0 + sx, y0, x0 + sx, y1], fill=white, width=lw)
    d.line([x1 - sx, y0, x1 - sx, y1], fill=white, width=lw)
    my = (y0 + y1) / 2
    sy = (y1 - y0) * 0.27
    d.line([x0 + sx, my - sy, x1 - sx, my - sy], fill=white, width=lw)
    d.line([x0 + sx, my + sy, x1 - sx, my + sy], fill=white, width=lw)
    d.line([(x0 + x1) / 2, my - sy, (x0 + x1) / 2, my + sy], fill=white, width=lw)
    d.line([x0 - W * 0.03, my, x1 + W * 0.03, my], fill=(40, 36, 34), width=lw)
    return _save(_wear(img, key, 0.8), key)


def shapes_print(w, h):
    key = f"shapes{w}{h}"
    W, H = int(w * 2000), int(h * 2000)
    img = Image.new("RGB", (W, H), (228, 220, 200))
    d = ImageDraw.Draw(img)
    d.ellipse([W * 0.18, H * 0.14, W * 0.72, H * 0.14 + W * 0.54], fill=(30, 46, 84))
    d.rectangle([W * 0.42, H * 0.46, W * 0.86, H * 0.82], fill=(196, 92, 44))
    d.pieslice([W * 0.12, H * 0.52, W * 0.56, H * 0.52 + W * 0.44], 90, 270, fill=(222, 170, 60))
    for i in range(5):
        d.line([W * 0.14, H * (0.86 + i * 0.012), W * 0.5, H * (0.86 + i * 0.012)], fill=(40, 36, 34), width=max(1, H // 500))
    return _save(_wear(img, key, 0.8), key)


def certificate(w, h, lines, seal=(150, 110, 40)):
    key = f"cert{lines}{w}{h}"
    W, H = int(w * 3000), int(h * 3000)
    img = Image.new("RGB", (W, H), (236, 228, 206))
    d = ImageDraw.Draw(img)
    m = int(W * 0.04)
    d.rectangle([m, m, W - m, H - m], outline=seal, width=max(2, W // 160))
    d.rectangle([m * 1.5, m * 1.5, W - m * 1.5, H - m * 1.5], outline=seal, width=1)
    ys = [0.2, 0.36, 0.52, 0.64]
    fonts_ = ["cinzel", "playfair-b", "garamond-i", "cinzel"]
    hs = [0.055, 0.12, 0.06, 0.05]
    for ln, y, fn, hh in zip(lines, ys, fonts_, hs):
        f = _fit(d, ln, fn, W * 0.8, H * hh)
        d.text((W / 2, H * y), ln, font=f, fill=(44, 38, 30), anchor="mm")
    d.ellipse([W * 0.44, H * 0.72, W * 0.56, H * 0.72 + W * 0.12], fill=seal)
    d.line([W * 0.12, H * 0.84, W * 0.34, H * 0.84], fill=(44, 38, 30), width=2)
    d.line([W * 0.66, H * 0.84, W * 0.88, H * 0.84], fill=(44, 38, 30), width=2)
    return _save(_wear(img, key, 0.5), key)


def note(w, h, bg, lines, fname="script", ruled=False, seed=0):
    key = f"note{lines}{bg}{w}{h}{ruled}"
    W, H = int(w * 3000), int(h * 3000)
    img = Image.new("RGB", (W, H), rgb(bg))
    d = ImageDraw.Draw(img)
    if ruled:
        for y in range(int(H * 0.2), H, max(8, int(H * 0.09))):
            d.line([0, y, W, y], fill=(150, 170, 200), width=1)
        d.line([W * 0.12, 0, W * 0.12, H], fill=(210, 120, 120), width=1)
    n = len(lines)
    for i, ln in enumerate(lines):
        f = _fit(d, ln, fname, W * 0.8, H * min(0.22, 0.7 / n))
        d.text((W * 0.5, H * (0.5 + (i - (n - 1) / 2) * min(0.26, 0.8 / n))), ln, font=f, fill=(34, 40, 70), anchor="mm")
    return _save(_wear(img, key, 0.5), key)


def clock_face(size):
    key = f"clock{size}"
    W = int(size * 3000)
    bg = (234, 226, 204)
    img = Image.new("RGB", (W, W), bg)
    d = ImageDraw.Draw(img)
    c = W / 2
    f = font("playfair", W * 0.12)
    for i in range(1, 13):
        a = i / 12 * 2 * math.pi
        d.text((c + math.sin(a) * W * 0.38, c - math.cos(a) * W * 0.38), str(i), font=f, fill=(34, 30, 26), anchor="mm")
    for i in range(60):
        a = i / 60 * 2 * math.pi
        r0 = W * (0.47 if i % 5 else 0.455)
        d.line([c + math.sin(a) * r0, c - math.cos(a) * r0, c + math.sin(a) * W * 0.49, c - math.cos(a) * W * 0.49], fill=(34, 30, 26), width=max(1, W // 220))
    return _save(img, key)


def calculator_face(w, h):
    key = f"calc{w}{h}"
    W, H = int(w * 6000), int(h * 6000)
    img = Image.new("RGB", (W, H), (30, 26, 24))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, H * 0.3], fill=(176, 138, 62))
    d.rounded_rectangle([W * 0.08, H * 0.06, W * 0.62, H * 0.25], radius=4, fill=(96, 108, 86))
    f = font("oswald", H * 0.12)
    d.text((W * 0.58, H * 0.155), "1,000.00", font=f, fill=(24, 30, 22), anchor="rm")
    for r_ in range(4):
        for c_ in range(10):
            x, y = W * (0.04 + c_ * 0.094), H * (0.36 + r_ * 0.155)
            col = (196, 140, 40) if (r_, c_) == (3, 0) else (60, 110, 160) if (r_, c_) == (3, 1) else (16, 14, 14)
            d.rounded_rectangle([x, y, x + W * 0.075, y + H * 0.11], radius=3, fill=col, outline=(70, 64, 58))
    return _save(img, key)


def plate(text, w, h, bg, fg, fname="cinzel", scale=0.5, spacing=0.0):
    """A horizontal label: one line of text centred on a flat colour."""
    key = f"plate{text}{w}{h}{bg}{fg}{fname}"
    W, H = int(w * PX), int(h * PX)
    img = Image.new("RGB", (W, H), rgb(bg))
    d = ImageDraw.Draw(img)
    f = _fit(d, text, fname, W * 0.9, H * scale, spacing * H)
    _text(d, (W / 2, H / 2), text, f, rgb(fg), "mm", spacing * H)
    return _save(_wear(img, key, 0.5), key)


def el_capitan(w, h):
    """A drawn view of El Capitan from the valley floor at sunset: the lit prow, the shaded wall, pines and meadow."""
    key = f"elcap{w}{h}"
    W, H = int(w * 2200), int(h * 2200)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([0, y, W, y], fill=(int(70 + 150 * t), int(110 + 90 * t), int(160 + 10 * t)))
    # distant wall on the right
    d.polygon([(W * 0.62, H * 0.55), (W * 0.74, H * 0.4), (W * 0.9, H * 0.36), (W, H * 0.42), (W, H * 0.8), (W * 0.6, H * 0.8)], fill=(150, 140, 150))
    # El Capitan: the sunlit south-west face and the shaded south-east face meet at the Nose
    top = [(W * 0.08, H * 0.34), (W * 0.2, H * 0.2), (W * 0.36, H * 0.13), (W * 0.47, H * 0.12), (W * 0.52, H * 0.15)]
    nose_x = W * 0.52
    lit = top + [(nose_x, H * 0.8), (W * 0.02, H * 0.8), (W * 0.0, H * 0.5)]
    d.polygon(lit, fill=(236, 190, 140))
    shade = [(nose_x, H * 0.15), (W * 0.6, H * 0.2), (W * 0.68, H * 0.3), (W * 0.72, H * 0.46), (W * 0.74, H * 0.8), (nose_x, H * 0.8)]
    d.polygon(shade, fill=(150, 112, 104))
    r = random.Random(11)
    for _ in range(70):                                   # cracks and streaks down the face
        x = r.uniform(W * 0.05, W * 0.7)
        y0 = r.uniform(H * 0.2, H * 0.6)
        col = (206, 160, 118) if x < nose_x else (128, 94, 90)
        d.line([x, y0, x + r.uniform(-6, 6), y0 + r.uniform(H * 0.05, H * 0.22)], fill=col, width=max(1, W // 500))
    d.polygon([(W * 0.2, H * 0.42), (W * 0.26, H * 0.36), (W * 0.33, H * 0.4), (W * 0.3, H * 0.52), (W * 0.22, H * 0.5)], fill=(214, 168, 124))
    # talus, pines, meadow
    d.polygon([(0, H * 0.72), (W * 0.3, H * 0.68), (W * 0.75, H * 0.7), (W, H * 0.66), (W, H), (0, H)], fill=(52, 66, 52))
    for i in range(46):
        x = r.uniform(0, W)
        base = H * r.uniform(0.74, 0.84)
        hh = H * r.uniform(0.08, 0.2)
        ww = hh * 0.28
        c = r.choice([(28, 44, 36), (36, 54, 42), (22, 36, 30)])
        d.polygon([(x, base - hh), (x - ww, base), (x + ww, base)], fill=c)
    d.polygon([(0, H * 0.84), (W, H * 0.82), (W, H), (0, H)], fill=(150, 132, 70))
    d.polygon([(0, H * 0.93), (W * 0.5, H * 0.9), (W, H * 0.94), (W, H), (0, H)], fill=(96, 110, 120))
    img = img.filter(ImageFilter.GaussianBlur(W / 1400))
    return _save(_wear(img, key, 0.5), key)


def piano_keys(w, h):
    key = f"keys{w}{h}"
    W, H = int(w * 2000), int(h * 2000)
    img = Image.new("RGB", (W, H), (236, 230, 214))
    d = ImageDraw.Draw(img)
    for i in range(53):
        x = i * W / 52
        d.line([x, 0, x, H], fill=(120, 112, 98), width=max(1, W // 1400))
    return _save(img, key)


def sheet_music(w, h, title=""):
    """Two pages of music on a stand. The notes are random marks, not a transcription of any piece."""
    key = f"sheet{w}{h}{title}"
    W, H = int(w * 2600), int(h * 2600)
    img = Image.new("RGB", (W, H), (238, 232, 214))
    d = ImageDraw.Draw(img)
    d.line([W / 2, 0, W / 2, H], fill=(200, 192, 170), width=3)
    r = random.Random(3)
    for page in (0, 1):
        x0, x1 = W * (0.05 + 0.5 * page), W * (0.45 + 0.5 * page)
        if title and page == 0:
            f = _fit(d, title, "playfair-b", (x1 - x0) * 0.8, H * 0.075)
            d.text(((x0 + x1) / 2, H * 0.075), title, font=f, fill=(30, 28, 26), anchor="mm")
        for s in range(6 if not (title and page == 0) else 5):
            y = H * ((0.14 if not (title and page == 0) else 0.28) + s * 0.14)
            for k in range(5):
                d.line([x0, y + k * H * 0.014, x1, y + k * H * 0.014], fill=(60, 56, 50), width=1)
            x = x0 + W * 0.02
            while x < x1 - W * 0.01:
                ny = y + r.randint(-2, 6) * H * 0.007
                d.ellipse([x, ny, x + W * 0.012, ny + H * 0.011], fill=(30, 28, 26))
                d.line([x + W * 0.012, ny + H * 0.005, x + W * 0.012, ny - H * 0.04], fill=(30, 28, 26), width=2)
                x += W * r.uniform(0.018, 0.04)
    return _save(img, key)


def _sphere_map(fn, W=1024, H=512):
    """Equirectangular image from a function of the unit direction (numpy arrays x, y, z -> RGB array)."""
    import numpy as np
    u = (np.arange(W) + 0.5) / W * 2 * np.pi - np.pi
    v = (np.arange(H) + 0.5) / H * np.pi - np.pi / 2
    uu, vv = np.meshgrid(u, v)
    x, y, z = np.cos(vv) * np.cos(uu), np.cos(vv) * np.sin(uu), np.sin(vv)
    return Image.fromarray(fn(np, x, y, z).astype("uint8")).transpose(Image.FLIP_TOP_BOTTOM)


def soccer_ball():
    key = "soccer3"

    def fn(np, x, y, z):
        phi = (1 + 5 ** 0.5) / 2
        vs = []
        for a in (-1, 1):
            for b in (-phi, phi):
                vs += [(0, a, b), (a, b, 0), (b, 0, a)]
        vs = np.array(vs) / np.linalg.norm(vs[0])
        dots = np.stack([x * vx + y * vy + z * vz for vx, vy, vz in vs])
        best = dots.max(axis=0)
        second = np.sort(dots, axis=0)[-2]
        out = np.full(x.shape + (3,), 232.0)
        out[(best - second) < 0.012] = 150          # seams between the white panels
        out[best > 0.952] = 26                      # black pentagons
        return out
    return _save(_sphere_map(fn), key)


def basketball():
    key = "basketball2"

    def fn(np, x, y, z):
        out = np.empty(x.shape + (3,))
        out[...] = (196, 88, 30)
        line = (np.abs(z) < 0.022) | (np.abs(y) < 0.022) | (np.abs(np.abs(x) - 0.62) < 0.02)
        out[line] = (24, 20, 18)
        return out
    return _save(_sphere_map(fn), key)


def tag(text, w, h, bg="#0c0c0c", fg="#f2f2f2", fname="oswald-b"):
    key = f"tag{text}{w}{h}{bg}"
    W, H = max(40, int(w * 9000)), max(16, int(h * 9000))
    img = Image.new("RGB", (W, H), rgb(bg))
    d = ImageDraw.Draw(img)
    f = _fit(d, text, fname, W * 0.86, H * 0.7)
    d.text((W / 2, H / 2), text, font=f, fill=rgb(fg), anchor="mm")
    return _save(img, key)


def photo(path, w, h, warmth=0.08):
    """A photo cropped to fill w x h, with a faint warm print tone."""
    key = f"photo{path}{w}{h}{warmth}"
    img = Image.open(path).convert("RGB")
    W, H = int(w * 2400), int(h * 2400)
    src_r, dst_r = img.width / img.height, W / H
    if src_r > dst_r:
        nw = int(img.height * dst_r)
        img = img.crop(((img.width - nw) // 2, 0, (img.width + nw) // 2, img.height))
    else:
        nh = int(img.width / dst_r)
        top = int((img.height - nh) * 0.35)
        img = img.crop((0, top, img.width, top + nh))
    img = img.resize((W, H), Image.LANCZOS)
    img = Image.blend(img, Image.new("RGB", (W, H), (240, 214, 170)), warmth)
    return _save(_wear(img, key, 0.4), key)


def wallpaper(w, h):
    """An original desktop picture: soft dusk bands, so the laptop screen reads as switched on."""
    key = f"wallpaper{w}{h}"
    W, H = int(w * 4000), int(h * 4000)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([0, y, W, y], fill=(int(40 + 190 * t), int(60 + 80 * t * t), int(120 + 40 * (1 - t))))
    for k, (c, a) in enumerate((((236, 150, 90), 0.62), ((180, 90, 110), 0.72), ((70, 50, 100), 0.84))):
        pts = [(x, H * a + H * 0.06 * math.sin(x / W * 5.2 + k * 1.7)) for x in range(0, W + 8, 8)]
        d.polygon(pts + [(W, H), (0, H)], fill=c)
    return _save(img.filter(ImageFilter.GaussianBlur(W / 300)), key)


def keyboard(w, h, rows=6, cols=15):
    """A flat, low-profile keyboard seen from above: pale keys on a silver deck."""
    key = f"kbd{w}{h}"
    W, H = int(w * 6000), int(h * 6000)
    img = Image.new("RGB", (W, H), (200, 201, 204))
    d = ImageDraw.Draw(img)
    m = W * 0.02
    kw, kh = (W - 2 * m) / cols, (H - 2 * m) / rows
    for r in range(rows):
        x = m
        widths = [1] * cols
        if r == rows - 1:
            widths = [1, 1, 1, 1.3, 6.2, 1.3, 1, 1, 1.2]
        elif r == 0:
            widths = [1.0] * cols
        scale = cols / sum(widths)
        for wk in widths:
            ww = wk * scale * kw
            hh = kh * (0.6 if r == 0 else 1)
            y = m + r * kh + (kh - hh) / 2
            d.rounded_rectangle([x + kw * 0.06, y + kh * 0.06, x + ww - kw * 0.06, y + hh - kh * 0.06], radius=kw * 0.12, fill=(246, 246, 247), outline=(175, 176, 180))
            x += ww
    return _save(img, key)


# ----------------------------------------------------------------------------- Caleb's own objects
CJK = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"


def cjk(size):
    return ImageFont.truetype(CJK, max(6, int(size)))


def unwarp(path, quad, out_w, out_h):
    """Straightens a photographed rectangle. quad: its corners in the photo, TL, TR, BR, BL (pixels)."""
    import numpy as np
    from PIL import ImageOps
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    dst = [(0, 0), (out_w, 0), (out_w, out_h), (0, out_h)]
    A, B = [], []
    for (x, y), (u, v) in zip(dst, quad):           # map output (x, y) -> photo (u, v)
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        B += [u, v]
    coeffs = np.linalg.solve(np.array(A, float), np.array(B, float))
    return img.transform((out_w, out_h), Image.PERSPECTIVE, tuple(coeffs), Image.BICUBIC)


def hanging_scroll(painting, w, h, mount_w):
    """A Chinese hanging scroll: patterned silk mount above and below, brown bands, the painting in the middle."""
    key = f"scroll{w}{h}{mount_w}{os.path.getmtime(painting)}"
    P = 1400
    W, H = int(mount_w * P), int(h * P)
    img = Image.new("RGB", (W, H), (226, 200, 150))
    d = ImageDraw.Draw(img)
    r = random.Random(9)
    for _ in range(int(W * H / 2600)):               # faint swirl pattern on the silk
        cx, cy, rad = r.uniform(0, W), r.uniform(0, H), r.uniform(W * 0.03, W * 0.07)
        d.arc([cx - rad, cy - rad, cx + rad, cy + rad], r.uniform(0, 360), r.uniform(0, 360) + 220, fill=(206, 168, 116), width=max(1, W // 300))
    top_silk, band = 0.14 / h, 0.035 / h
    pic = Image.open(painting).convert("RGB")
    pw = int(w * P)
    ph = int(pic.height * pw / pic.width)
    y0 = int(H * (top_silk + band))
    d.rectangle([0, int(H * top_silk), W, y0], fill=(150, 104, 80))
    d.rectangle([0, y0 + ph, W, y0 + ph + int(H * band)], fill=(150, 104, 80))
    img.paste(pic.resize((pw, ph), Image.LANCZOS), ((W - pw) // 2, y0))
    d.rectangle([(W - pw) // 2 - 2, y0, (W - pw) // 2 + 1, y0 + ph], fill=(150, 104, 80))
    d.rectangle([(W + pw) // 2 - 2, y0, (W + pw) // 2 + 1, y0 + ph], fill=(150, 104, 80))
    return _save(_wear(img, key, 0.35), key)


def three_body_cover(w, h):
    """An original cover in the spirit of Caleb's Taiwanese edition of 三體: magenta night, silver title."""
    key = f"santi{w}{h}"
    W, H = int(w * 4000), int(h * 4000)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([0, y, W, y], fill=(int(176 - 120 * t * t), int(36 - 20 * t), int(76 - 40 * t)))
    r = random.Random(3)
    for _ in range(260):                              # stars
        x, y = r.uniform(0, W), r.uniform(0, H * 0.8)
        d.point((x, y), fill=(255, 220, 235))
    for cx, cy, rad in ((0.05, 0.08, 0.1), (0.36, 0.11, 0.07), (0.92, 0.27, 0.1)):
        d.ellipse([W * (cx - rad), H * cy - W * rad, W * (cx + rad), H * cy + W * rad], fill=(70, 80, 200))
    d.pieslice([W * 0.17, H * 0.0, W * 0.83, H * 0.34], 0, 180, fill=(120, 80, 200))
    for k in range(18):                               # fine wave lines
        pts = [(x, H * (0.17 + 0.004 * k) + H * 0.04 * math.sin(x / W * 6 + k * 0.08)) for x in range(0, W, 6)]
        d.line(pts, fill=(240, 120, 180) if k % 2 else (120, 150, 255), width=1)
    f = cjk(W * 0.3)
    d.text((W * 0.5, H * 0.41), "三體", font=f, fill=(206, 210, 214), anchor="mm")
    f2 = cjk(W * 0.045)
    d.text((W * 0.5, H * 0.54), "人類不斷向宇宙發出訊號，", font=f2, fill=(240, 235, 240), anchor="mm")
    d.text((W * 0.5, H * 0.58), "但我們不知道宇宙鄰居會如何回應……", font=f2, fill=(240, 235, 240), anchor="mm")
    d.line([(W * 0.28, H * 0.66), (W * 0.36, H * 0.645), (W * 0.42, H * 0.67), (W * 0.5, H * 0.65), (W * 0.55, H * 0.665)], fill=(200, 200, 210), width=max(2, W // 250))
    d.ellipse([W * 0.38, H * 0.82, W * 0.62, H * 0.82 + W * 0.24], fill=(40, 70, 90))
    return _save(_wear(img, key, 0.6), key)


def ocarina_paint(w, h):
    """The painted panel of the ocarina: red-leaved pines, a scholar in yellow, blue water."""
    key = f"ocarina{w}{h}"
    W, H = int(w * 6000), int(h * 6000)
    img = Image.new("RGB", (W, H), (244, 242, 236))
    d = ImageDraw.Draw(img)
    d.line([W * 0.3, H * 0.92, W * 0.42, H * 0.15], fill=(40, 50, 120), width=max(2, W // 60))
    d.line([W * 0.42, H * 0.92, W * 0.5, H * 0.3], fill=(40, 50, 120), width=max(2, W // 80))
    r = random.Random(5)
    for cx, cy in ((0.42, 0.15), (0.38, 0.32), (0.47, 0.42)):
        for _ in range(40):
            x, y = W * (cx + r.uniform(-0.12, 0.12)), H * (cy + r.uniform(-0.03, 0.03))
            d.ellipse([x - W * 0.012, y - W * 0.012, x + W * 0.012, y + W * 0.012], fill=(190, 40, 40))
    d.polygon([(W * 0.62, H * 0.62), (W * 0.7, H * 0.62), (W * 0.76, H * 0.9), (W * 0.58, H * 0.9)], fill=(226, 180, 60))
    d.ellipse([W * 0.62, H * 0.56, W * 0.69, H * 0.56 + W * 0.07], fill=(226, 180, 60))
    d.ellipse([W * 0.15, H * 0.85, W * 0.85, H * 1.02], fill=(40, 70, 170))
    f = cjk(W * 0.12)
    d.text((W * 0.62, H * 0.25), "萬", font=f, fill=(30, 30, 30), anchor="mm")
    d.text((W * 0.66, H * 0.45), "文红", font=cjk(W * 0.1), fill=(30, 30, 30), anchor="mm")
    return _save(img, key)


def wall_calendar(w, h, photo_path, year, month):
    """A wall calendar page: a photo on top, the month's grid below, like the one on /calendar."""
    import calendar as _cal
    key = f"wallcal{photo_path}{year}{month}{w}{h}"
    W, H = int(w * 2400), int(h * 2400)
    img = Image.new("RGB", (W, H), (250, 248, 242))
    d = ImageDraw.Draw(img)
    m = int(W * 0.05)
    ph = int((W - 2 * m) * 11 / 16)
    pic = Image.open(photo_path).convert("RGB").resize((W - 2 * m, ph), Image.LANCZOS)
    img.paste(pic, (m, m))
    name = _cal.month_name[month]
    y0 = m + ph + int(H * 0.025)
    f = _fit(d, f"{name} {year}", "garamond", W * 0.7, H * 0.06)
    d.text((W / 2, y0 + H * 0.035), f"{name} {year}", font=f, fill=(44, 74, 48), anchor="mm")
    d.line([m, y0 + H * 0.075, W - m, y0 + H * 0.075], fill=(217, 166, 46), width=max(1, W // 300))
    gy = y0 + H * 0.09
    cw, chh = (W - 2 * m) / 7, (H - m - gy - H * 0.03) / 7
    fs = _fit(d, "WED", "oswald", cw * 0.6, chh * 0.4)
    for i, dn in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")):
        d.text((m + cw * (i + 0.5), gy + chh * 0.5), dn, font=fs, fill=(86, 98, 79), anchor="mm")
    fd = _fit(d, "28", "garamond", cw * 0.4, chh * 0.42)
    weeks = _cal.Calendar(firstweekday=6).monthdayscalendar(year, month)
    for r, wk in enumerate(weeks):
        for c, day in enumerate(wk):
            x0, yy = m + cw * c, gy + chh * (r + 1)
            d.rectangle([x0, yy, x0 + cw, yy + chh], outline=(214, 217, 207), width=1)
            if day:
                d.text((x0 + cw - cw * 0.12, yy + chh * 0.08), str(day), font=fd, fill=(22, 36, 24), anchor="ra")
    return _save(_wear(img, key, 0.25), key)


def notebook_page(w, h, lines, seed=0, side="left"):
    """One page of an open notebook: ruled, with a few lines of handwriting."""
    key = f"nbpage{lines}{w}{h}{seed}{side}"
    W, H = int(w * 3000), int(h * 3000)
    img = Image.new("RGB", (W, H), (244, 238, 222))
    d = ImageDraw.Draw(img)
    step = H / 24
    for k in range(3, 24):
        d.line([0, step * k, W, step * k], fill=(176, 190, 206), width=max(1, W // 500))
    gutter = (0, int(W * 0.06)) if side == "right" else (int(W * 0.94), W)
    for i in range(gutter[0], gutter[1]):          # a little shadow toward the spine
        t = (i - gutter[0]) / max(1, gutter[1] - gutter[0])
        a = t if side == "left" else 1 - t
        d.line([i, 0, i, H], fill=tuple(int(c * (1 - 0.18 * a)) for c in (244, 238, 222)))
    r = random.Random(seed)
    for i, ln in enumerate(lines):
        if not ln:
            continue
        f = font("script", step * 0.85)
        d.text((W * 0.1 + r.uniform(-4, 4), step * (3 + i) - step * 0.12), ln, font=f, fill=(30, 40, 78), anchor="ls")
    return _save(_wear(img, key, 0.2), key)
