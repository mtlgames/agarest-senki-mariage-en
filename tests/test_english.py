"""English fitting: packed dialogue lines, squeezed labels, the second line of a one-string box."""
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import cells
import english
import insert
import mariage_lz as lz
import mariage_text as mt


@pytest.fixture
def font():
    """Glyph 0.. of page 4 (symbols) and 0x4e (kanji); every letter is a 5 px bar with 1 px either side."""
    elf = bytearray(0xc0 + 0x192850)
    for high, page, glyphs in ((4, 0x100, range(1, 200)), (0x4e, 0x400, range(200, 400))):
        struct.pack_into("<I", elf, 0xc0 + 0x192350 + 4 * high, page)
        for i, g in enumerate(glyphs):
            struct.pack_into("<H", elf, 0xc0 + page + 2 * i, g)
    elf[0xc0 + 0x192750:0xc0 + 0x1927b0] = bytes(range(1, 97))
    row = bytes((0xf0, 0xff, 0xff, 0x00))
    return cells.Font(bytes(elf), bytes(cells.HEAD + 400 * cells.FULL), bytes(cells.HEAD) + row * 16 * 96)


def test_pack_keeps_columns_and_character_limit(font):
    line = "The quick brown fox jumps over the lazy dog"[:cells.WIDE]
    packed = font.pack(line, cells.common_pairs([line], 99))
    assert len(packed) == cells.CHARS
    assert sum(1 if ord(c) < 128 else 2 for c in packed) == len(line)
    back = {chr(cp): two for two, cp in font.pairs.items()}
    assert "".join(back.get(c, c) for c in packed) == line
    assert font.pack("Short", {}) == "Short"


def test_squeeze_width_and_reuse(font):
    text = "Healing Drop"
    assert font.width(text) == 11 * 6 + cells.SPACE - 1
    out = font.squeeze(text)
    assert len(out) == -(-font.width(text) // 16)
    assert font.squeeze(text) == out and len(font.cells) == len(out)


def test_tutorial_lines_count_characters_and_descriptions_never_squeeze(font):
    page = "\u3000" * 6 + "x" * 24
    assert english.wide(page, "tutorial_page") == 30 and english.fit(font, page, 30, "id", "tutorial_page") == page
    assert english.wide("\u3000" * 22 + "x" * 7, "tutorial_page") == 51  # over the 50-column box
    assert len(english.fit(font, "x" * 24, 18, "id", "item")) == 9
    with pytest.raises(ValueError):
        english.fit(font, "x" * 24, 18, "id", "detail")


def test_an_event_name_plate_grows_and_a_town_list_does_not():
    name = {"id": "x", "offset": 0, "jp": "怪盗シャッフル", "status": "done"}
    assert english.limits(name | {"box": "event"}) == [len("Phantom Thief Shuffle")]
    assert english.limits(name | {"box": "town_speaker"}) == [12]


def test_wrap_keeps_forced_breaks():
    assert cells.wrap("one two[n]three", 5) == ["one", "two", "three"]
    assert cells.wrap("a" * 42 + " b") == ["a" * 42, "b"]


def test_second_line_reads_back_and_neighbours_stay_single():
    data = bytearray(mt.VM_MAGIC + bytes(8) + struct.pack("<I", 14))
    data.extend(struct.pack("<4H", 0x172, 1, 0x172, 2))
    data.extend(b"\0\0A\0B\0")
    data.extend(bytes(-len(data) % 4))
    struct.pack_into("<II", data, 8, len(data), lz.checksum(data[20:]))
    doc = {"pool": 28, "entries": [
        {"id": "a", "offset": 30, "ptr": [20], "jp": "A", "box": "dialogue"},
        {"id": "b", "offset": 32, "ptr": [24], "jp": "B", "box": "dialogue"}]}
    for first in ("Even", "Odd"):
        texts = {"a": first + insert.SPLIT + "second", "b": "alone"}
        new = bytes(insert.pool(memoryview(data), doc, texts, True))
        _, refs = mt.vm_refs(new)
        assert [mt.vm_lines(new, s) for s in sorted(refs)] == [[first.encode(), b"second"], [b"alone"]]


def test_handler_patch_keeps_every_relocated_jump():
    for address in (0x84a0, 0x84ac, 0x84b8):
        assert insert.TWO_LINES[address][1] >> 26 in (2, 3)
    assert not {0x8478, 0x847c, 0x8490} & insert.TWO_LINES.keys()


def test_quests_title_room_leaves_event_badge_margin():
    row = {"id": "quests_000afc", "offset": 0, "jp": "材料調達依頼１", "box": "quests_title", "status": "done"}
    assert english.limits(row) == [17]


def test_tutorial_colors_cover_all_22_pages_and_clear_stray_entries(font):
    doc = json.loads((Path(__file__).resolve().parents[1] / "script/tutorial.json").read_text(encoding="utf-8"))
    assert set(insert.TUTORIAL_COLORS) == {r["id"] for r in doc["entries"]}
    buf = bytearray(0x60 + len(doc["entries"]) * 0x418)
    for i in range(len(doc["entries"])):
        rec = 0x60 + i * 0x418
        struct.pack_into("<I", buf, rec, 1)
        struct.pack_into("<256I", buf, rec + 0x18, *([0xdeadbeef] * 256))
    texts = english.finish({"tutorial": doc}, font)
    assert "[n] [n]" in texts["tutorial_0075cc"]  # blank-line filler preserved by english.finish
    insert.patch_tutorial_colors(buf, doc, texts)
    # Every page must be rewritten (no sentinel left behind on any of the 22 pages)
    for i, row in enumerate(doc["entries"]):
        cols = struct.unpack_from("<256I", buf, 0x60 + i * 0x418 + 0x18)
        assert 0xdeadbeef not in cols, f"{row['id']} color table was skipped"
    # Page 13 (Town Facilities): "About Town Facilities" cyan, "<Inn>" orange, "New talks:" white (0)
    cols13 = struct.unpack_from("<256I", buf, 0x60 + 13 * 0x418 + 0x18)
    flat13 = "".join(texts["tutorial_00721f"].split("[n]"))
    assert cols13[0] == insert._CYAN and cols13[20] == insert._CYAN
    assert cols13[21] == insert._ORANGE and cols13[25] == insert._ORANGE
    nt = flat13.index("New talks:")
    assert all(c == 0 for c in cols13[nt:])
    # Page 15 (Guild / Cafe, with blank-line filler): "<Guild>" and "<Cafe>" orange, all else white
    cols15 = struct.unpack_from("<256I", buf, 0x60 + 15 * 0x418 + 0x18)
    flat15 = "".join(texts["tutorial_0075cc"].split("[n]"))
    g_at, c_at = flat15.index("<Guild>"), flat15.index("<Cafe>")
    want15 = [insert._ORANGE if (g_at <= k < g_at + 7 or c_at <= k < c_at + 6) else 0 for k in range(256)]
    assert list(cols15) == want15
    # Marker / untouched JP text is skipped
    assert insert.expected_tutorial_colors(doc["entries"][15], doc["entries"][15]["jp"]) is None
