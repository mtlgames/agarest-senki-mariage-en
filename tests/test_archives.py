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


def test_lz_optimal_distance_256():
    data = bytes(range(256)) + bytes(range(17))
    packed = lz.compress(data, 0xC5BA, 7, optimal=True)
    assert lz.decompress(packed, 0xC5BA) == (data, 7)
    assert len(packed) < len(lz.compress(data, 0xC5BA, 7, optimal=False))


def test_external_keep_and_tail_repack():
    # External index with 3 entries (unit=16): slot 0 fixed, slots 1..2 repacked in tail
    header = bytearray(0x28 + 3 * 8)
    struct.pack_into("<HI", header, 2, 4, 6)  # shift=4 (unit=16), total_units=6 (96 B)
    struct.pack_into("<II", header, 16, 3, 0x28)
    # entry 0: start=0, len=2 (32 B); entry 1: start=2, len=3 (48 B); entry 2: start=5, len=1 (16 B)
    header[0x28:0x40] = bytes.fromhex("000000 000002 0000  000002 000003 0000  000005 000001 0000")
    idx = dat.Index.read(header, external=True)
    parts = [b"A" * 32, b"B" * 20, b"C" * 32]  # slot 1 shrunk 3->2, slot 2 grew 1->2
    with pytest.raises(ValueError, match="its place holds"):
        idx.pack(parts, keep=True)
    new_hdr, new_data = idx.pack(parts, keep=True, tail_from=1)
    assert len(new_data) == 96 and new_data[:32] == b"A" * 32
    re = dat.Index.read(new_hdr, external=True)
    assert [bytes(p).rstrip(b"\0") for p in re.unpack(new_data)] == parts
    with pytest.raises(ValueError, match="tail overflow"):
        idx.pack([b"A" * 32, b"B" * 48, b"C" * 32], keep=True, tail_from=1)


def test_pgd_incremental_build_matches_full():
    import pgd
    # Construct a minimal valid drm_type=1, key_index=1 PGD header + 4 KB payload
    vkey = bytes(range(16))
    dkey = bytes(range(16, 32))
    h = bytearray(0x90)
    h[:4] = b"\0PGD"
    struct.pack_into("<II", h, 4, 1, 1)
    h[0x10:0x20] = bytes(range(32, 48))
    desc = dkey + struct.pack("<IIII", 0, 4096, 1024, 0x90) + bytes(16)
    h[0x30:0x60] = pgd.cipher(desc, pgd.xor(h[0x10:0x20], vkey), 1)
    h[0x70:0x80] = pgd.mac_with(bytes(h[:0x70]), vkey)
    h[0x80:0x90] = pgd.mac_with(bytes(h[:0x80]), pgd.FKEY)
    orig_plain = bytes(i & 255 for i in range(4096))
    orig_bundle = pgd.build(bytes(h), orig_plain)
    new_plain = bytearray(orig_plain)
    new_plain[1024:2048] = b"\x55" * 1024  # change only block 1
    full = pgd.build(orig_bundle[:0x90], bytes(new_plain))
    fast = pgd.build(orig_bundle[:0x90], bytes(new_plain), orig_bundle=orig_bundle)
    assert fast == full
