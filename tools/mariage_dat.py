"""Read and rebuild Mariage DAT packs and the standalone indexes in 10.DAT."""
import struct
from dataclasses import dataclass

import mariage_lz as lz

MAGICS = (bytes.fromhex("01010410 01000010"), bytes.fromhex("01010010 01000010"))
EXTERNAL = ("00.DAT", "01.DAT", "02.DAT", "03.DAT",
            "SV00.DAT", "SV01.DAT", "SV02.DAT", "SV03.DAT")


@dataclass(frozen=True)
class Entry:
    start: int
    size: int
    flags: int


@dataclass
class Index:
    header: bytes
    unit: int
    size: int
    table: int
    entries: list[Entry]
    external: bool

    @classmethod
    def read(cls, src, *, external=False):
        """Read an inline pack or one standalone table for a separate DAT."""
        base = 0 if external else 16
        if len(src) < base + 40 or (not external and src[:8] not in MAGICS):
            raise ValueError("invalid archive header")
        shift, units = struct.unpack_from("<HI", src, base + 2)
        count, table = struct.unpack_from("<II", src, base + 16)
        if shift > 11 or table < base + 40 or table + 8 * count > len(src):
            raise ValueError("invalid archive table")
        unit = 1 << shift
        size = units * unit
        head = len(src) if external else (table + count * 8 + unit - 1) // unit * unit
        if not external:
            total, payload = struct.unpack_from("<II", src, 8)
            if src[:8] == MAGICS[1]:
                # 01010010 counts the entire pack at +12 and has no unit count.
                if units:
                    raise ValueError("unexpected 01010010 unit count")
                size = payload
            elif total != size:
                raise ValueError("inconsistent unit count")
            if not head <= size <= len(src) or total != payload + 16:
                raise ValueError("inconsistent archive size")
        entries = []
        previous = 0 if external else head
        for i in range(count):
            p = table + i * 8
            start = int.from_bytes(src[p:p + 3], "big") * unit
            flags = src[p + 6]
            length = int.from_bytes(src[p + 3:p + 6], "big") * (1 if flags & 1 else unit)
            if length:
                if start < previous or start + length > size:
                    raise ValueError(f"invalid extent at entry {i}: {start:#x}+{length:#x}")
                previous = start + length
            entries.append(Entry(start, length, flags))
        return cls(bytes(src[:head]), unit, size, table, entries, external)

    def unpack(self, data):
        """Return one view per slot, including empty slots, in index order."""
        if len(data) < self.size or (self.external and len(data) != self.size):
            raise ValueError(f"archive needs {self.size} bytes, got {len(data)}")
        view = memoryview(data)
        return [view[e.start:e.start + e.size] for e in self.entries]

    def pack(self, parts, keep=False, tail_from=None):
        """Return (standalone table or None, packed data), rebuilding offsets and sizes.

        keep: every entry that fits stays at its original offset so unchanged data does not shift (crucial for
        the PGD install bundle and patch carry size). For external archives, the archive keeps its exact size
        (with optional tail_from repacking entries >= tail_from within self.size). For inline archives, any
        entry that grew past its original slot is appended at the end while all other entries stay in place."""
        if len(parts) != len(self.entries):
            raise ValueError("wrong archive entry count")
        header = bytearray(self.header)
        if keep and not self.external:
            if all(not len(p) or (e.start >= len(header) and len(p) <= -(-e.size // self.unit) * self.unit)
                   for e, p in zip(self.entries, parts)):
                data = bytearray(self.size)
                data[:len(header)] = header
                for i, (entry, part) in enumerate(zip(self.entries, parts)):
                    start = entry.start // self.unit if len(part) else 0
                    if len(part):
                        data[entry.start:entry.start + len(part)] = part
                    length = len(part) if entry.flags & 1 else (len(part) + self.unit - 1) // self.unit
                    p = self.table + i * 8
                    header[p:p + 3] = start.to_bytes(3, "big")
                    header[p + 3:p + 6] = length.to_bytes(3, "big")
                data[:len(header)] = header
                return None, data
            keep = False  # fallback to monotonic pack if an inline entry grew past its original slot
        data = bytearray(self.size) if keep else bytearray() if self.external else header
        repack_tail = (
            keep and tail_from is not None
            and any(len(p) > -(-e.size // self.unit) * self.unit
                    for e, p in zip(self.entries[tail_from:], parts[tail_from:]))
        )
        cursor = self.entries[tail_from].start if repack_tail else 0
        for i, (entry, part) in enumerate(zip(self.entries, parts)):
            if keep and repack_tail and i >= tail_from:
                if len(part):
                    end = cursor + -(-len(part) // self.unit) * self.unit
                    if end > self.size:
                        raise ValueError(f"entry {i}: tail overflow {end} > {self.size}")
                    start = cursor // self.unit
                    data[cursor:cursor + len(part)] = part
                    cursor = end
                else:
                    start = 0
            elif keep:
                room = -(-entry.size // self.unit) * self.unit
                if len(part) > room:
                    raise ValueError(f"entry {i}: {len(part)} bytes, its place holds {room}")
                start = entry.start // self.unit if len(part) else 0
                data[entry.start:entry.start + len(part)] = part
            else:
                start = len(data) // self.unit if len(part) else 0
                data.extend(part)
                data.extend(bytes(-len(data) % self.unit))
            length = len(part) if entry.flags & 1 else (len(part) + self.unit - 1) // self.unit
            if self.external and (start > 0x7FFFF or length > 0x1FFF):
                raise ValueError(f"entry {i} exceeds the game's packed RAM index")
            p = self.table + i * 8
            header[p:p + 3] = start.to_bytes(3, "big")
            header[p + 3:p + 6] = length.to_bytes(3, "big")
        if self.external:
            struct.pack_into("<I", header, 4, len(data) // self.unit)
            return header, data
        if header[:8] == MAGICS[1]:
            struct.pack_into("<II", header, 8, len(data) + 16, len(data))
        else:
            struct.pack_into("<II", header, 8, len(data), len(data) - 16)
            struct.pack_into("<I", header, 20, len(data) // self.unit)
        return None, data


def rebuild_nested(data):
    """Recursively pack inline archives. The parent restores its own alignment."""
    if data[:8] not in MAGICS:
        return data
    index = Index.read(data)
    parts = [rebuild_nested(part) for part in index.unpack(data)]
    return index.pack(parts)[1]


def rebuild_compressed(job):
    """One independent LZ chunk, including any tables inside its payload."""
    name, i, chunk = job
    try:
        key = lz.chunk_key(name, i)
        raw, seed = lz.decompress(chunk, key)
        return i, lz.compress(rebuild_nested(raw), key, seed)
    except ValueError as exc:
        raise ValueError(f"{name}[{i}]: {exc}") from exc


def rebuild(files, pool):
    """Repack USRDIR DATs in a filename -> data mapping. Return compressed counts."""
    master = Index.read(files["10.DAT"])
    slots = master.unpack(files["10.DAT"])
    counts = {}
    for slot, name in enumerate(EXTERNAL, start=4):
        index = Index.read(slots[slot], external=True)
        parts = index.unpack(files[name])
        jobs = []
        for i, part in enumerate(parts):
            if part[:8] == lz.MAGIC:
                jobs.append((name, i, bytes(part)))
            else:
                parts[i] = rebuild_nested(part)
        if jobs:
            counts[name] = len(jobs)
            for i, packed in pool.map(rebuild_compressed, jobs, chunksize=3):
                parts[i] = packed
        slots[slot], files[name] = index.pack(parts)
    files["10.DAT"] = master.pack([rebuild_nested(part) for part in slots])[1]
    return counts
