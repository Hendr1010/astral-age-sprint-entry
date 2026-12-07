# Astral Age Sprint — "Vela and the Star Road"
# Builds video.mp4 (vertical 1080x1920, H.264 + AAC synth pad) and
# keyframes.jpg (the exact 8-still sheet from the bounty rules) for the
# make.fun bounty "Astral Age Sprint: One Minute of Star Magic".
#
# Everything in the video is generated here, from code, on this machine:
# no downloaded images, clips, music, fonts-as-art, logos or borrowed
# characters. The traveller "Vela", her star-moth companion "Mote", the
# nebulae, chrome shapes, sigils, crystals and the synth-pad soundtrack
# are all original and drawn / synthesised by this program.
#
# Run:  python3 build_video.py            (needs numpy, Pillow, ffmpeg)
# It writes video.mp4 and keyframes.jpg next to this file and prints
# their paths, durations and sizes. Deterministic: fixed seed, so a
# re-run reproduces the same video.
#
# All images stay in RGB mode; every glow / overlay is composited with
# paste + an L mask, so there is no RGBA/RGB mode mismatch anywhere.
import math
import os
import random
import subprocess
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SEED = 19860707
W, H = 1080, 1920
FPS = 24
SHOT = 7.5          # seconds per shot
FADE = 0.8          # crossfade between shots
NSHOTS = 8
DURATION = NSHOTS * SHOT - (NSHOTS - 1) * FADE   # 54.4 s
SR = 44100

INK = (10, 8, 32)
VIOLET = (58, 28, 110)
MAGENTA = (255, 93, 162)
PINK = (255, 140, 200)
CYAN = (55, 230, 255)
TEAL = (40, 190, 205)
GOLD = (255, 209, 102)
COPPER = (198, 132, 66)
CREAM = (255, 244, 214)
WHITE = (255, 255, 255)
NIGHT = (8, 5, 20)

rng = random.Random(SEED)
np_rng = np.random.default_rng(SEED)


# ---------------------------------------------------------------- fonts
def font(bold, size):
    names = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def tracked_size(draw, text, fnt, tracking):
    total = 0
    for ch in text:
        total += draw.textlength(ch, font=fnt) + tracking
    return total - tracking


def paste_blend(base, overlay, mask):
    """Blend an RGB overlay onto base through an L mask, in place."""
    base.paste(overlay, (0, 0), mask)


def soft_layer(base, draw_fn, color, alpha=160, blur=6):
    """Draw a shape in `color` on a temp layer, blur it, blend it onto
    base at `alpha` strength. Used for glows and translucent shapes."""
    layer = Image.new("RGB", base.size, (0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    if blur:
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
    lum = layer.convert("L").point(lambda v: v * alpha // 255)
    paste_blend(base, layer, lum)
    return base


def draw_tracked(base, cx, y, text, fnt, fill, tracking=8, glow=None):
    """Centred, letter-spaced caps text; optional soft glow behind it."""
    if glow is not None:
        def _draw(d):
            total = tracked_size(d, text, fnt, tracking)
            x = cx - total / 2
            for ch in text:
                d.text((x, y), ch, font=fnt, fill=glow)
                x += d.textlength(ch, font=fnt) + tracking
        soft_layer(base, _draw, glow, alpha=200, blur=8)
    d = ImageDraw.Draw(base)
    total = tracked_size(d, text, fnt, tracking)
    x = cx - total / 2
    for ch in text:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + tracking


# ---------------------------------------------------------------- sky
def vgrad(top, bottom):
    """Vertical gradient as an RGB image."""
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)[None, None, :]
    bot_a = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = (top_a * (1 - t) + bot_a * t).astype(np.uint8)
    arr = np.repeat(arr, W, axis=1)
    return Image.fromarray(arr, "RGB")


def nebula(base, blobs):
    """Soft airbrushed nebula clouds: blurred blobs on a small layer,
    upscaled for a smooth 80s airbrush feel."""
    small_w, small_h = 270, 480
    layer = Image.new("RGB", (small_w, small_h), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for (bx, by, br, color) in blobs:
        sx, sy, sr = bx * small_w, by * small_h, br * small_w
        d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(28))
    layer = layer.resize((W, H), Image.BICUBIC)
    return Image.blend(base, Image.fromarray(
        np.clip(np.asarray(base, dtype=np.int16)
                + np.asarray(layer, dtype=np.int16) * 0.85, 0, 255).astype(np.uint8)), 0.85)


def stars(base, count=340, ymax=1.0):
    d = ImageDraw.Draw(base)
    for _ in range(count):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H * ymax)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        b = rng.randint(140, 255)
        col = (b, b, min(255, b + 20))
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    # a few bright four-point sparkles
    for _ in range(14):
        x = rng.uniform(40, W - 40)
        y = rng.uniform(40, H * ymax - 40)
        s = rng.uniform(10, 26)
        d.polygon([(x, y - s), (x + s * 0.18, y - s * 0.18), (x + s, y),
                   (x + s * 0.18, y + s * 0.18), (x, y + s),
                   (x - s * 0.18, y + s * 0.18), (x - s, y),
                   (x - s * 0.18, y - s * 0.18)], fill=WHITE)
    return base


def vignette(base, strength=70):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2, H / 2
    dist = np.sqrt(((xx - cx) / (W * 0.62)) ** 2 + ((yy - cy) / (H * 0.62)) ** 2)
    dark = np.clip(1 - strength / 255.0 * np.clip(dist - 0.55, 0, 1) ** 2 * 2.2, 0, 1)
    arr = (np.asarray(base, dtype=np.float32) * dark[:, :, None]).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def ground_hills(base, y0, color):
    d = ImageDraw.Draw(base)
    pts = [(0, H), (0, y0 + rng.randint(-30, 30))]
    x = 0
    while x < W:
        x += rng.randint(120, 260)
        pts.append((min(x, W), y0 + rng.randint(-70, 40)))
    pts.append((W, H))
    d.polygon(pts, fill=color)
    return base


def grid_floor(base, y_horizon, color):
    """Retro perspective grid floor below the horizon."""
    d = ImageDraw.Draw(base)
    cx = W / 2
    for i in range(-12, 13):
        x_bottom = cx + i * 170
        x_top = cx + i * 26
        d.line([(x_top, y_horizon), (x_bottom, H)], fill=color, width=3)
    y = y_horizon
    gap = 14
    while y < H:
        d.line([(0, y), (W, y)], fill=color, width=3)
        gap = int(gap * 1.45) + 6
        y += gap
    return base


# ---------------------------------------------------------------- shapes
def chrome_gradient(size, top=(240, 246, 255), mid=(150, 175, 215), bot=(70, 95, 140)):
    w, h = size
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    cols = [np.array(c, dtype=np.float32) for c in (top, mid, bot)]
    arr = np.where(t < 0.5,
                   cols[0] * (1 - t * 2) + cols[1] * (t * 2),
                   cols[1] * (1 - (t - 0.5) * 2) + cols[2] * ((t - 0.5) * 2))
    arr = np.repeat(arr.astype(np.uint8), w, axis=1)
    return Image.fromarray(arr, "RGB")


def poly_chrome(base, pts, edge=WHITE):
    """Fill a polygon with a vertical chrome gradient + bright edge."""
    minx = int(min(p[0] for p in pts)); maxx = int(max(p[0] for p in pts))
    miny = int(min(p[1] for p in pts)); maxy = int(max(p[1] for p in pts))
    grad = chrome_gradient((maxx - minx, maxy - miny))
    mask = Image.new("L", (maxx - minx, maxy - miny), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - minx, y - miny) for x, y in pts], fill=255)
    base.paste(grad, (minx, miny), mask)
    d = ImageDraw.Draw(base)
    d.line(pts + [pts[0]], fill=edge, width=4, joint="curve")
    return base


def glow_disc(base, cx, cy, r, color, blur=40, alpha=200):
    def _draw(d):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    soft_layer(base, _draw, color, alpha=alpha, blur=blur)
    return base


def planet(base, cx, cy, r, col1, col2, ring_color, tilt=-18):
    glow_disc(base, cx, cy, int(r * 1.25), col2, blur=60, alpha=120)
    # sphere: vertical gradient clipped to a circle
    grad = vgrad(col1, col2).crop((0, 0, r * 2, r * 2))
    mask = Image.new("L", (r * 2, r * 2), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, r * 2, r * 2], fill=255)
    base.paste(grad, (cx - r, cy - r), mask)
    # ring: draw on its own layer, tilt it, paste through its alpha
    ring = Image.new("RGBA", base.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse([cx - r * 1.9, cy - r * 0.34, cx + r * 1.9, cy + r * 0.34],
               outline=ring_color + (235,), width=10)
    rd.ellipse([cx - r * 1.9, cy - r * 0.34, cx + r * 1.9, cy + r * 0.34],
               outline=(255, 255, 255, 120), width=3)
    ring = ring.rotate(tilt, resample=Image.BICUBIC, center=(cx, cy))
    rgb = Image.new("RGB", base.size, (0, 0, 0))
    rgb.paste(ring.convert("RGB"), (0, 0), ring.split()[3])
    # paste the ring pixels through the rotated alpha channel
    base.paste(rgb, (0, 0), ring.split()[3])
    return base


def sigil(base, cx, cy, r, ring_col, glow_col):
    glow_disc(base, cx, cy, int(r * 1.05), glow_col, blur=50, alpha=150)
    # soft halo: draw the sigil on a layer, blur, blend
    def _draw(d):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=ring_col, width=8)
        d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78],
                  outline=ring_col, width=5)
        tri = [(cx, cy - r * 0.62),
               (cx + r * 0.54, cy + r * 0.31),
               (cx - r * 0.54, cy + r * 0.31)]
        d.line(tri + [tri[0]], fill=ring_col, width=5, joint="curve")
        for k in range(12):
            a = math.pi * 2 * k / 12
            x0, y0 = cx + math.cos(a) * r * 0.84, cy + math.sin(a) * r * 0.84
            x1, y1 = cx + math.cos(a) * r * 0.97, cy + math.sin(a) * r * 0.97
            d.line([(x0, y0), (x1, y1)], fill=ring_col, width=5)
        d.ellipse([cx - r * 0.14, cy - r * 0.14, cx + r * 0.14, cy + r * 0.14],
                  fill=ring_col)
    soft_layer(base, _draw, ring_col, alpha=110, blur=5)
    _draw(ImageDraw.Draw(base))
    return base


def sparkle_mote(base, cx, cy, s=16, color=GOLD):
    """Mote, the tiny star-moth companion: a 4-point star + glow."""
    glow_disc(base, cx, cy, int(s * 2.2), color, blur=14, alpha=170)
    d = ImageDraw.Draw(base)
    d.polygon([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22), (cx + s, cy),
               (cx + s * 0.22, cy + s * 0.22), (cx, cy + s),
               (cx - s * 0.22, cy + s * 0.22), (cx - s, cy),
               (cx - s * 0.22, cy - s * 0.22)], fill=color)
    return base


# ---------------------------------------------------------------- Vela
def draw_vela(base, cx, feet_y, h, staff=True, glow_orb=1.0):
    """The hooded traveller. Same design in every shot so the judge can
    follow her from the first still to the last: indigo cloak, copper
    trim, dark face with two gold star-eyes, crescent-moon staff."""
    d = ImageDraw.Draw(base)
    w = h * 0.42
    shoulder_y = feet_y - h * 0.86
    head_cy = feet_y - h * 0.90
    head_r = h * 0.115
    # cloak: vertical gradient clipped to a flared cloak polygon
    cloak = [(cx - w * 0.30, shoulder_y), (cx + w * 0.30, shoulder_y),
             (cx + w * 0.52, feet_y - h * 0.06), (cx + w * 0.44, feet_y),
             (cx - w * 0.44, feet_y), (cx - w * 0.52, feet_y - h * 0.06)]
    grad = vgrad((88, 58, 160), (28, 16, 52)).crop((0, 0, int(w * 1.1), int(h)))
    mask = Image.new("L", (int(w * 1.1), int(h)), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - (cx - w * 0.55), y - (feet_y - h)) for x, y in cloak], fill=255)
    base.paste(grad, (int(cx - w * 0.55), int(feet_y - h)), mask)
    # hood
    hood = [(cx - head_r * 1.25, head_cy + head_r * 0.9),
            (cx - head_r * 1.05, head_cy - head_r * 1.15),
            (cx, head_cy - head_r * 1.45),
            (cx + head_r * 1.05, head_cy - head_r * 1.15),
            (cx + head_r * 1.25, head_cy + head_r * 0.9)]
    d.polygon(hood, fill=(52, 32, 96))
    d.line(hood + [hood[0]], fill=COPPER, width=max(4, int(h * 0.008)))
    # face void + star eyes
    d.ellipse([cx - head_r * 0.72, head_cy - head_r * 0.75,
               cx + head_r * 0.72, head_cy + head_r * 0.75], fill=NIGHT)
    for ex in (-head_r * 0.30, head_r * 0.30):
        exx = cx + ex
        ey = head_cy - head_r * 0.05
        s = head_r * 0.20
        d.polygon([(exx, ey - s), (exx + s * 0.25, ey - s * 0.25), (exx + s, ey),
                   (exx + s * 0.25, ey + s * 0.25), (exx, ey + s),
                   (exx - s * 0.25, ey + s * 0.25), (exx - s, ey),
                   (exx - s * 0.25, ey - s * 0.25)], fill=GOLD)
    # copper trim along cloak edges + belt + pendant
    d.line([cloak[0], cloak[5]], fill=COPPER, width=max(3, int(h * 0.007)))
    d.line([cloak[1], cloak[2]], fill=COPPER, width=max(3, int(h * 0.007)))
    belt_y = feet_y - h * 0.34
    d.line([(cx - w * 0.36, belt_y), (cx + w * 0.36, belt_y)],
           fill=COPPER, width=max(3, int(h * 0.008)))
    pcx, pcy, pr = cx, feet_y - h * 0.62, h * 0.045
    d.ellipse([pcx - pr, pcy - pr, pcx + pr, pcy + pr],
              outline=GOLD, width=max(2, int(h * 0.005)))
    d.polygon([(pcx, pcy - pr * 0.6), (pcx + pr * 0.55, pcy + pr * 0.45),
               (pcx - pr * 0.55, pcy + pr * 0.45)], outline=GOLD)
    # cyan rim light on the cloak's left edge, gold rim on the right,
    # and two fold lines so the cloak reads as cloth, not a flat slab
    d.line([cloak[0], cloak[5]], fill=CYAN, width=max(2, int(h * 0.004)))
    d.line([cloak[1], cloak[2]], fill=GOLD, width=max(2, int(h * 0.003)))
    fold_y0 = feet_y - h * 0.80
    d.line([(cx - w * 0.16, fold_y0), (cx - w * 0.22, feet_y - h * 0.04)],
           fill=(40, 24, 78), width=max(3, int(h * 0.006)))
    d.line([(cx + w * 0.16, fold_y0), (cx + w * 0.22, feet_y - h * 0.04)],
           fill=(110, 78, 190), width=max(2, int(h * 0.004)))
    # staff: copper rod + crescent moon + glowing orb
    if staff:
        sx = cx + w * 0.62
        top_y = feet_y - h * 1.06
        d.line([(sx, feet_y), (sx, top_y)], fill=COPPER,
               width=max(4, int(h * 0.008)))
        glow_disc(base, sx, top_y - h * 0.03, int(46 * glow_orb) + 18,
                  GOLD, blur=26, alpha=int(190 * glow_orb))
        # crescent moon: gold disc with a small night-coloured bite
        # taken out of its right edge (a big bite reads as a black
        # dot at still size, so most of the disc stays gold)
        d.ellipse([sx - 26, top_y - 62, sx + 26, top_y - 10], fill=GOLD)
        d.ellipse([sx + 14, top_y - 56, sx + 30, top_y - 16], fill=NIGHT)
    return base


# ---------------------------------------------------------------- shots
def label(base, text):
    draw_tracked(base, W // 2, H - 150, text, font(True, 44), CREAM,
                 tracking=10, glow=(0, 0, 0))


def shot1():
    img = vgrad((24, 10, 58), (96, 24, 96))
    img = nebula(img, [(0.78, 0.16, 0.55, (150, 60, 140)),
                       (0.15, 0.30, 0.45, (40, 110, 160)),
                       (0.45, 0.08, 0.35, (200, 90, 120))])
    img = stars(img, 320)
    planet(img, 830, 350, 185, (255, 190, 220), (150, 60, 150),
           (255, 170, 210))
    img = grid_floor(img, 1330, MAGENTA)
    img = ground_hills(img, 1560, (16, 8, 38))
    draw_vela(img, 480, 1640, 950, glow_orb=1.0)
    sparkle_mote(img, 640, 480, 18)
    draw_tracked(img, W // 2, 140, "ASTRAL AGE", font(True, 108), CREAM,
                 tracking=16, glow=(255, 93, 162))
    draw_tracked(img, W // 2, 290, "ONE MINUTE OF STAR MAGIC",
                 font(True, 40), GOLD, tracking=6)
    return vignette(img)


def shot2():
    img = vgrad((12, 26, 66), (40, 90, 110))
    img = nebula(img, [(0.2, 0.2, 0.5, (30, 120, 130)),
                       (0.85, 0.35, 0.4, (120, 60, 150))])
    img = stars(img, 300)
    # chrome pyramid + floating shards
    poly_chrome(img, [(540, 420), (300, 1180), (780, 1180)])
    d = ImageDraw.Draw(img)
    d.line([(540, 420), (540, 1180)], fill=WHITE, width=4)
    d.line([(420, 800), (660, 800)], fill=WHITE, width=3)
    d.line([(480, 990), (600, 990)], fill=WHITE, width=3)
    for (sx, sy, s) in [(220, 620, 46), (880, 540, 38), (830, 900, 30), (180, 980, 26)]:
        poly_chrome(img, [(sx, sy - s), (sx + s, sy), (sx, sy + s), (sx - s, sy)])
    img = ground_hills(img, 1420, (12, 20, 40))
    draw_vela(img, 470, 1560, 400, glow_orb=0.9)
    sparkle_mote(img, 620, 1080, 15)
    label(img, "THE CHROME PYRAMID")
    return vignette(img)


def shot3():
    img = vgrad((20, 12, 60), (90, 50, 110))
    img = nebula(img, [(0.8, 0.15, 0.5, (140, 70, 150)),
                       (0.1, 0.55, 0.45, (60, 90, 160))])
    img = stars(img, 320)
    # constellation
    d = ImageDraw.Draw(img)
    pts = [(180, 300), (330, 210), (520, 260), (700, 170), (880, 260)]
    d.line(pts, fill=CYAN, width=3)
    for (x, y) in pts:
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=CREAM)
    # golden stairs ascending to the bright star
    glow_disc(img, 830, 330, 150, GOLD, blur=60, alpha=180)
    sparkle_mote(img, 830, 330, 42, GOLD)
    for k in range(9):
        t = k / 8
        x0 = 150 + t * 620
        y0 = 1560 - t * 1080
        wdt = 300 - t * 120
        d.rectangle([x0 - wdt / 2, y0, x0 + wdt / 2, y0 + 26], fill=GOLD)
        d.rectangle([x0 - wdt / 2, y0, x0 + wdt / 2, y0 + 8],
                    fill=(255, 240, 200))
    draw_vela(img, 460, 1050, 430, glow_orb=1.0)
    sparkle_mote(img, 560, 980, 14)
    label(img, "THE STAIRS OF LIGHT")
    return vignette(img)


def shot4():
    img = vgrad((10, 30, 54), (30, 90, 90))
    img = nebula(img, [(0.25, 0.25, 0.5, (30, 130, 120)),
                       (0.8, 0.5, 0.45, (140, 60, 150))])
    img = stars(img, 300)
    # crystal wood: tall faceted crystals framing the traveller
    crystals = [(90, 1500, 150, 950, TEAL), (210, 1560, 120, 760, CYAN),
                (330, 1600, 90, 560, MAGENTA), (760, 1580, 130, 880, MAGENTA),
                (890, 1520, 150, 1020, TEAL), (990, 1600, 95, 620, CYAN)]
    for (x, base_y, wd, ht, col) in crystals:
        glow_disc(img, x, base_y - ht, 90, col, blur=30, alpha=110)
        poly_chrome(img, [(x, base_y - ht), (x - wd / 2, base_y),
                          (x + wd / 2, base_y)])
        d = ImageDraw.Draw(img)
        d.line([(x, base_y - ht), (x, base_y)], fill=WHITE, width=3)
    img = ground_hills(img, 1620, (10, 22, 34))
    draw_vela(img, 540, 1680, 560, glow_orb=1.0)
    for (mx, my) in [(380, 900), (700, 760), (620, 1150), (430, 1250)]:
        sparkle_mote(img, mx, my, 12, CYAN if (mx + my) % 2 else GOLD)
    label(img, "THE CRYSTAL WOOD")
    return vignette(img)


def shot5():
    img = vgrad((40, 12, 70), (110, 30, 100))
    img = nebula(img, [(0.5, 0.3, 0.55, (170, 60, 140)),
                       (0.15, 0.6, 0.4, (60, 80, 150))])
    img = stars(img, 300)
    sigil(img, 540, 700, 470, GOLD, MAGENTA)
    # faint light rays from the sigil, blended softly so they never
    # overpower the rings (the first render's solid bars hid the sigil)
    def _rays(d):
        for k in range(12):
            a = math.pi * 2 * k / 12
            x1 = 540 + math.cos(a) * 900
            y1 = 700 + math.sin(a) * 900
            d.line([(540, 700), (x1, y1)], fill=GOLD, width=10)
    soft_layer(img, _rays, GOLD, alpha=42, blur=4)
    img = ground_hills(img, 1560, (18, 8, 40))
    draw_vela(img, 540, 1700, 520, glow_orb=1.3)
    sparkle_mote(img, 880, 420, 16)
    label(img, "THE SIGIL GATE")
    return vignette(img)


def shot6():
    img = vgrad((10, 16, 60), (50, 30, 110))
    img = nebula(img, [(0.2, 0.3, 0.55, (50, 110, 170)),
                       (0.8, 0.2, 0.45, (160, 70, 150)),
                       (0.5, 0.7, 0.4, (90, 60, 150))])
    img = stars(img, 340)
    # sky jellies: giant glowing jellyfish of the nebula
    for (jx, jy, jr, col) in [(300, 620, 190, CYAN), (780, 420, 150, PINK),
                              (830, 1250, 180, GOLD)]:
        glow_disc(img, jx, jy, int(jr * 1.3), col, blur=55, alpha=130)

        def _dome(d, jx=jx, jy=jy, jr=jr, col=col):
            d.ellipse([jx - jr, jy - jr * 0.8, jx + jr, jy + jr * 0.8], fill=col)
        soft_layer(img, _dome, col, alpha=70, blur=2)
        d = ImageDraw.Draw(img)
        d.arc([jx - jr, jy - jr * 0.8, jx + jr, jy + jr * 0.8],
              180, 360, fill=WHITE, width=5)
        for k in range(-3, 4):
            tx = jx + k * jr * 0.22
            pts = [(tx, jy + jr * 0.55)]
            for s in range(1, 5):
                pts.append((tx + math.sin(s * 1.3 + k) * 22, jy + jr * 0.55 + s * 62))
            d.line(pts, fill=col, width=5)
    draw_vela(img, 540, 1500, 520, glow_orb=1.1)
    sparkle_mote(img, 400, 780, 15)
    sparkle_mote(img, 700, 1300, 13, CYAN)
    label(img, "THE SKY JELLIES")
    return vignette(img)


def shot7():
    img = vgrad((30, 14, 66), (190, 70, 100))
    img = nebula(img, [(0.7, 0.2, 0.5, (200, 90, 120)),
                       (0.2, 0.4, 0.45, (80, 60, 150))])
    img = stars(img, 300)
    # two moons
    glow_disc(img, 300, 380, 130, CREAM, blur=40, alpha=150)
    d = ImageDraw.Draw(img)
    d.ellipse([200, 280, 400, 480], fill=(255, 244, 214))
    d.ellipse([250, 320, 295, 365], fill=(230, 210, 180))
    d.ellipse([305, 385, 335, 415], fill=(230, 210, 180))
    glow_disc(img, 830, 300, 70, CYAN, blur=30, alpha=130)
    d.ellipse([780, 250, 880, 350], fill=(120, 220, 240))
    # chrome spires
    for k in range(9):
        x = 60 + k * 112
        ht = 420 + ((k * 137) % 380)
        top = 1330 - ht
        poly_chrome(img, [(x, top), (x + 44, top - 60), (x + 88, top),
                          (x + 88, 1330), (x, 1330)])
        for wy in range(top + 90, 1300, 64):
            d.rectangle([x + 14, wy, x + 30, wy + 22], fill=GOLD)
            d.rectangle([x + 58, wy, x + 74, wy + 22], fill=GOLD)
    img = grid_floor(img, 1330, CYAN)
    img = ground_hills(img, 1700, (20, 10, 44))
    draw_vela(img, 740, 1540, 560, glow_orb=1.0)
    sparkle_mote(img, 660, 900, 14)
    label(img, "CITY OF TWO MOONS")
    return vignette(img)


def shot8():
    img = vgrad((24, 10, 58), (110, 30, 96))
    img = nebula(img, [(0.2, 0.2, 0.55, (150, 60, 140)),
                       (0.8, 0.35, 0.45, (40, 110, 160))])
    img = stars(img, 320)
    planet(img, 240, 380, 150, (255, 190, 220), (150, 60, 150),
           (255, 170, 210))
    sigil(img, 850, 450, 190, CYAN, MAGENTA)
    img = ground_hills(img, 1620, (16, 8, 38))
    draw_vela(img, 540, 1700, 1250, glow_orb=1.5)
    sparkle_mote(img, 700, 560, 18)
    sparkle_mote(img, 380, 700, 14, CYAN)
    draw_tracked(img, W // 2, 130, "THE STAR REMEMBERS",
                 font(True, 54), CREAM, tracking=7, glow=(255, 93, 162))
    draw_tracked(img, W // 2, H - 150, "TO BE CONTINUED",
                 font(True, 44), GOLD, tracking=12)
    return vignette(img)


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]


# ---------------------------------------------------------------- audio
# Original synth-pad soundtrack: one dreamy chord per shot, detuned pad
# voices, sparse pentatonic sparkle plucks and a soft wind bed.
CHORDS = [
    [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
    [87.31, 110.00, 130.81, 164.81],           # Fmaj7
    [130.81, 164.81, 196.00, 246.94],          # Cmaj7
    [98.00, 123.47, 146.83, 164.81],           # G6
    [82.41, 98.00, 123.47, 146.83, 185.00],    # Em9
    [73.42, 87.31, 110.00, 130.81, 164.81],    # Dm9
    [116.54, 146.83, 174.61, 220.00],          # Bbmaj7
    [110.00, 130.81, 164.81, 196.00, 246.94],  # Am9, home again
]
PENTA = [440.00, 523.25, 587.33, 659.25, 783.99, 880.00]


def synth_pad(path):
    n = int(DURATION * SR)
    t = np.arange(n, dtype=np.float64) / SR
    mix = np.zeros(n, dtype=np.float64)
    seg = DURATION / NSHOTS
    for ci, chord in enumerate(CHORDS):
        start = ci * seg
        end = min((ci + 1) * seg + FADE, DURATION)
        i0, i1 = int(start * SR), int(end * SR)
        tt = t[i0:i1] - start
        env = np.minimum(1.0, tt / 2.0) * np.minimum(1.0, (end - start - tt) / 2.0)
        env = np.clip(env, 0, 1) ** 1.5
        for f in chord:
            for det in (0.9988, 1.0012):
                mix[i0:i1] += 0.055 * np.sin(2 * np.pi * f * det * tt) * env
                mix[i0:i1] += 0.02 * np.sin(2 * np.pi * f * det * 2 * tt) * env
    # sparkle plucks: deterministic pentatonic pattern, one per ~1.7 s
    for k in range(int(DURATION / 1.7)):
        f = PENTA[(k * 5 + 2) % len(PENTA)] * (1 if k % 7 else 2)
        start = 0.9 + k * 1.7
        i0 = int(start * SR)
        ln = int(1.4 * SR)
        i1 = min(n, i0 + ln)
        tt = np.arange(i1 - i0, dtype=np.float64) / SR
        decay = np.exp(-tt * 3.2)
        mix[i0:i1] += 0.05 * np.sin(2 * np.pi * f * tt) * decay
        mix[i0:i1] += 0.02 * np.sin(2 * np.pi * f * 2 * tt) * decay
    # wind bed: lowpassed noise, very quiet
    noise = np_rng.standard_normal(n)
    kernel = np.ones(2048) / 2048
    wind = np.convolve(noise, kernel, mode="same")
    wind = wind / (np.max(np.abs(wind)) + 1e-9) * 0.035
    wind *= np.minimum(1.0, t / 3.0) * np.minimum(1.0, (DURATION - t) / 3.0)
    mix += wind
    # master fade + normalise
    mix *= np.minimum(1.0, t / 1.0) * np.minimum(1.0, (DURATION - t) / 2.0)
    peak = np.max(np.abs(mix)) or 1.0
    mix = (mix / peak * 0.82)
    stereo = np.stack([mix, mix * 0.995], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return path


# ---------------------------------------------------------------- build
def run(cmd, **kw):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_mp4 = os.path.join(here, "video.mp4")
    out_sheet = os.path.join(here, "keyframes.jpg")
    tmp = tempfile.mkdtemp(prefix="astral-build-")
    keep_tmp = os.environ.get("ASTRAL_KEEP_TMP") == "1"
    try:
        print(f"rendering {NSHOTS} shots at {W}x{H} (seed {SEED}) ...")
        shot_files = []
        for i, fn in enumerate(SHOTS):
            img = fn()
            assert img.size == (W, H), img.size
            p = os.path.join(tmp, f"shot-{i}.png")
            img.save(p)
            shot_files.append(p)
            print(f"  shot {i + 1}/8 ok")
        audio = synth_pad(os.path.join(tmp, "pad.wav"))
        print("audio ok:", audio)

        # per-shot slow-zoom clips (upscale first: keeps zoompan smooth)
        seg_files = []
        for i, p in enumerate(shot_files):
            seg = os.path.join(tmp, f"seg-{i}.mp4")
            run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", p,
                 "-vf", f"scale={W * 2}:{H * 2},zoompan=z='min(1+0.06*on/179,1.06)':"
                        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=180:s={W}x{H}:fps={FPS}",
                 "-t", str(SHOT), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-r", str(FPS), seg])
            seg_files.append(seg)
        # crossfade chain: offsets 6.7, 13.4, 20.1, 26.8, 33.5, 40.2, 46.9
        inputs = []
        for s in seg_files:
            inputs += ["-i", s]
        fc = []
        prev = "0:v"
        for k in range(1, NSHOTS):
            out_label = f"x{k}"
            offset = round(6.7 + (k - 1) * 6.7, 2)
            fc.append(f"[{prev}][{k}:v]xfade=transition=fade:duration={FADE}"
                      f":offset={offset}[{out_label}]")
            prev = out_label
        fc.append(f"[{prev}]format=yuv420p[v]")
        run(["ffmpeg", "-v", "error", "-y"] + inputs +
            ["-i", audio, "-filter_complex", ";".join(fc),
             "-map", "[v]", "-map", f"{NSHOTS}:a",
             "-c:v", "libx264", "-crf", "18", "-preset", "medium",
             "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
             "-t", str(DURATION), out_mp4])
        print("video ok:", out_mp4)

        # verify the video: vertical, H.264 + AAC, 30-90 s, < 100 MiB
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height",
             "-show_entries", "format=duration,size",
             "-of", "json", out_mp4],
            check=True, capture_output=True, text=True).stdout
        print(probe)
        import json
        info = json.loads(probe)
        dur = float(info["format"]["duration"])
        size = int(info["format"]["size"])
        assert 30 <= dur <= 90, f"duration {dur} outside 30-90 s"
        assert size < 100 * 1024 * 1024, f"video {size} over 100 MiB"
        vstream = [s for s in info["streams"] if s["codec_type"] == "video"][0]
        astream = [s for s in info["streams"] if s["codec_type"] == "audio"][0]
        assert vstream["codec_name"] == "h264", vstream
        assert vstream["width"] == W and vstream["height"] == H, vstream
        assert astream["codec_name"] == "aac", astream

        # keyframes sheet with the EXACT commands from the bounty rules
        work = os.path.join(tmp, "sheet")
        os.makedirs(work)
        subprocess.run(["cp", out_mp4, os.path.join(work, "video.mp4")], check=True)
        sheet_cmds = r"""
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)
for i in 0 1 2 3 4 5 6 7; do
  T=$(awk -v i=$i -v d="$D" 'BEGIN { printf "%.3f", (i + 0.5) * d / 8 }')
  ffmpeg -v error -y -ss "$T" -i video.mp4 -frames:v 1 \
    -vf "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black" still-$i.png
done
ffmpeg -v error -y -i still-%d.png -vf "tile=4x2:padding=4:color=black" -frames:v 1 -q:v 3 keyframes.jpg
"""
        run(["bash", "-c", sheet_cmds], cwd=work)
        sheet = Image.open(os.path.join(work, "keyframes.jpg"))
        assert sheet.size == (1004, 886), sheet.size
        if os.path.getsize(os.path.join(work, "keyframes.jpg")) > 1048576:
            run(["ffmpeg", "-v", "error", "-y", "-i", "still-%d.png",
                 "-vf", "tile=4x2:padding=4:color=black", "-frames:v", "1",
                 "-q:v", "8", "keyframes.jpg"], cwd=work)
        subprocess.run(["cp", os.path.join(work, "keyframes.jpg"), out_sheet],
                       check=True)
        print(f"sheet ok: {out_sheet} "
              f"({os.path.getsize(out_sheet)} bytes, {sheet.size})")
        print(f"wrote {out_mp4}")
        print(f"wrote {out_sheet}")
    finally:
        if not keep_tmp:
            subprocess.run(["rm", "-rf", tmp], check=False)
        else:
            print("kept tmp:", tmp)


if __name__ == "__main__":
    main()
