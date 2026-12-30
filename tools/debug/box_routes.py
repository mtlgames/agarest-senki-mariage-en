"""Cold boot to detail views and capture the successive windows in each route."""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import viewer
import warp
import mariage

ROOT = Path("work/qa/markers")
ISO = "build/marker3.iso"
EXTRA = {
    "menu_gallery_monster": "cross;square;triangle;cross",
    "menu_quest": "square;circle;square",
    "town_guild_quest": "circle;square;circle",
    "town_shrine_reinforce": "circle;circle;down;circle",
    "town_inn": "circle;circle;circle",
    "battle_command": "circle;circle;circle;circle",
    "menu_item": "circle;circle;circle",
    "menu_skill": "circle;circle;circle",
    "menu_save": "circle;circle",
    "dungeon_slumber": "tut 3;cross;triangle;square",
    "choices": ";".join(["circle"] * 15),
    "affinity": ";".join(["circle"] * 18),
}


def run(name, dst, game=None):
    folder = dst / name
    if name == "glyphs":
        raw = "".join(map(chr, range(32, 127))) + "  Geolette  Captain Pastram"
        rows = [(f"ascii{i}", raw[i:i+32]) for i in range(0, len(raw), 32)]
        shown = viewer.run_viewer(rows, ISO, str(folder), one_per_box=True)
        return 0 if len(shown) == len(rows) else 1
    by_name = {s["name"]: s for s in warp.read_scenes()}
    if name in ("choices", "affinity"):
        idx = "171" if name == "choices" else "182"
        spec = dict(name=name, kind="script", arg=idx, proof=f"file=0:{idx}", keys=[], settle=150)
    else:
        spec = by_name[name]
    spec["keys"].extend([f'wait {spec["settle"]}', "shot f000"])
    for i, action in enumerate(EXTRA.get(name, "").split(";"), 1):
        if action:
            spec["keys"].extend([action, "wait 100", f"shot f{i:03}"])
    spec["settle"] = 0
    ok, detail = warp.run_scene(spec, ISO, str(folder), game=game)
    print(name, detail, flush=True)
    return 0 if ok else 1


def tour(names, dst):
    """Branch from frame 3 of this very boot. Never use a state from another ISO."""
    dst.mkdir(parents=True, exist_ok=True)
    game = mariage.Game(iso=ISO, out=str(dst), timeout=3000)
    state = str((dst / "boot.ppst").resolve())
    try:
        game.run(3)
        game.save_state(state)
        for i, name in enumerate(names):
            if name == "glyphs":
                raise ValueError("run the viewer separately")
            if i:
                for addr in list(game.hooks):
                    game.unhook(addr - game.load)
                game.press(set())
                game.ws.call("game.state.load", path=state, wait=True)
                game.f = 3
                game.later.clear()
            game.out = str(dst / name)
            if run(name, dst, game):
                return 1
    finally:
        game.close()
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "tour")
    parser.add_argument("--one")
    parser.add_argument("--tour", action="store_true")
    parser.add_argument("scenes", nargs="*")
    args = parser.parse_args()
    if args.one:
        sys.exit(run(args.one, args.out))
    if args.tour:
        sys.exit(tour(args.scenes or list(EXTRA), args.out))

    def launch(name):
        return subprocess.call([sys.executable, "-X", "utf8", __file__, "--one", name,
                                "--out", args.out], timeout=3000)

    with ThreadPoolExecutor(4) as pool:
        sys.exit(max(pool.map(launch, args.scenes or [*EXTRA, "glyphs"])))
