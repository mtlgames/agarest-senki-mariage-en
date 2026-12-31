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
import pgd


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
# Header button hints give each label the room of its Japanese (docs/re/font.md, section 5).
# - 0x9e180: "Sacred Treasure Skill" (18 cols of 6 px) starts 101 px left of the next hint instead of 54.
# - 0x9e738/0x9e800: Character View "Rotate" (6 cols = 36 px) collided with the Square+Zoom icon at 24 px;
#   widen the per-label slot 24->36 px (2.0f->3.0f) and shift the strip left by 24 px (-55.0f->-79.0f).
# - 0x9f208/0x9f244 & 0x9f388/0x9f3c4: "Select" (6 cols = 36 px) had 30 px before "Next"; shift left 11 px.
# - 0x9f59c/0x9f5e4: "Details" (7 cols = 42 px) had 33 px before "Back"; shift left 16 px.
HINTS = {
    0x9e180: (0x3c044258, 0x3c0442ca),  # lui a0,54.0f -> 101.0f
    0x9e738: (0x3c08c25c, 0x3c08c29e),  # lui t0,-55.0f -> -79.0f
    0x9e800: (0x3c044000, 0x3c044040),  # lui a0,2.0f -> 3.0f (36.0f per label)
    0x9f208: (0x3c0542f6, 0x3c0542e0),  # lui a1,123.0f -> 112.0f (Select icon, Mother Skill)
    0x9f244: (0x3c05430b, 0x3c054300),  # lui a1,139.0f -> 128.0f (Select text, Mother Skill)
    0x9f388: (0x3c0542f6, 0x3c0542e0),  # lui a1,123.0f -> 112.0f (Select icon, Father Skill)
    0x9f3c4: (0x3c05430b, 0x3c054300),  # lui a1,139.0f -> 128.0f (Select text, Father Skill)
    0x9f59c: (0x3c05430e, 0x3c0542fc),  # lui a1,142.0f -> 126.0f (Details icon)
    0x9f5e4: (0x3c05431f, 0x3c05430f),  # lui a1,159.0f -> 143.0f (Details text)
}
# Cafe Talk list (0x17b79c, 0x17ba60): pass per_char_buf=0 so 0x136bd0 uses whole-string blit (0x101ce8),
# eliminating vertical quad seams on squeezed 12-column town speaker names.
TALK_LIST = {
    0x17ba1c: (0xafa5000c, 0xafa0000c),  # sw a1,0xc(sp) -> sw zero,0xc(sp)
    0x17bb44: (0xafa5000c, 0xafa0000c),  # sw a1,0xc(sp) -> sw zero,0xc(sp)
}
CODE_PATCHES = TWO_LINES | HINTS | TALK_LIST

# Tutorial page highlight colors (02.DAT[1][0], 256 x u32 at record+0x18, indexed by char index excluding [n]).
# Colors are 0x00BBGGRR, matching the original Japanese highlights on every page.
_CYAN, _ORANGE, _PINK, _PURPLE, _GREEN, _RED = 0x00ccff00, 0x0000c0ff, 0x00cc66ff, 0x00ff00cc, 0x0000ff00, 0x000033ff
TUTORIAL_COLORS = {
    "tutorial_005a70": [(_CYAN, "About Turn Order"), (_PINK, "What you do decides your"),
                        (_PINK, "next turn: stronger"), (_PINK, "skills delay it more.")],
    "tutorial_005c65": [(_CYAN, "About Battle Commands"), (_ORANGE, "<Attack>"), (_ORANGE, "<Skill>")],
    "tutorial_005db6": [(_ORANGE, "<Item>"), (_ORANGE, "<Guard>"), (_ORANGE, "<Escape>")],
    "tutorial_005f6c": [(_CYAN, "About Number Colors"), (_PURPLE, "Purple"), (_ORANGE, "Orange"), (_GREEN, "Green")],
    "tutorial_006106": [(_CYAN, "About Roles"), (_PINK, "A Role's effects work"), (_PINK, "only while it is assigned.")],
    "tutorial_00628f": [(_ORANGE, "<Attacker>"), (_ORANGE, "<Defender>")],
    "tutorial_006466": [(_ORANGE, "<Supporter>"), (_ORANGE, "<Conductor>")],
    "tutorial_006655": [(_CYAN, "About Link Skills"), (_PINK, "Each one who joins in"), (_PINK, "pays MP.")],
    "tutorial_006861": [(_PINK, "A Link with the Hero in"), (_PINK, "it raises affection with"),
                        (_PINK, "the heroines who joined.")],
    "tutorial_0069f4": [(_CYAN, "About Sacred Treasure Skills"), (_PINK, "They cost GP.")],
    "tutorial_006b6d": [(_PINK, "Special Attacks are"), (_PINK, "powerful Sacred"), (_PINK, "Treasure Skills."),
                        (_PINK, "Each user pays GP."), (_PINK, "Only heroines who take part"), (_PINK, "gain affection.")],
    "tutorial_006da6": [(_CYAN, "About the Rite of Unification")],
    "tutorial_006fde": [(_PINK, "Press up or down to"), (_PINK, "aim your Sacred"), (_PINK, "Treasure's power."),
                        (_PINK, "Press O to confirm."), (_PINK, "and gains an"), (_PINK, "extra stage in battle.")],
    "tutorial_00721f": [(_CYAN, "About Town Facilities"), (_ORANGE, "<Inn>"),
                        (_PINK, "talk to raise her"), (_PINK, "affection.")],
    "tutorial_00740c": [(_ORANGE, "<Shop>"), (_ORANGE, "<Temple>"), (_PINK, "with G"), (_PINK, "and materials")],
    "tutorial_0075cc": [(_ORANGE, "<Guild>"), (_ORANGE, "<Cafe>")],
    "tutorial_00774c": [(_CYAN, "About Innerwear"), (_PINK, "Worn, it alters"),
                        (_PINK, "element resistance"), (_PINK, "or triggers skills.")],
    "tutorial_007962": [(_CYAN, "About Elements"), (_PINK, "Higher means more resistance.")],
    "tutorial_007b66": [(_GREEN, "up"), (_RED, "down"), (_ORANGE, "<Quick Tip>"),
                        (_PINK, "Pick Innerwear and"), (_PINK, "Roles to counter enemy attacks"),
                        (_PINK, "and exploit their weaknesses.")],
    "tutorial_007d7f": [],
    "tutorial_007fc8": [(_CYAN, "About Traps"), (_PINK, "Once set, a trap"), (_PINK, "triggers on a set condition.")],
    "tutorial_00818c": [(_PINK, "enemies may set"), (_PINK, "traps as well.")],
}


def expected_tutorial_colors(row, text):
    """256-entry per-character highlight color table for a translated tutorial page, or None if not English."""
    shown = "[n]".join("" if line == " " else line for line in text.split("[n]"))
    if shown != row.get("en"):
        return None  # marker or untouched Japanese build
    colors = [0] * 256
    flat = "".join(text.split("[n]"))
    if len(flat) > 256:
        raise ValueError(f"{row['id']}: tutorial text exceeds 256-char color table ({len(flat)})")
    pos = 0
    for color, phrase in TUTORIAL_COLORS[row["id"]]:
        at = flat.find(phrase, pos)
        if at < 0:
            at = flat.find(phrase)
        if at < 0:
            raise ValueError(f"{row['id']}: tutorial highlight phrase not found: {phrase!r}")
        for k in range(at, at + len(phrase)):
            colors[k] = color
        pos = at + len(phrase)
    return colors


def patch_tutorial_colors(data, doc, texts):
    """Rewrite the 256-entry per-character highlight color table of each tutorial page in 02.DAT[1][0]."""
    for i, row in enumerate(doc["entries"]):
        colors = expected_tutorial_colors(row, texts[row["id"]])
        if colors is None:
            continue
        rec = 0x60 + i * 0x418
        if mt.u32(data, rec) == 0:
            raise ValueError(f"{row['id']}: missing tutorial record pointer")
        struct.pack_into("<256I", data, rec + 0x18, *colors)


def pool(data, doc, texts, vm, dedup=False, sort_key=None, tight=False):
    base = doc["pool"]
    out = bytearray(data[:base])
    rows = doc["entries"]
    if not rows:
        return data
    out.extend(data[base:rows[0]["offset"]])
    if vm and dedup:
        groups = {}
        for i, row in enumerate(rows):
            start = row["offset"]
            end = rows[i + 1]["offset"] if i + 1 < len(rows) else len(data)
            original = encode(row["jp"])
            if data[start:end].tobytes().rstrip(b"\0") != original:
                raise ValueError(f"{row['id']}: wrong source bytes")
            for p in row["ptr"]:
                prev = mt.u32(data, p)
                if (prev & 0xfff) != 0x172 or base + 2 * ((prev >> 16) | (prev & 0xf000) << 4) != start:
                    raise ValueError(f"{row['id']}: wrong VM reference")
            lines = tuple(vm_payload(row, texts[row["id"]]))
            groups.setdefault(lines, []).append(row)
        items = list(groups.items())
        if sort_key is not None:
            items.sort(key=lambda kv: sort_key(kv[0]))
        for lines, group_rows in items:
            if len(lines) == 2:
                out.extend((0, len(lines[0]) + 1))  # TWO_LINES reads the byte before the string
            pos = len(out)
            out.extend(b"\0".join(lines))
            out.extend(bytes(1 + (len(out) + 1) % 2))
            off = (pos - base) // 2
            for row in group_rows:
                for p in row["ptr"]:
                    struct.pack_into("<HH", out, p, 0x172 | (off >> 16) << 12, off & 65535)
    else:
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
                out.extend(b"\0" if tight else bytes(end - start - len(original)))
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


def patch_elf(doc, texts, writes=None):
    orig = extract.ELF.read_bytes()
    elf = bytearray(orig)
    if hashlib.sha1(elf).hexdigest() != "a33cfaa0c03c62db34c0159387bd286485be28ac":
        raise ValueError("expected original v1.01 EBOOT.ELF")
    room, moved, touched_slots, ptr_writes = [], [], [], []  # room: (start, end) left over in the slots
    for row in doc["entries"]:
        start = mt.PH0 + row["offset"]
        original = encode(row["jp"])
        raw = payload(row, texts[row["id"]])
        if elf[start:start + len(original) + 1] != original + b"\0":
            raise ValueError(f"{row['id']}: wrong ELF source")
        used = len(raw) + 2  # keep at least two NULs: help-bar strings use double-NUL line-2 terminators
        if len(raw) > len(original):
            moved.append((raw + b"\0\0", row))
            raw, used = b"", 0
        elf[start:start + len(original)] = raw.ljust(len(original), b"\0")
        touched_slots.append((start, start + len(original) + 1, f"str:{row['id']}"))
        free_start = start + used + -(start + used) % 4
        if free_start < start + len(original) + 1:
            room.append((free_start, start + len(original) + 1))
    for raw, row in sorted(moved, key=lambda m: (-len(m[0]), m[1]["offset"])):
        fits = [(b - a, a, b) for a, b in room if b - a >= len(raw)]
        if not fits or not row["ptr"]:
            raise ValueError(f"{row['id']}: no room to move it to")
        _, a, b = min(fits)
        room[room.index((a, b))] = (a + len(raw) + -len(raw) % 4, b)
        elf[a:a + len(raw)] = raw
        point(elf, row, a - mt.PH0)
        for p in row["ptr"]:
            if isinstance(p, int):
                ptr_writes.append((mt.PH0 + p, mt.PH0 + p + 4, f"ptr:{row['id']}"))
            else:
                ptr_writes.append((mt.PH0 + p[1], mt.PH0 + p[1] + 2, f"lo16:{row['id']}"))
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
    hook_writes = []
    for address, (old, new) in CODE_PATCHES.items():
        if struct.unpack_from("<I", elf, mt.PH0 + address)[0] != old:
            raise ValueError(f"unexpected code at {address:#x}")
        struct.pack_into("<I", elf, mt.PH0 + address, new)
        hook_writes.append((mt.PH0 + address, mt.PH0 + address + 4, f"code:{address:#x}"))
    if writes is not None:
        seen = set()
        for lo, hi, label in sorted(touched_slots + ptr_writes + hook_writes):
            if (lo, hi) not in seen and orig[lo:hi] != elf[lo:hi]:
                seen.add((lo, hi))
                writes.append(f"{lo:X} {orig[lo:hi].hex()} {bytes(elf[lo:hi]).hex()} {label}")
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
        doc = docs[f"vm{i:03}"]
        new = bytes(pool(memoryview(raw), doc, texts, True, dedup=True))
        if new != raw:
            comp = lz.compress(new, key, seed, optimal=True)
            room = -(-indexes[0].entries[i].size // indexes[0].unit) * indexes[0].unit
            if len(comp) > room:
                for sk in (lambda ls: ls, lambda ls: b"".join(ls)[::-1]):
                    alt = bytes(pool(memoryview(raw), doc, texts, True, dedup=True, sort_key=sk))
                    cand = lz.compress(alt, key, seed, optimal=True)
                    if len(cand) < len(comp):
                        comp = cand
            parts[0][i] = comp

    def edit(part, path, doc, stride, fields, name):
        if path:
            pack = dat.Index.read(part)
            children = pack.unpack(part)
            i = path[0]
            children[i] = edit(children[i], path[1:], doc, stride, fields, name)
            return pack.pack(children, keep=True)[1]
        new = pool(part, doc, texts, False)
        if len(new) > len(part):
            alt = pool(part, doc, texts, False, tight=True)
            if len(alt) < len(new):
                new = alt
        if name == "tutorial":
            patch_tutorial_colors(new, doc, texts)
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
        tail_from = 70 if n == 0 else None  # keep 00.DAT[0..69] BGM at original offsets; repack modified tail 70..620
        slots[4 + n], result[dat.EXTERNAL[n]] = index.pack(parts[n], keep=True, tail_from=tail_from)
    if art:
        import opmovie
        result[opmovie.MOVIE] = opmovie.build(files[opmovie.MOVIE])
    result["10.DAT"] = master.pack(slots)[1]
    return {"/PSP_GAME/USRDIR/" + k: v for k, v in result.items()}


INSTALL = "/PSP_GAME/INSDIR/GAME.DAT"


def installed(files, changes):
    """What Data Install puts on the memory stick: 00.DAT..03.DAT end to end, as they are on the built disc."""
    return b"".join(changes.get("/PSP_GAME/USRDIR/" + name, files[name]) for name in dat.EXTERNAL[:4])


def install_bundle(files, changes):
    with extract.ISO.open("rb") as f:
        sector, size = next((s, n) for path, s, n, _ in iso9660.listing(f) if path == INSTALL)
        f.seek(2048 * sector)
        orig = f.read(size)
    new = pgd.build(orig[:0x90], installed(files, changes), orig_bundle=orig)
    if len(new) != size:
        raise ValueError("install bundle changed size")
    return new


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
        changes["/PSP_GAME/INSDIR/ICON0.PNG"] = (gfx.ICONS / "icon_install.png").read_bytes()
    changes[INSTALL] = install_bundle(files, changes)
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
            if (path in ("/PSP_GAME/PARAM.SFO", "/PSP_GAME/SYSDIR/EBOOT.BIN", INSTALL)
                    or path == "/PSP_GAME/USRDIR/" + name and name in {*dat.EXTERNAL[:4], "10.DAT"}):
                f.seek(2048 * sector)
                files[name] = f.read(size)
    bundle = files["GAME.DAT"]
    head = pgd.parse(bundle[:0x90])
    plain = b"".join(files[n] for n in dat.EXTERNAL[:4])
    step = 1 << 24
    if head.data_size != len(plain) or any(
            pgd.cipher(bundle[head.data_offset + at:head.data_offset + at + len(plain[at:at + step])],
                       head.key, (at >> 4) + 1) != plain[at:at + step] for at in range(0, len(plain), step)):
        raise ValueError("the install bundle is not the disc's archives")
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
