"""Rebuild the live text resources for a UMD boot (no install data)."""
import hashlib
import re
import struct
import tempfile
from pathlib import Path

import extract
import iso9660
import mariage_dat as dat
import mariage_lz as lz
import mariage_text as mt


def encode(text):
    return re.sub(r"\[(n|lf)\]", lambda m: "\0" if m[1] == "n" else "\n", text).encode()


def payload(row, text):
    original = row["jp"]
    for pattern in (r"\[(?:n|lf)\]", r"%[0-9]*[sd]"):
        if re.findall(pattern, original) != re.findall(pattern, text):
            raise ValueError(f"{row['id']}: changed controls or format arguments")
    return encode(text)


SPLIT = "[line]"  # a dialogue string that fills both lines of its box


def vm_payload(row, text):
    lines = [payload(row, line) for line in text.split(SPLIT)]
    if len(lines) > 2 or len(lines) == 2 and (row["box"] != "dialogue" or len(lines[0]) > 254):
        raise ValueError(f"{row['id']}: bad line split")
    return lines


# The add-line command (0x845c) fetches two arguments it never uses. Use their room to queue a second line:
# the byte before a string holds the distance to it, 0 in every original string. Each address with a relocated
# jump keeps a j or jal, so the module's relocation table stays valid.
QUEUE = 0x13b22c  # queue_line(window, &line)
TWO_LINES = {
    0x849c: (0x02002025, 0x02202025),  # move a0,s1        after the loop top at 0x8498: sw v0,0(sp)
    0x84a0: (0x0c04b65f, 0x0c000000 | QUEUE >> 2),
    0x84a4: (0x34050001, 0x03a02825),  # move a1,sp
    0x84a8: (0x02002025, 0x8fa40000),  # lw a0,0(sp)       the string just queued
    0x84ac: (0x0c04b65f, 0x08000000 | 0x84b4 >> 2),
    0x84b0: (0x34050002, 0x9085ffff),  # lbu a1,-1(a0)
    0x84b4: (0x02202025, 0x00851021),  # addu v0,a0,a1
    0x84b8: (0x0c04ec8b, 0x08000000 | 0x84c0 >> 2),
    0x84bc: (0x03a02825, 0x8fb0000c),  # lw s0,12(sp)
    0x84c0: (0x34020001, 0x14a0fff5),  # bnez a1,0x8498    v0 = second line
    0x84c4: (0x8fb0000c, 0x8fbf0014),  # lw ra,20(sp)
    0x84c8: (0x8fb10010, 0x34020001),  # li v0,1
    0x84cc: (0x8fbf0014, 0x8fb10010),  # lw s1,16(sp)
}
# The Status screen's header gives each button hint the room of its Japanese (docs/re/font.md, section 5). "Sacred Treasure
# Skill" takes 18 columns of 6 px: start its icon 101 px left of where the next hint's room begins instead of 54.
HINTS = {0x9e180: (0x3c044258, 0x3c0442ca)}  # lui a0,54.0f -> 101.0f


def pool(data, doc, texts, vm):
    base = doc["pool"]
    out = bytearray(data[:base])
    rows = doc["entries"]
    if not rows:
        return data
    out.extend(data[base:rows[0]["offset"]])
    for i, row in enumerate(rows):
        start = row["offset"]
        end = rows[i + 1]["offset"] if i + 1 < len(rows) else len(data)
        original = encode(row["jp"])
        if data[start:end].tobytes().rstrip(b"\0") != original:
            raise ValueError(f"{row['id']}: wrong source bytes")
        if vm:
            lines = vm_payload(row, texts[row["id"]])
            if len(lines) == 2:
                out.extend((0, len(lines[0]) + 1))  # TWO_LINES reads the byte before the string
        for p in row["ptr"]:
            if vm:
                off = (len(out) - base) // 2
                prev = mt.u32(data, p)
                if (prev & 0xfff) != 0x172 or base + 2 * ((prev >> 16) | (prev & 0xf000) << 4) != start:
                    raise ValueError(f"{row['id']}: wrong VM reference")
                struct.pack_into("<HH", out, p, 0x172 | (off >> 16) << 12, off & 65535)
            else:
                if mt.u32(data, p) != start:
                    raise ValueError(f"{row['id']}: wrong pointer")
                struct.pack_into("<I", out, p, len(out))
        out.extend(b"\0".join(lines) if vm else payload(row, texts[row["id"]]))
        if vm:
            out.extend(bytes(1 + (len(out) + 1) % 2))
        else:
            out.extend(bytes(end - start - len(original)))
    out.extend(bytes(-len(out) % 4))
    if vm:
        struct.pack_into("<II", out, 8, len(out), lz.checksum(out[20:]))
        check_vm(bytes(out), rows, texts)
    return out


def check_vm(data, rows, texts):
    """Every push instruction leads to its row's text, read the way the game reads it."""
    _, refs = mt.vm_refs(data)
    starts = {p: start for start, uses in refs.items() for p, _ in uses}
    if len(starts) != sum(len(r["ptr"]) for r in rows):
        raise ValueError("rewritten VM references disagree")
    for row in rows:
        for p in row["ptr"]:
            if mt.vm_lines(data, starts[p]) != vm_payload(row, texts[row["id"]]):
                raise ValueError(f"{row['id']}: disc readback mismatch")


def point(elf, row, to):
    """Every pointer of an executable string to its new offset. The text shares one 64 KB page, so of a HI16/LO16 pair
    only the low half changes and other code may keep using the high one."""
    page = lambda offset: (offset + 0x8000) >> 16
    if page(to) != page(row["offset"]):
        raise ValueError(f"{row['id']}: moved to another page")
    for p in row["ptr"]:
        if isinstance(p, int):
            struct.pack_into("<I", elf, mt.PH0 + p, to)
        else:
            struct.pack_into("<H", elf, mt.PH0 + p[1], to & 0xffff)


def patch_elf(doc, texts):
    elf = bytearray(extract.ELF.read_bytes())
    if hashlib.sha1(elf).hexdigest() != "a33cfaa0c03c62db34c0159387bd286485be28ac":
        raise ValueError("expected original v1.01 EBOOT.ELF")
    room, moved = [], []  # room: (start, end) left over in the slots
    for row in doc["entries"]:
        start = mt.PH0 + row["offset"]
        original = encode(row["jp"])
        raw = payload(row, texts[row["id"]])
        if elf[start:start + len(original) + 1] != original + b"\0":
            raise ValueError(f"{row['id']}: wrong ELF source")
        used = len(raw) + 1
        if len(raw) > len(original):
            moved.append((raw + b"\0", row))
            raw, used = b"", 0
        elf[start:start + len(original)] = raw.ljust(len(original), b"\0")
        room.append((start + used + -(start + used) % 4, start + len(original) + 1))
    for raw, row in sorted(moved, key=lambda m: (-len(m[0]), m[1]["offset"])):
        fits = [(b - a, a, b) for a, b in room if b - a >= len(raw)]
        if not fits or not row["ptr"]:
            raise ValueError(f"{row['id']}: no room to move it to")
        _, a, b = min(fits)
        room[room.index((a, b))] = (a + len(raw) + -len(raw) % 4, b)
        elf[a:a + len(raw)] = raw
        point(elf, row, a - mt.PH0)
    for row in doc["entries"]:
        raw = payload(row, texts[row["id"]]) + b"\0"
        for p in row["ptr"]:
            if isinstance(p, int):
                at = mt.u32(elf, mt.PH0 + p)
            else:
                hi, lo = (struct.unpack_from("<H", elf, mt.PH0 + a)[0] for a in p)
                at = (hi << 16) + (lo ^ 0x8000) - 0x8000
            if elf[mt.PH0 + at:mt.PH0 + at + len(raw)] != raw:
                raise ValueError(f"{row['id']}: executable readback mismatch")
    for address, (old, new) in (TWO_LINES | HINTS).items():
        if struct.unpack_from("<I", elf, mt.PH0 + address)[0] != old:
            raise ValueError(f"unexpected code at {address:#x}")
        struct.pack_into("<I", elf, mt.PH0 + address, new)
    return bytes(elf)


def executable(doc, texts):
    import pyeboot
    elf = patch_elf(doc, texts)
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp, "game.elf"), Path(tmp, "game.bin")
        src.write_bytes(elf)
        pyeboot.sign(str(src), str(dst), "1")
        signed = dst.read_bytes()
        if not signed.startswith(b"~PSP"):
            raise ValueError("signing failed")
        return signed


def fonts(files):
    """The full-width and half-width font leaves (10.DAT[1][0..1])."""
    slot = dat.Index.read(files["10.DAT"]).unpack(files["10.DAT"])[1]
    return [bytes(part) for part in dat.Index.read(slot).unpack(slot)[:2]]


def replace_font(pack, old, new):
    index = dat.Index.read(pack)
    parts = index.unpack(pack)
    if parts[0] != old or len(new) != len(old):
        raise ValueError("unexpected font leaf")
    new = bytearray(new)
    struct.pack_into("<I", new, 12, lz.checksum(new[16:]))
    parts[0] = new
    return index.pack(parts)[1]


def archives(files, docs, texts, font=None, art=False):
    master = dat.Index.read(files["10.DAT"])
    slots = master.unpack(files["10.DAT"])
    indexes = {}
    parts = {}
    for n in (0, 2, 3):
        indexes[n] = dat.Index.read(slots[4 + n], external=True)
        parts[n] = indexes[n].unpack(files[dat.EXTERNAL[n]])
    for i, part in enumerate(parts[0]):
        if part[:8] != lz.MAGIC:
            continue
        key = lz.chunk_key("00.DAT", i)
        raw, seed = lz.decompress(part, key)
        new = pool(memoryview(raw), docs[f"vm{i:03}"], texts, True)
        parts[0][i] = lz.compress(bytes(new), key, seed)

    def edit(part, path, doc, stride, fields, name):
        if path:
            pack = dat.Index.read(part)
            children = pack.unpack(part)
            i = path[0]
            children[i] = edit(children[i], path[1:], doc, stride, fields, name)
            return pack.pack(children)[1]
        new = pool(part, doc, texts, False)
        _, spans = mt.table_spans(bytes(new), name, stride, fields)
        for span, row in zip(spans, doc["entries"], strict=True):
            if span.ptr != row["ptr"] or new[span.start:span.end] != encode(texts[row["id"]]):
                raise ValueError(f"{row['id']}: table readback mismatch")
        return new

    for name, paths, stride, fields in mt.tables():
        for n, i, *path in paths:
            source = slots if n == 10 else parts[n]
            source[i] = edit(source[i], path, docs[name], stride, fields, name)
    if font:
        old = fonts(files)[0]
        slots[1] = replace_font(slots[1], old, font)
        parts[2][0] = replace_font(parts[2][0], old, font)
    if art:
        import gfx
        for (n, i), changes in gfx.edits(files).items():
            if n == 10:
                slots[i] = gfx.patch(slots[i], changes)
            else:
                if n not in parts:
                    indexes[n] = dat.Index.read(slots[4 + n], external=True)
                    parts[n] = indexes[n].unpack(files[dat.EXTERNAL[n]])
                parts[n][i] = gfx.patch_packed(dat.EXTERNAL[n], i, parts[n][i], changes)
        parts[0][gfx.ICON_SLOT] = gfx.patch_icons(parts[0][gfx.ICON_SLOT])
    result = {}
    for n, index in indexes.items():
        slots[4 + n], result[dat.EXTERNAL[n]] = index.pack(parts[n])
    if art:
        import opmovie
        result[opmovie.MOVIE] = opmovie.build(files[opmovie.MOVIE])
    result["10.DAT"] = master.pack(slots)[1]
    return {"/PSP_GAME/USRDIR/" + k: v for k, v in result.items()}


def build(out, docs, texts, font=None, art=False):
    """font: the full-width font leaf; art: put the redrawn graphics in too."""
    if out.resolve() == extract.ISO.resolve() or (out.exists() and out.samefile(extract.ISO)):
        raise ValueError("refusing to overwrite the source disc")
    files = extract.read_disc()
    sfo = bytearray(files["PARAM.SFO"])
    title, = docs["title"]["entries"]
    span = mt.title_span(sfo)
    raw = payload(title, texts[title["id"]]) + b"\0"
    if len(raw) > 128:
        raise ValueError("XMB title overflow")
    sfo[span.start:span.start + 128] = raw.ljust(128, b"\0")
    struct.pack_into("<I", sfo, span.ptr[0] - 8, len(raw))
    mt.title_span(sfo)
    changes = archives(files, docs, texts, font, art)
    if art:
        import gfx
        changes["/PSP_GAME/ICON0.PNG"] = (gfx.ICONS / "icon_game.png").read_bytes()
    changes["/PSP_GAME/PARAM.SFO"] = sfo
    changes["/PSP_GAME/SYSDIR/EBOOT.BIN"] = executable(docs["system"], texts)
    out.parent.mkdir(parents=True, exist_ok=True)
    iso9660.patch(extract.ISO, out, changes)
    return hashlib.sha256(changes["/PSP_GAME/SYSDIR/EBOOT.BIN"]).hexdigest()


def verify(iso, docs, texts, scan=None):
    """Follow the actual disc indexes back to each pool and compare by pointer site."""
    files = {}
    with iso.open("rb") as f:
        for path, sector, size, _ in iso9660.listing(f):
            name = path.split("/")[-1]
            if (path in ("/PSP_GAME/PARAM.SFO", "/PSP_GAME/SYSDIR/EBOOT.BIN")
                    or path == "/PSP_GAME/USRDIR/" + name and name in {"00.DAT", "02.DAT", "03.DAT", "10.DAT"}):
                f.seek(2048 * sector)
                files[name] = f.read(size)
    sfo = files["PARAM.SFO"]
    span = mt.title_span(sfo)
    title, = docs["title"]["entries"]
    if sfo[span.start:span.end] != encode(texts[title["id"]]):
        raise ValueError("XMB title readback mismatch")
    if scan:
        scan("PARAM.SFO", sfo)
    master = files["10.DAT"]
    slots = dat.Index.read(master).unpack(master)
    parts = {10: slots}
    for n in (0, 2, 3):
        parts[n] = dat.Index.read(slots[4+n], external=True).unpack(files[dat.EXTERNAL[n]])
    seen = set()

    def check(name, data, spans):
        if scan:
            scan(name, data)
        for span, row in zip(spans, docs[name]["entries"], strict=True):
            if span.ptr != row["ptr"] or data[span.start:span.end] != encode(texts[row["id"]]):
                raise ValueError(f"{row['id']}: disc readback mismatch")
        seen.add(name)

    for i, part in enumerate(parts[0]):
        if part[:8] == lz.MAGIC:
            raw, _ = lz.decompress(part, lz.chunk_key("00.DAT", i))
            name = f"vm{i:03}"
            if scan:
                scan(name, raw)
            check_vm(raw, docs[name]["entries"], texts)
            seen.add(name)
    for name, paths, stride, fields in mt.tables():
        for n, i, *path in paths:
            leaf = parts[n][i]
            for j in path:
                leaf = dat.Index.read(leaf).unpack(leaf)[j]
            check(name, leaf, mt.table_spans(bytes(leaf), name, stride, fields)[1])
    if seen != set(docs) - {"system", "title"}:
        raise ValueError("incomplete pool inventory")
    print(f"verified {len(seen)} logical pools, including all mirrored copies, and PARAM.SFO")
    return hashlib.sha256(files["EBOOT.BIN"]).hexdigest()
