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


TINY = {"N": "101 111 111 111 101", "U": "101 101 101 101 111", "L": "100 100 100 100 111",
        "A": "010 101 111 101 101", "B": "110 101 110 101 110", "S": "011 100 010 001 110"}


def resist(image, arg, en):
    data = np.array(image)
    for left, text, colour in ((0, en[0], (235, 235, 245)), (17, en[1], (255, 235, 170))):
        data[102:122, left:left + 14] = 0
        cell = data[104:116, left:left + 12]
        cell[:] = 0
        for i, letter in enumerate(text):
            for y, bits in enumerate(TINY[letter].split()):
                for x, bit in enumerate(bits):
                    if bit == "1":
                        cell[3 + y, 4 * i + x] = (*colour, 255)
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
    # the Japanese line rows: 24 px apart, a blank line is 8 px
    y = 3
    for line in en:
        if not line:
            y += 8
            continue
        cover = mask(image.size, line, (0, y, 480, 24), SERIF, 17)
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


KEYED = {"prompt": prompt, "chapter": chapter, "prologue": prologue}


def main(kinds):
    done = 0
    for key, kind, arg, en in rows():
        if kinds and kind not in kinds:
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
