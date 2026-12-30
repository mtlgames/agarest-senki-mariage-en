"""Phase 4. Always check the committed script against the original sources."""
import json
import re
import struct

import pytest

from tools import extract
import mariage_text as mt


@pytest.fixture(scope="module")
def sources():
    return {b.name: b for b in extract.blocks()}


def test_inventory(sources):
    files = {p.stem for p in extract.SCRIPT.glob("*.json")}
    assert files == sources.keys()
    vm = [b for name, b in sources.items() if name.startswith("vm")]
    tables = [b for b in sources.values() if b.base is not None and b not in vm]
    assert (len(vm), sum(len(b.spans) for b in vm)) == (508, 37893)
    assert (len(tables), sum(len(b.spans) for b in tables)) == (43, 4196)
    assert sum(len(b.sources) for b in tables) == 81
    assert len(sources["system"].spans) == 461
    assert len(sources["title"].spans) == 1
    assert sum(len(b.spans) * len(b.sources) for b in sources.values()) == 48489
    assert sum(len(s.ptr) for b in sources.values() for s in b.spans) == 44785


def test_roundtrip_and_coverage(sources):
    table = extract.codec(sources.values())
    seen = set()
    size = 0
    for name, b in sources.items():
        doc = json.loads((extract.SCRIPT / f"{name}.json").read_bytes())
        assert doc["sources"] == b.sources and doc["pool"] == b.base, name
        # Recreate each entire tail from zero bytes. This accounts for all
        # padding, unreferenced lines and pointers to shared text.
        if b.base is not None:
            pool = bytearray(len(b.data) - b.base)
        previous = b.base or 0
        for entry, span in zip(doc["entries"], b.spans, strict=True):
            key = entry["id"]
            assert key == f"{name}_{span.start:06x}" and key not in seen
            seen.add(key)
            assert isinstance(entry["en"], str) and entry["box"] and entry["status"]
            assert entry["offset"] == span.start and entry["ptr"] == span.ptr, key
            assert previous <= span.start < span.end and b.data[span.end] == 0, key
            previous = span.end + 1
            raw = b.raw(span)
            jp, used = table.decode(raw, length=len(raw))
            assert used == len(raw) and jp == entry["jp"], key
            encoded = table.encode(entry["jp"])
            assert encoded == raw, key
            size += len(encoded)
            if b.base is not None:
                pool[span.start - b.base:span.end - b.base] = encoded
                for p in span.ptr:
                    if name.startswith("vm"):
                        word, low = struct.unpack_from("<HH", b.data, p)
                        assert word & 0xfff == 0x172
                        assert b.base + 2 * ((word >> 12) * 65536 + low) == span.start
                    else:
                        assert mt.u32(b.data, p) == span.start
        if b.base is not None:
            assert pool == b.data[b.base:], name
    assert len(seen) == 42551
    assert size == 1793286


def test_page_context_matches_bytecode(sources):
    """speaker, voice, page, lines and branch are read off the scripts, never edited by hand."""
    table = extract.codec(sources.values())
    names = extract.speaker_names(extract.document(sources["speakers"], table))
    keys = ("speaker", "voice", "page", "lines", "branch")
    for name, b in sources.items():
        talk = name in ("town", "dungeon0", "dungeon1")
        if name.startswith("vm") or talk:
            doc = extract.document(b, table)
            (extract.add_talk if talk else extract.add_pages)(doc, b, names)
            committed = json.loads((extract.SCRIPT / f"{name}.json").read_bytes())["entries"]
            assert [{k: e.get(k) for k in keys} for e in doc["entries"]] == [
                {k: e.get(k) for k in keys} for e in committed], name


def test_executable_and_metadata(sources):
    b = sources["system"]
    # Check each UTF-8 triple, including punctuation, single kanji and strings
    # immediately adjacent to binary constants. The one accidental match is
    # inside a double in a math table after the game and library strings.
    covered = bytearray(mt.RO_END)
    for s in b.spans:
        covered[s.start:s.end] = bytes([1]) * (s.end - s.start)
        assert s.ptr or not b.raw(s).decode().strip()
        for ptr in s.ptr:
            if isinstance(ptr, list):
                hi, lo = ptr
                assert ((mt.u32(b.data, hi) & 65535) << 16) + struct.unpack_from(
                    "<h", b.data, lo)[0] == s.start
            else:
                assert mt.u32(b.data, ptr) == s.start
    triples = re.compile(rb"[\xe2-\xef][\x80-\xbf]{2}")
    assert [m.start() for m in triples.finditer(b.data, mt.RO_START, mt.RO_END)
            if not all(covered[m.start():m.end()])] == [0x184f2e]
    title = sources["title"]
    s = title.spans[0]
    assert mt.u32(title.data, 12) + mt.u32(title.data, s.ptr[0]) == s.start
    assert title.raw(s).decode() == "アガレスト戦記 Mariage"
    assert any(b.raw(t) == title.raw(s) for t in b.spans)


def test_reject_orphan_and_partial_targets():
    with pytest.raises(ValueError, match="unreferenced VM"):
        list(mt.pool_spans(b"abc\0def\0", 0, {0: [(0, "line")]}, vm=True))
    with pytest.raises(ValueError, match="pointer boundary"):
        list(mt.pool_spans(b"abcd\0", 0, {0: [(0, "a")], 2: [(4, "b")]}))
    with pytest.raises(ValueError, match="uncovered"):
        extract.audit("fixture", b"abc" + "薫華".encode(), [])


def test_dump_refuses_overwrite(tmp_path):
    path = tmp_path / "scene.json"
    path.write_bytes(b'[{"en":"Already translated"}]')
    with pytest.raises(FileExistsError):
        extract.dump(tmp_path, "en")
    assert path.read_bytes() == b'[{"en":"Already translated"}]'
