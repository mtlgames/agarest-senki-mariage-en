"""Agarest Senki Mariage 01030010 chunks. See docs/re/compression.md."""
import struct

MAGIC = bytes.fromhex("01030010 03000010")
LIMIT = 16 << 20


def chunk_key(archive, index):
    if archive == "01.DAT" and index == 1:
        return 0x9831
    return {"00.DAT": 0xC5BA, "01.DAT": 0x5E7A, "02.DAT": 0xA9D2}[archive]


def checksum(payload):
    """Little-endian word sum of a four-byte aligned chunk payload."""
    return sum(value for value, in struct.iter_unpack("<I", payload)) & 0xFFFFFFFF


def decompress(src, key):
    """Return (unpacked bytes, seed). Ignore sector padding after the chunk."""
    if len(src) < 24 or src[:8] != MAGIC:
        raise ValueError("missing compressed chunk header")
    end, expected = struct.unpack_from("<II", src, 8)
    if not 24 <= end <= len(src) or end % 4:
        raise ValueError(f"invalid compressed size {end}")
    src = memoryview(src)[:end]
    if checksum(src[16:]) != expected:
        raise ValueError("compressed checksum mismatch")
    hi, lo = divmod(key or 0x9831, 256)
    mask = hi ^ lo
    seed = src[16] ^ mask
    size = int.from_bytes([src[18] ^ seed ^ lo, src[20] ^ seed ^ lo,
                           src[17] ^ seed ^ hi, src[19] ^ seed ^ hi], "little")
    if not 0 < size <= LIMIT:
        raise ValueError(f"invalid decompressed size {size}")
    out = bytearray()
    pending = None
    p = 21
    try:
        while len(out) < size:
            flags = src[p] ^ mask
            p += 1
            for bit in range(8):
                pos = len(out)
                if pos == size:
                    break
                if flags & (1 << bit):
                    if pending is None:
                        lengths = src[p] ^ lo
                        p += 1
                        length = (lengths & 15) + 2
                        pending = lengths >> 4
                    else:
                        length = pending + 2
                        pending = None
                    distance = (src[p] ^ mask ^ (pos & 255)) + 1
                    p += 1
                    if distance > pos or pos + length > size:
                        raise ValueError(f"invalid back-reference at {pos:#x}")
                    # Overlapping matches repeat the initial distance-byte pattern.
                    start = pos - distance
                    pattern = out[start:start + length]
                    if length > distance:
                        pattern = (pattern * ((length + distance - 1) // distance))[:length]
                    out.extend(pattern)
                else:
                    out.append(src[p] ^ hi ^ (~pos & 255))
                    p += 1
    except IndexError as exc:
        raise ValueError("truncated compressed stream") from exc
    if end - p > 3 or any(src[p:]):
        raise ValueError("unexpected trailing compressed data")
    return bytes(out), seed


def compress(data, key, seed):
    """Greedy longest, nearest on ties. The encoder searches only 255 bytes."""
    size = len(data)
    if not 0 < size <= LIMIT:
        raise ValueError(f"invalid input size {size}")
    hi, lo = divmod(key or 0x9831, 256)
    mask = hi ^ lo
    a, b, c, d = size.to_bytes(4, "little")
    out = bytearray(MAGIC + bytes(8))
    out.extend([seed ^ mask, c ^ seed ^ hi, a ^ seed ^ lo, d ^ seed ^ hi, b ^ seed ^ lo])
    pending = None
    pos = 0
    while pos < size:
        flag_at = len(out)
        out.append(mask)
        for bit in range(8):
            if pos == size:
                break
            # Find the nearest pair. Only an earlier start can improve on
            # that match. Include lookahead for distance < match length.
            first = max(0, pos - 255)
            stop = pos
            length = 1
            limit = min(17, size - pos)
            while length < limit:
                hit = data.rfind(data[pos:pos + length + 1], first, stop + length)
                if hit < 0:
                    break
                stop = hit
                length += 1
                while length < limit and data[hit + length] == data[pos + length]:
                    length += 1
            if length == 1:
                out.append(data[pos] ^ hi ^ (~pos & 255))
            else:
                out[flag_at] ^= 1 << bit
                if pending is None:
                    pending = len(out)
                    out.append((length - 2) ^ lo)
                else:
                    out[pending] ^= (length - 2) << 4
                    pending = None
                out.append((pos - stop - 1) ^ mask ^ (pos & 255))
            pos += length
    out.extend(bytes(-len(out) % 4))
    struct.pack_into("<II", out, 8, len(out), checksum(memoryview(out)[16:]))
    return bytes(out)
