"""Strings of a scene that find no strip in the game's text cache: the game writes them to a null rectangle and stops.

    python -X utf8 tools/debug/text_cache.py SCENE --iso ISO [--scenes TSV] [--out DIR]

A string takes the first free strip at least as wide as it is (0x101ce8), 8 px a column; the strips have fixed widths and
sit in pools. Prints each miss with its pool: width x used/all. Exit 1 on a miss.
"""
import argparse
import struct
import sys
from collections import Counter

import mariage
import warp


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene")
    ap.add_argument("--iso", required=True)
    ap.add_argument("--scenes", default=warp.SCENES_TSV)
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=3000, help="seconds, once the emulator runs")
    a = ap.parse_args()
    spec, = [r for r in warp.read_scenes(a.scenes) if r["name"] == a.scene]
    out = a.out or f"work/qa/text_cache/{a.scene}"
    game = mariage.Game(iso=a.iso, out=out, timeout=a.timeout)
    missed = []

    def miss(g, r):  # after the search: s1 = string, s2 = text object, a1 = strips searched, s3 = past the last
        raw = g.rd(r["s3"] - 8 * r["a1"], 8 * r["a1"])
        every, used = Counter(), Counter()
        for _, _, width, busy in struct.iter_unpack("<4H", raw):
            every[width] += 1
            used[width] += busy != 0
        missed.append(r["s1"])
        print(f"frame {g.f}: no strip for {g.rd32(r['s2'] + 0xc4)} px {g.rd_cstr(r['s1'], 200).decode('utf-8', 'replace')!r}; "
              + ", ".join(f"{w} px {used[w]}/{n}" for w, n in sorted(every.items())), flush=True)

    game.hook(0x101e38, miss, "[s2+0xb4]==0")
    try:
        print(*warp.run_scene(spec, a.iso, out, game=game))
    except RuntimeError as stop:
        print("stopped:", stop)
    finally:
        game.close()
    return bool(missed)


if __name__ == "__main__":
    sys.exit(main())
