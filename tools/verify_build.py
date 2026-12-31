"""Phase 7 build verification: ROM-level romdiff, code-hook branch audit, relocated ELF string audit,
archive leaf diff, leftover-Japanese scan, box gate, polish check, and graphics readback.

    python -X utf8 tools/verify_build.py [ISO]
"""
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import cells
import english
import extract
import gfx
import insert
import iso9660
import mariage_dat as dat
import mariage_lz as lz
import mariage_text as mt
import markers
import opmovie
import pgd
from skill import SCRIPTS

ISO_DEFAULT = ROOT / "build/agarest_mariage_en.iso"
OUT = ROOT / "work/qa/phase7"


def decrypt_eboot(signed_bytes):
    """Decrypt signed ~PSP EBOOT.BIN with pyeboot (silencing its C stdout)."""
    import pyeboot
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp, "eboot.bin"), Path(tmp, "eboot.elf")
        src.write_bytes(signed_bytes)
        devnull = os.open(os.devnull, os.O_WRONLY)
        saved = os.dup(1)
        try:
            os.dup2(devnull, 1)
            pyeboot.decrypt(str(src), str(dst))
        finally:
            os.dup2(saved, 1)
            os.close(saved)
            os.close(devnull)
        return dst.read_bytes()


def check_eboot_romdiff(iso_files, docs, texts):
    """Verify patched EBOOT.ELF with romdiff.py --writes and (when iso_files given) confirm EBOOT.BIN decrypts to it."""
    OUT.mkdir(parents=True, exist_ok=True)
    writes = []
    patched = insert.patch_elf(docs["system"], texts, writes=writes)
    if iso_files is not None:
        actual = decrypt_eboot(iso_files["/PSP_GAME/SYSDIR/EBOOT.BIN"])
        if actual != patched:
            raise ValueError("decrypted EBOOT.BIN on disc does not match insert.patch_elf()")
        if iso_files["/PSP_GAME/SYSDIR/EBOOT.BIN"][:4] == b"\x7fELF":
            raise ValueError("EBOOT.BIN on disc is a plain ELF, not signed ~PSP")
    patched_path = OUT / "patched.elf"
    writes_path = ROOT / "build/eboot_writes.txt"
    writes_path.parent.mkdir(parents=True, exist_ok=True)
    patched_path.write_bytes(patched)
    writes_path.write_text("\n".join(writes) + "\n", encoding="utf-8", newline="\n")
    res = subprocess.run(
        [sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "romdiff.py"),
         str(extract.ELF), str(patched_path), "--writes", str(writes_path)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if res.returncode:
        raise ValueError(f"romdiff.py failed on EBOOT.ELF:\n{res.stdout}\n{res.stderr}")
    return patched, len(writes)


def check_code_hooks():
    """Assert no branch or jump within +-4 KB lands strictly inside any multi-instruction code hook."""
    elf = extract.ELF.read_bytes()
    addrs = sorted(insert.CODE_PATCHES)
    spans = []
    for a in addrs:
        if spans and a == spans[-1][1]:
            spans[-1] = (spans[-1][0], a + 4)
        else:
            spans.append((a, a + 4))
    text_end = 0x17cab4
    for lo, hi in spans:
        if hi - lo <= 4:
            continue  # single-instruction patch has no interior target
        scan_lo = max(0, lo - 4096)
        scan_hi = min(text_end, hi + 4096)
        for pc in range(scan_lo, scan_hi, 4):
            w = struct.unpack_from("<I", elf, mt.PH0 + pc)[0]
            op = w >> 26
            target = None
            if op in (2, 3):  # j / jal
                target = (w & 0x03ffffff) << 2
            elif op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or (op == 17 and ((w >> 21) & 31) == 8):
                imm = (w & 0xffff) - ((w & 0x8000) << 1)
                target = pc + 4 + (imm << 2)
            if target is not None and lo < target < hi and not (lo <= pc < hi):
                raise ValueError(f"branch at {pc:#x} targets interior of hook {lo:#x}..{hi:#x} ({target:#x})")


def check_relocated_strings(docs, texts, patched_elf):
    """Assert every ELF relocation targeting a vacated string address was updated to a valid new address."""
    orig = extract.ELF.read_bytes()
    vacated = set()
    for row in docs["system"]["entries"]:
        raw = insert.payload(row, texts[row["id"]])
        if len(raw) > len(insert.encode(row["jp"])):
            vacated.add(row["offset"])
    if not vacated:
        return 0
    # Parse PH[2] PRX relocations (file 0x19da88, size 0x5f470 -> 48,782 entries)
    e_phoff = struct.unpack_from("<I", orig, 28)[0]
    e_phentsize, e_phnum = struct.unpack_from("<HH", orig, 42)
    rel_off = rel_sz = 0
    for i in range(e_phnum):
        p_type, p_offset, _, _, p_filesz = struct.unpack_from("<5I", orig, e_phoff + i * e_phentsize)
        if p_type == 0x700000a0:
            rel_off, rel_sz = p_offset, p_filesz
            break
    assert rel_sz > 0
    hi_orig = hi_new = None
    stale = []
    for pos in range(rel_off, rel_off + rel_sz, 8):
        r_offset, r_info = struct.unpack_from("<II", orig, pos)
        r_type = r_info & 0xff
        of_base = (r_info >> 8) & 0xff
        addr_base = (r_info >> 16) & 0xff
        if of_base != 0 or addr_base != 0:
            continue  # only PH[0] -> PH[0]
        if r_type == 2:  # R_MIPS_32
            o_val = struct.unpack_from("<I", orig, mt.PH0 + r_offset)[0]
            n_val = struct.unpack_from("<I", patched_elf, mt.PH0 + r_offset)[0]
            if o_val in vacated and n_val == o_val:
                stale.append((r_offset, o_val, "R_MIPS_32"))
        elif r_type == 5:  # R_MIPS_HI16
            hi_orig = struct.unpack_from("<H", orig, mt.PH0 + r_offset)[0]
            hi_new = struct.unpack_from("<H", patched_elf, mt.PH0 + r_offset)[0]
        elif r_type == 6 and hi_orig is not None:  # R_MIPS_LO16
            o_lo = struct.unpack_from("<H", orig, mt.PH0 + r_offset)[0]
            n_lo = struct.unpack_from("<H", patched_elf, mt.PH0 + r_offset)[0]
            o_target = (hi_orig << 16) + (o_lo ^ 0x8000) - 0x8000
            n_target = (hi_new << 16) + (n_lo ^ 0x8000) - 0x8000
            if o_target in vacated and n_target == o_target:
                stale.append((r_offset, o_target, "HI16/LO16"))
    if stale:
        raise ValueError(f"stale references to vacated ELF strings: {stale[:10]}")
    return len(vacated)


def read_iso_map(path):
    out = {}
    with path.open("rb") as f:
        for p, lba, size, _ in iso9660.listing(f):
            f.seek(2048 * lba)
            out[p] = f.read(size)
    return out


def check_leaves(orig_iso, new_iso):
    """Compare disc files and archive leaves against the original ISO; fail on any unexpected change."""
    allowed_iso = {
        "/PSP_GAME/PARAM.SFO",
        "/PSP_GAME/ICON0.PNG",
        "/PSP_GAME/INSDIR/ICON0.PNG",
        "/PSP_GAME/INSDIR/GAME.DAT",
        "/PSP_GAME/SYSDIR/EBOOT.BIN",
        "/PSP_GAME/USRDIR/10.DAT",
        "/PSP_GAME/USRDIR/00.DAT",
        "/PSP_GAME/USRDIR/01.DAT",
        "/PSP_GAME/USRDIR/02.DAT",
        "/PSP_GAME/USRDIR/03.DAT",
        "/PSP_GAME/USRDIR/08.DAT",
    }
    if set(orig_iso) != set(new_iso):
        raise ValueError("ISO file inventory changed")
    for path in sorted(orig_iso):
        if path not in allowed_iso and orig_iso[path] != new_iso[path]:
            raise ValueError(f"unexpected ISO file modified: {path}")

    # Check icons and opening movie readback
    if new_iso["/PSP_GAME/ICON0.PNG"] != (gfx.ICONS / "icon_game.png").read_bytes():
        raise ValueError("ICON0.PNG mismatch on disc")
    if new_iso["/PSP_GAME/INSDIR/ICON0.PNG"] != (gfx.ICONS / "icon_install.png").read_bytes():
        raise ValueError("INSDIR/ICON0.PNG mismatch on disc")
    if new_iso["/PSP_GAME/USRDIR/" + opmovie.MOVIE] != opmovie.target(orig_iso["/PSP_GAME/USRDIR/" + opmovie.MOVIE]).read_bytes():
        raise ValueError("08.DAT opening movie mismatch on disc")

    # Build set of allowed (archive_num, slot) leaves
    orig_usr = {k.split("/")[-1]: v for k, v in orig_iso.items() if k.startswith("/PSP_GAME/USRDIR/")}
    new_usr = {k.split("/")[-1]: v for k, v in new_iso.items() if k.startswith("/PSP_GAME/USRDIR/")}
    allowed_slots = {
        (10, 1), (10, 4), (10, 5), (10, 6), (10, 7), (10, 13),
        (0, gfx.ICON_SLOT),
        (2, 0),
    }
    # All VM script slots in 00.DAT
    orig_master = dat.Index.read(orig_usr["10.DAT"]).unpack(orig_usr["10.DAT"])
    new_master = dat.Index.read(new_usr["10.DAT"]).unpack(new_usr["10.DAT"])
    if len(orig_master) != len(new_master):
        raise ValueError("10.DAT slot count changed")
    for slot_i in range(len(orig_master)):
        if (10, slot_i) not in allowed_slots and bytes(orig_master[slot_i]) != bytes(new_master[slot_i]):
            raise ValueError(f"unexpected 10.DAT[{slot_i}] modified")

    # Add table and graphics slots
    for _, paths, _, _ in mt.tables():
        for n, i, *_ in paths:
            allowed_slots.add((n, i))
    index = json.loads(gfx.INDEX.read_text(encoding="utf-8"))
    for key in gfx.drawn():
        for n, i, *_ in index[key]["places"]:
            allowed_slots.add((n, i))

    new_ext_parts = {}
    for n in (0, 1, 2, 3):
        name = dat.EXTERNAL[n]
        o_idx = dat.Index.read(orig_master[4 + n], external=True)
        n_idx = dat.Index.read(new_master[4 + n], external=True)
        if len(o_idx.entries) != len(n_idx.entries) or o_idx.size != n_idx.size:
            raise ValueError(f"{name}: entry count or archive size changed")
        o_parts = o_idx.unpack(orig_usr[name])
        n_parts = n_idx.unpack(new_usr[name])
        new_ext_parts[n] = n_parts
        changed = 0
        for i, (op, np_) in enumerate(zip(o_parts, n_parts)):
            if n == 0 and op[:8] == lz.MAGIC:
                allowed_slots.add((0, i))
            if bytes(op) != bytes(np_):
                if (n, i) not in allowed_slots:
                    raise ValueError(f"unexpected leaf modified: {name}[{i}]")
                changed += 1
        print(f"leaf check {name}: {len(o_parts)} slots, {changed} changed (all allowed)")

    # Verify PGD header mac80, block-table MAC, and every per-block MAC (insert.verify checks plaintext decryption)
    n_blocks = pgd.verify_macs(new_iso["/PSP_GAME/INSDIR/GAME.DAT"])
    print(f"PGD MAC check INSDIR/GAME.DAT: mac80, table MAC, and {n_blocks:,} block MACs ok")
    return {10: new_master, **new_ext_parts}


def check_tutorial_colors(new_parts, docs, texts):
    """Read back every tutorial page's 256-entry highlight color table from 02.DAT[1][0] on disc."""
    leaf = dat.Index.read(new_parts[2][1]).unpack(new_parts[2][1])[0]
    entries = docs["tutorial"]["entries"]
    for i, row in enumerate(entries):
        want = insert.expected_tutorial_colors(row, texts[row["id"]])
        if want is None:
            raise ValueError(f"{row['id']}: tutorial color table was skipped")
        rec = 0x60 + i * 0x418
        got = list(struct.unpack_from("<256I", leaf, rec + 0x18))
        if got != want:
            raise ValueError(f"{row['id']}: tutorial color table readback mismatch on disc")
    print(f"tutorial color tables: {len(entries)}/{len(entries)} verified on disc")


def check_graphics_readback(new_parts):
    """Decode every redrawn texture at every disc place in gfx/index.json and compare against its PNG."""
    index = json.loads(gfx.INDEX.read_text(encoding="utf-8"))
    drawn = gfx.drawn()
    cache = {}
    places = 0
    for key, png in drawn.items():
        want = np.array(Image.open(png).convert("RGBA"))
        want[want[..., 3] == 0] = 0
        w_pm = want.astype(np.float32)
        w_pm[..., :3] *= w_pm[..., 3:] / 255.0
        for n, i, *path, at in index[key]["places"]:
            if (n, i) not in cache:
                cache[n, i] = new_parts[10][i] if n == 10 else gfx.unpacked(dat.EXTERNAL[n], i, new_parts[n][i])[0]
            chunk = gfx.chunk_at(gfx.leaf_at(cache[n, i], path), at)
            if struct.unpack_from("<I", chunk, 12)[0] != lz.checksum(chunk[16:]):
                raise ValueError(f"{key} at {(n, i, *path, at)}: bad texture checksum on disc")
            tex = gfx.Texture(chunk)
            got = np.array(tex.image().convert("RGBA"))
            got[got[..., 3] == 0] = 0
            if got.shape != want.shape:
                raise ValueError(f"{key} at {(n, i, *path, at)}: size mismatch {got.shape} != {want.shape}")
            if tex.bits == 32:
                if not (got == want).all():
                    raise ValueError(f"{key} at {(n, i, *path, at)}: 32bpp pixel mismatch on disc")
            else:
                g_pm = got.astype(np.float32)
                g_pm[..., :3] *= g_pm[..., 3:] / 255.0
                diff = np.abs(g_pm - w_pm).max(2)
                bad_frac = float((diff > 48).mean())
                if bad_frac > 0.01 or float(diff.mean()) > 5.0:
                    raise ValueError(
                        f"{key} at {(n, i, *path, at)}: indexed readback mismatch "
                        f"({bad_frac:.2%} > 48, mean {diff.mean():.2f})"
                    )
            places += 1
    print(f"graphics readback: {len(drawn)} redraws verified across {places:,} disc places")


def check_japanese(iso_path, docs, texts, font, patched_elf):
    """Run jp_left.py over patched ELF and all decompressed text blocks, excluding squeezed-English kanji cells."""
    folder = OUT / "scan"
    folder.mkdir(parents=True, exist_ok=True)
    used_kanji = set(font.cells.values())
    table = folder / "utf8.tbl"
    with table.open("w", encoding="utf-8", newline="\n") as stream:
        for lo, hi in ((0x3040, 0x30ff), (0x3400, 0x9fff), (0xff66, 0xff9f)):
            for cp in range(lo, hi + 1):
                if cp not in used_kanji:
                    ch = chr(cp)
                    print(f"{ch.encode().hex()}={ch}", file=stream)
    exe = folder / "patched.elf"
    exe.write_bytes(patched_elf)
    pools = folder / "blocks.bin"
    with pools.open("wb") as stream, (folder / "map.tsv").open("w", encoding="utf-8", newline="\n") as log:
        def add(name, data):
            print(f"{stream.tell():08x}\t{name}", file=log)
            stream.write(data)
            stream.write(b"\0")

        insert.verify(iso_path, docs, texts, scan=add)
    for target in (exe, pools):
        res = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "jp_left.py"),
             str(target), "--tbl", str(table), "--kanji-runs", "--min", "2"],
            capture_output=True, text=True, encoding="utf-8",
        )
        if res.returncode:
            raise ValueError(f"jp_left.py found leftover Japanese in {target}:\n{res.stdout}\n{res.stderr}")


def check_boxes(docs, texts):
    """Run boxes.py on exported English text against docs/boxes.tsv."""
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / "text.tsv"
    with dest.open("w", encoding="utf-8", newline="\n") as f:
        for doc in docs.values():
            for row in doc["entries"]:
                key = markers.group(row)
                if not key or "page" in row:
                    continue
                shown = texts[row["id"]] if key != "dialogue" else row["en"]
                print(row["id"], key, markers.display(row, row["jp"]), markers.display(row, shown), sep="\t", file=f)
    res = subprocess.run(
        [sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "boxes.py"), str(dest), str(markers.BOXES)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if res.returncode:
        raise ValueError(f"boxes.py failed:\n{res.stdout}\n{res.stderr}")
    print(res.stdout.strip())


def check_polish():
    """Fail if any unchecked item remains in docs/polish.md."""
    text = (ROOT / "docs/polish.md").read_text(encoding="utf-8")
    open_items = [line.strip() for line in text.splitlines() if re.match(r"^\s*-\s*\[\s*\]", line)]
    if open_items:
        raise ValueError(f"open items in docs/polish.md: {open_items[:5]}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    static_only = "--static" in argv
    debug_off = "--debug-off" in argv
    argv = [a for a in argv if a not in ("--static", "--debug-off")]
    iso_path = Path(argv[0]) if argv else ISO_DEFAULT
    if debug_off:
        if not iso_path.exists():
            raise SystemExit(f"missing built ISO: {iso_path} (run python -X utf8 build.py first)")
        docs = english.load()
        orig_iso = read_iso_map(extract.ISO)
        new_iso = read_iso_map(iso_path)
        if set(orig_iso) != set(new_iso):
            raise ValueError("ISO file inventory differs from original (unexpected files present)")
        eboot = new_iso["/PSP_GAME/SYSDIR/EBOOT.BIN"]
        if not eboot.startswith(b"~PSP") or eboot[:4] == b"\x7fELF":
            raise ValueError("EBOOT.BIN is not a signed ~PSP binary")
        orig_usr = {k.split("/")[-1]: v for k, v in orig_iso.items() if k.startswith("/PSP_GAME/USRDIR/")}
        font = english.make_font(docs, *insert.fonts(orig_usr))
        texts = english.finish(docs, font)
        expected = insert.patch_elf(docs["system"], texts)
        if decrypt_eboot(eboot) != expected:
            raise ValueError("decrypted EBOOT.BIN does not match release insert.patch_elf() (debug code present?)")
        print("debug-off ok: signed ~PSP EBOOT matches release patch_elf and ISO has no extra files")
        return
    check_polish()
    check_code_hooks()
    docs = english.load()
    if static_only:
        orig_usr = extract.read_disc()
        font = english.make_font(docs, *insert.fonts(orig_usr))
        texts = english.finish(docs, font)
        patched_elf, n_writes = check_eboot_romdiff(None, docs, texts)
        n_moved = check_relocated_strings(docs, texts, patched_elf)
        check_boxes(docs, texts)
        print(f"static verify ok: {n_writes} EBOOT writes, {n_moved} relocated ELF strings, boxes ok, polish ok")
        return
    if not iso_path.exists():
        raise SystemExit(f"missing built ISO: {iso_path} (run python -X utf8 build.py first)")
    orig_iso = read_iso_map(extract.ISO)
    new_iso = read_iso_map(iso_path)
    orig_usr = {k.split("/")[-1]: v for k, v in orig_iso.items() if k.startswith("/PSP_GAME/USRDIR/")}
    font = english.make_font(docs, *insert.fonts(orig_usr))
    texts = english.finish(docs, font)
    patched_elf, n_writes = check_eboot_romdiff(new_iso, docs, texts)
    n_moved = check_relocated_strings(docs, texts, patched_elf)
    new_parts = check_leaves(orig_iso, new_iso)
    check_tutorial_colors(new_parts, docs, texts)
    check_graphics_readback(new_parts)
    check_japanese(iso_path, docs, texts, font, patched_elf)
    check_boxes(docs, texts)
    print(f"phase 7 verify ok: {n_writes} EBOOT writes logged/checked, {n_moved} relocated ELF strings audited, 0 leftover JP")


if __name__ == "__main__":
    main()
