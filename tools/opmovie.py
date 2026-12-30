"""The opening movie (08.DAT) in English: voice credits, song credits and the title logo. Needs ffmpeg and opencv-python.

    python -X utf8 tools/opmovie.py          work/gfx/opening-<hash>.dat, made once per change of the sources
    python -X utf8 tools/opmovie.py sheet    also work/gfx/opening.png: before and after for one frame of each credit

Every frame is 480x272. The credits never move on screen. Only the keyframe groups that hold a changed frame are encoded
again (tools/pmf.py); sound, timing and all other pictures keep their bytes.
"""
import hashlib
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import gfx
import pmf

MOVIE = "08.DAT"
W, H = 480, 272
PURPLE, GREEN = (122, 20, 190), (20, 92, 82)
FONT = gfx.ROOT / "fonts/LiberationSans-Bold.ttf"
# name, frames it can show in, a frame at full strength, left end and middle of the Japanese name, degrees, its length
CAST = [("Junichi Yanagita", 408, 466, 450, (91, 240), 0, 77, PURPLE), ("Suzuko Mimori", 526, 573, 560, (90, 214), 20, 106, PURPLE),
        ("Manami Numakura", 616, 663, 655, (236, 236), -20, 88, PURPLE), ("Harumi Sakurai", 726, 770, 755, (341, 217), -20, 84, PURPLE),
        ("Ryota Asari", 854, 902, 890, (99, 233), 0, 88, GREEN), ("Eriko Nakamura", 970, 1012, 1006, (323, 233), 0, 104, GREEN),
        ("Ai Shimizu", 1080, 1110, 1102, (132, 210), 20, 62, GREEN), ("Yu Asakawa", 1155, 1201, 1191, (286, 232), -20, 64, GREEN),
        ("Mayumi Yoshida", 1258, 1300, 1290, (286, 232), -20, 86, GREEN)]
SONG = (1634, 1814, 1700)
SONG_LINES = {70: "Opening Theme", 106: "“Connecting Feelings”", 124: "Vocals: mao", 142: "Lyrics: mao",
              160: "Music, Arrangement: Takago Azuma", 197: "Production: TEAM Entertainment"}
SONG_BOX = 120, 58, 362, 210
# the last frame before the logo's letters, ours fades in, the letters no longer fly all over the picture, the logo is gone
PLATE, LOGO_IN, LETTERS, LOGO_END = 2443, 2466, 2488, 2745
LOGO_BOX = 40, 64, 440, 204


def decode(movie):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "h264", "-i", "-", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         input=pmf.es(movie), stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).copy()


def detail(frame):
    grey = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY).astype(np.float32)
    return grey - cv2.GaussianBlur(grey, (0, 0), 4)


def strength(frame, ref, where):
    """How far the credit has faded in, 0..1, from the lettering of ref inside the mask where."""
    a, b = detail(frame)[where], detail(ref)[where]
    share = float((a * b).sum() / (b * b).sum())
    return 0 if share < .08 else min(1, share / .8)


def band(at, degrees, start, end, half):
    """Mask of a strip along a slanted line of text."""
    along = np.array([np.cos(np.radians(degrees)), np.sin(np.radians(degrees))])
    up = np.array([along[1], -along[0]]) * half
    ends = np.array(at) + along * start, np.array(at) + along * end
    mask = np.zeros((H, W), np.uint8)
    cv2.fillPoly(mask, [np.array([ends[0] + up, ends[1] + up, ends[1] - up, ends[0] - up]).round().astype(np.int32)], 255)
    return mask


def lettering(text, at, size, degrees, anchor, edge, stroke=2, zoom=4):
    """RGBA layer: white letters on a coloured edge and glow, turned about at."""
    layer = Image.new("L", (W * zoom, H * zoom))
    heavy = layer.copy()
    font = ImageFont.truetype(str(FONT), size * zoom)
    place = at[0] * zoom, at[1] * zoom
    ImageDraw.Draw(layer).text(place, text, 255, font, anchor)
    ImageDraw.Draw(heavy).text(place, text, 255, font, anchor, stroke_width=stroke * zoom)
    fill, rim = (np.asarray(i.rotate(-degrees, Image.BICUBIC, center=place).resize((W, H), Image.LANCZOS), np.float32) / 255
                 for i in (layer, heavy))
    rim = np.maximum(rim, np.minimum(1, cv2.GaussianBlur(rim, (0, 0), 2.5) * .9))
    out = np.zeros((H, W, 4), np.float32)
    out[..., 3] = np.maximum(fill, rim)
    out[..., :3] = np.array(edge) * (1 - fill[..., None]) + 255 * fill[..., None]
    return out


def over(frame, layer, share=1):
    a = layer[..., 3:] * share
    return (frame * (1 - a) + layer[..., :3] * a).round().clip(0, 255).astype(np.uint8)


def wiped(frame, mask):
    """The strip painted over from its surroundings."""
    soft = cv2.GaussianBlur(cv2.dilate(mask, np.ones((3, 3), np.uint8)), (0, 0), 1)[..., None] / 255
    return (frame * (1 - soft) + cv2.inpaint(frame, mask, 4, cv2.INPAINT_TELEA) * soft).round().astype(np.uint8)


def cast(frames, out):
    for name, first, last, ref, at, degrees, length, edge in CAST:
        mask, label = band(at, degrees, -3, length, 11), band(at, degrees, -50, -5, 11) > 0
        layer = lettering(name, at, 14, degrees, "lm", edge)
        for n in range(first, last):
            if share := strength(frames[n], frames[ref], label):
                out[n] = over(wiped(frames[n], mask), layer, share)


def song(frames, out):
    first, last, ref = SONG
    a, b, c, d = SONG_BOX
    steady = frames[1660:1800:7, b:d, a:c].min(3).min(0)  # white in every picture: the letters
    mask = np.zeros((H, W), np.uint8)
    mask[b:d, a:c] = cv2.dilate((steady > 110).astype(np.uint8) * 255, np.ones((9, 9), np.uint8))
    layer = np.zeros((H, W, 4), np.float32)
    for y, text in SONG_LINES.items():
        line = lettering(text, (240, y), 14, 0, "mm", (0, 0, 0))
        layer = np.where(line[..., 3:] > layer[..., 3:], line, layer)
    for n in range(first, last):
        if share := strength(frames[n], frames[ref], mask > 0):
            out[n] = over(wiped(frames[n], mask), layer, share)


def camera(n):
    """Frame n -> the picture as it stands at frame 2592: a steady zoom out, measured with SIFT matches from 2430 to 2680."""
    back = 2592 - n
    return np.array([[1 + .000945 * back, 0, -.205 * back], [0, 1 + .000945 * back, -.09 * back], [0, 0, 1]])


def logo(frames, out):
    """Our logo over a clean plate: the picture just before the Japanese letters fly in, moved along with the camera."""
    a, b, c, d = LOGO_BOX
    ring = np.full((H, W), 255, np.uint8)
    ring[b:d, a:c] = 0
    ring[230:] = 0
    soft = np.zeros((H, W), np.float32)
    soft[b + 8:d - 8, a + 8:c - 8] = 1
    soft = cv2.GaussianBlur(soft, (0, 0), 5)[..., None]
    art = Image.open(gfx.OUT / "logo/e0226.png").convert("RGBA")
    art = art.crop(art.getbbox())
    art = art.resize((356, 108), Image.LANCZOS, box=(0, 0, 455, 138))
    still = np.zeros((H, W, 4), np.float32)
    still[80:80 + art.height, 62:62 + art.width] = np.asarray(art, np.float32) / (1, 1, 1, 255)
    halo = cv2.GaussianBlur(still[..., 3], (0, 0), 7)[..., None]
    plate = frames[PLATE].astype(np.float32)
    inside = np.s_[b + 20:d - 20, a + 30:c - 30]
    full = frames[2700][inside].mean()
    for n in range(PLATE + 1, LOGO_END):
        way = (np.linalg.inv(camera(PLATE)) @ camera(n))[:2]
        clean = cv2.warpAffine(plate, way, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        here, there = frames[n][ring > 0].astype(np.float32), clean[ring > 0]
        clean = ((clean - there.mean(0)) * (here.std(0) / there.std(0)).clip(0, 1.5) + here.mean(0)).clip(0, 255)
        clean *= 1 - np.clip((n - 2660) / 40, 0, 1)  # the scene sinks into the dark behind the logo
        area = np.maximum(soft, np.clip((LETTERS - n) / 8, 0, 1))
        frame = frames[n] * (1 - area) + clean * area
        glow = halo * np.clip((n - 2645) / 40, 0, 1) * .8
        frame = frame * (1 - glow) + np.array((105, 14, 50)) * glow
        layer = still.copy()
        flash = np.clip((2520 - n) / 40, 0, 1)
        layer[..., :3] += (np.array((250, 235, 255)) - layer[..., :3]) * flash * .8
        fade = min(1, frames[n][inside].mean() / full) if n > 2700 else 1
        out[n] = (over(frame, layer, np.clip((n - LOGO_IN) / 16, 0, 1)) * fade).astype(np.uint8)


def redrawn(frames):
    out = frames.copy()
    cast(frames, out)
    song(frames, out)
    logo(frames, out)
    return out


def whole_groups(movie, changed):
    """changed, plus the frames up to the next group that brings its own parameter sets: ours must not reach the rest."""
    units = pmf.access_units(pmf.es(movie))
    kinds = [{t for _, t in pmf.nals(u)} for u in units]
    out, ours = set(changed), False
    for n, kind in enumerate(kinds):
        if 5 in kind and {7, 8} <= kind:
            ours = False
        ours |= n in changed
        if ours:
            out.add(n)
    return out


def target(movie):
    """The finished film's file, named after everything it is made from."""
    key = hashlib.sha256(movie)
    for path in (__file__, pmf.__file__, FONT, gfx.OUT / "logo/e0226.png"):
        key.update(open(path, "rb").read())
    return gfx.ROOT / f"work/gfx/opening-{key.hexdigest()[:16]}.dat"


def build(movie):
    made = target(movie)
    if not made.exists():
        frames = decode(movie)
        new = redrawn(frames)
        changed = {n for n in range(len(frames)) if (new[n] != frames[n]).any()}
        data = pmf.replace(movie, new, whole_groups(movie, changed))
        for old in made.parent.glob("opening-*.dat"):
            old.unlink()
        made.write_bytes(data)
    return made.read_bytes()


def sheet(movie):
    before, after = decode(movie), decode(build(movie))
    shown = [c[3] for c in CAST] + [1660, 1780, 2480, 2500, 2560, 2680]
    picture = np.vstack([np.hstack([before[n], after[n]]) for n in shown])
    Image.fromarray(picture).save(gfx.ROOT / "work/gfx/opening.png")


if __name__ == "__main__":
    import extract
    source = extract.read_disc()[MOVIE]
    sheet(source) if sys.argv[1:] == ["sheet"] else build(source)
