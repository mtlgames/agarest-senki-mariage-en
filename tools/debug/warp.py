"""Cold-boot warp, scene-state library generator, and save-case verifier for Agarest Senki Mariage (PSP).

Single scene or ad-hoc warp:
    python -X utf8 tools/debug/warp.py title [--iso ISO] [--out DIR] [--state-out F] [--text-log] [--shots] [--god]
    python -X utf8 tools/debug/warp.py --script-id 265 --out work/qa/ev265
    python -X utf8 tools/debug/warp.py --dungeon-id 3 --out work/qa/dng3
    python -X utf8 tools/debug/warp.py --town-id 1 --out work/qa/dubhe
    python -X utf8 tools/debug/warp.py --battle-id 1 --god --out work/qa/btl1

Regenerate full scene state library + verify edited saves (Phase 2 done-when check):
    python -X utf8 tools/debug/warp.py regen tools/debug/scenes.tsv --iso build/agarest_mariage_en.iso \\
        --out work/states --jobs 4 [--resume] [--match REGEX] [--sav-cases "work/saves/test_*"]

Make base plain save fixture in-game:
    python -X utf8 tools/debug/warp.py make-base-save --iso build/agarest_mariage_en.iso --out work/saves/base_alcor
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mariage  # noqa: E402
import save as save_mod  # noqa: E402
from mariage import psp  # noqa: E402

SCENES_TSV = os.path.join(HERE, "scenes.tsv")
DLL_INIT_FAILED = 0xC0000142


def read_scenes(path=SCENES_TSV):
    rows = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.split("#", 1)[0].strip()
            if not ln:
                continue
            parts = ln.split("\t")
            if len(parts) != 6:
                raise ValueError(f"{path}: bad row ({len(parts)} cols, want 6): {ln!r}")
            name, kind, arg, proof, keys, settle = parts
            rows.append({
                "name": name,
                "kind": kind,
                "arg": arg,
                "proof": proof,
                "keys": [] if keys in ("", "-") else [k.strip() for k in keys.split(";") if k.strip()],
                "settle": int(settle),
            })
    return rows


def check_proof(g, proof_str):
    if not proof_str or proof_str == "-":
        return True, "ok"
    for item in proof_str.split(","):
        item = item.strip()
        if not item:
            continue
        k, v = item.split("=", 1)
        if k == "file":
            d, idx = (int(x, 0) for x in v.split(":"))
            if (d, idx) not in g.files:
                return False, f"missing file ({d}, {idx}); last={g.files[-6:]}"
        elif k == "mode":
            want = int(v, 0)
            if g.cur_mode() != want:
                return False, f"cur_mode={g.cur_mode()} != {want}"
        elif k == "boot":
            want = int(v, 0)
            if g.boot_state() != want:
                return False, f"boot_state={g.boot_state()} != {want}"
        elif k.startswith("g") and k[1:].isdigit():
            gi, want = int(k[1:]), int(v, 0)
            got = g.get_g(gi)
            if got != want:
                return False, f"G[{gi}]={got} != {want}"
        else:
            raise ValueError(f"unknown proof token: {item!r}")
    return True, "ok"


def run_keys(g, keys):
    for step in keys:
        if step.startswith("wait "):
            g.run(int(step.split()[1]))
        elif step.startswith("tut "):
            g.dismiss_tutorial(int(step.split()[1]))
        elif step.startswith("shot "):
            name = step.split()[1]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
                raise ValueError("invalid shot name")
            g.shot(name + ".png")
        else:
            g.tap(step, 6, 22)


def warp_after_ng(g, mode_id, extra_g=None, dungeon=None, battle_id=None, unlock=True, quests=1, god=False,
                  hook_pc=mariage.FN_NG_INIT_END):
    fired = [False]

    def on_hook(g, r):
        if g.cur_mode() == 8 and not fired[0]:
            fired[0] = True
            if extra_g:
                for k, v in extra_g.items():
                    g.set_g(k, v)
            if dungeon:
                g.set_dungeon_spawn(dungeon[0], dungeon[1])
            if battle_id is not None:
                g.set_battle_encounter(battle_id)
            if unlock:
                g.unlock_all(quests=quests)
            if god:
                g.set_god_mode()
            g.set_g(mariage.G_NEXT_MODE, mode_id)

    g.hook(hook_pc, on_hook)
    g.tap("circle", 6, 40)  # NEW GAME -> difficulty
    g.tap("circle", 6, 40)  # NORMAL
    ok = g.until(lambda g: g.cur_mode() == mode_id, 1500, None, step=20)
    g.unhook(hook_pc)
    return ok


def run_scene(spec, iso, out, state_out=None, text_log=False, shots=False, god=False, sav=None, game=None):
    os.makedirs(out, exist_ok=True)
    plain = bool(sav)
    g = game or mariage.Game(iso=iso, out=out, sav=sav, plain_save=plain, timeout=3000)
    log_fh = None
    try:
        g.watch_files()
        if text_log:
            log_fh = g.log_text(os.path.join(out, "text.tsv"), shots=shots)
        kind = spec["kind"]
        arg = spec["arg"]

        if kind == "boot":
            g.until(lambda g: (3, 7) in g.files, 900, None, step=15)
        elif kind == "prologue":
            g.fast_boot_to_title(skip_movies=True, stop_at_prologue=True)
        elif kind == "title":
            g.fast_boot_to_title(skip_movies=True)
        elif kind == "title_mode":
            mode_id = int(arg, 0)
            g.fast_boot_to_title(skip_movies=True)
            g.hook(mariage.FN_TITLE_EXIT, lambda g, r, m=mode_id: g.set_g(mariage.G_NEXT_MODE, m))
            g.tap("circle", 6, 40)
            g.tap("circle", 6, 40)
            g.until(lambda g: g.cur_mode() == mode_id, 1200, "circle", step=30)
            g.unhook(mariage.FN_TITLE_EXIT)
        elif kind == "script":
            sidx = int(arg, 0)
            g.fast_boot_to_title(skip_movies=True)
            if sidx != 77:
                swapped = [False]

                def on_sc(g, r):
                    if not swapped[0] and r["s0"] == 77:
                        swapped[0] = True
                        g.setreg("s0", sidx)

                g.hook(mariage.FN_LOAD_SCRIPT_IDX, on_sc)
            g.tap("circle", 6, 40)
            g.tap("circle", 6, 40)
            g.until(lambda g: (0, sidx) in g.files, 1800, "circle", step=30)
            if sidx != 77:
                g.unhook(mariage.FN_LOAD_SCRIPT_IDX)
        elif kind == "town":
            parts = arg.split(":")
            town_id = int(parts[0], 0)
            keep_tut = "tut" in parts[1:]
            quests = 2 if "q2" in parts[1:] else 1
            g.fast_boot_to_title(skip_movies=True)
            if town_id > 0:
                g.hook(mariage.FN_TOWN_LOAD, lambda g, r, tid=town_id + 1: g.setreg("a0", tid))
            warp_after_ng(g, 18, dungeon=(2, town_id), extra_g={mariage.G_TOWN_ID: town_id, 52: town_id},
                          unlock=True, quests=quests, god=god)
            g.run(180)
            if town_id > 0:
                g.unhook(mariage.FN_TOWN_LOAD)
            if not keep_tut:
                g.dismiss_tutorial(3)
        elif kind == "prebattle":
            g.fast_boot_to_title(skip_movies=True)
            warp_after_ng(g, 24, unlock=True, god=god)
        elif kind == "dungeon":
            parts = arg.split(":")
            dng_id = int(parts[0], 0)
            spawn_id = int(parts[1], 0) if len(parts) > 1 else 2
            g.fast_boot_to_title(skip_movies=True)
            warp_after_ng(g, 16, dungeon=(dng_id, spawn_id), unlock=True, god=god)
        elif kind == "battle":
            btl_id = int(arg, 0)
            g.fast_boot_to_title(skip_movies=True)
            warp_after_ng(g, 17, battle_id=btl_id, unlock=True, god=god)
        else:
            raise ValueError(f"unknown scene kind: {kind!r}")

        run_keys(g, spec["keys"])
        if spec["settle"] > 0:
            g.run(spec["settle"])

        proof_png = os.path.join(out, "proof.png")
        g.shot("proof.png")
        with open(os.path.join(out, "files.txt"), "w", encoding="utf-8") as ff:
            ff.write(" ".join(f"{d}:{i}" for d, i in g.files))
        ok_proof, why_proof = check_proof(g, spec["proof"])
        if not ok_proof:
            return False, f"proof failed: {why_proof} (f={g.f})"
        if psp.blank(proof_png):
            return False, f"blank proof.png (mode={g.cur_mode()} f={g.f})"
        if state_out:
            g.save_state(os.path.abspath(state_out))
        return True, f"mode={g.cur_mode()} f={g.f}"
    finally:
        if log_fh:
            log_fh.close()
        if game is None:
            g.close()


def make_base_save(iso, dst_parent):
    """Warp to Alcor and save in-game to Slot 1 using plain-save config, writing dst_parent/NPJH50639DATA00."""
    tmp = os.path.join("work", "qa", "_make_base_save")
    os.makedirs(tmp, exist_ok=True)
    g = mariage.Game(iso=iso, out=tmp, plain_save=True, timeout=240)
    try:
        g.watch_files()
        g.fast_boot_to_title(skip_movies=True)
        warp_after_ng(g, 18, extra_g={mariage.G_TOWN_ID: 0}, unlock=True)
        g.run(180)
        g.dismiss_tutorial(3)
        # START -> Main Menu -> Save (row 7) -> Slot 1 -> confirm PSP save dialog
        g.tap("start", 6, 60)
        for _ in range(7):
            g.tap("down", 6, 15)
        g.tap("circle", 6, 90)
        g.tap("circle", 6, 60)
        g.tap("up", 6, 20)
        g.tap("circle", 6, 120)
        g.tap("circle", 6, 120)
        g.tap("circle", 6, 90)
        src = os.path.join(tmp, "memstick", "PSP", "SAVEDATA", "NPJH50639DATA00")
        if not os.path.isfile(os.path.join(src, "DATA.BIN")):
            raise RuntimeError(f"in-game save failed: {src}/DATA.BIN not created")
        dst = os.path.join(dst_parent, "NPJH50639DATA00")
        if os.path.exists(dst):
            shutil.rmtree(dst)
        os.makedirs(dst_parent, exist_ok=True)
        shutil.copytree(src, dst)
        print(f"created base save: {dst}")
        return dst
    finally:
        g.close()


def verify_sav_case(iso, sav_path, out_root):
    """Cold boot with plain save SAV_PATH -> Title > CONTINUE > Slot 1 -> verify RAM gold/level/mode + non-blank shot."""
    data_bin = save_mod.find_data_bin(sav_path)
    save_dir = os.path.dirname(os.path.abspath(data_bin))
    info = save_mod.read_summary(open(data_bin, "rb").read())
    case_name = os.path.basename(os.path.dirname(save_dir)) if os.path.basename(save_dir).startswith("NPJH") else os.path.basename(save_dir)
    out = os.path.join(out_root, "_sav", case_name)
    os.makedirs(out, exist_ok=True)

    g = mariage.Game(iso=iso, out=out, sav=save_dir, plain_save=True, timeout=240)
    try:
        g.watch_files()
        g.fast_boot_to_title(skip_movies=True)
        # When a save exists, Title defaults the cursor to CONTINUE (row 1): press Circle directly!
        g.tap("circle", 6, 90)
        g.tap("circle", 6, 90)
        g.tap("left", 6, 20)
        g.tap("circle", 6, 120)
        ok = g.until(lambda g: g.cur_mode() == info["mode"], 1200, "circle", step=35)
        if not ok:
            g.shot("fail.png")
            return f"{case_name}: never reached mode {info['mode']} (cur={g.cur_mode()}) ({out})"
        g.run(180)
        # Dismiss town tutorial if it popped up
        if (2, 1) in g.files:
            g.dismiss_tutorial(3)
        g.shot("proof.png")
        if psp.blank(os.path.join(out, "proof.png")):
            return f"{case_name}: blank proof.png ({out})"
        got_gold = g.get_gold()
        got_lv = g.get_char0_level()
        want_lv = info["chars"][0][2] if info["chars"] else 1
        if got_gold != info["gold"] or got_lv != want_lv:
            return f"{case_name}: RAM mismatch gold={got_gold} (want {info['gold']}), lv={got_lv} (want {want_lv}) ({out})"
        shutil.copy(os.path.join(out, "proof.png"), os.path.join(out_root, f"_sav_{case_name}.png"))
        return None
    finally:
        g.close()


def run_scene_subprocess(row, iso, out_root, resume=False, god=False, timeout=3000):
    name = row["name"]
    state_dst = os.path.join(out_root, f"{name}.ppst")
    png_dst = os.path.join(out_root, f"{name}.png")
    run_dir = os.path.join(out_root, "_run", name)
    stamp = os.path.join(run_dir, "scene.txt")
    src_mtime = max(os.path.getmtime(iso), os.path.getmtime(__file__), os.path.getmtime(mariage.__file__))
    if (resume and os.path.exists(state_dst) and os.path.exists(png_dst)
            and os.path.getmtime(state_dst) >= src_mtime
            and os.path.exists(stamp) and open(stamp, encoding="utf-8").read() == repr(row)):
        return name, 0, f"cached {name}"

    cmd = [sys.executable, "-X", "utf8", __file__, name,
           "--iso", iso, "--out", run_dir, "--state-out", state_dst]
    if god:
        cmd.append("--god")
    last_out = ""
    for attempt in range(2):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout)
            last_out = (r.stdout + r.stderr).strip().splitlines()
            msg = last_out[-1] if last_out else f"exit {r.returncode}"
            if r.returncode == 0 and os.path.exists(state_dst) and os.path.exists(os.path.join(run_dir, "proof.png")):
                shutil.copy(os.path.join(run_dir, "proof.png"), png_dst)
                with open(stamp, "w", encoding="utf-8") as sf:
                    sf.write(repr(row))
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
            return name, 124, f"TIMEOUT ({timeout}s)"
    return name, 1, "failed"


def same_picture(out_root, rows):
    by = {}
    for row in rows:
        p = os.path.join(out_root, f"{row['name']}.png")
        if os.path.exists(p):
            by.setdefault(open(p, "rb").read(), []).append(row["name"])
    return [g for g in by.values() if len(g) > 1]


def ensure_default_sav_cases(iso, pattern):
    """If pattern matches nothing under work/saves/test_*, bootstrap base_alcor + test_rich/test_max."""
    found = sorted(glob.glob(pattern))
    if found:
        return found
    if "work/saves/test_" not in pattern.replace("\\", "/"):
        return []
    base = os.path.join("work", "saves", "base_alcor", "NPJH50639DATA00")
    if not os.path.isfile(os.path.join(base, "DATA.BIN")):
        make_base_save(iso, os.path.join("work", "saves", "base_alcor"))
    save_mod.main(["edit", base, os.path.join("work", "saves", "test_rich", "NPJH50639DATA00"),
                   "--gold", "123456", "--playtime", "3661", "--level", "50", "--quests", "2"])
    save_mod.main(["edit", base, os.path.join("work", "saves", "test_max", "NPJH50639DATA00"),
                   "--gold", "9999999", "--playtime", "359999", "--level", "99", "--max-stats",
                   "--unlock-all", "--quests", "3", "--clear-count", "3"])
    return sorted(glob.glob(pattern))


def cmd_regen(a):
    rows = read_scenes(a.scenes)
    if a.match:
        rows = [r for r in rows if re.search(a.match, r["name"])]
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        futs = {ex.submit(run_scene_subprocess, r, a.iso, a.out, a.resume, a.god): r["name"] for r in rows}
        for n, f in enumerate(as_completed(futs), 1):
            name, rc, msg = f.result()
            results.append((name, rc, msg))
            tag = "OK  " if rc == 0 else "FAIL"
            print(f"[{n}/{len(rows)}] {tag} {name}: {msg}", flush=True)

    sav_misses = []
    sav_paths = ensure_default_sav_cases(a.iso, a.sav_cases) if a.sav_cases else []
    if a.sav_cases and not sav_paths:
        sys.exit(f"--sav-cases {a.sav_cases}: no matching saves")
    for sp in sav_paths:
        err = verify_sav_case(a.iso, sp, a.out)
        if err:
            sav_misses.append(err)
            print(f"[SAV] FAIL {err}", flush=True)
        else:
            print(f"[SAV] OK   {sp}", flush=True)

    with open(os.path.join(a.out, "results.tsv"), "w", encoding="utf-8") as rf:
        for name, rc, msg in sorted(results):
            rf.write(f"{name}\t{rc}\t{msg}\n")

    bad = [r for r in results if r[1] != 0]
    dups = same_picture(a.out, rows)
    total = len(rows) + len(sav_paths)
    passed = total - len(bad) - len(sav_misses)
    print(f"\n{passed}/{total} ok in {time.time()-t0:.1f}s ({len(rows)} scenes -> {a.out}, {len(sav_paths)} saves)")
    for name, rc, msg in bad:
        print(f"MISS {name}: {msg}")
    for err in sav_misses:
        print(f"MISS SAV {err}")
    for g in dups:
        print("SAME PICTURE", *g)
    if bad or sav_misses or dups:
        return 1
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "regen":
        ap = argparse.ArgumentParser(prog="warp.py regen")
        ap.add_argument("scenes", nargs="?", default=SCENES_TSV)
        ap.add_argument("--iso", default=mariage.ORIG)
        ap.add_argument("--out", default="work/states")
        ap.add_argument("--jobs", type=int, default=4)
        ap.add_argument("--resume", action="store_true")
        ap.add_argument("--match", default="")
        ap.add_argument("--god", action="store_true")
        ap.add_argument("--sav-cases", help="glob of plain save folders to boot-check")
        return cmd_regen(ap.parse_args(argv[1:]))

    if argv and argv[0] == "make-base-save":
        ap = argparse.ArgumentParser(prog="warp.py make-base-save")
        ap.add_argument("--iso", default=mariage.ORIG)
        ap.add_argument("--out", default="work/saves/base_alcor")
        a = ap.parse_args(argv[1:])
        make_base_save(a.iso, a.out)
        return 0

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", nargs="?", help="scene name from tools/debug/scenes.tsv")
    ap.add_argument("--iso", default=mariage.ORIG)
    ap.add_argument("--out", help="output directory (default work/qa/warp/<scene>)")
    ap.add_argument("--state-out", help="save PPSSPP savestate (.ppst) at end")
    ap.add_argument("--scenes", default=SCENES_TSV)
    ap.add_argument("--text-log", action="store_true", help="log every UTF-8 string blitted to text.tsv")
    ap.add_argument("--shots", action="store_true", help="with --text-log, capture a shot for each new string")
    ap.add_argument("--god", action="store_true", help="max level/HP/MP/stats on active party")
    ap.add_argument("--sav", help="seed memstick SAVEDATA from folder (uses plain-save config)")
    ap.add_argument("--script-id", type=int, help="ad-hoc warp to 00.DAT[N] event script (75..621)")
    ap.add_argument("--dungeon-id", type=int, help="ad-hoc warp to dungeon N (2..19 -> 02.DAT[724..741])")
    ap.add_argument("--town-id", type=int, help="ad-hoc warp to town N (0..7)")
    ap.add_argument("--battle-id", type=int, help="ad-hoc warp to battle group N")
    a = ap.parse_args(argv)

    if a.script_id is not None:
        spec = {"name": f"script_{a.script_id}", "kind": "script", "arg": str(a.script_id),
                "proof": f"file=0:{a.script_id}", "keys": ["wait 120", "circle"], "settle": 90}
    elif a.dungeon_id is not None:
        spec = {"name": f"dungeon_{a.dungeon_id}", "kind": "dungeon", "arg": str(a.dungeon_id),
                "proof": f"mode=16,file=2:{722 + a.dungeon_id}", "keys": [], "settle": 180}
    elif a.town_id is not None:
        spec = {"name": f"town_{a.town_id}", "kind": "town", "arg": str(a.town_id),
                "proof": f"mode=18,g31={a.town_id}", "keys": [], "settle": 60}
    elif a.battle_id is not None:
        spec = {"name": f"battle_{a.battle_id}", "kind": "battle", "arg": str(a.battle_id),
                "proof": "mode=17", "keys": ["wait 240", "tut 4"], "settle": 60}
    elif a.scene:
        by_name = {r["name"]: r for r in read_scenes(a.scenes)}
        if a.scene not in by_name:
            sys.exit(f"unknown scene {a.scene!r}; available: {', '.join(by_name)}")
        spec = by_name[a.scene]
    else:
        ap.error("specify a SCENE name, regen, make-base-save, or --script-id/--dungeon-id/--town-id/--battle-id")

    out = a.out or os.path.join("work", "qa", "warp", spec["name"])
    try:
        ok, info = run_scene(spec, a.iso, out, state_out=a.state_out,
                             text_log=a.text_log, shots=a.shots, god=a.god, sav=a.sav)
    except Exception as e:
        ok, info = False, f"crash {e!r}"
    print("ok" if ok else "FAIL", spec["name"], info)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
