"""Turn the English in script/*.json into the strings the disc holds, and build the translated ISO.

    python -X utf8 tools/english.py [OUT.iso]

A dialogue box's English sits whole in the "en" of its first line; the rest of its lines carry "page": first id.
Rows with no English yet keep their Japanese.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import cells
import insert
import markers

SCRIPT = ROOT / "script"
ELF = ROOT / "work/re/EBOOT.ELF"
PAIRS = 330  # letter pairs offered to dialogue: every symbol glyph not in cells.KEEP
WIDTHS = {line.split("\t")[0]: int(line.split("\t")[2])
          for line in (ROOT / "docs/boxes.tsv").read_text(encoding="utf8").splitlines()
          if line and not line.startswith("#")}
# Never squeezed: together these texts would take three times the glyphs the font can spare.
# The PSP's own save screen draws "firmware" texts with its own font.
PLAIN = {"bestiary_description", "detail", "quests_description", "tutorial_page", "firmware", "firmware_title"}
EVENT_NAME = 21  # an event's name plate grows with the name (docs/re/font.md, section 5); a town's talk list doesn't
GROUP_ROOM = {"quests_title": 17}  # keep a clear margin before the Quest list EVENT badge
ROOM = {"system_17eb70": 8,  # Main Menu -> Item submenu popup is 8 cols wide beside the Item list panel
        "system_17eb78": 8,
        "system_17eb88": 8,
        "system_18160c": 18,  # insert.HINTS moves its icon; the menus' text cache has no strip over 18 columns
        "system_182538": 42}  # the PSP's own screen: 6 px letters, 300 px


def load():
    return {p.stem: json.loads(p.read_bytes()) for p in sorted(SCRIPT.glob("*.json"))}


def limits(row):
    """Columns of 8 px for each stored line of a row that isn't VM dialogue."""
    key = markers.group(row)
    width = EVENT_NAME if key == "tag" and row["box"] == "event" else ROOM.get(row["id"], GROUP_ROOM.get(key, WIDTHS[key]))
    out = []
    for i, line in enumerate(re.split(r"\[n\]|\[lf\]", row["jp"])):
        limit = width
        if key == "bestiary_description" and i:
            limit = 46
        elif key == "tutorial_page":
            limit = 30  # characters: wide()
        elif key == "prompt" and i and line in ("は　い", "いいえ"):
            limit = 6
        out.append(limit)
    return out


def wide(line, key):
    """What a line takes of limits(): columns, but on a tutorial page the characters, while its columns fit the box."""
    columns = cells.columns_of(line)
    return len(line) if key == "tutorial_page" and columns <= WIDTHS[key] else columns


def fit(font, line, limit, name, key):
    """The line as it is, or squeezed when only that fits."""
    if wide(line, key) <= limit:
        return line
    odd = [c for c in line if c not in font.ink]
    plain = key in PLAIN
    if plain or odd or cells.squeezed(font.ink, line, cells.SHARES[-1]) > 8 * limit:
        raise ValueError(f"{name}: {line!r} is over {limit} columns{'' if plain else ', squeezed too'}")
    return font.squeeze(line, 8 * limit)


def finish(docs, font):
    """id -> stored text. Raises on the first line that can't fit."""
    texts, english = {}, []
    for doc in docs.values():
        rest = {}
        for row in doc["entries"]:
            if "page" in row:
                rest.setdefault(row["page"], []).append(row["id"])
        for row in doc["entries"]:
            if "page" in row:
                texts.setdefault(row["id"], row["jp"])
            elif not row["en"]:
                texts[row["id"]] = row["jp"]
            elif markers.group(row) == "dialogue":
                lines = cells.wrap(row["en"])
                if len(lines) > row.get("lines", 2) or max(map(cells.columns_of, lines)) > cells.WIDE:
                    raise ValueError(f"{row['id']}: {lines} is over its box")
                english.append(([row["id"], *rest.get(row["id"], [])], lines))
            else:
                parts = re.split(markers.BREAK, row["en"])
                room = limits(row)
                if len(parts) // 2 + 1 != len(room):
                    raise ValueError(f"{row['id']}: changed the number of lines")
                key = markers.group(row)
                was = re.split(markers.BREAK, row["jp"])[::2]  # a line left empty: see blank above
                parts[::2] = [fit(font, line, limit, row["id"], key) or (" " if jp else "")
                              for line, limit, jp in zip(parts[::2], room, was)]
                texts[row["id"]] = "".join(parts)
    common = cells.common_pairs([line for _, lines in english for line in lines], PAIRS)
    for ids, lines in english:
        lines = [font.pack(line, common) for line in lines]
        if len(ids) == 1:
            texts[ids[0]] = insert.SPLIT.join(lines)
        else:  # the table reader takes an empty string for damage
            blank = "" if ids[0].startswith("vm") else " "
            texts.update(zip(ids, lines + [blank] * (len(ids) - len(lines))))
    return texts


def make_font(docs, full, half):
    """Glyphs that a row still in Japanese shows are not up for reuse."""
    busy = {c for doc in docs.values() for row in doc["entries"] if not row["en"] and "page" not in row for c in row["jp"]}
    font = cells.Font(ELF.read_bytes(), full, half)
    font.symbols = [cp for cp in font.symbols if chr(cp) not in busy]
    font.kanji = [cp for cp in font.kanji if chr(cp) not in busy]
    return font


def build(out, docs=None):
    docs = docs or load()
    font = make_font(docs, *insert.fonts(insert.extract.read_disc()))
    texts = finish(docs, font)
    print(f"{len(font.pairs)} letter pairs, {len(font.cells)} squeezed cells of {len(font.kanji)}")
    insert.build(out, docs, texts, font.full, art=True)
    insert.verify(out, docs, texts)


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/agarest_mariage_en.iso")
