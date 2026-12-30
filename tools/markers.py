"""Build and verify a full-width marker disc. Run from the project root."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import insert

ISO = Path("build/marker3.iso")
OUT = Path("work/qa/markers")
BOXES = Path("docs/boxes.tsv")
FORMAT = r"%[0-9]*[ds]"
BREAK = r"(\[n\]|\[lf\])"


def group(row):
    box, jp, addr = row["box"], row["jp"], row["offset"]
    if row["status"] == "data":
        return None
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
        return "credit_right" if (row["ptr"][0] - 4) % 20 == 12 else "credit_left" if (
            (row["ptr"][0] - 4) % 20 == 8 and row["offset"] in PAIRED) else "credit_single"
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
    if addr == 0x17e694:
        return "label"
    if 0x17e65c <= addr <= 0x17e6d8 or 0x17eb48 <= addr <= 0x17eb5c:
        return "stat"
    if 0x17e704 <= addr <= 0x17e8d0 or 0x17e9f4 <= addr <= 0x17ea94 or 0x182038 <= addr <= 0x1820b4:
        return "condition"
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
    parts = re.split(BREAK, row["jp"])
    for i in range(0, len(parts), 2):
        line = parts[i]
        args = "".join(re.findall(FORMAT, line))
        limit = width
        if row["box"] == "system":
            limit = min(limit, len(line.encode()) - len(args))
            if i and line in ("は　い", "いいえ"):
                limit = min(limit, 6)
        if row["box"] == "tutorial_page":
            indent = len(line) - len(line.lstrip("　"))
            prefix = "　" * indent
            limit = min(12 if i == 0 else 30, width - indent)
        else:
            prefix = ""
        size = max(0, limit - len(prefix))
        tag = f"[{code}]" if size >= 5 else code[-size:]
        sample = (tag + " The quick brown fox jumps over the lazy dog! 0123456789 ABCDEFGHIJKLMNOP")
        if size > 5:
            sample = sample[:size - 1] + "|"
        parts[i] = prefix + sample[:size] + args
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


def display(text):
    """Render the two stored break forms as the line separators boxes.py expects."""
    lines = re.split(r"\[n\]|\[lf\]", text)
    return r"\n".join(lines)


def check_boxes(docs, texts):
    from skill import SCRIPTS
    dest = OUT / "text.tsv"
    with dest.open("w", encoding="utf8") as f:
        for doc in docs.values():
            for row in doc["entries"]:
                key = group(row)
                if key:
                    ident = row["id"]
                    print(ident, key, display(row["jp"]), display(texts[ident]), sep="\t", file=f)
    result = subprocess.run([sys.executable, "-X", "utf8", str(Path(SCRIPTS) / "boxes.py"),
                             dest, BOXES])
    if result.returncode:
        raise SystemExit(result.returncode)


def smoke():
    subprocess.run([sys.executable, "-X", "utf8", "tools/skill.py", "emu.py", ISO,
                    "--out", OUT / "smoke", "--timeout", "3000",
                    "--route", "tools/routes/boot.txt", "--smoke"], check=True)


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
        check_boxes(docs, texts)
        smoke()


if __name__ == "__main__":
    main()
