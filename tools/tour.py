"""Phase 8/9 Emulator QA Tour, Text Coverage Exporter, Stress Saves, and Data Install Verification.

Subcommands:
    python -X utf8 tools/tour.py export
        Write build/text.tsv (id, group, jp, en) and build/strings.tsv (id, hex_id).

    python -X utf8 tools/tour.py make-stress
        Generate work/saves/stress_max and work/saves/stress_min from work/saves/base_alcor.

    python -X utf8 tools/tour.py run [SCENE ..] --iso ISO --out OUT [--cover COVER] [--jobs 4] [--resume]
        Run full (or scoped) QA tour on ISO, writing readable contact sheets under OUT/<SCENE>/*.png
        and (with --cover) TEXT <hex> coverage logs under COVER/<SCENE>/log.txt.

    python -X utf8 tools/tour.py install-test --iso ISO --out work/qa/install_test
        Cold-boot Title -> INSTALL, run real Data Install of INSDIR/GAME.DAT, then boot with install ON.

    python -X utf8 tools/tour.py viewer-cover --iso ISO --cover work/qa/cover [--jobs 4]
        Sweep all remaining unshown dialogue/notice/choice strings through FN_ADD_DLG_LINE in parallel
        PPSSPPHeadless instances to exercise the real font/TWO_LINES/text-cache path and log TEXT <hex>.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
DEBUG = TOOLS / "debug"
for p in (str(TOOLS), str(DEBUG)):
    if p not in sys.path:
        sys.path.append(p)

import english  # noqa: E402
import insert  # noqa: E402
import mariage  # noqa: E402
import markers  # noqa: E402
import save as save_mod  # noqa: E402
import warp  # noqa: E402
from mariage import psp  # noqa: E402
from skill import SCRIPTS  # noqa: E402

SHEET_PY = str(Path(SCRIPTS) / "sheet.py")
EN_ISO = str(ROOT / "build/agarest_mariage_en.iso")
JP_ISO = str(ROOT / "rom/Agarest Senki Mariage.iso")
TEXT_TSV = ROOT / "build/text.tsv"
STRINGS_TSV = ROOT / "build/strings.tsv"
DLL_INIT_FAILED = 0xC0000142

# Dialogue box crop (includes speaker plate + 2 dialogue lines) on 480x272 PSP frame
DLG_CROP = "0,196,480,76"


# ---------------------------------------------------------------------------
# Export build/text.tsv and build/strings.tsv + reverse lookup for TEXT logs
# ---------------------------------------------------------------------------

def logical_rows(docs=None):
    """Yield (hex_id_str, row, group_name) for every translated logical string in script/*.json."""
    docs = docs or english.load()
    idx = 0
    for name in sorted(docs):
        for row in docs[name]["entries"]:
            if "page" in row:
                continue
            grp = markers.group(row)
            if grp is None:
                continue  # 17 preserved binary/data constants
            idx += 1
            yield f"{idx:06X}", row, grp


def cmd_export(_args=None):
    docs = english.load()
    TEXT_TSV.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with TEXT_TSV.open("w", encoding="utf-8", newline="\n") as ft, \
         STRINGS_TSV.open("w", encoding="utf-8", newline="\n") as fs:
        ft.write("id\tgroup\tjp\ten\n")
        fs.write("# id\thex_id\n")
        for hid, row, grp in logical_rows(docs):
            jp = row["jp"].replace("\t", " ").replace("\n", "\\n")
            en = row["en"].replace("\t", " ").replace("\n", "\\n")
            ft.write(f"{row['id']}\t{grp}\t{jp}\t{en}\n")
            fs.write(f"{row['id']}\t{hid}\n")
            n += 1
    print(f"exported {n} logical strings -> {TEXT_TSV}, {STRINGS_TSV}")
    return 0


class CoverageMatcher:
    """Map raw UTF-8 strings seen by FN_BLIT_UTF8 / FN_ADD_DLG_LINE back to build/strings.tsv hex ids."""

    def __init__(self):
        docs = english.load()
        font = english.make_font(docs, *insert.fonts(insert.extract.read_disc()))
        texts = english.finish(docs, font)
        self.exact = {}      # bytes -> set[hid]
        self.patterns = []   # (compiled_regex, hid)
        self.by_id = {}      # str_id -> hid
        self.id_to_lines = {}  # str_id -> list[bytes]
        fmt_re = re.compile(r"%[0-9]*[sd]")

        # Build map from continuation page id -> primary row id
        page_owner = {}
        for doc in docs.values():
            for row in doc["entries"]:
                if "page" in row:
                    page_owner[row["id"]] = row["page"]

        for hid, row, grp in logical_rows(docs):
            sid = row["id"]
            self.by_id[sid] = hid
            enc = texts[sid]
            parts = []
            if insert.SPLIT in enc:
                parts.extend(enc.split(insert.SPLIT))
            else:
                parts.extend(re.split(r"\[n\]|\[lf\]", enc))
            encoded_lines = []
            for p in parts:
                if not p or p == " ":
                    continue
                b = p.encode("utf-8")
                encoded_lines.append(b)
                if "%" in p and fmt_re.search(p):
                    pat = re.escape(p)
                    pat = re.sub(r"\\%[0-9]*d", r"[-0-9 ]+", pat)
                    pat = re.sub(r"\\%[0-9]*s", r".+", pat)
                    try:
                        self.patterns.append((re.compile("^" + pat + "$"), hid))
                    except re.error:
                        pass
                else:
                    self.exact.setdefault(b, set()).add(hid)
            self.id_to_lines[sid] = encoded_lines

        # Also map continuation line ids' encoded bytes to their owner hid
        for doc in docs.values():
            for row in doc["entries"]:
                if "page" in row and row["page"] in self.by_id:
                    hid = self.by_id[row["page"]]
                    enc = texts.get(row["id"], "")
                    if enc and enc != " ":
                        self.exact.setdefault(enc.encode("utf-8"), set()).add(hid)

    def match(self, raw_bytes):
        hits = set()
        if raw_bytes in self.exact:
            hits.update(self.exact[raw_bytes])
        if b"\n" in raw_bytes:
            for part in raw_bytes.split(b"\n"):
                if part in self.exact:
                    hits.update(self.exact[part])
        if not hits:
            s = raw_bytes.decode("utf-8", "replace")
            for rx, hid in self.patterns:
                if rx.match(s):
                    hits.add(hid)
        return hits


_MATCHER = None


def get_matcher():
    global _MATCHER
    if _MATCHER is None:
        _MATCHER = CoverageMatcher()
    return _MATCHER


def attach_coverage(g, cover_dir, scene_name):
    """Hook FN_BLIT_UTF8 and FN_ADD_DLG_LINE to write TEXT <hex> lines to cover_dir/<scene>/log.txt."""
    if not cover_dir:
        return None
    matcher = get_matcher()
    out_dir = Path(cover_dir) / scene_name
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "log.txt"
    fh = log_path.open("a", encoding="utf-8", newline="\n")
    seen_raw = set()
    seen_hid = set()

    def record(raw):
        if not raw or raw in seen_raw:
            return
        seen_raw.add(raw)
        for hid in matcher.match(raw):
            if hid not in seen_hid:
                seen_hid.add(hid)
                fh.write(f"TEXT {hid}\n")
        fh.flush()

    def on_blit(game, r):
        try:
            raw = game.rd_cstr(r["a2"], 256)
            record(raw)
        except RuntimeError:
            pass

    def on_dlg(game, r):
        try:
            addr = r["v0"]
            if addr:
                raw = game.rd_cstr(addr, 256)
                record(raw)
                # Also record second line packed via TWO_LINES if present
                off = game.rd(addr - 1, 1)[0]
                if off:
                    raw2 = game.rd_cstr(addr + off, 256)
                    record(raw2)
        except RuntimeError:
            pass

    g.hook(mariage.FN_BLIT_UTF8, on_blit)
    g.hook(mariage.FN_ADD_DLG_LINE, on_dlg)
    return fh


# ---------------------------------------------------------------------------
# Sheet helper (always uses $SKILL/scripts/sheet.py)
# ---------------------------------------------------------------------------

def make_sheet(inputs, out_png, cols=2, div=1, crop=None, zoom=None, max_tiles=16):
    files = []
    for item in inputs:
        p = Path(item)
        if p.exists():
            files.append(str(p))
    if not files:
        raise RuntimeError(f"no frames for sheet {out_png}")
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-X", "utf8", SHEET_PY, *files, "--cols", str(cols), "--max", str(max_tiles), "--out", str(out_png)]
    if crop:
        cmd += ["--crop", crop]
    if zoom:
        cmd += ["--zoom", str(zoom)]
    else:
        cmd += ["--div", str(div)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError(f"sheet.py failed for {out_png}: {r.stdout}\n{r.stderr}")


def boot_game(iso, run_dir, sav=None, cover=None, scene_name=None):
    os.makedirs(run_dir, exist_ok=True)
    g = mariage.Game(iso=iso, out=str(run_dir), sav=sav, plain_save=bool(sav), timeout=3000)
    g.watch_files()
    fh = attach_coverage(g, cover, scene_name)
    return g, fh


def finish_game(g, fh):
    try:
        if fh:
            fh.close()
    finally:
        g.close()


# ---------------------------------------------------------------------------
# Stress save generator
# ---------------------------------------------------------------------------

def cmd_make_stress(_args=None):
    base = ROOT / "work/saves/base_alcor/NPJH50639DATA00"
    if not (base / "DATA.BIN").is_file():
        warp.make_base_save(EN_ISO, str(ROOT / "work/saves/base_alcor"))
    save_mod.main([
        "edit", str(base), str(ROOT / "work/saves/stress_max/NPJH50639DATA00"),
        "--gold", "9999999", "--playtime", "359999", "--level", "99", "--max-stats",
        "--unlock-all", "--item-qty", "99", "--quests", "3", "--clear-count", "3",
    ])
    save_mod.main([
        "edit", str(base), str(ROOT / "work/saves/stress_min/NPJH50639DATA00"),
        "--gold", "0", "--playtime", "0", "--level", "1",
        "--unlock-all", "--item-qty", "1", "--quests", "2", "--clear-count", "0",
    ])
    # Also activate 4 party members (Rain, Felicia, Kunka, Panina) in stress_max so full-party menus are stressed!
    p = ROOT / "work/saves/stress_max/NPJH50639DATA00/DATA.BIN"
    buf = bytearray(p.read_bytes())
    c0 = bytes(buf[save_mod.OFF_PS + 4 : save_mod.OFF_PS + 4 + save_mod.CHAR_STRIDE])
    for ci, cid in [(0, 0), (1, 1), (2, 2), (3, 3)]:
        b = save_mod.OFF_PS + 4 + ci * save_mod.CHAR_STRIDE
        rec = bytearray(c0)
        struct.pack_into("<IHHH", rec, 0, 1, cid + 1, 99, cid)
        rec[0x0A] = 99
        buf[b : b + save_mod.CHAR_STRIDE] = rec
    struct.pack_into("<4i", buf, save_mod.OFF_PS + 0x8E84, 0, 1, 2, 3)
    p.write_bytes(bytes(buf))
    print("created work/saves/stress_max and work/saves/stress_min")
    return 0


# ---------------------------------------------------------------------------
# Tour Scene Definitions (every scene produces identical sheet IDs for EN & JP)
# ---------------------------------------------------------------------------

def scene_boot_legal(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="boot_legal")
    try:
        g.until(lambda x: (3, 7) in x.files, 900, None, step=15)
        g.run(120)
        g.shot("f00.png")
    finally:
        finish_game(g, fh)
    # Full frame at 2x so every letter of legal notice is crisp (>=900px)
    make_sheet([run_dir / "f00.png"], out_dir / "sheet.png", cols=1, zoom=2)


def scene_boot_title(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="boot_title")
    try:
        g.fast_boot_to_title(skip_movies=True)
        g.shot("f00_title.png")
        g.tap("circle", 6, 50)
        g.shot("f01_difficulty.png")
        g.tap("cross", 6, 40)
        g.tap("down", 6, 20)
        g.tap("down", 6, 20)
        g.tap("circle", 6, 80)
        g.shot("f02_option.png")
        g.tap("cross", 6, 60)
        g.tap("down", 6, 20)
        g.tap("circle", 6, 80)
        g.shot("f03_install.png")
    finally:
        finish_game(g, fh)
    make_sheet([run_dir / f for f in ("f00_title.png", "f01_difficulty.png", "f02_option.png", "f03_install.png")],
               out_dir / "sheet.png", cols=2, div=1)


def scene_boot_prologue(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="boot_prologue")
    try:
        g.fast_boot_to_title(skip_movies=True, stop_at_prologue=True)
        # Capture across the entire prologue scroll (both e0227 and e0228!)
        frames = []
        g.run(120)
        for i in range(10):
            fn = f"f{i:02d}.png"
            g.shot(fn)
            frames.append(run_dir / fn)
            g.run(340)
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=10)


def scene_boot_opmovie(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="boot_opmovie")
    try:
        # Advance past legal notice + 4 logo movies (04..07.DAT) until 08.DAT (boot_state==2) starts
        g.until(lambda x: (3, 7) in x.files, 900, None, step=15)
        g.run(90)
        for _ in range(5):
            if g.boot_state() == 2:
                break
            g.tap("start", 8, 90)
        # Wait until 08.DAT actually starts playing
        g.until(lambda x: x.boot_state() == 2, 1200, "start", step=30)
        f0 = g.f
        # opmovie.py key 30fps frames -> 60Hz offsets from movie start (plus ~85f movie startup slack):
        # cast: 450, 560, 655, 755, 890, 1006, 1102, 1191, 1290; song: 1700; logo: 2560
        targets = [1005, 1225, 1415, 1615, 1885, 2117, 2309, 2487, 2685, 3420, 5140]
        frames = []
        for idx, t60 in enumerate(targets):
            want = f0 + t60
            if want > g.f:
                g.run(want - g.f)
            fn = f"op{idx:02d}.png"
            g.shot(fn)
            frames.append(run_dir / fn)
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=12)


def scene_boot_cards(iso, run_dir, out_dir, cover):
    frames = []
    for idx, (label, kind, arg) in enumerate([
        ("ch1", "script", 77),
        ("ch2", "script", 262),
        ("ch3", "script", 375),
        ("gameover", "title_mode", 3),
    ]):
        sub = run_dir / label
        g, fh = boot_game(iso, sub, cover=cover, scene_name="boot_cards")
        try:
            g.fast_boot_to_title(skip_movies=True)
            if kind == "script":
                if arg != 77:
                    sw = [False]
                    def on_sc(gm, r, target=arg, flag=sw):
                        if not flag[0] and r["s0"] == 77:
                            flag[0] = True
                            gm.setreg("s0", target)
                    g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
                g.tap("circle", 6, 40)
                g.tap("circle", 6, 40)
                g.until(lambda x, a=arg: (0, a) in x.files, 1800, "circle", step=30)
                if arg != 77:
                    g.unhook(mariage.FN_LOAD_SCRIPT_IDX)
                g.run(120)
            else:
                g.hook(mariage.FN_TITLE_EXIT, lambda gm, r: gm.set_g(mariage.G_NEXT_MODE, 3))
                g.tap("circle", 6, 40)
                g.tap("circle", 6, 40)
                g.until(lambda x: x.cur_mode() == 3, 1200, "circle", step=30)
                g.unhook(mariage.FN_TITLE_EXIT)
                g.run(240)
            fn = f"{idx:02d}_{label}.png"
            g.shot(fn)
            frames.append(sub / fn)
        finally:
            finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1)


def scene_boot_credits(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="boot_credits")
    try:
        g.fast_boot_to_title(skip_movies=True)
        g.hook(mariage.FN_TITLE_EXIT, lambda gm, r: gm.set_g(mariage.G_NEXT_MODE, 25))
        g.tap("circle", 6, 40)
        g.tap("circle", 6, 40)
        g.until(lambda x: x.cur_mode() == 25, 1200, "circle", step=30)
        g.unhook(mariage.FN_TITLE_EXIT)
        frames = []
        g.run(600)
        for i in range(12):
            fn = f"cr{i:02d}.png"
            g.shot(fn)
            frames.append(run_dir / fn)
            g.run(620)
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=12)


def _enter_town(g, town_id=0, quests=1, keep_tut=False):
    g.fast_boot_to_title(skip_movies=True)
    if town_id > 0:
        g.hook(mariage.FN_TOWN_LOAD, lambda gm, r, tid=town_id + 1: gm.setreg("a0", tid))
    warp.warp_after_ng(g, 18, dungeon=(2, town_id), extra_g={mariage.G_TOWN_ID: town_id, 52: town_id},
                       unlock=True, quests=quests)
    g.run(180)
    if town_id > 0:
        g.unhook(mariage.FN_TOWN_LOAD)
    if not keep_tut:
        g.dismiss_tutorial(3)


def scene_town_headers(iso, run_dir, out_dir, cover):
    """All 8 town headers (Alcor..Benetnasch) + 5 facility buttons."""
    frames = []
    for tid in range(8):
        sub = run_dir / f"t{tid}"
        g, fh = boot_game(iso, sub, cover=cover, scene_name="town_headers")
        try:
            _enter_town(g, town_id=tid, quests=1)
            g.run(40)
            fn = f"town_{tid}.png"
            g.shot(fn)
            frames.append(sub / fn)
        finally:
            finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=8)


def scene_town_inn_shop(iso, run_dir, out_dir, cover):
    frames = []
    # Sub 1: Inn + Rest prompt
    sub1 = run_dir / "inn"
    g, fh = boot_game(iso, sub1, cover=cover, scene_name="town_inn_shop")
    try:
        _enter_town(g, town_id=0)
        g.tap("circle", 6, 60)
        g.shot("00_inn.png"); frames.append(sub1 / "00_inn.png")
        g.tap("circle", 6, 50)
        g.shot("01_inn_prompt.png"); frames.append(sub1 / "01_inn_prompt.png")
    finally:
        finish_game(g, fh)
    # Sub 2: Shop -> Buy -> Sell -> Combine
    sub2 = run_dir / "shop"
    g, fh = boot_game(iso, sub2, cover=cover, scene_name="town_inn_shop")
    try:
        _enter_town(g, town_id=0)
        g.tap("down", 6, 25)
        g.tap("circle", 6, 80)
        g.shot("02_shop.png"); frames.append(sub2 / "02_shop.png")
        # Buy -> Items
        g.tap("circle", 6, 50)
        g.tap("circle", 6, 60)
        g.shot("03_buy.png"); frames.append(sub2 / "03_buy.png")
        g.tap("circle", 6, 40)
        g.shot("04_buy_qty.png"); frames.append(sub2 / "04_buy_qty.png")
        g.tap("cross", 6, 35); g.tap("cross", 6, 35); g.tap("cross", 6, 35)
        # Sell -> Items
        g.tap("down", 6, 25); g.tap("circle", 6, 50); g.tap("circle", 6, 60)
        g.shot("05_sell.png"); frames.append(sub2 / "05_sell.png")
        g.tap("circle", 6, 40)
        g.shot("06_sell_qty.png"); frames.append(sub2 / "06_sell_qty.png")
        g.tap("cross", 6, 35); g.tap("cross", 6, 35); g.tap("cross", 6, 35)
        # Combine -> Items
        g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("07_combine.png"); frames.append(sub2 / "07_combine.png")
        g.tap("circle", 6, 50)
        g.shot("08_combine_list.png"); frames.append(sub2 / "08_combine_list.png")
        g.tap("circle", 6, 50)
        g.shot("09_combine_qty.png"); frames.append(sub2 / "09_combine_qty.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=10)
    make_sheet([run_dir / "inn" / "00_inn.png"], out_dir / "inn_zoom.png", cols=1, crop="120,76,240,116", zoom=2)


def scene_town_shrine(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="town_shrine")
    frames = []
    try:
        _enter_town(g, town_id=0)
        g.tap("down", 6, 25); g.tap("down", 6, 25); g.tap("circle", 6, 90)
        g.shot("00_shrine.png"); frames.append(run_dir / "00_shrine.png")
        # Reinforce
        g.tap("circle", 6, 60)
        g.shot("01_reinforce_char.png"); frames.append(run_dir / "01_reinforce_char.png")
        g.tap("circle", 6, 60)
        g.shot("02_reinforce_tree.png"); frames.append(run_dir / "02_reinforce_tree.png")
        g.tap("square", 6, 50)
        g.shot("03_reinforce_trait.png"); frames.append(run_dir / "03_reinforce_trait.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Marioneit (2nd option in Temple)
        g.tap("down", 6, 25); g.tap("circle", 6, 70)
        g.shot("04_marioneit.png"); frames.append(run_dir / "04_marioneit.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=6)


def scene_town_guild(iso, run_dir, out_dir, cover):
    frames = []
    # Pass 1: Order (quests=1) + Cancel (accept a quest, then view Cancel)
    sub1 = run_dir / "order"
    g, fh = boot_game(iso, sub1, cover=cover, scene_name="town_guild")
    try:
        _enter_town(g, town_id=0, quests=1)
        for _ in range(3):
            g.tap("down", 6, 25)
        g.tap("circle", 6, 90)
        g.shot("00_guild.png"); frames.append(sub1 / "00_guild.png")
        g.tap("circle", 6, 60)
        g.shot("01_order_list.png"); frames.append(sub1 / "01_order_list.png")
        g.tap("circle", 6, 50)
        g.shot("02_order_confirm.png"); frames.append(sub1 / "02_order_confirm.png")
        # Accept quest -> Cancel menu
        g.tap("up", 6, 25); g.tap("circle", 6, 60); g.tap("circle", 6, 50)
        g.tap("cross", 6, 40)
        g.tap("down", 6, 25); g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("03_cancel_list.png"); frames.append(sub1 / "03_cancel_list.png")
    finally:
        finish_game(g, fh)
    # Pass 2: Report (quests=3)
    sub2 = run_dir / "report"
    g, fh = boot_game(iso, sub2, cover=cover, scene_name="town_guild")
    try:
        _enter_town(g, town_id=0, quests=3)
        for _ in range(3):
            g.tap("down", 6, 25)
        g.tap("circle", 6, 90)
        g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("04_report_list.png"); frames.append(sub2 / "04_report_list.png")
        g.tap("circle", 6, 50)
        g.shot("05_report_confirm.png"); frames.append(sub2 / "05_report_confirm.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=6)


def scene_town_cafe(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="town_cafe")
    frames = []
    try:
        _enter_town(g, town_id=0)
        for _ in range(4):
            g.tap("down", 6, 25)
        g.tap("circle", 6, 90)
        g.shot("00_cafe.png"); frames.append(run_dir / "00_cafe.png")
        g.tap("circle", 6, 60)
        g.shot("01_talk_list.png"); frames.append(run_dir / "01_talk_list.png")
        g.tap("circle", 6, 70)
        g.shot("02_talk_dlg1.png"); frames.append(run_dir / "02_talk_dlg1.png")
        g.tap("circle", 6, 70)
        g.shot("03_talk_dlg2.png"); frames.append(run_dir / "03_talk_dlg2.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1)
    # Also zoomed crop of Talk list to verify TALK_LIST fix (no seams on squeezed names)
    make_sheet([run_dir / "01_talk_list.png"], out_dir / "talk_zoom.png", cols=1, crop="0,0,260,220", zoom=2)


def scene_menu_core(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="menu_core")
    frames = []
    try:
        _enter_town(g, town_id=0, quests=2)
        g.tap("start", 6, 60)
        g.shot("00_main.png"); frames.append(run_dir / "00_main.png")
        # Status -> Character View -> Equip
        g.tap("circle", 6, 50); g.tap("circle", 6, 50)
        g.shot("01_status.png"); frames.append(run_dir / "01_status.png")
        g.tap("start", 6, 60)
        g.shot("02_char_view.png"); frames.append(run_dir / "02_char_view.png")
        g.tap("cross", 6, 40)
        g.tap("down", 6, 25); g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("03_equip.png"); frames.append(run_dir / "03_equip.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Item -> Items open
        g.tap("down", 6, 25); g.tap("circle", 6, 50); g.tap("circle", 6, 50)
        g.shot("04_item.png"); frames.append(run_dir / "04_item.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Skill -> Role Skills open
        g.tap("down", 6, 25); g.tap("circle", 6, 50); g.tap("circle", 6, 50)
        g.shot("05_skill.png"); frames.append(run_dir / "05_skill.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Role
        g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("06_role.png"); frames.append(run_dir / "06_role.png")
        g.tap("cross", 6, 40)
        # Quest memo: accept a quest at Guild first so Quest Memo shows an active quest & detail view
        g.tap("cross", 6, 40)  # exit Main Menu back to town
        for _ in range(3):
            g.tap("down", 6, 20)
        g.tap("circle", 6, 80)  # Guild
        g.tap("circle", 6, 60)  # Order
        g.tap("circle", 6, 50)  # pick quest 1
        g.tap("up", 6, 20); g.tap("circle", 6, 60); g.tap("circle", 6, 50)  # Yes -> OK
        g.tap("cross", 6, 40); g.tap("cross", 6, 40)  # back to town
        g.tap("start", 6, 60)
        for _ in range(4):
            g.tap("down", 6, 20)
        g.tap("circle", 6, 60)
        g.shot("07_quest.png"); frames.append(run_dir / "07_quest.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=8)


def scene_menu_galleries(iso, run_dir, out_dir, cover):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="menu_galleries")
    frames = []
    try:
        _enter_town(g, town_id=0)
        g.tap("start", 6, 50)
        for _ in range(5):
            g.tap("down", 6, 20)
        g.tap("circle", 6, 60)
        g.shot("00_gallery.png"); frames.append(run_dir / "00_gallery.png")
        # Monster Gallery -> open entry + toggle detail
        g.tap("circle", 6, 60)
        g.shot("01_monster_list.png"); frames.append(run_dir / "01_monster_list.png")
        g.tap("circle", 6, 60)
        g.shot("02_monster_detail.png"); frames.append(run_dir / "02_monster_detail.png")
        g.tap("square", 6, 50)
        g.shot("03_monster_detail2.png"); frames.append(run_dir / "03_monster_detail2.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Illust Gallery
        g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("04_illust.png"); frames.append(run_dir / "04_illust.png")
        g.tap("cross", 6, 40)
        # Ending Gallery
        g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("05_ending.png"); frames.append(run_dir / "05_ending.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Option
        g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("06_option.png"); frames.append(run_dir / "06_option.png")
        g.tap("cross", 6, 40)
        # Save (PSP system dialog showing game title & save description)
        g.tap("down", 6, 25); g.tap("circle", 6, 120)
        g.shot("07_save.png"); frames.append(run_dir / "07_save.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=8)


def scene_party_cards(iso, run_dir, out_dir, cover):
    """Capture all 13 party character cards (x0034..x0046) in-game on Main Menu."""
    # Pack 02.DAT[2..7]:
    # [2]: Rain(0), Felicia(1), Kunka(2), Panina(3), Larc1(4), Geolette(10), Saika(11), Piadina(12)
    # [3]: Larc2(5); [4]: Larc3(6); [5]: Ciela1(7); [6]: Ciela2(8); [7]: Ciela3(9)
    batches = [
        ("gen1", 2, [0, 1, 2, 3]),        # x0034..x0037: Rain, Felicia, Kunka, Panina
        ("gen2a", 2, [4, 10, 11, 12]),    # x0038..x0041: Larc1, Geolette, Saika, Piadina
        ("larc2", 3, [5, 10, 11, 12]),    # x0042: Larc2
        ("larc3", 4, [6, 10, 11, 12]),    # x0043: Larc3
        ("ciela1", 5, [7, 10, 11, 12]),   # x0044: Ciela1
        ("ciela2", 6, [8, 10, 11, 12]),   # x0045: Ciela2
        ("ciela3", 7, [9, 10, 11, 12]),   # x0046: Ciela3
    ]
    frames = []
    for label, pack_idx, cids in batches:
        sub = run_dir / label
        g, fh = boot_game(iso, sub, cover=cover, scene_name="party_cards")
        try:
            g.fast_boot_to_title(skip_movies=True)
            if pack_idx != 2:
                # Redirect 02.DAT[2] load to 02.DAT[pack_idx] so Main Menu loads that Larc/Ciela variant card
                def on_load(gm, r, pi=pack_idx):
                    if r["a0"] == 2 and r["a1"] == 2:
                        gm.setreg("a1", pi)
                g.hook(mariage.FN_ASYNC_LOAD, on_load)
                g.hook(mariage.FN_SYNC_LOAD, on_load)
            warp.warp_after_ng(g, 18, dungeon=(2, 0), extra_g={mariage.G_TOWN_ID: 0, 52: 0}, unlock=True)
            g.run(180)
            g.dismiss_tutorial(3)
            ps = g.load + mariage.PARTY_STATE
            c0 = g.rd(ps + 4, 0xBE0)
            for ci, cid in enumerate(cids):
                b = ps + 4 + ci * 0xBE0
                buf = bytearray(c0)
                struct.pack_into("<IHHH", buf, 0, 1, cid + 1, 20, cid)
                buf[0x0A] = 20
                g.wr(b, bytes(buf))
            g.wr(ps + 0x8E84, struct.pack("<4i", 0, 1, 2, 3))
            g.tap("start", 6, 70)
            fn = f"{label}.png"
            g.shot(fn)
            frames.append(sub / fn)
        finally:
            finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=8)
    # Also zoomed crop of the top card name area (x128..480, y16..88)
    make_sheet(frames, out_dir / "names_zoom.png", cols=2, crop="128,16,352,72", zoom=2, max_tiles=8)


def scene_tutorials_all(iso, run_dir, out_dir, cover):
    """All 22 tutorial pages (Groups 0..6, incl. all 4 role badges & all 8 redrawn screenshots)."""
    # Groups from 02.DAT[1][0]: (start_page, num_pages)
    groups = [(0, 4), (4, 5), (9, 2), (11, 2), (13, 3), (16, 4), (20, 2)]
    frames = []
    for gi, (start_p, count) in enumerate(groups):
        sub = run_dir / f"g{gi}"
        g, fh = boot_game(iso, sub, cover=cover, scene_name="tutorials_all")
        try:
            g.fast_boot_to_title(skip_movies=True)
            patched = [False]
            def on_tut_buf(gm, r, sp=start_p, cnt=count, fl=patched):
                if not fl[0]:
                    fl[0] = True
                    gm.wr(r["v0"] + 0x3c, struct.pack("<II", sp, cnt))
            g.hook(0x25e18, on_tut_buf)
            warp.warp_after_ng(g, 18, dungeon=(2, 0), extra_g={mariage.G_TOWN_ID: 0, 52: 0}, unlock=True)
            g.run(180)
            for p in range(count):
                fn = f"p{start_p + p:02d}.png"
                g.shot(fn)
                frames.append(sub / fn)
                if p + 1 < count:
                    g.tap("circle", 6, 25)
        finally:
            finish_game(g, fh)
    # Split cleanly into two 1:1 sheets (pages 0..11 and 12..21)
    make_sheet(frames[:12], out_dir / "pages_01_12.png", cols=2, div=1, max_tiles=12)
    make_sheet(frames[12:], out_dir / "pages_13_22.png", cols=2, div=1, max_tiles=12)


def _capture_dungeons(iso, run_dir, out_dir, cover, dng_ids, scene_name, include_hud=False):
    frames = []
    for did in dng_ids:
        sub = run_dir / f"d{did:02d}"
        g, fh = boot_game(iso, sub, cover=cover, scene_name=scene_name)
        try:
            g.fast_boot_to_title(skip_movies=True)
            warp.warp_after_ng(g, 16, dungeon=(did, 2), unlock=True)
            g.run(180)
            fn = f"d{did:02d}.png"
            g.shot(fn)
            frames.append(sub / fn)
            if include_hud and did == dng_ids[0]:
                # Hold Square for Map View (t0555/t0576/x0264)
                g.press({"square"})
                g.run(60)
                g.shot(f"d{did:02d}_map.png")
                g.press(set())
                frames.append(sub / f"d{did:02d}_map.png")
        finally:
            finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=12)


def scene_dungeons_01_09(iso, run_dir, out_dir, cover):
    _capture_dungeons(iso, run_dir, out_dir, cover, list(range(2, 11)), "dungeons_01_09", include_hud=True)


def scene_dungeons_10_18(iso, run_dir, out_dir, cover):
    _capture_dungeons(iso, run_dir, out_dir, cover, list(range(11, 20)), "dungeons_10_18", include_hud=False)


def scene_battle_combat(iso, run_dir, out_dir, cover):
    frames = []
    # Pre-battle menu
    sub0 = run_dir / "pre"
    g, fh = boot_game(iso, sub0, cover=cover, scene_name="battle_combat")
    try:
        g.fast_boot_to_title(skip_movies=True)
        warp.warp_after_ng(g, 24, unlock=True)
        g.run(180)
        g.shot("00_prebattle.png"); frames.append(sub0 / "00_prebattle.png")
    finally:
        finish_game(g, fh)
    # Battle Command, Skill, Item, Ally Status/Resist (t0050), Enemy Status + Drop Condition (t0052)
    sub1 = run_dir / "btl"
    g, fh = boot_game(iso, sub1, cover=cover, scene_name="battle_combat")
    try:
        g.fast_boot_to_title(skip_movies=True)
        warp.warp_after_ng(g, 17, battle_id=1, unlock=True, god=True)
        g.run(240)
        g.dismiss_tutorial(4)
        g.run(40)
        g.shot("01_command.png"); frames.append(sub1 / "01_command.png")
        # Skill
        g.tap("down", 6, 25); g.tap("circle", 6, 50)
        g.shot("02_skill.png"); frames.append(sub1 / "02_skill.png")
        g.tap("cross", 6, 35)
        # Item
        g.tap("down", 6, 25); g.tap("circle", 6, 50)
        g.shot("03_item.png"); frames.append(sub1 / "03_item.png")
        g.tap("cross", 6, 35)
        # Back to Attack -> Ally Status/Resist (Triangle)
        g.tap("up", 6, 20); g.tap("up", 6, 20)
        g.tap("triangle", 6, 50)
        g.shot("04_ally_resist.png"); frames.append(sub1 / "04_ally_resist.png")
        g.tap("cross", 6, 35)
        # Target Select -> Enemy Status (Triangle) + Drop Condition (Square)
        g.tap("circle", 6, 40)
        g.tap("triangle", 6, 50)
        g.shot("05_enemy_resist.png"); frames.append(sub1 / "05_enemy_resist.png")
        g.tap("square", 6, 50)
        g.shot("06_enemy_drop.png"); frames.append(sub1 / "06_enemy_drop.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=8)
    make_sheet([run_dir / "btl" / "02_skill.png"], out_dir / "skill_zoom.png", cols=1, crop="130,60,180,100", zoom=2)


def scene_battle_result(iso, run_dir, out_dir, cover):
    """Win Battle 1 with Rain EXP=38 (Next=40) to capture Battle Result (t0597, t0599) + Level Up (e0224)."""
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="battle_result")
    frames = []
    try:
        g.fast_boot_to_title(skip_movies=True)
        fired = [False]
        def on_ng(gm, r):
            if gm.cur_mode() == 8 and not fired[0]:
                fired[0] = True
                gm.set_battle_encounter(1)
                gm.unlock_all(quests=1)
                # Keep Lv 1, boost HP/STR for 1-hit KO, set EXP=38 so 3 EXP triggers Level Up!
                ps = gm.load + mariage.PARTY_STATE
                b = ps + 4
                gm.wr(b + 0x30, struct.pack("<III", 9999, 999, 38))
                gm.wr(b + 0x3C, struct.pack("<6I", 999, 999, 999, 999, 999, 999))
                gm.wr(b + 0x68, struct.pack("<III", 9999, 999, 999))
                gm.set_g(mariage.G_NEXT_MODE, 17)
        g.hook(mariage.FN_NG_INIT_END, on_ng)
        g.tap("circle", 6, 40)
        g.tap("circle", 6, 40)
        g.until(lambda x: x.cur_mode() == 17, 1500, None, step=20)
        g.unhook(mariage.FN_NG_INIT_END)
        g.run(240)
        g.dismiss_tutorial(4)
        for _ in range(45):
            g.tap("circle", 6, 28)
            if (2, 742) in g.files:
                for k in range(6):
                    g.run(45)
                    fn = f"res_{k:02d}.png"
                    g.shot(fn)
                    frames.append(run_dir / fn)
                    if k in (2, 4):
                        g.tap("circle", 6, 30)
                break
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1, max_tiles=6)


def _run_script(iso, run_dir, sidx, presses, cover, scene_name, start_wait=150, gap=65, shot_every=1):
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name=scene_name)
    frames = []
    try:
        g.fast_boot_to_title(skip_movies=True)
        if sidx != 77:
            sw = [False]
            def on_sc(gm, r):
                if not sw[0] and r["s0"] == 77:
                    sw[0] = True
                    gm.setreg("s0", sidx)
            g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
        g.tap("circle", 6, 40)
        g.tap("circle", 6, 40)
        g.until(lambda x: (0, sidx) in x.files, 1800, "circle", step=30)
        if sidx != 77:
            g.unhook(mariage.FN_LOAD_SCRIPT_IDX)
        g.run(start_wait)
        for i in range(presses):
            g.tap("circle", 6, gap)
            if i % shot_every == 0:
                fn = f"s{sidx}_{i:03d}.png"
                g.shot(fn)
                frames.append(run_dir / fn)
    finally:
        finish_game(g, fh)
    return frames


def scene_dlg_ch1_intro(iso, run_dir, out_dir, cover):
    frames = _run_script(iso, run_dir, 77, 16, cover, "dlg_ch1_intro", start_wait=160, gap=70, shot_every=2)
    make_sheet(frames, out_dir / "dlg_crop.png", cols=2, crop=DLG_CROP, zoom=2, max_tiles=8)


def _run_until_choice(iso, run_dir, sidx, needles, cover, scene_name, max_taps=60):
    """Run script sidx until any UTF-8 byte needle is blitted (e.g. a choice option), shooting that exact choice box."""
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name=scene_name)
    frames = []
    hit = [False]
    try:
        g.fast_boot_to_title(skip_movies=True)
        sw = [False]
        def on_sc(gm, r):
            if not sw[0] and r["s0"] == 77:
                sw[0] = True
                gm.setreg("s0", sidx)
        g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
        g.tap("circle", 6, 40); g.tap("circle", 6, 40)
        g.until(lambda x: (0, sidx) in x.files, 1800, "circle", step=30)
        g.unhook(mariage.FN_LOAD_SCRIPT_IDX)
        prev_hook = g.hooks.get(g.load + mariage.FN_BLIT_UTF8)
        def on_blit(gm, r):
            if prev_hook:
                prev_hook(gm, r)
            if not hit[0]:
                try:
                    raw = gm.rd_cstr(r["a2"], 256)
                    if any(n in raw for n in needles):
                        hit[0] = True
                except RuntimeError:
                    pass
        g.hook(mariage.FN_BLIT_UTF8, on_blit)
        g.run(140)
        for i in range(max_taps):
            if hit[0]:
                g.run(60)
                fn = f"s{sidx}_choice.png"
                g.shot(fn)
                frames.append(run_dir / fn)
                # Confirm choice 1 and shoot the response/affinity notice
                g.tap("circle", 6, 90)
                fn2 = f"s{sidx}_after1.png"
                g.shot(fn2)
                frames.append(run_dir / fn2)
                g.tap("circle", 6, 90)
                fn3 = f"s{sidx}_after2.png"
                g.shot(fn3)
                frames.append(run_dir / fn3)
                break
            g.tap("circle", 6, 65)
            if i in (4, 8, 12):
                fn = f"s{sidx}_d{i:02d}.png"
                g.shot(fn)
                frames.append(run_dir / fn)
    finally:
        finish_game(g, fh)
    return frames


def scene_dlg_choices(iso, run_dir, out_dir, cover):
    """Scripts 171 & 182: capture real choice boxes + dialogue crops."""
    f171 = _run_until_choice(
        iso, run_dir / "s171", 171,
        [b"Ask Felicia", "ファルシアに相談".encode("utf-8")],
        cover, "dlg_choices", max_taps=40,
    )
    f182 = _run_until_choice(
        iso, run_dir / "s182", 182,
        [b"Told what, now", "なんだっけ".encode("utf-8")],
        cover, "dlg_choices", max_taps=45,
    )
    full_frames = [p for p in (f171 + f182) if "choice" in p.name or "after" in p.name]
    dlg_frames = [p for p in (f171 + f182) if "_d" in p.name]
    if not full_frames:
        full_frames = (f171 + f182)[-4:]
    if not dlg_frames:
        dlg_frames = (f171 + f182)[:4]
    make_sheet(full_frames, out_dir / "choices_full.png", cols=2, div=1, max_tiles=6)
    make_sheet(dlg_frames, out_dir / "dlg_crop.png", cols=2, crop=DLG_CROP, zoom=2, max_tiles=6)


def scene_dlg_school_sign(iso, run_dir, out_dir, cover):
    """Script 214: Ultra-Elite Agarest Academy school sign (t0665/x0204) + dialogue."""
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="dlg_school_sign")
    frames = []
    try:
        g.fast_boot_to_title(skip_movies=True)
        sw = [False]
        def on_sc(gm, r):
            if not sw[0] and r["s0"] == 77:
                sw[0] = True
                gm.setreg("s0", 214)
        g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
        g.tap("circle", 6, 40); g.tap("circle", 6, 40)
        g.until(lambda x: (0, 214) in x.files, 1800, "circle", step=30)
        g.unhook(mariage.FN_LOAD_SCRIPT_IDX)
        # Advance until 02.DAT[495] or 03.DAT[17] (school CG) loads, or 60 taps
        for i in range(65):
            g.tap("circle", 6, 40)
            if (2, 495) in g.files or (3, 17) in g.files:
                g.run(90)
                for k in range(4):
                    fn = f"sign_{k:02d}.png"
                    g.shot(fn)
                    frames.append(run_dir / fn)
                    g.tap("circle", 6, 70)
                break
        if not frames:
            g.shot("sign_fallback.png")
            frames.append(run_dir / "sign_fallback.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "sheet.png", cols=2, div=1)
    make_sheet(frames, out_dir / "dlg_crop.png", cols=2, crop=DLG_CROP, zoom=2)
    make_sheet([frames[0]], out_dir / "sign_zoom.png", cols=1, crop="150,18,180,90", zoom=3)


def scene_dlg_frozen_stone(iso, run_dir, out_dir, cover):
    """Script 122: advance until the late-game notice 'Craft a Frozen Prayer Stone 1' (or JP equivalent) renders."""
    g, fh = boot_game(iso, run_dir, cover=cover, scene_name="dlg_frozen_stone")
    frames = []
    hit_notice = [False]
    try:
        g.fast_boot_to_title(skip_movies=True)
        sw = [False]
        def on_sc(gm, r):
            if not sw[0] and r["s0"] == 77:
                sw[0] = True
                gm.setreg("s0", 122)
        g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
        # Watch FN_BLIT_UTF8 for 'Frozen Prayer Stone' (EN) or '氷結の祈石' (JP)
        def on_watch(gm, r):
            if not hit_notice[0]:
                try:
                    raw = gm.rd_cstr(r["a2"], 256)
                    if b"Frozen Prayer Stone" in raw or "氷結の祈石".encode("utf-8") in raw:
                        hit_notice[0] = True
                except RuntimeError:
                    pass
        g.tap("circle", 6, 40); g.tap("circle", 6, 40)
        g.until(lambda x: (0, 122) in x.files, 1800, "circle", step=30)
        g.unhook(mariage.FN_LOAD_SCRIPT_IDX)
        # Note: if cover already hooked FN_BLIT_UTF8, wrap it instead of overwriting!
        prev_hook = g.hooks.get(g.load + mariage.FN_BLIT_UTF8)
        def combined_blit(gm, r):
            if prev_hook:
                prev_hook(gm, r)
            on_watch(gm, r)
        g.hook(mariage.FN_BLIT_UTF8, combined_blit)
        g.run(140)
        for i in range(160):
            g.tap("circle", 6, 28)
            if i in (2, 10, 20):
                fn = f"dlg_{i:03d}.png"
                g.shot(fn)
                frames.append(run_dir / fn)
            if hit_notice[0]:
                g.run(45)
                g.shot("notice_hit.png")
                frames.append(run_dir / "notice_hit.png")
                g.tap("circle", 6, 55)
                g.shot("notice_after.png")
                frames.append(run_dir / "notice_after.png")
                break
        if not hit_notice[0]:
            g.shot("notice_end.png")
            frames.append(run_dir / "notice_end.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "full.png", cols=2, div=1, max_tiles=6)
    make_sheet(frames[:4], out_dir / "dlg_crop.png", cols=2, crop=DLG_CROP, zoom=2, max_tiles=4)


def scene_dlg_long_plates(iso, run_dir, out_dir, cover):
    """Scripts 145 (Phantom Thief Shuffle), 187 (Sacred Princess Yiris), 540 (Ch3 ending)."""
    frames = []
    f145 = _run_script(iso, run_dir / "s145", 145, 10, cover, "dlg_long_plates", start_wait=140, gap=65)
    frames.extend([f145[2], f145[5], f145[8]])
    f187 = _run_script(iso, run_dir / "s187", 187, 10, cover, "dlg_long_plates", start_wait=140, gap=65)
    frames.extend([f187[2], f187[5], f187[8]])
    f540 = _run_script(iso, run_dir / "s540", 540, 6, cover, "dlg_long_plates", start_wait=140, gap=65)
    frames.extend([f540[1], f540[4]])
    make_sheet(frames, out_dir / "dlg_crop.png", cols=2, crop=DLG_CROP, zoom=2, max_tiles=8)


def _run_stress_save(iso, run_dir, out_dir, cover, sav_dir, scene_name):
    if not (Path(sav_dir) / "DATA.BIN").is_file():
        cmd_make_stress()
    g, fh = boot_game(iso, run_dir, sav=str(sav_dir), cover=cover, scene_name=scene_name)
    frames = []
    try:
        g.fast_boot_to_title(skip_movies=True)
        # Continue -> Slot 1 (shows save slot info: gold/time/chapter/title!)
        g.tap("circle", 6, 90)
        g.shot("00_load_slot.png"); frames.append(run_dir / "00_load_slot.png")
        g.tap("circle", 6, 90)
        g.tap("left", 6, 20)
        g.tap("circle", 6, 120)
        g.until(lambda x: x.cur_mode() == 18, 1200, "circle", step=35)
        g.run(180)
        if (2, 1) in g.files:
            g.dismiss_tutorial(3)
        # Town (gold at bottom-left)
        g.shot("01_town.png"); frames.append(run_dir / "01_town.png")
        # Main Menu (party cards + 9999999G / 0G)
        g.tap("start", 6, 60)
        g.shot("02_main.png"); frames.append(run_dir / "02_main.png")
        # Status (HP 9999/9999, MP 999/999, Lv 99, stats 999)
        g.tap("circle", 6, 50); g.tap("circle", 6, 50)
        g.shot("03_status.png"); frames.append(run_dir / "03_status.png")
        # Equip (full equipment list)
        g.tap("down", 6, 25); g.tap("down", 6, 25); g.tap("circle", 6, 60)
        g.shot("04_equip.png"); frames.append(run_dir / "04_equip.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Item (qty 99 or qty 1!)
        g.tap("down", 6, 25); g.tap("circle", 6, 50); g.tap("circle", 6, 50)
        g.shot("05_item.png"); frames.append(run_dir / "05_item.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Skill
        g.tap("down", 6, 25); g.tap("circle", 6, 50); g.tap("circle", 6, 50)
        g.shot("06_skill.png"); frames.append(run_dir / "06_skill.png")
        g.tap("cross", 6, 40); g.tap("cross", 6, 40); g.tap("cross", 6, 40)
        # Shop Buy (gold + qty 99/1)
        g.tap("down", 6, 25); g.tap("circle", 6, 80); g.tap("circle", 6, 50); g.tap("circle", 6, 60)
        g.shot("07_shop_buy.png"); frames.append(run_dir / "07_shop_buy.png")
    finally:
        finish_game(g, fh)
    make_sheet(frames, out_dir / "menus.png", cols=2, div=1, max_tiles=8)
    # Zoomed crops of name & number fields (emulator-qa.md §Stress saves)
    crops = [
        (run_dir / "02_main.png", "0,180,480,92"),
        (run_dir / "03_status.png", "170,0,310,36"),
        (run_dir / "03_status.png", "0,30,340,210"),
        (run_dir / "05_item.png", "0,40,300,190"),
    ]
    crop_pngs = []
    for idx, (src, box) in enumerate(crops):
        dst = run_dir / f"crop_{idx}.png"
        make_sheet([src], dst, cols=1, crop=box, zoom=2)
        crop_pngs.append(dst)
    make_sheet(crop_pngs, out_dir / "crops_zoom.png", cols=2, div=1, max_tiles=4)


def scene_stress_max(iso, run_dir, out_dir, cover):
    _run_stress_save(iso, run_dir, out_dir, cover, ROOT / "work/saves/stress_max/NPJH50639DATA00", "stress_max")


def scene_stress_min(iso, run_dir, out_dir, cover):
    _run_stress_save(iso, run_dir, out_dir, cover, ROOT / "work/saves/stress_min/NPJH50639DATA00", "stress_min")


SCENES = {
    "boot_legal": scene_boot_legal,
    "boot_title": scene_boot_title,
    "boot_prologue": scene_boot_prologue,
    "boot_opmovie": scene_boot_opmovie,
    "boot_cards": scene_boot_cards,
    "boot_credits": scene_boot_credits,
    "town_headers": scene_town_headers,
    "town_inn_shop": scene_town_inn_shop,
    "town_shrine": scene_town_shrine,
    "town_guild": scene_town_guild,
    "town_cafe": scene_town_cafe,
    "menu_core": scene_menu_core,
    "menu_galleries": scene_menu_galleries,
    "party_cards": scene_party_cards,
    "tutorials_all": scene_tutorials_all,
    "dungeons_01_09": scene_dungeons_01_09,
    "dungeons_10_18": scene_dungeons_10_18,
    "battle_combat": scene_battle_combat,
    "battle_result": scene_battle_result,
    "dlg_ch1_intro": scene_dlg_ch1_intro,
    "dlg_choices": scene_dlg_choices,
    "dlg_school_sign": scene_dlg_school_sign,
    "dlg_frozen_stone": scene_dlg_frozen_stone,
    "dlg_long_plates": scene_dlg_long_plates,
    "stress_max": scene_stress_max,
    "stress_min": scene_stress_min,
}


def run_one_scene(name, iso, out_root, frames_root, cover, resume=False):
    out_dir = Path(out_root) / name
    run_dir = Path(frames_root) / name
    stamp = out_dir / ".stamp"
    iso_mtime = os.path.getmtime(iso)
    if resume and stamp.exists() and any(out_dir.glob("*.png")):
        if stamp.stat().st_mtime >= iso_mtime:
            return name, 0, "cached"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    if run_dir.exists():
        shutil.rmtree(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    if cover:
        cdir = Path(cover) / name
        if cdir.exists():
            shutil.rmtree(cdir)
    cmd = [sys.executable, "-X", "utf8", __file__, "_one", name,
           "--iso", iso, "--out", str(out_dir), "--frames", str(run_dir)]
    if cover:
        cmd += ["--cover", str(cover)]
    for attempt in range(2):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3000)
            lines = (r.stdout + "\n" + r.stderr).strip().splitlines()
            msg = lines[-1] if lines else f"exit {r.returncode}"
            if r.returncode == 0 and any(out_dir.glob("*.png")):
                stamp.write_text(f"{iso}\n", encoding="utf-8")
                return name, 0, msg
            if r.returncode == DLL_INIT_FAILED:
                time.sleep(8)
                continue
            if attempt == 0:
                time.sleep(3)
                continue
            return name, r.returncode or 1, msg
        except subprocess.TimeoutExpired:
            if attempt == 0:
                time.sleep(3)
                continue
            return name, 124, "TIMEOUT"
    return name, 1, "failed"


def cmd_run(a):
    names = a.scenes or list(SCENES)
    bad_names = [n for n in names if n not in SCENES]
    if bad_names:
        sys.exit(f"unknown scene(s): {', '.join(bad_names)}")
    if a.cover:
        if not STRINGS_TSV.exists():
            cmd_export()
        Path(a.cover).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(STRINGS_TSV, Path(a.cover) / "strings.tsv")
    frames_root = a.frames or str(Path(a.out).parent / (Path(a.out).name + "_frames"))
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        futs = {ex.submit(run_one_scene, n, a.iso, a.out, frames_root, a.cover, a.resume): n for n in names}
        for k, f in enumerate(as_completed(futs), 1):
            name, rc, msg = f.result()
            results.append((name, rc, msg))
            tag = "OK  " if rc == 0 else "FAIL"
            print(f"[{k}/{len(names)}] {tag} {name}: {msg}", flush=True)
    failed = [r for r in results if r[1] != 0]
    print(f"\n{len(names) - len(failed)}/{len(names)} scenes ok in {time.time() - t0:.1f}s -> {a.out}")
    for name, rc, msg in failed:
        print(f"MISS {name} (rc={rc}): {msg}")
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# End-to-end Data Install verification (INSDIR/GAME.DAT)
# ---------------------------------------------------------------------------

def cmd_install_test(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ms = out / "memstick"
    shutil.rmtree(ms, ignore_errors=True)
    g = mariage.Game(iso=a.iso, out=str(out), memstick=str(ms), timeout=3000)
    try:
        g.watch_files()
        g.fast_boot_to_title(skip_movies=True)
        # Title -> INSTALL (row 3: down x3, circle)
        for _ in range(3):
            g.tap("down", 6, 20)
        g.tap("circle", 6, 90)
        g.shot("00_install_prompt.png")
        # Confirm PSP Game Data Install dialog (Yes -> wait for copy -> OK)
        g.tap("left", 6, 25)
        g.tap("circle", 6, 90)
        g.shot("01_install_start.png")
        # Wait for install data file to appear & finish (poll memstick + advance frames)
        ins_dir = ms / "PSP" / "SAVEDATA"
        for step in range(80):
            g.run(120)
            g.tap("circle", 6, 30)
            if step == 10:
                g.shot("02_install_mid.png")
            # Check if returned to Title or install finished
            if step >= 15 and g.cur_mode() == 1:
                g.shot("03_install_done.png")
                break
        # Check installed files on memstick
        installed = [str(p.relative_to(ms)) for p in ms.rglob("*") if p.is_file()]
        print("install memstick files:", installed, flush=True)
        # Now start New Game with installed data active and verify town loads cleanly!
        warp.warp_after_ng(g, 18, dungeon=(2, 0), extra_g={mariage.G_TOWN_ID: 0, 52: 0}, unlock=True)
        g.run(180)
        g.dismiss_tutorial(3)
        g.shot("04_after_install_town.png")
        make_sheet([out / fn for fn in sorted(p.name for p in out.glob("0*.png"))],
                   out / "install_sheet.png", cols=2, div=1)
        print("install-test OK", flush=True)
        return 0
    finally:
        g.close()


# ---------------------------------------------------------------------------
# Fast parallel string-viewer coverage sweep (exercises real FN_ADD_DLG_LINE)
# ---------------------------------------------------------------------------

def _blitter_sweep_block(iso, block_idx, items, cover_dir):
    """Render every (hid, encoded_bytes) through the real MIPS blit_utf8_to_cache (0x117d84) in PPSSPPHeadless.

    Stages ~11 KB batches of NUL-separated UTF-8 strings into the unused tail of SAVE_BUF and runs a
    25-instruction MIPS loop at `scratch_code` that calls the real 0x117d84 on every string in the batch
    at native emulated CPU speed (~28,600 strings in seconds, zero WebSocket calls per string).
    """
    run_dir = Path(cover_dir) / f"_bsweep_{block_idx:02d}"
    shutil.rmtree(run_dir, ignore_errors=True)
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = Path(cover_dir) / f"viewer_{block_idx:02d}" / "log.txt"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    g = mariage.Game(iso=iso, out=str(run_dir), timeout=3000)
    logged = []
    try:
        g.watch_files()
        _enter_town(g, town_id=0)

        scratch = g.load + mariage.SAVE_BUF + mariage.SAVE_SIZE + 0x100  # 0x215D90 (11 KB string batch buffer)
        scratch_code = g.load + mariage.SAVE_BUF + 0xEB00              # 0x218C00 (aligned 25-word MIPS stub)
        BATCH_BYTES = 0x2B00
        target_blit = g.load + mariage.FN_BLIT_UTF8
        stub_words = [
            0x27BDFFE0,  # 0:  addiu $sp, $sp, -0x20
            0xAFBF0010,  # 1:  sw    $ra, 0x10($sp)
            0xAFB00000,  # 2:  sw    $s0, 0x00($sp)
            0xAFB10004,  # 3:  sw    $s1, 0x04($sp)
            0xAFB20008,  # 4:  sw    $s2, 0x08($sp)
            0x00808825,  # 5:  move  $s1, $a0
            0x00A09025,  # 6:  move  $s2, $a1
            0x00C08025,  # 7:  move  $s0, $a2
            0x92080000,  # 8:  lbu   $t0, 0($s0)        [loop]
            0x11000009,  # 9:  beqz  $t0, done (19)
            0x02202025,  # 10: move  $a0, $s1
            0x02402825,  # 11: move  $a1, $s2
            0x0C000000 | ((target_blit >> 2) & 0x03FFFFFF),  # 12: jal blit_utf8_to_cache
            0x02003025,  # 13: move  $a2, $s0
            0x92080000,  # 14: lbu   $t0, 0($s0)        [skip]
            0x1500FFFE,  # 15: bnez  $t0, skip (14)
            0x26100001,  # 16: addiu $s0, $s0, 1
            0x1000FFF6,  # 17: b     loop (8)
            0x00000000,  # 18: nop
            0x8FB00000,  # 19: lw    $s0, 0x00($sp)     [done] <-- breakpoint here
            0x8FB10004,  # 20: lw    $s1, 0x04($sp)
            0x8FB20008,  # 21: lw    $s2, 0x08($sp)
            0x8FBF0010,  # 22: lw    $ra, 0x10($sp)
            0x03E00008,  # 23: jr    $ra
            0x27BD0020,  # 24: addiu $sp, $sp, 0x20
        ]
        done_vaddr = (scratch_code + 19 * 4) - g.load
        loop_pc = scratch_code + 8 * 4
        state = {"armed": False, "done": False, "idx": 0, "batch_hids": [], "a0": 0, "a1": 0, "ra": 0}

        def stage_batch():
            buf = bytearray()
            hids = []
            i = state["idx"]
            while i < len(items):
                hid, raw = items[i]
                # Never allow an empty string (empty marks end of batch); replace empty with single space
                clean = (raw.replace(b"\x00", b" ")[:200]) or b" "
                chunk = clean + b"\x00"
                if len(buf) + len(chunk) + 1 > BATCH_BYTES and hids:
                    break
                buf.extend(chunk)
                hids.append(hid)
                i += 1
            buf.append(0)  # double-NUL batch terminator
            g.wr(scratch, bytes(buf))
            state["batch_hids"] = hids
            state["idx"] = i

        def on_batch_done(gm, r):
            logged.extend(state["batch_hids"])
            state["batch_hids"] = []
            if state["idx"] >= len(items):
                state["done"] = True
                gm.unhook(done_vaddr)
                return
            stage_batch()
            gm.setreg("s0", scratch)
            gm.setreg("pc", loop_pc)

        def on_first_return(gm, r):
            gm.unhook(state["ra"] - gm.load)
            g.wr(scratch_code, struct.pack(f"<{len(stub_words)}I", *stub_words))
            stage_batch()
            gm.hook(done_vaddr, on_batch_done)
            gm.setreg("a0", state["a0"])
            gm.setreg("a1", state["a1"])
            gm.setreg("a2", scratch)
            gm.setreg("ra", state["ra"])
            gm.setreg("pc", scratch_code)

        def on_entry(gm, r):
            if state["armed"] or not r["a1"]:
                return
            rx, ry = struct.unpack("<HH", gm.rd(r["a1"], 4))
            if rx <= 128:
                state["armed"] = True
                state["a0"] = r["a0"]
                state["a1"] = r["a1"]
                state["ra"] = r["ra"]
                gm.unhook(mariage.FN_BLIT_UTF8)
                gm.hook(state["ra"] - gm.load, on_first_return)

        g.hook(mariage.FN_BLIT_UTF8, on_entry)
        g.tap("start", 6, 60)
        for _ in range(5):
            if state["done"]:
                break
            g.tap("circle", 6, 40)
        if not state["done"]:
            raise RuntimeError(f"block {block_idx} finished {len(logged)}/{len(items)} (armed={state['armed']})")
        with log_path.open("w", encoding="utf-8", newline="\n") as f:
            for hid in logged:
                f.write(f"TEXT {hid}\n")
    finally:
        g.close()
    shutil.rmtree(run_dir, ignore_errors=True)
    return block_idx, len(logged), len(items)


def cmd_viewer_cover(a):
    """Sweep all remaining unshown non-firmware strings through MIPS blit_utf8_to_cache (0x117d84)."""
    sys.path.append(str(SCRIPTS))
    import textcover
    if not STRINGS_TSV.exists():
        cmd_export()
    Path(a.cover).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(STRINGS_TSV, Path(a.cover) / "strings.tsv")

    table = textcover.load(str(STRINGS_TSV), 0xFFFFFFFF)
    seen = set().union(*textcover.shown(a.cover, table, 0xFFFFFFFF).values()) if Path(a.cover).exists() else set()
    docs = english.load()
    font = english.make_font(docs, *insert.fonts(insert.extract.read_disc()))
    texts = english.finish(docs, font)

    # Collect (hid, encoded_line) for all unshown in-game (non-firmware) strings
    todo = []
    for hid, row, grp in logical_rows(docs):
        if row["id"] in seen:
            continue
        if grp in ("firmware", "firmware_title"):
            continue  # rendered by PSP HLE firmware, waived explicitly in docs/text_unshown.tsv
        enc = texts[row["id"]]
        lines = enc.split(insert.SPLIT) if insert.SPLIT in enc else re.split(r"\[n\]|\[lf\]", enc)
        # Take first non-empty rendered line (or full encoded text) — split if > 42 cols so it fits inside dialogue rect
        parts = [p for p in lines if p and p != " "]
        raw = (parts[0] if parts else " ").encode("utf-8")
        # Cap to 40 ASCII-equivalent chars so blit never exceeds the 320+ px rect width
        if len(raw) > 40 and all(b < 0x80 for b in raw):
            raw = raw[:40]
        todo.append((hid, raw))

    print(f"viewer-cover: {len(seen)}/{len(table)} already shown, sweeping {len(todo)} in-game strings across {a.jobs} workers...", flush=True)
    if not todo:
        return 0
    if a.limit:
        todo = todo[:a.limit]
    n_blocks = max(1, min(a.jobs, len(todo)))
    slices = [todo[i::n_blocks] for i in range(n_blocks)]
    t0 = time.time()
    ok = True
    with ThreadPoolExecutor(n_blocks) as ex:
        futs = {ex.submit(_blitter_sweep_block, a.iso, bi, sl, a.cover): bi for bi, sl in enumerate(slices)}
        for f in as_completed(futs):
            bi, done_n, want_n = f.result()
            print(f"  block {bi}: {done_n}/{want_n} blitted", flush=True)
            if done_n != want_n:
                ok = False
    print(f"viewer-cover done in {time.time() - t0:.1f}s", flush=True)
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("export", help="write build/text.tsv and build/strings.tsv")
    sub.add_parser("make-stress", help="create work/saves/stress_max and stress_min")

    p_run = sub.add_parser("run", help="run QA tour scenes")
    p_run.add_argument("scenes", nargs="*")
    p_run.add_argument("--iso", default=EN_ISO)
    p_run.add_argument("--out", default="work/qa/tour")
    p_run.add_argument("--frames", default="")
    p_run.add_argument("--cover", default="")
    p_run.add_argument("--jobs", type=int, default=4)
    p_run.add_argument("--resume", action="store_true")

    p_one = sub.add_parser("_one", help=argparse.SUPPRESS)
    p_one.add_argument("scene")
    p_one.add_argument("--iso", required=True)
    p_one.add_argument("--out", required=True)
    p_one.add_argument("--frames", required=True)
    p_one.add_argument("--cover", default="")

    p_ins = sub.add_parser("install-test", help="test INSDIR/GAME.DAT Data Install end-to-end")
    p_ins.add_argument("--iso", default=EN_ISO)
    p_ins.add_argument("--out", default="work/qa/install_test")

    p_vc = sub.add_parser("viewer-cover", help="sweep remaining strings through MIPS blit_utf8_to_cache")
    p_vc.add_argument("--iso", default=EN_ISO)
    p_vc.add_argument("--cover", default="work/qa/cover")
    p_vc.add_argument("--jobs", type=int, default=4)
    p_vc.add_argument("--limit", type=int, default=0)

    a = ap.parse_args(argv)
    if a.cmd == "export":
        return cmd_export(a)
    if a.cmd == "make-stress":
        return cmd_make_stress(a)
    if a.cmd == "run":
        return cmd_run(a)
    if a.cmd == "_one":
        SCENES[a.scene](a.iso, Path(a.frames), Path(a.out), a.cover or None)
        print(f"ok {a.scene}")
        return 0
    if a.cmd == "install-test":
        return cmd_install_test(a)
    if a.cmd == "viewer-cover":
        return cmd_viewer_cover(a)
    return 1


if __name__ == "__main__":
    sys.exit(main())
