"""Build and verify a full-width marker disc. Run from the project root."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import insert

ISO = Path("build/agarest_mariage_markers.iso")
OUT = Path("work/qa/markers")
BOXES = Path("docs/boxes.tsv")
FORMAT = r"%[0-9]*[ds]"
BREAK = r"(\[n\]|\[lf\])"


def group(row):
    box, jp, addr = row["box"], row["jp"], row["offset"]
    if row["status"] == "data":
        return None
    if jp == "アガレスト戦記 Mariage":
        return "firmware_title"
    if box == "event":
        if "上がった" in jp or "上昇" in jp:
            return "notice"
        if "へ行く" in jp or jp == "一人は選べない":
            return "choice"
        return "tag"
    if box in ("speakers_name", "town_speaker", "dungeon0_speaker", "dungeon1_speaker"):
        return "tag"
    if box in ("town_line", "dungeon0_line", "dungeon1_line"):
        return "dialogue"
    if box.startswith("map"):
        return "area"
    if box == "credits_credit":
        if (row["ptr"][0] - 4) % 20 == 12:
            return "credit_right"
        return "credit_left" if row["offset"] in PAIRED else "credit_single"
    if box.startswith("db"):
        if box == "db00_name":
            return "party"
        if box == "db01_name":
            return "enemy"
        if box.endswith("description"):
            return "detail"
        return "trait" if box == "db62_name" else "item"
    if box != "system":
        return box
    if jp in ("は　い", "いいえ"):
        return "answer"
    if 0x1815d8 <= addr < 0x181800 or 0x181cd0 <= addr <= 0x181d28 or addr >= 0x184038:
        return "button"
    if (0x17ec54 <= addr < 0x17efc4 or 0x181198 <= addr <= 0x181468
            or 0x1818b0 <= addr <= 0x1818fc or 0x182260 <= addr <= 0x1822c8
            or 0x1825d0 <= addr <= 0x182730 or addr == 0x183df8):
        return "help"
    if addr == 0x17e694 or 0x17e6b8 <= addr <= 0x17e6d8:  # the elements: parts of "Earth.Water Res 2 Rank Up"
        return "label"
    if 0x17e65c <= addr <= 0x17e6d8 or 0x17eb48 <= addr <= 0x17eb5c:
        return "stat"
    if 0x17e704 <= addr <= 0x17e8d0 or 0x17e9f4 <= addr <= 0x17ea94 or 0x182038 <= addr <= 0x1820b4:
        return "condition"
    if jp == "？" * 9:
        return "label"
    if 0x17ebb0 <= addr <= 0x17ec34:
        return "shop"
    if (0x17eae8 <= addr <= 0x17ec34 or 0x180250 <= addr <= 0x1802a4
            or addr in (0x182304, 0x182318)):
        return "category"
    if 0x181e30 <= addr <= 0x18201c:
        return "area"
    if 0x1834f8 <= addr < 0x183648:
        return "endings_title"
    if ("[lf]" in jp or 0x1824fc <= addr <= 0x182538 or 0x182fe8 <= addr <= 0x1834e8
            or 0x183ca0 <= addr <= 0x183cec or addr == 0x181b50):
        return "firmware"
    if (0x180f60 <= addr <= 0x181040 or 0x17efc4 <= addr <= 0x17f040
            or 0x17fb50 <= addr <= 0x17fc3c):
        return "notice"
    if "？" in jp or "[n]" in jp or len(jp) > 10:
        return "prompt"
    return "label"


def token(number):
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return "".join(alphabet[number // 36**i % 36] for i in (2, 1, 0))


def paired_credits():
    rows = json.loads(Path("script/credits.json").read_bytes())["entries"]
    sites = {p for r in rows for p in r["ptr"]}
    return {r["offset"] for r in rows if any((p - 4) % 20 == 8 and p + 4 in sites for p in r["ptr"])}


PAIRED = paired_credits()


def marker(row, code, width):
    # Keep the resident database inside its original allocation. Most enemy
    # skill descriptions never appear in the early-game menu tour.
    if row["box"] in ("db20_description", "db19_description", "db16_description"):
        width = min(40, width)
    if row["box"].startswith("map"):
        width = min(10, width)
    if row["box"] == "system" and row["offset"] == 0x1815d8:
        width = min(6, width)
    parts = re.split(BREAK, row["jp"])
    for i in range(0, len(parts), 2):
        line = parts[i]
        args = "".join(re.findall(FORMAT, line))
        limit = width
        if row["box"] == "system":
            limit = min(limit, len(line.encode()) - len(args))
            if row["offset"] in (0x182d4c, 0x182d80, 0x182d9c, 0x182db8, 0x182dd4,
                                0x182e0c, 0x182e2c, 0x182ea4):
                limit = min(limit, 9)  # prepend opener and 18-cell quest title
            if i and line in ("は　い", "いいえ"):
                limit = min(limit, 6)
        if row["box"] == "tutorial_page":
            indent = len(line) - len(line.lstrip("　"))
            prefix = "　" * indent
            limit = min(12 if i == 0 else 30, width - indent)
        elif row["box"] == "bestiary_description" and i:
            prefix = ""
            limit = 46
        else:
            prefix = ""
        size = max(0, limit - len(prefix))
        tag = f"[{code}]" if size >= 5 else code[-size:]
        sample = (tag + " The quick brown fox jumps over the lazy dog! 0123456789 ABCDEFGHIJKLMNOP")
        if size > 5:
            sample = sample[:size - 1] + "|"
        shown = prefix + sample[:size] + args
        if row["box"] == "tutorial_page":
            # NEW, EVENT and diagram gaps are sprite positions, in full-width cells.
            for gap in re.finditer("　{2,}", line):
                if gap.start() and 2 * gap.start() < limit + len(prefix):
                    start = 2 * gap.start() - len(prefix)
                    end = min(len(shown), 2 * gap.end() - len(prefix))
                    shown = shown[:start] + " " * (end - start) + shown[end:]
        parts[i] = shown
    return "".join(parts)


def generate(widths):
    docs = {p.stem: json.loads(p.read_text(encoding="utf8")) for p in sorted(Path("script").glob("*.json"))}
    texts = {}
    rows = []
    for doc in docs.values():
        for row in doc["entries"]:
            key = group(row)
            ident = row["id"]
            if not key:
                texts[ident] = row["jp"]
                continue
            code = token(len(rows))
            texts[ident] = marker(row, code, widths[key])
            rows.append((code, ident, key, row["jp"], texts[ident]))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "index.tsv").open("w", encoding="utf8") as f:
        print("code", "id", "group", "jp", "marker", sep="\t", file=f)
        for record in rows:
            print(*record, sep="\t", file=f)
    print(f"{len(rows)} markers, {len(texts) - len(rows)} layout constants")
    return docs, texts


# Maximum formatted field sizes in the save details and steal notification.
# The three %s fields join two party names and a four-heart rating.
SUBSTITUTIONS = {
    0x17fc3c: (9,), 0x183ca0: (10,), 0x183cb8: (10, 10, 8),
    0x183cc4: (10,), 0x183cd4: (10, 2, 7), 0x183cec: (3, 2, 2),
}


def display(row, text):
    lengths = iter(SUBSTITUTIONS.get(row["offset"], ()) if row["box"] == "system" else ())
    text = re.sub(FORMAT, lambda _: "8" * next(lengths), text)
    return r"\n".join(re.split(r"\[n\]|\[lf\]", text))


def check_fit(row, text, width):
    """Enforce English budgets even on px rows with different Japanese glyph counts."""
    key = group(row)
    lines = display(row, text).split(r"\n")
    if len(lines) != 1 + len(re.findall(BREAK, row["jp"])):
        raise ValueError(f"{row['id']}: changed the number of lines")
    for i, line in enumerate(lines):
        limit = width
        if key == "bestiary_description" and i:
            limit = 46
        if key == "tutorial_page" and len(line) > 30:
            raise ValueError(f"{row['id']}: tutorial character array overflow")
        if key == "dialogue" and len(line) > 32:
            raise ValueError(f"{row['id']}: dialogue character array overflow")
        if key == "prompt" and i and re.split(r"\[n\]|\[lf\]", row["jp"])[i] in ("は　い", "いいえ"):
            limit = 6
        cells = sum(1 if ord(c) < 128 else 2 for c in line)
        if cells > limit:
            raise ValueError(f"{row['id']} line {i + 1}: {cells} cells > {limit}")


def verify_proof(docs, texts):
    title, = docs["title"]["entries"]
    status = json.loads((OUT / "tour/game.json").read_bytes())
    if status["id"] != "NPJH50639" or status["title"] != texts[title["id"]]:
        raise ValueError("PPSSPP did not load the expected SFO marker")
    shots = [Path(line.split("\t")[3]) for line in BOXES.read_text(encoding="utf8").splitlines()
             if line and not line.startswith("#")]
    shots.append(OUT / "tour/dungeon_slumber/f000.png")
    shots.extend(OUT / f"alphabet/glyphs/v{i:04}.png" for i in range(4))
    stamp = ISO.stat().st_mtime_ns
    for shot in shots:
        if not shot.is_file() or shot.stat().st_mtime_ns < stamp:
            raise ValueError(f"missing or stale proof: {shot}")
        if shot.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"bad PNG: {shot}")


def check_boxes(docs, texts, widths):
    from skill import SCRIPTS
    dest = OUT / "text.tsv"
    with dest.open("w", encoding="utf8") as f:
        for doc in docs.values():
            for row in doc["entries"]:
                key = group(row)
                if key:
                    ident = row["id"]
                    check_fit(row, texts[ident], widths[key])
                    print(ident, key, display(row, row["jp"]), display(row, texts[ident]), sep="\t", file=f)
    result = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "boxes.py"),
                             dest, BOXES])
    if result.returncode:
        raise SystemExit(result.returncode)


def smoke():
    subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "emu.py", ISO,
                    "--out", OUT / "smoke", "--timeout", "3000",
                    "--route", "tools/routes/boot.txt", "--smoke"], check=True)


def scan_japanese(docs, texts):
    """Scan complete rebuilt blocks, including bytes outside the pointer inventory."""
    from skill import SCRIPTS
    folder = OUT / "scan"
    folder.mkdir(exist_ok=True)
    table = folder / "utf8.tbl"
    with table.open("w", encoding="utf8") as stream:
        for lo, hi in ((0x3040, 0x30ff), (0x3400, 0x9fff), (0xff66, 0xff9f)):
            for i in range(lo, hi + 1):
                ch = chr(i)
                print(f"{ch.encode().hex()}={ch}", file=stream)
    exe = folder / "unsigned.elf"
    exe.write_bytes(insert.patch_elf(docs["system"], texts))
    pools = folder / "blocks.bin"
    with pools.open("wb") as stream, (folder / "map.tsv").open("w", encoding="utf8") as log:
        def add(name, data):
            print(f"{stream.tell():08x}\t{name}", file=log)
            stream.write(data)
            stream.write(b"\0")

        actual = insert.verify(ISO, docs, texts, scan=add)
    results = [subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "jp_left.py"),
                               path, "--tbl", table, "--kanji-runs", "--min", "2"]).returncode
               for path in (exe, pools)]
    if any(results):
        raise ValueError(f"check Japanese scan of {folder} (ELF, blocks): {results}")
    return actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify", "check"))
    args = parser.parse_args()
    widths = {line.split("\t")[0]: int(line.split("\t")[2])
              for line in BOXES.read_text(encoding="utf8").splitlines() if line and not line.startswith("#")}
    docs, texts = generate(widths)
    stamp = OUT / "build.json"
    if args.action == "build":
        signed = insert.build(ISO, docs, texts)
    if args.action == "check":
        actual = scan_japanese(docs, texts)
    else:
        actual = insert.verify(ISO, docs, texts)
    index = hashlib.sha256((OUT / "index.tsv").read_bytes()).hexdigest()
    info = {"index": index, "eboot": actual}
    if args.action == "build":
        if actual != signed:
            raise ValueError("signed executable readback mismatch")
        stamp.write_text(json.dumps(info), encoding="utf8")
    elif args.action == "check":
        if json.loads(stamp.read_bytes()) != info:
            raise ValueError("stale marker build")
        check_boxes(docs, texts, widths)
        verify_proof(docs, texts)
        smoke()


if __name__ == "__main__":
    main()
