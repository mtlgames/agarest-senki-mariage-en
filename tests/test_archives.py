"""Small format tests that run without game data."""
import struct

import pytest

import build
import mariage_dat as dat
import mariage_lz as lz


@pytest.mark.parametrize("data", [
    b"x", b"A" * 300, b"abcd" * 18, bytes(range(256)) * 3,
    b"abab1234567890123456ab" * 8,
])
def test_lz_roundtrip(data):
    packed = lz.compress(data, 0, 0xFE)
    assert len(packed) % 4 == 0
    assert lz.decompress(packed + bytes(17), 0x9831) == (data, 0xFE)
    with pytest.raises(ValueError, match="checksum"):
        lz.decompress(packed[:-1] + bytes([packed[-1] ^ 1]), 0)


def test_lz_window_boundary():
    # All tokens stay literal when only a distance-256 match is available.
    data = bytes(range(256)) + bytes(range(17))
    packed = lz.compress(data, 0xC5BA, 7)
    assert packed[21 + 32 * 9] == 0xC5 ^ 0xBA
    closer = lz.compress(data[:255] + data[256:], 0xC5BA, 7)
    assert len(closer) < len(packed) - 12


@pytest.mark.parametrize("variant", [0, 1])
def test_resize_and_reparse(variant):
    # A byte-sized file, an empty slot and a unit-sized file.
    buf = bytearray(112)
    buf[:8] = dat.MAGICS[variant]
    struct.pack_into("<II", buf, 8, 112 + 16 * variant, 96 + 16 * variant)
    struct.pack_into("<HI", buf, 18, 4, 0 if variant else 7)
    struct.pack_into("<II", buf, 32, 3, 56)
    buf[56:64] = bytes.fromhex("000005 000003 0100")
    buf[72:80] = bytes.fromhex("000006 000001 0000")
    buf[80:83] = b"abc"
    index = dat.Index.read(buf)
    parts = index.unpack(buf)
    assert parts == [b"abc", b"", bytes(16)]
    assert index.pack(parts) == (None, buf)
    parts[0] = b"x" * 17
    _, packed = index.pack(parts)
    changed = dat.Index.read(packed)
    assert changed.size == 128
    assert changed.entries[2].start == 112
    assert changed.unpack(packed) == parts
    with pytest.raises(ValueError, match="archive size"):
        dat.Index.read(packed[:-1])


def test_install_extent_size():
    bundle = b"\0PGD" + bytes(0x90 - 4 + 4 * (1024 + 16))
    assert build.repack_install(bundle, [1024] * 4) == bundle
    with pytest.raises(ValueError, match="sizes disagree"):
        build.repack_install(bundle[:-1], [1024] * 4)
