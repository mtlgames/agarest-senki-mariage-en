"""String viewer for Agarest Senki Mariage (PSP): show arbitrary strings inside the game's real dialogue box.

Hooks FN_ADD_DLG_LINE (0x008498, SYS 0x4040) over PPSSPPHeadless WebSocket, swaps each queued line
with UTF-8 text from --text / --tsv, captures proof shots, and logs `TEXT <id>` for textcover.py.

Examples:
    python -X utf8 tools/debug/viewer.py --out work/qa/viewer_test \\
        --text "0001:[0001] The quick brown fox jumps over the lazy dog!" \\
        --text "0002:[0002] Record of Agarest War Mariage - String Viewer" \\
        --text "0003:[0003] Line three with symbols: 100% HP/MP + ♥"
    python -X utf8 tools/debug/viewer.py --tsv strings.tsv --out work/qa/viewer_run --one-per-box
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mariage  # noqa: E402
from mariage import psp  # noqa: E402

# Scratch pool in unused tail of PH1 64KB save staging buffer (SAVE_BUF=0x20A100, SAVE_SIZE=0xBB90)
SCRATCH_REL = mariage.SAVE_BUF + mariage.SAVE_SIZE + 0x100  # 0x215D90 (< 0x21A100)
SLOT_STRIDE = 0x100
SLOT_COUNT = 48  # 12 KB rotating pool


def load_entries(args):
    entries = []
    if args.tsv:
        with open(args.tsv, encoding="utf-8") as f:
            for ln in f:
                ln = ln.rstrip("\r\n")
                if not ln or ln.startswith("#"):
                    continue
                parts = ln.split("\t")
                if len(parts) < 2:
                    continue
                if parts[0].lower() == "id" and not entries:
                    continue
                entries.append((parts[0], parts[1]))
    for i, raw in enumerate(args.text or (), 1):
        if ":" in raw and not raw.startswith("["):
            sid, txt = raw.split(":", 1)
        else:
            sid, txt = f"str_{i:04d}", raw
        entries.append((sid, txt))
    if args.limit:
        entries = entries[: args.limit]
    return entries


def run_viewer(entries, iso, out, state=None, one_per_box=False, donor_script=77,
               settle_frames=90, max_frames=18000):
    os.makedirs(out, exist_ok=True)
    log_path = os.path.join(out, "log.txt")
    tsv_path = os.path.join(out, "viewer.tsv")
    g = mariage.Game(iso=iso, out=out, state=state, timeout=3000)
    shown = []
    try:
        g.watch_files()
        if not state:
            g.fast_boot_to_title(skip_movies=True)
            if donor_script != 77:
                warped = [False]
                def on_sc(g, r):
                    if not warped[0] and r["s0"] == 77:
                        warped[0] = True
                        g.setreg("s0", donor_script)
                g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
            g.tap("circle", 6, 40)  # NEW GAME -> difficulty
            g.tap("circle", 6, 40)  # NORMAL

        scratch_base = g.load + SCRATCH_REL
        idx = [0]
        slot = [0]
        box_lines = []  # entries placed into the current on-screen box
        last_box_frame = [-100]

        def put_str(s):
            data = s.encode("utf-8")[: SLOT_STRIDE - 1] + b"\x00"
            addr = scratch_base + (slot[0] % SLOT_COUNT) * SLOT_STRIDE
            slot[0] += 1
            g.wr(addr, data)
            return addr

        def on_dlg_line(g, r):
            same_box = (g.f - last_box_frame[0]) <= 3
            if not same_box:
                last_box_frame[0] = g.f
                box_lines.clear()
            if one_per_box and same_box:
                # Blank remaining lines in the same box so each entry gets its own clean box
                g.setreg("v0", put_str(""))
                return
            if idx[0] >= len(entries):
                return
            sid, txt = entries[idx[0]]
            idx[0] += 1
            g.setreg("v0", put_str(txt))
            box_lines.append((sid, txt))

        g.hook(mariage.FN_ADD_DLG_LINE, on_dlg_line)

        with open(log_path, "w", encoding="utf-8") as flog, \
             open(tsv_path, "w", encoding="utf-8") as ftsv:
            ftsv.write("box\tid\ttext\tshot\n")
            box_num = 0
            deadline = g.f + max_frames
            while len(shown) < len(entries) and g.f < deadline:
                if not box_lines:
                    g.tap("circle", 6, 30)
                    continue
                # Snapshot the lines currently queued into this box
                cur_batch = list(box_lines)
                box_lines.clear()
                # Fast-complete typewriter with one tap, then settle so full text is visible
                g.run(12)
                g.tap("circle", 6, settle_frames)
                shot_name = f"v{box_num:04d}.png"
                g.shot(shot_name)
                if psp.blank(os.path.join(out, shot_name)):
                    # Retry slightly later if captured during a fade
                    g.run(60)
                    g.shot(shot_name)
                for sid, txt in cur_batch:
                    flog.write(f"TEXT {sid}\n")
                    ftsv.write(f"{box_num}\t{sid}\t{txt}\t{shot_name}\n")
                    shown.append((sid, txt, shot_name))
                flog.flush()
                ftsv.flush()
                box_num += 1
                if len(shown) >= len(entries):
                    break
                # Advance past this completed dialogue box
                g.tap("circle", 6, 30)

        g.unhook(mariage.FN_ADD_DLG_LINE)
    finally:
        g.close()
    return shown


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--iso", default=mariage.ORIG)
    ap.add_argument("--out", default="work/qa/viewer")
    ap.add_argument("--state", help="optional savestate right before dialogue")
    ap.add_argument("--tsv", help="TSV file with id<TAB>text rows")
    ap.add_argument("--text", action="append", help="inline string ([id:]text); repeatable")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--one-per-box", action="store_true", help="show 1 string per dialogue box (default packs lines)")
    ap.add_argument("--donor-script", type=int, default=77, help="00.DAT script index hosting boxes (default 77)")
    ap.add_argument("--settle", type=int, default=24, help="frames after fast-complete before shot")
    a = ap.parse_args(argv)

    entries = load_entries(a)
    if not entries:
        sys.exit("viewer.py: provide --tsv or --text")
    shown = run_viewer(entries, a.iso, a.out, state=a.state, one_per_box=a.one_per_box,
                       donor_script=a.donor_script, settle_frames=a.settle)
    print(f"viewer: showed {len(shown)}/{len(entries)} strings -> {a.out}")
    return 0 if len(shown) == len(entries) else 1


if __name__ == "__main__":
    sys.exit(main())
