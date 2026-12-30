"""Disc-independent marker and pointer regression tests."""
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import insert
import markers
import mariage_lz as lz
import mariage_text as mt


def test_vm_growth_and_shared_push():
    data = bytearray(mt.VM_MAGIC + bytes(8) + struct.pack("<I", 16))
    data.extend(struct.pack("<6H", 0x172, 0, 0x172, 0, 0x172, 1))
    data.extend(b"A\0B\0")
    struct.pack_into("<II", data, 8, len(data), lz.checksum(data[20:]))
    doc = {"pool": 32, "entries": [
        {"id": "a", "offset": 32, "ptr": [20, 24], "jp": "A"},
        {"id": "b", "offset": 34, "ptr": [28], "jp": "B"},
    ]}
    for length in (8, 9, 131073):
        new = insert.pool(memoryview(data), doc, {"a": "X" * length, "b": "End"}, True)
        first, second = mt.vm_spans(bytes(new))[1]
        assert first.ptr == [20, 24]
        assert second.start == 32 + (length + 2) // 2 * 2
        assert new[second.start:second.end] == b"End"


def test_table_preserves_delimiters_and_aliases():
    data = struct.pack("<4I", 1, 16, 16, 21) + b"A\0B\0\0OK\0"
    doc = {"pool": 16, "entries": [
        {"id": "a", "offset": 16, "ptr": [4, 8], "jp": "A[n]B"},
        {"id": "b", "offset": 21, "ptr": [12], "jp": "OK"},
    ]}
    new = insert.pool(memoryview(data), doc, {"a": "Long[n]Line", "b": "Bye"}, False)
    assert struct.unpack_from("<4I", new) == (1, 16, 16, 27)
    assert new[16:] == b"Long\0Line\0\0Bye\0\0"
    with pytest.raises(ValueError, match="changed controls"):
        insert.pool(memoryview(data), doc, {"a": "One line"}, False)


def test_format_and_control_order():
    row = {"jp": "%s[lf]%02d[n]%d", "id": "fixture"}
    assert insert.payload(row, "X%s[lf]%02d[n]%d") == b"X%s\n%02d\0%d"
    for invalid in ("%s[n]%02d[lf]%d", "%s[lf]%d[n]%d", "%s[lf]%02d[n]"):
        with pytest.raises(ValueError, match="controls or format"):
            insert.payload(row, invalid)


def test_marker_inventory():
    widths = {s.split("\t")[0]: int(s.split("\t")[2])
              for s in markers.BOXES.read_text(encoding="utf8").splitlines() if s and not s.startswith("#")}
    seen = set()
    used = set()
    excluded = []
    for path in sorted(Path("script").glob("*.json")):
        for row in json.loads(path.read_bytes())["entries"]:
            key = markers.group(row)
            if key is None:
                excluded.append(row)
                continue
            used.add(key)
            sample = markers.marker(row, markers.token(len(seen)), widths[key])
            markers.check_fit(row, sample, widths[key])
            raw = insert.payload(row, sample)
            if row["box"] == "system":
                assert len(raw) <= len(insert.encode(row["jp"]))
            assert raw not in seen, row["id"]
            seen.add(raw)
    assert len(seen) == 42534 and used == widths.keys()
    assert len(excluded) == 17
    assert all(not r["jp"].strip() or r["offset"] in mt.PUNCTUATION for r in excluded)


def test_runtime_line_limits():
    row = {"id": "fixture", "box": "town_line", "jp": "A", "status": "todo", "offset": 0}
    with pytest.raises(ValueError, match="dialogue character"):
        markers.check_fit(row, "A" * 33, 64)
    row.update(box="bestiary_description", jp="A[n]B")
    with pytest.raises(ValueError, match="47 cells > 46"):
        markers.check_fit(row, "A" * 66 + "[n]" + "B" * 47, 66)
    row.update(box="system", jp="%s %d %d", offset=0x183cd4)
    with pytest.raises(ValueError, match="37 cells > 36"):
        markers.check_fit(row, "X" * 18 + "%s%d%d", 36)
