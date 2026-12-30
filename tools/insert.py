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
        out.extend(payload(row, texts[row["id"]]))
        if vm:
            out.extend(bytes(1 + (len(out) + 1) % 2))
        else:
            out.extend(bytes(end - start - len(original)))
    out.extend(bytes(-len(out) % 4))
    if vm:
        struct.pack_into("<II", out, 8, len(out), lz.checksum(out[20:]))
        _, spans = mt.vm_spans(bytes(out))
        if [s.ptr for s in spans] != [r["ptr"] for r in rows]:
            raise ValueError("rewritten VM references disagree")
    return out


def patch_elf(doc, texts):
    elf = bytearray(extract.ELF.read_bytes())
    if hashlib.sha1(elf).hexdigest() != "a33cfaa0c03c62db34c0159387bd286485be28ac":
        raise ValueError("expected original v1.01 EBOOT.ELF")
    for row in doc["entries"]:
        start = mt.PH0 + row["offset"]
        original = encode(row["jp"])
        raw = payload(row, texts[row["id"]])
        if elf[start:start + len(original) + 1] != original + b"\0" or len(raw) > len(original):
            raise ValueError(f"{row['id']}: wrong ELF source or slot overflow")
        elf[start:start + len(original)] = raw.ljust(len(original), b"\0")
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


def archives(files, docs, texts):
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
    result = {}
    for n, index in indexes.items():
        slots[4 + n], result[dat.EXTERNAL[n]] = index.pack(parts[n])
    result["10.DAT"] = master.pack(slots)[1]
    return {"/PSP_GAME/USRDIR/" + k: v for k, v in result.items()}


def build(out, docs, texts):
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
    changes = archives(files, docs, texts)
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
            check(f"vm{i:03}", raw, mt.vm_spans(raw)[1])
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
