"""Redraw the graphics text of gfx/text.tsv in English: gfx/out/<class>/<id>.png, from the originals (tools/gfx.py export).

    python -X utf8 tools/gen_gfx.py [CLASS ..]   default: every class
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import gfx
from skill import SCRIPTS

sys.path.append(SCRIPTS)
import typeset

typeset.FONT_DIR = str(gfx.ROOT / "fonts")
SERIF, ITALIC, NARROW, SANS = "serif-b", "LiberationSerif-BoldItalic.ttf", "sans-cond-b", "sans-b"
CLEAR = (0, 0, 0, 0)


def rows():
    for line in (gfx.ROOT / "gfx/text.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        key, kind, _, en = line.split("\t")
        kind, _, arg = kind.partition(":")
        yield key, kind, arg, en.split("|")


def mask(size, text, box, font, size_px=None, **style):
    """Coverage of the lettering as an L image, in a smaller size where size_px is too wide for the box."""
    while size_px and size_px > 8 and typeset.font(font, size_px).getlength(text) > box[2] - 2 - 2 * style.get("pad", 0):
        size_px -= 1
    image = typeset.text_image(*size, text, font, size_px, box=box, canvas=Image.new("RGBA", size, (255, 255, 255, 0)), **style)
    return image.getchannel("A")


def paint(image, cover, colour):
    """Colour: one RGB, or a list of RGB per row."""
    if isinstance(colour, list):
        fill = Image.fromarray(np.repeat(np.array(colour, np.uint8)[:, None, :3], image.width, 1)).convert("RGBA")
    else:
        fill = Image.new("RGBA", image.size, (*colour, 255))
    fill.putalpha(cover)
    image.alpha_composite(fill)


def grown(cover, times=1):
    for _ in range(times):
        cover = cover.filter(ImageFilter.MaxFilter(3))
    return cover


def glow(cover, radius, gain):
    return cover.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * gain)))


def gradient(stops, top, bottom, height):
    """An RGB per image row: stops spread from top to bottom."""
    at = np.linspace(top, bottom, len(stops))
    return [tuple(int(np.interp(y, at, [s[c] for s in stops])) for c in range(3)) for y in range(height)]


def header(image, arg, en):
    """The game's own English stays; the Japanese to its right goes, from the emptiest column near arg."""
    data = np.array(image)
    ink = data[..., 3].astype(int).sum(0)
    near = range(int(arg) - 4, int(arg) + 5)
    data[:, min(near, key=lambda x: (ink[x], abs(x - int(arg)))):] = 0
    return Image.fromarray(data)


def gold(image, arg, en):
    """A header whose English is ours, in the style of the game's own."""
    out = Image.new("RGBA", image.size, CLEAR)
    cover = mask(image.size, en[0], (3, 2, image.width - 4, 29), ITALIC, 25, align="l")
    paint(out, glow(grown(cover), 0.8, 1.2), (92, 46, 18))
    paint(out, cover, gradient([(255, 252, 238), (255, 242, 200), (252, 196, 100), (236, 146, 44)], 7, 24, image.height))
    return out


def button(image, arg, en):
    out = Image.new("RGBA", image.size, CLEAR)
    cover = mask(image.size, en[0], (3, 0, 114, 24), ITALIC, 17, align="l", valign="m")
    paint(out, glow(grown(cover), 1.2, 1.6), (78, 64, 160))
    paint(out, cover, (255, 255, 255))
    return out


def smooth_fill(image, bad):
    """Fill the masked pixels from their neighbours."""
    data, known = np.array(image).astype(float), ~bad
    data[bad] = 0
    while not known.all():
        total, weight = np.zeros(data.shape), np.zeros(known.shape)
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near = np.roll(known, step, axis)
            total += np.roll(data, step, axis) * near[..., None]
            weight += near
        fill = ~known & (weight > 0)
        data[fill] = total[fill] / weight[fill][:, None]
        known |= fill
    return Image.fromarray(data.round().astype(np.uint8))


def role(image, arg, en):
    x, y, w, h = (22, 4, 61, 12) if image.height == 32 else (19, 8, 59, 11)
    data = np.array(image)
    for line in data[y:y + h, x:x + w]:  # each row of the plate in one shade, without lettering and its shadow
        plain = line[line[:, :3].min(1) < 170]
        line[:] = plain[plain[:, :3].sum(1).argsort()[len(plain) * 6 // 10]]
    out = Image.fromarray(data)
    cover = mask(image.size, en[0], (x, y - 1, w, h + 2), SANS, 12)
    dark = tuple(int(c * 0.35) for c in np.median(data[y:y + h, x:x + w, :3], (0, 1)))
    paint(out, grown(cover), dark)
    paint(out, cover, (255, 255, 255))
    result = np.array(out)
    result[data[..., 3] == 0] = 0
    return Image.fromarray(result)


def purple(image, arg, en):
    data = np.array(image)
    line = [y for y in range(10, 16) if (data[y, 4:-4, 3] == 255).all() and data[y, 4:-4, 2].min() > 150]
    out = Image.new("RGBA", image.size, CLEAR)
    cover = mask(image.size, en[0], (0, 0, image.width, 15), NARROW, 12, align="l", pad=2)
    paint(out, glow(grown(cover), 1.0, 0.45), (149, 123, 181))
    paint(out, cover, (81, 20, 115))
    if line:
        out.paste(image.crop((0, line[0], image.width, line[-1] + 1)), (0, line[0]))
    return out


def green(image, arg, en):
    data = np.array(image)
    left, top, right, bottom = image.getbbox()
    plate = np.zeros_like(data)
    for y in range(top, bottom):
        # the plate without its lettering: the darkest shade of the row's ends
        ends = data[y, [left + 2, right - 3]]
        plate[y, left:right] = ends[ends[:, :3].sum(1).argmin()]
    for x in (left, left + 1, right - 1, right - 2):
        plate[top:bottom, x] = data[top:bottom, x]
    out = Image.fromarray(plate)
    cover = mask(image.size, en[0], (left, top, right - left, bottom - top), NARROW, 12)
    paint(out, cover, (75, 150, 138))
    return out


def banner(image, arg, en):
    out = Image.new("RGBA", image.size, CLEAR)
    cover = mask(image.size, en[0], (1, 1, 110, 21), SANS if len(en[0]) < 15 else NARROW, 14 if len(en[0]) < 19 else 12)
    paint(out, glow(grown(cover), 1.0, 1.7), (36, 31, 128))
    paint(out, cover, gradient([(225, 255, 60), (255, 240, 60), (255, 255, 255), (255, 235, 70), (255, 200, 30)], 5, 18, 24))
    return out


PROMPT = {"t0288": ((41, 88, 12), (126, 150, 12)), "t0555": ((62, 126, 12), (158, 208, 12)), "t0556": ((84, 184, 12),)}


def prompt(key, image, en):
    data = np.array(image)
    for (left, right, _), text in zip(PROMPT[key], en):
        if key == "t0288":
            clean = 124 if text == "View" else 89
            data[7:19, left:right] = data[7:19, clean:clean + 1]
        else:
            data[:, left:right] = 0
    out = Image.fromarray(data)
    for (left, right, _), text in zip(PROMPT[key], en):
        cover = mask(image.size, text, (left, 3, right - left, 18), NARROW, 13, align="l")
        if key == "t0288":
            paint(out, grown(cover), (40, 36, 80))
            paint(out, cover, (255, 255, 255))
        else:
            paint(out, glow(grown(cover), 0.8, 1.7), (36, 31, 100))
            paint(out, cover, gradient([(255, 240, 60), (255, 255, 255), (255, 210, 40)], 6, 18, image.height))
    return out


def area(image, arg, en):
    data = np.array(image)
    data[3:21, 122:158] = data[3:21, 118:119]
    out = Image.fromarray(data)
    cover = mask(image.size, en[0], (122, 3, 36, 18), SANS, 12)
    paint(out, grown(cover), (30, 26, 90))
    paint(out, cover, (255, 255, 255))
    return out


def effect(image, arg, en):
    data = np.array(image)
    data[5:20, 10:62] = data[5:20, 62:63]
    out = Image.fromarray(data)
    cover = mask(image.size, en[0], (8, 5, 56, 15), NARROW, 13)
    paint(out, grown(cover), (20, 24, 60))
    paint(out, cover, (225, 232, 250))
    return out


def box_mask(data, box):
    x, y, w, h = box
    bad = np.zeros(data.shape[:2], bool)
    bad[y:y + h, x:x + w] = True
    return bad


def levelup(image, arg, en):
    out = Image.new("RGBA", image.size, CLEAR)
    cover = mask(image.size, en[0], (0, 0, 104, 30), SERIF, 23, tracking=1)
    paint(out, grown(cover), (92, 42, 10))
    paint(out, cover, gradient([(255, 250, 225), (255, 235, 170), (240, 150, 50)], 8, 23, 32))
    return out


TINY = {"N": "101 111 111 111 101", "u": "000 101 101 101 111", "l": "1 1 1 1 1", "A": "010 101 111 101 101",
        "B": "110 101 110 101 110", "S": "011 100 010 001 110", "O": "111 101 101 101 111", "R": "110 101 110 101 101"}


def resist(image, arg, en):
    data = np.array(image)
    for left, text, colour in ((0, en[0], (235, 235, 245)), (17, en[1], (255, 235, 170))):
        data[106:121, left:left + 14] = 0
        cell = data[106:118, left:left + 13]
        lines = text.split("/")  # a long word is stacked: the game draws 12 x 12 pixels
        for n, line in enumerate(lines):
            top, at = (3 if len(lines) == 1 else 6 * n), 1
            for letter in line:
                rows = TINY[letter].split()
                for y, bits in enumerate(rows):
                    for x, bit in enumerate(bits):
                        if bit == "1":
                            cell[top + y, at + x] = (*colour, 255)
                at += len(rows[0]) + 1
        solid = cell[..., 3] == 255
        ring = np.array(Image.fromarray(solid.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
        cell[ring & ~solid] = (40, 36, 80, 255)
    return Image.fromarray(data)


def card(image, arg, en):
    data = np.array(image)
    # every card has the same frame: Rain's short name leaves its corners clear
    rain = np.array(Image.open(gfx.ORIG / "x0034.png").convert("RGBA"))
    frame = (rain[..., :3].min(2) < 250) & ~box_mask(rain, (22, 14, 42, 17))
    data[box_mask(data, (6, 13, 76, 18)) & ~frame] = (255, 255, 255, 255)
    over = box_mask(data, (6, 13, 76, 18)) & (data[..., :3].max(2) < 205)  # a long name's ends on the frame
    out = smooth_fill(Image.fromarray(data), np.array(grown(Image.fromarray(over.astype(np.uint8) * 255))) > 0)
    cover = mask(image.size, en[0], (4, 12, 80, 18), SANS, 14)
    paint(out, glow(grown(cover), 1.0, 0.5), (190, 185, 215))
    paint(out, cover, (43, 32, 84))
    return out


def chapter(key, image, en):
    out = Image.new("RGBA", image.size, (0, 0, 0, 255))
    cream, rim = (255, 248, 225), (120, 90, 45)
    marks = {"Hero": ((255, 170, 140), (150, 50, 30)), "Maidens": ((255, 160, 235), (150, 30, 110)),
             "Honeymoon": ((255, 225, 90), (150, 90, 10)), "Rainbow": ((215, 255, 120), (80, 130, 30))}
    tops = {2: (122, 158), 3: (118, 156, 184)}[len(en)]
    for n, (line, top) in enumerate(zip(en, tops)):
        size = 26 if n == 0 else 24 if len(en) == 2 or key != "x0192" or n == 1 else 19
        font = typeset.font(SERIF, size)
        total = font.getlength(line)
        x = (480 - total) / 2 + (512 - 480) / 2
        for word in line.split(" "):
            plain = word.strip("~,.")
            fill, edge = ((225, 225, 225), (95, 95, 95)) if n == 0 else marks.get(plain, (cream, rim))
            if plain == "Rainbow" and key != "x0193":
                fill, edge = cream, rim
            cover = mask(image.size, word, (round(x), top, 300, 34), SERIF, size, align="l", valign="m", pad=0)
            paint(out, glow(grown(cover), 1.2, 1.3), edge)
            paint(out, cover, fill)
            x += font.getlength(word + " ")
    return out


def prologue(key, image, en):
    data = np.array(image)
    ink = data[..., 3] > 0
    if key == "e0228":
        ink[:, 470:] = False  # a white block other sprites use
    data[ink] = 0
    out = Image.fromarray(data)
    # the strips the game draws, 304x16 at x 88 (gfx.strips): 24 px apart, a blank line is 8 px
    y = 0
    for line in en:
        if not line:
            y += 8
            continue
        cover = mask(image.size, line, (88, y, 304, 16), SERIF, 14)
        paint(out, cover, (255, 255, 255))
        y += 24
    if y > image.height:
        raise ValueError(f"{key}: {y} rows of text")
    return out


def legal(image, arg, en):
    data = np.array(image)
    x, y, w, h = 70, 55, 345, 165
    dark = data[..., 1].astype(int) < 215
    area = box_mask(data, (x, y, w, h))
    ink = area & (data[..., 1].astype(int) < 150) & (data[..., 0].astype(int) < 170)
    ink = np.array(Image.fromarray(ink.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(7))) > 0
    out = smooth_fill(image, ink & area & (dark | True))
    for n, line in enumerate(en):
        top, size, font = (62, 25, SERIF) if n == 0 else (98 + 19 * n, 15, SANS)
        cover = mask(image.size, line, (40, top, 400, 26 if n == 0 else 19), font, size)
        paint(out, glow(grown(cover, 2), 2.0, 1.3), (255, 255, 255))
        paint(out, cover, (76, 40, 116))
    return out


def capitals(size, text, left, right, baseline, caps):
    """Coverage of Cinzel Black capitals from left to right; the first letter of a word is taller."""
    fonts = [ImageFont.truetype(str(gfx.ROOT / "fonts/Cinzel.ttf"), round(4 * px / 0.7)) for px in caps]
    for font in fonts:
        font.set_variation_by_axes([900])
    parts = [(letter, fonts[bool(i)]) for word in text.split(" ") for i, letter in enumerate(word + " ")]
    wide = round(sum(font.getlength(letter) for letter, font in parts[:-1]))
    line = Image.new("L", (wide, size[1] * 4))
    draw, x = ImageDraw.Draw(line), 0
    for letter, font in parts[:-1]:
        draw.text((x, baseline * 4), letter, 255, font, "ls")
        x += font.getlength(letter)
    out = Image.new("L", size)
    out.paste(line.resize((right - left, size[1]), Image.LANCZOS), (left, 0))
    return out


def logo(image, arg, en):
    """AGAREST WAR in place of the big Japanese title; the plate under it is rebuilt, the English script lettering stays."""
    data = np.array(image)
    art = data[:144].astype(int)
    r, g, b = art[..., 0], art[..., 1], art[..., 2]
    sage = (g > b + 5) & (abs(r - g) < 28) & (g > 105) & (g < 200) & (art[..., 3] == 255)
    plate = art.copy()
    for y in range(58, 106):
        row = art[y, 90:420][sage[y, 90:420]]
        plate[y, 44:434] = np.percentile(row, 60, 0) if len(row) > 8 else plate[y - 1, 200]
    plate[44:58, 44:434] = art[44:58, 218:219]
    script = (r > b + 45) & (r > 190) & (g > 75)  # Mariage
    pen = (r > g + 25) & (r < 150) & (abs(g - b) < 40)  # Record of Agarest War
    pen = np.array(grown(Image.fromarray(pen.astype(np.uint8) * 255))) > 0
    clean = art.copy()
    clean[:52] = 0
    lead = box_mask(art, (0, 52, 80, 30))  # the left point: its lower half, mirrored
    clean[52:82, :80] = art[82:112, :80][::-1]
    for x, y, w, h, keep in ((76, 52, 358, 26, None), (128, 78, 12, 12, None), (140, 78, 14, 12, pen), (154, 78, 40, 11, None),
                             (222, 78, 16, 8, None), (222, 86, 16, 10, pen), (238, 78, 14, 18, None), (252, 78, 40, 20, script), (290, 78, 58, 14, script), (346, 78, 78, 20, script)):
        spot = box_mask(art, (x, y, w, h)) & ~lead
        if keep is not None:
            spot &= ~keep
        clean[spot] = plate[spot]
    clean[52:82, 434:] = art[52:82, 434:]
    out = Image.fromarray(clean.astype(np.uint8))
    cover = capitals(out.size, en[0], 14, 446, 78, (62, 52))
    paint(out, glow(grown(cover, 4), 2.5, 0.7), (40, 25, 25))
    paint(out, grown(cover, 3), (255, 248, 214))
    paint(out, grown(cover, 1), (120, 18, 22))
    paint(out, cover, gradient([(232, 104, 40), (252, 170, 66), (255, 240, 128), (252, 190, 130), (206, 128, 160), (90, 120, 220)], 16, 80, 144))
    # the script M stands in front of the title, as in the original
    front = np.array(out)
    face = script & box_mask(art, (290, 76, 60, 30))
    front[face] = art[face]
    out = Image.fromarray(front)
    data[:144] = front
    # the title screen fades in a white glow of the same outline, stored below the logo
    halo = glow(grown(out.getchannel("A").point(lambda v: 255 if v > 200 else 0), 2), 1.5, 1.5)
    white = np.full((144, image.width, 4), 255, np.uint8)
    white[..., 3] = np.array(halo)
    data[144:] = white
    return Image.fromarray(data)


def icon(image, arg, en):
    """The redrawn title logo, small, over the old one."""
    new = Image.open(gfx.OUT / "logo/e0226.png").convert("RGBA").crop((0, 0, 480, 144))
    top = int(arg)
    out = smooth_fill(image, box_mask(np.array(image), (3, top - 3, 138, 45)))
    out.alpha_composite(new.resize((144, 43), Image.LANCZOS), (0, top))
    return out.convert("RGB")


def tutorial(key, image, en):
    """A screenshot of the game, shrunk: gfx/tutorial.tsv gives its text at screen scale (480x272)."""
    data = np.array(image)
    solid = np.nonzero(data[:, 60, 3])[0]  # a purple and a white line frame the picture
    box = 2, solid[0] + 2, 149, solid[-1] - 1
    zoom = np.array([(box[2] - box[0]) / 480, (box[3] - box[1]) / 272])
    layer = Image.new("RGBA", (480, 272))
    draw = ImageDraw.Draw(layer)
    for line in (gfx.ROOT / "gfx/tutorial.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        k, left, middle, right, colour, text = line.split("\t")
        if k != key:
            continue
        (x0, y0), (x1, y1) = (np.array([[int(left), int(middle) - 9], [int(right), int(middle) + 9]]) * zoom).round().astype(int)
        area = data[max(y0, 0) + box[1]:y1 + box[1]]
        x0, x1 = x0 + box[0], x1 + box[0]
        # each row takes the colour beside it, from the side that looks more like the text's own background
        sides = [np.median(area[:, a:b], 1, keepdims=True) for a, b in ((x0 - 2, x0), (x1, x1 + 2)) if a >= box[0] and b <= box[2]]
        area[:, x0:x1] = min(sides, key=lambda s: np.percentile(np.abs(area[:, x0:x1] - s).sum(2), 25, 1).sum())
        if text != "-":
            draw.text((int(left), int(middle)), text, f"#{colour}", typeset.font(NARROW, 16), "lm")
    out = Image.fromarray(data)
    small = layer.convert("RGBa").resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS).convert("RGBA")
    out.alpha_composite(small, box[:2])
    return out


def sign(key, image, en):
    """The school's name on a slanted gold plate. The second copy is the first at half size, mirrored and faded at the edge."""
    import cv2
    big = np.array(Image.open(gfx.ORIG / "t0665.png").convert("RGB"))
    turn = cv2.getRotationMatrix2D((101, 187), -48.2, 1) + [[0, 0, 59], [0, 0, -127]]  # the plate upright, 340 x 120
    plate = cv2.warpAffine(big, turn, (340, 120), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(float)
    left, top, right, bottom = 23, 33, 323, 91
    # the bare gold: from the strip above the letters to the one below; past the ornaments, towards the plate's end
    end, u = np.median(plate[45:80, 324:328], (0, 1)), np.arange(340)
    under = np.stack([np.interp(u, [*u[12:278], 326], [*np.median(plate[88:91], 0)[12:278, c], end[c]]) for c in range(3)], 1)
    over = np.stack([np.interp(u, [*u[48:278], 326], [*np.median(plate[33:36], 0)[48:278, c], end[c]]) for c in range(3)], 1)
    over[:48] = over[48] + under[:48] - under[48]
    over, under = (cv2.GaussianBlur(a[None], (0, 0), 5)[0] for a in (over, under))
    down = ((np.arange(top, bottom) - top) / (bottom - top - 1))[:, None, None]
    clean = plate.copy()
    clean[top:bottom, left:right] = ((1 - down) * over + down * under)[:, left:right].clip(0, 255)
    picture = Image.fromarray(clean.round().astype(np.uint8)).convert("RGBA")
    for text, box, size in ((en[0], (110, 35, 120, 18), 16), (en[1], (30, 52, 280, 38), 34)):
        cover = mask(picture.size, text, box, SERIF, size)
        paint(picture, grown(cover), (158, 104, 62))
        paint(picture, cover, (254, 236, 160))
    new = np.array(picture.convert("RGB"))
    back = cv2.invertAffineTransform(turn)
    share = np.zeros((120, 340), np.float32)
    share[top:bottom, left:right] = 1
    share = cv2.warpAffine(cv2.GaussianBlur(share, (3, 3), 0), back, (512, 512))[..., None]
    done = big + share * (cv2.warpAffine(new, back, (512, 512), flags=cv2.INTER_CUBIC).astype(float) - big)
    if key == "x0204":
        half = np.float64([[.5, 0, 15.86], [0, .5, 15.87]])

        def small(a):
            return cv2.warpAffine(cv2.GaussianBlur(a.astype(np.float32), (0, 0), .7), half, image.size, borderMode=cv2.BORDER_REFLECT)
        old, big = np.array(image.convert("RGB")).astype(float), big.astype(float)
        before, fade = 255 - small(big)[30:200], np.ones(image.width)
        for x in range(24):
            fade[x] = min(1, ((255 - old[30:200, x]) * before[:, x]).sum() / (before[:, x] ** 2).sum())
        share = np.minimum(small(share)[..., None], 1)
        share[:, 180:] = 0  # the border mode mirrors the plate there too
        done = old + share * (255 - fade[None, :, None] * (255 - small(done)) - old)
    return Image.fromarray(done.round().clip(0, 255).astype(np.uint8))


KEYED = {"prompt": prompt, "chapter": chapter, "prologue": prologue, "tutorial": tutorial, "sign": sign}


def main(kinds):
    done = 0
    for key, kind, arg, en in rows():
        if kinds and kind not in kinds or kind == "movie":  # tools/opmovie.py
            continue
        image = Image.open(gfx.ORIG / f"{key}.png").convert("RGBA")
        out = KEYED[kind](key, image, en) if kind in KEYED else globals()[kind](image, arg, en)
        folder = gfx.ICONS if kind == "icon" else gfx.OUT / kind
        folder.mkdir(parents=True, exist_ok=True)
        out.save(folder / f"{key}.png", optimize=True)
        done += 1
    print(f"{done} redrawn")


if __name__ == "__main__":
    main(sys.argv[1:])
