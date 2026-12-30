"""Save editor for Agarest Senki Mariage (NPJH-50639) plain PPSSPP saves.

Starts from a real game-written plain save folder (see tools/debug/save_layout.md and
tools/debug/ppsspp-plain-save.ini) and writes an edited copy ready for --sav.

Examples:
    python -X utf8 tools/debug/save.py inspect tests/saves/base_alcor/NPJH50639DATA00
    python -X utf8 tools/debug/save.py edit tests/saves/base_alcor/NPJH50639DATA00 work/saves/test_rich/NPJH50639DATA00 \\
        --gold 123456 --playtime 3661 --level 50 --quests 2
    python -X utf8 tools/debug/save.py edit tests/saves/base_alcor/NPJH50639DATA00 work/saves/test_max/NPJH50639DATA00 \\
        --gold 9999999 --playtime 359999 --level 99 --max-stats --unlock-all --quests 3 --clear-count 3
"""
import argparse
import os
import shutil
import struct
import sys

SAVE_SIZE = 0xBB90
OFF_G = 0x0010
OFF_F = 0x0410
OFF_GS = 0x0510
OFF_PS = 0x2CE4
CHAR_STRIDE = 0xBE0
CHAR_COUNT = 12
DIFFICULTIES = {"easy": 0, "normal": 1, "hard": 2}


def find_data_bin(path):
    """Accept either a DATA.BIN file, a NPJH50639DATAxx dir, or a parent dir containing one."""
    if os.path.isfile(path):
        return path
    cand = os.path.join(path, "DATA.BIN")
    if os.path.isfile(cand):
        return cand
    for name in sorted(os.listdir(path)):
        sub = os.path.join(path, name, "DATA.BIN")
        if os.path.isfile(sub):
            return sub
    raise FileNotFoundError(f"no DATA.BIN under {path}")


def read_summary(data):
    if len(data) != SAVE_SIZE:
        raise ValueError(f"unexpected DATA.BIN size {len(data):#x}, expected {SAVE_SIZE:#x}")
    flags, stype, clear_cnt, _, playtime, psz = struct.unpack_from("<HhhHII", data, 0)
    g0, g20, g30, g31 = (struct.unpack_from("<i", data, OFF_G + i * 4)[0] for i in (0, 20, 30, 31))
    diff = data[OFF_GS + 3]
    gold = struct.unpack_from("<I", data, OFF_GS + 8)[0]
    chars = []
    for ci in range(CHAR_COUNT):
        base = OFF_PS + 4 + ci * CHAR_STRIDE
        cf = struct.unpack_from("<I", data, base)[0]
        if cf & 1:
            cid = struct.unpack_from("<H", data, base + 8)[0]
            lv = data[base + 0xA]
            hp = struct.unpack_from("<I", data, base + 0x68)[0]
            mp = struct.unpack_from("<I", data, base + 0x6C)[0]
            chars.append((ci, cid, lv, hp, mp))
    return {
        "flags": flags,
        "save_type": stype,
        "clear_count": clear_cnt,
        "playtime_frames": playtime,
        "payload_size": psz,
        "mode": g0,
        "chapter": g20,
        "dungeon": g30,
        "town": g31,
        "difficulty": diff,
        "gold": gold,
        "chars": chars,
    }


def apply_edits(buf, args):
    if len(buf) != SAVE_SIZE:
        raise ValueError(f"unexpected DATA.BIN size {len(buf):#x}, expected {SAVE_SIZE:#x}")
    if args.gold is not None:
        struct.pack_into("<I", buf, OFF_GS + 8, max(0, min(9999999, args.gold)))
    if args.playtime is not None:
        frames = max(0, int(args.playtime * 60))
        struct.pack_into("<I", buf, 0x08, frames)
        struct.pack_into("<I", buf, OFF_GS + 0x27D0, frames)
    if args.difficulty is not None:
        buf[OFF_GS + 3] = DIFFICULTIES[args.difficulty]
    if args.clear_count is not None:
        struct.pack_into("<h", buf, 0x04, args.clear_count)
    if args.chapter is not None:
        struct.pack_into("<i", buf, OFF_G + 20 * 4, args.chapter)
    if args.town is not None:
        struct.pack_into("<i", buf, OFF_G + 0 * 4, 18)
        struct.pack_into("<i", buf, OFF_G + 225 * 4, 18)
        struct.pack_into("<i", buf, OFF_G + 31 * 4, args.town)
    if args.unlock_all:
        qty = args.item_qty
        buf[OFF_GS + 0x0044 : OFF_GS + 0x0044 + 17 * 2] = bytes([min(99, qty), 1] * 17)
        buf[OFF_GS + 0x0066 : OFF_GS + 0x0066 + 5 * 2] = bytes([min(99, qty), 1] * 5)
        buf[OFF_GS + 0x0070 : OFF_GS + 0x0070 + 186 * 2] = bytes([min(99, qty), 1] * 186)
        buf[OFF_GS + 0x0200 : OFF_GS + 0x0200 + 398 * 2] = bytes([min(99, qty), 1] * 398)
        mp_data = b"".join(struct.pack("<II", 0x1F, 99) for _ in range(182))
        buf[OFF_GS + 0x1FCC : OFF_GS + 0x1FCC + len(mp_data)] = mp_data
        buf[OFF_GS + 0x260C : OFF_GS + 0x260C + 24] = b"\xff" * 24
        if args.quests is None:
            buf[OFF_GS + 0x2624 : OFF_GS + 0x2624 + 39] = bytes([1] * 39)
    if args.quests is not None:
        buf[OFF_GS + 0x2624 : OFF_GS + 0x2624 + 39] = bytes([args.quests] * 39)
    if args.level is not None or args.max_stats:
        for ci in range(CHAR_COUNT):
            base = OFF_PS + 4 + ci * CHAR_STRIDE
            if not (struct.unpack_from("<I", buf, base)[0] & 1):
                continue
            if args.level is not None:
                lv = max(1, min(99, args.level))
                struct.pack_into("<H", buf, base + 0x06, lv)
                buf[base + 0x0A] = lv
            if args.max_stats:
                struct.pack_into("<II", buf, base + 0x30, 9999, 999)   # max HP/MP
                struct.pack_into("<I", buf, base + 0x38, 999999)       # EXP
                for s in range(6):
                    struct.pack_into("<I", buf, base + 0x3C + s * 4, 999)
                struct.pack_into("<III", buf, base + 0x68, 9999, 999, 999)  # cur HP/MP/GP
    for spec in args.g or ():
        idx_s, val_s = spec.split("=", 1)
        idx, val = int(idx_s, 0), int(val_s, 0)
        if not (0 <= idx < 256):
            raise ValueError(f"G index out of range: {idx}")
        struct.pack_into("<i", buf, OFF_G + idx * 4, val)
    for spec in args.f or ():
        idx_s, val_s = spec.split("=", 1)
        idx, val = int(idx_s, 0), int(val_s, 0)
        if not (0 <= idx < 64):
            raise ValueError(f"F index out of range: {idx}")
        struct.pack_into("<i", buf, OFF_F + idx * 4, val)
    return buf


def cmd_inspect(args):
    p = find_data_bin(args.save)
    info = read_summary(open(p, "rb").read())
    sec = info["playtime_frames"] // 60
    h, m, s = sec // 3600, (sec % 3600) // 60, sec % 60
    print(f"{p}: gold={info['gold']}G mode={info['mode']} ch={info['chapter']} town={info['town']} "
          f"dng={info['dungeon']} diff={info['difficulty']} clear={info['clear_count']} "
          f"time={h}:{m:02d}:{s:02d} chars={info['chars']}")
    return 0


def cmd_edit(args):
    src_bin = find_data_bin(args.src)
    src_dir = os.path.dirname(os.path.abspath(src_bin))
    dst_dir = os.path.abspath(args.dst)
    if os.path.exists(dst_dir):
        shutil.rmtree(dst_dir)
    shutil.copytree(src_dir, dst_dir)
    dst_bin = os.path.join(dst_dir, "DATA.BIN")
    buf = bytearray(open(dst_bin, "rb").read())
    apply_edits(buf, args)
    with open(dst_bin, "wb") as f:
        f.write(buf)
    info = read_summary(bytes(buf))
    print(f"wrote {dst_dir}: gold={info['gold']}G ch={info['chapter']} town={info['town']} "
          f"clear={info['clear_count']} chars={info['chars']}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="print summary of a plain save")
    p_ins.add_argument("save")
    p_ins.set_defaults(fn=cmd_inspect)

    p_ed = sub.add_parser("edit", help="copy a base save folder and edit DATA.BIN")
    p_ed.add_argument("src", help="source save folder (containing DATA.BIN)")
    p_ed.add_argument("dst", help="destination save folder (e.g. work/saves/test_rich/NPJH50639DATA00)")
    p_ed.add_argument("--gold", type=int)
    p_ed.add_argument("--playtime", type=int, help="play time in seconds")
    p_ed.add_argument("--difficulty", choices=sorted(DIFFICULTIES))
    p_ed.add_argument("--clear-count", type=int)
    p_ed.add_argument("--chapter", type=int, choices=[1, 2, 3])
    p_ed.add_argument("--town", type=int, help="town id 0..7 (switches mode to 18)")
    p_ed.add_argument("--level", type=int, help="set active party level (1..99)")
    p_ed.add_argument("--max-stats", action="store_true", help="set active party HP/MP/GP/EXP/stats to max")
    p_ed.add_argument("--unlock-all", action="store_true", help="unlock all equipment, items, monsterpedia, gallery")
    p_ed.add_argument("--item-qty", type=int, default=99, help="quantity for --unlock-all (default 99)")
    p_ed.add_argument("--quests", type=int, choices=[0, 1, 2, 3, 4], help="set all 39 quest states")
    p_ed.add_argument("--g", action="append", help="set VM global IDX=VAL")
    p_ed.add_argument("--f", action="append", help="set VM flag IDX=VAL")
    p_ed.set_defaults(fn=cmd_edit)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
