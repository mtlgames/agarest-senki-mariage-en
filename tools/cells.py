"""Fit English into the game's fixed cells by redrawing full-width glyphs no English string uses.

The engine draws ASCII in 8 px cells and everything else in 16 px cells, and stores 32 characters per dialogue line.
- pack(): two letters per full-width cell, so a line shows WIDE columns with at most 32 characters.
- squeeze(): the string drawn with the font's own letters at their ink width, or condensed if that is still too wide, cut
  into 16 px cells, for names and labels wider than their box.
Codepoints: letter pairs take symbols, squeezed strings take kanji. Both keep the UTF-8 decoder and tables unchanged.
"""
import struct

FULL, HALF = 128, 64  # bytes per 16x16 and 8x16 4bpp glyph
HEAD = 0x18
CHARS = 32  # decoded characters per dialogue line
WIDE = 42  # columns per dialogue line: x74..410, left of the page arrow
KEEP = set("①②③④♪♡♥☆★°×→←↑↓‥…　")  # symbols the English text may use as themselves
SPACE = 4  # px, squeezed
SHARES = 1, .82, .68  # letter widths squeeze() may use, widest first


def charmap(elf, ph0=0xc0):
    """codepoint -> 0-based glyph in the full-width font, from the table at 0x192350."""
    found = {}
    for high in range(256):
        page, = struct.unpack_from("<I", elf, ph0 + 0x192350 + 4 * high)
        if page:
            for low, glyph in enumerate(struct.unpack_from("<256H", elf, ph0 + page)):
                if glyph:
                    found[high << 8 | low] = glyph - 1
    return found


def unpack(raw):
    return [n for b in raw for n in (b & 15, b >> 4)]


class Font:
    def __init__(self, elf, full, half):
        self.full = bytearray(full)
        glyphs = charmap(elf)
        once = {}
        for cp, g in glyphs.items():
            once.setdefault(g, []).append(cp)
        spare = [cp for cp, g in sorted(glyphs.items()) if len(once[g]) == 1 and chr(cp) not in KEEP]
        self.glyphs = glyphs
        kana = lambda cp: 0x3040 <= cp <= 0x30ff
        self.symbols = [cp for cp in spare if cp < 0x3400 and not kana(cp) or cp > 0xff00]
        self.kanji = [cp for cp in spare if 0x3400 <= cp <= 0x9fff]
        self.letters = {}
        for code in range(33, 127):
            table = elf[0xc0 + 0x192750 + code - 32] - 1
            raw = unpack(half[HEAD + HALF * table:HEAD + HALF * (table + 1)])
            self.letters[chr(code)] = [raw[8 * y:8 * y + 8] for y in range(16)]
        self.letters[" "] = [[0] * 8] * 16
        self.ink = {}
        for c, rows in self.letters.items():
            used = [x for x in range(8) if any(row[x] > 3 for row in rows)]
            self.ink[c] = (used[0], used[-1] + 1) if used else (0, SPACE - 1)
        self.pairs, self.cells, self.slim = {}, {}, {}

    def draw(self, cp, rows):
        at = HEAD + FULL * self.glyphs[cp]
        flat = [n for row in rows for n in row]
        self.full[at:at + FULL] = bytes(a | b << 4 for a, b in zip(flat[::2], flat[1::2]))

    def pair(self, two):
        if two not in self.pairs:
            if len(self.pairs) == len(self.symbols):
                raise ValueError("out of glyphs for letter pairs")
            cp = self.pairs[two] = self.symbols[len(self.pairs)]
            self.draw(cp, [a + b for a, b in zip(*(self.letters[c] for c in two))])
        return chr(self.pairs[two])

    def pack(self, line, common):
        """A line over CHARS characters: replace as few letter pairs as needed, common ones first; a line with too few of
        those gets pairs of its own while pair() has glyphs left."""
        spare = len(line) - CHARS
        if spare <= 0:
            return line
        two = [line[i:i + 2] for i in range(len(line) - 1)]
        spots = sorted((common.get(p, len(common)), i) for i, p in enumerate(two) if set(p) <= self.letters.keys())
        taken = set()
        for _, i in spots:
            if len(taken) == spare:
                break
            if not {i - 1, i, i + 1} & taken:
                taken.add(i)
        if len(taken) < spare:
            raise ValueError(f"no letter pairs left for {line!r}")
        out, i = "", 0
        while i < len(line):
            out += self.pair(line[i:i + 2]) if i in taken else line[i]
            i += 2 if i in taken else 1
        return out

    def width(self, text):
        return squeezed(self.ink, text)

    def tight(self, c, share):
        """A letter's inked rows, resampled to share of their width."""
        if (c, share) not in self.slim:
            a, b = self.ink[c]
            old, new = b - a, slim(b - a, share)
            rows = [row[a:b] for row in self.letters[c]]
            if new < old:  # area average, lifted so thin strokes keep their weight
                step = old / new
                part = [[max(0, min((x + 1) * step, s + 1) - max(x * step, s)) / step for s in range(old)]
                        for x in range(new)]
                rows = [[min(15, round(1.25 * sum(n * p for n, p in zip(row, mix)))) for mix in part] for row in rows]
            self.slim[c, share] = rows
        return self.slim[c, share]

    def squeeze(self, text, room=None):
        """room: pixels to stay within; the letters are as wide as that allows."""
        share = next((s for s in SHARES if room is None or squeezed(self.ink, text, s) <= room), SHARES[-1])
        rows = [[] for _ in range(16)]
        for c in text:
            for y, row in enumerate(self.tight(c, share)):
                rows[y] += row + [0]
        out = ""
        for x in range(0, len(rows[0]) - 1, 16):
            cell = tuple(tuple((row[x:x + 16] + [0] * 16)[:16]) for row in rows)
            if cell not in self.cells:
                if len(self.cells) == len(self.kanji):
                    raise ValueError("out of glyphs for squeezed text")
                self.cells[cell] = self.kanji[len(self.cells)]
                self.draw(self.cells[cell], cell)
            out += chr(self.cells[cell])
        return out


def common_pairs(lines, limit):
    """Letter pair -> rank, over the lines that need packing."""
    count = {}
    for line in lines:
        if len(line) > CHARS:
            for i in range(len(line) - 1):
                count[line[i:i + 2]] = count.get(line[i:i + 2], 0) + 1
    return {p: n for n, p in enumerate(sorted(count, key=lambda p: (-count[p], p))[:limit])}


def slim(width, share):
    return width if width <= 3 else max(3, round(width * share))


def squeezed(ink, text, share=1):
    """Pixels of the squeezed string."""
    return sum(slim(b - a, share) + 1 for a, b in (ink[c] for c in text)) - 1


def columns_of(text):
    """8 px columns at the font's own spacing: a symbol takes two."""
    return sum(1 if ord(c) < 128 else 2 for c in text)


def wrap(text, columns=WIDE):
    """Greedy word wrap; the writer's own breaks ([n]) stay."""
    lines = []
    for part in text.split("[n]"):
        line = ""
        for word in part.split(" "):
            if line and columns_of(line) + 1 + columns_of(word) > columns:
                lines.append(line)
                line = word
            else:
                line = f"{line} {word}" if line else word
        lines.append(line)
    return lines
