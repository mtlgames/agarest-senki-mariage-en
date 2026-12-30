"""Dump Mariage source text to script/*.json without overwriting translations."""
import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import check_rom
import iso9660
import mariage_dat as dat
import mariage_lz as lz
import mariage_text as mt
from tbl import Table

ISO = ROOT / "rom/Agarest Senki Mariage.iso"
ELF = ROOT / "work/re/EBOOT.ELF"
SCRIPT = ROOT / "script"


@dataclass
class Block:
    name: str
    sources: list
    data: bytes
    base: int | None
    spans: list[mt.Span]

    def raw(self, span):
        return self.data[span.start:span.end]


def leaves(path, data):
    if data[:8] in dat.MAGICS:
        for i, part in enumerate(dat.Index.read(data).unpack(data)):
            if part:
                yield from leaves((*path, i), part)
    else:
        yield path, data


def archive_leaves(files):
    master = files["10.DAT"]
    slots = dat.Index.read(master).unpack(master)
    yield from leaves((10,), master)
    for n, name in enumerate(dat.EXTERNAL[:4]):
        index = dat.Index.read(slots[4 + n], external=True)
        for i, part in enumerate(index.unpack(files[name])):
            if not part:
                continue
            if part[:8] == lz.MAGIC:
                part, _ = lz.decompress(part, lz.chunk_key(name, i))
            yield from leaves((n, i), part)


def read_disc():
    check_rom.check()
    names = {"08.DAT", "10.DAT", *dat.EXTERNAL[:4]}
    paths = {"/PSP_GAME/USRDIR/" + n: n for n in names}
    paths["/PSP_GAME/PARAM.SFO"] = "PARAM.SFO"
    files = {}
    with ISO.open("rb") as disc:
        for path, sector, size, _ in iso9660.listing(disc):
            if path in paths:
                disc.seek(2048 * sector)
                files[paths[path]] = disc.read(size)
    return files


def resource(path):
    return f"{path[0]:02}.DAT" + "".join(f"[{i}]" for i in path[1:])


# Independent of the pointer readers. Check even unselected unpacked resources,
# binary prefixes and the executable for kana runs and known names.
NAMES = ("レイン ファルシア 薫華 パニーニャ ラルク シエラ ジオレット 彩華 ピアディナ "
         "キュプラ ドーズ リフル ティタニア ペルチェ Ａ－ＫＵＭＡ ノーヴァ ルグレ "
         "エギーユ エクリプス リベロス パストラム ブッチャー イーリス アガレスト "
         "アルコル ドゥーベ メラク フェクダ メグレス アリオト ミザール ベルトナーシェ")
RUNS = re.compile(rb"\xe3[\x81-\x83][\x80-\xbf](?:\xe3[\x81-\x83][\x80-\xbf]){2,}"
                  + b"|" + b"|".join(n.encode() for n in NAMES.split()))


def audit(source, data, spans):
    i = 0
    for match in RUNS.finditer(data):
        while i < len(spans) and spans[i].end <= match.start():
            i += 1
        if i == len(spans) or spans[i].start > match.start() or spans[i].end < match.end():
            raise ValueError(f"{source} uncovered text at {match.start():#x}: {match[0]!r}")


def blocks():
    files = read_disc()
    # The original, owner-supplied plaintext resource is a separate input.
    elf = ELF.read_bytes()
    if hashlib.sha1(elf).hexdigest() != "a33cfaa0c03c62db34c0159387bd286485be28ac":
        raise ValueError("expected the original v1.01 EBOOT.ELF")
    system = Block("system", ["EBOOT.ELF"], elf[mt.PH0:], None, mt.system_spans(elf))
    audit("EBOOT.ELF", system.data, system.spans)
    sfo = files["PARAM.SFO"]
    title = Block("title", ["PARAM.SFO"], sfo, None, [mt.title_span(sfo)])
    audit("PARAM.SFO", sfo, title.spans)
    result = [system, title]
    wanted = {p for _, paths, _, _ in mt.tables() for p in paths}
    tables = {}
    for path, data in archive_leaves(files):
        if path in wanted:
            tables[path] = bytes(data)
        elif data[:8] == mt.VM_MAGIC:
            if len(path) != 2 or path[0] != 0:
                raise ValueError(f"unexpected VM at {path}")
            data = bytes(data)
            base, spans = mt.vm_spans(data)
            audit(path, data, spans)
            result.append(Block(f"vm{path[1]:03}", [resource(path)], data, base, spans))
        else:
            audit(path, data, [])
    for name, paths, stride, fields in mt.tables():
        data = tables[paths[0]]
        base, spans = mt.table_spans(data, name, stride, fields)
        for p in paths:
            if tables[p] != data:
                raise ValueError(f"divergent {name} copy at {p}")
            audit(p, tables[p], spans)
        result.append(Block(name, list(map(resource, paths)), data, base, spans))
    return result


def codec(sources):
    # UTF-8 is canonical. Build the Thingy table from the source repertoire
    # plus printable ASCII. NUL between lines differs from an actual LF.
    chars = set(map(chr, range(32, 127)))
    for block in sources:
        for span in block.spans:
            chars.update(block.raw(span).decode("utf-8"))
    lines = ["00=[n]", "0A=[lf]"]
    for char in sorted(chars - {"\0", "\n"}):
        if ord(char) < 32:
            raise ValueError(f"unknown control {ord(char):02X}")
        lines.append(f"{char.encode().hex()}={char}")
    return Table(lines)


def document(block, table, lang="en"):
    doc = {"sources": block.sources, "pool": block.base, "entries": []}
    for span in block.spans:
        raw = block.raw(span)
        jp, used = table.decode(raw, length=len(raw))
        if used != len(raw) or table.encode(jp) != raw:
            raise ValueError(f"{block.name} codec mismatch at {span.start:#x}")
        status = "data" if span.box == "punctuation" or not jp.strip() else "todo"
        doc["entries"].append({
            "id": f"{block.name}_{span.start:06x}", "offset": span.start, "ptr": span.ptr,
            "jp": jp, lang: "", "box": span.box, "status": status,
        })
    return doc


def add_pages(doc, block, names):
    """Dialogue context for translators: the first line of a box gets speaker (and voice id, and the player's choice it
    depends on), the rest its id."""
    rows = {p: e for e in doc["entries"] for p in e["ptr"]}
    branches = mt.vm_branches(block.data)
    for lines, speaker, voice, shares in mt.vm_pages(block.data):
        first = rows[lines[0]]
        if shares:
            first["lines"] = 1  # room for one line: the script adds another to the same box
        if isinstance(speaker, tuple):
            speaker = rows[speaker[1]]["jp"] if speaker[0] == "ptr" else f"var{speaker[1]:x}"
        else:
            speaker = names.get(speaker, "")
        first["speaker"] = speaker
        if voice:
            first["voice"] = voice
        if label := branch(branches[lines[0]], names):
            first["branch"] = label
        for p in lines[1:]:
            rows[p]["page"] = first["id"]


def branch(tests, names):
    """The lead, wife or Maiden a line is for, e.g. `lead ラルク; wife not 薫華`; empty for a shared line."""
    out, chosen = [], {variable for variable, _, holds in tests if holds}
    for variable, value, holds in tests:
        if variable in chosen and not holds and variable != 0x3e:
            continue
        if variable == 0x3e:
            text = "lead " + ("ラルク" if (value == 0) == holds else "シエラ")
        elif variable in (0x3c, 0x3d) and names.get(value):
            text = ("wife " if variable == 0x3c else "Maiden ") + ("" if holds else "not ") + names[value]
        else:
            continue
        if text not in out:
            out.append(text)
    return "; ".join(out)


def add_talk(doc, block, names):
    """The same context for the town and dungeon talk tables: a 28-byte record holds a speaker index (70: the name
    at +4) and two line pointers. A line shared by unlike records stands alone, with room for one line."""
    rows = {p: e for e in doc["entries"] for p in e["ptr"]}
    for e in doc["entries"]:
        if not e["box"].endswith("_line") or e.get("page"):
            continue
        p = e["ptr"][0]
        if (p - 4) % 28 == 12:
            who = rows.get(p - 8)
            e["speaker"] = who["jp"] if who else names.get(mt.u32(block.data, p - 12), "")
            second = rows.get(p + 4)
            if second and second["ptr"] == [q + 4 for q in e["ptr"]]:
                second["page"] = e["id"]
                continue
        e["lines"] = 1


def speaker_names(doc):
    """Speakers table index -> name. Alternate costumes have no name of their own."""
    given = {(p - 4) // 40: e["jp"] for e in doc["entries"] for p in e["ptr"]}
    names, last = {}, ""
    for i in range(max(given) + 1):
        last = names[i] = given.get(i, last)
    names[200] = "ラルク/シエラ"  # the second-generation lead: the player's pick
    return names


def dump(out, lang):
    if not lang.isalpha() or lang in {"id", "jp", "offset", "ptr", "box", "status"}:
        raise ValueError("invalid language field")
    if out.exists() and any(out.glob("*.json")):
        raise FileExistsError(f"{out} already contains JSON. Use --out with a fresh directory")
    sources = blocks()
    table = codec(sources)
    docs = {b.name: document(b, table, lang) for b in sources}
    names = speaker_names(docs["speakers"])
    for b in sources:
        if b.name.startswith("vm"):
            add_pages(docs[b.name], b, names)
        elif b.name in ("town", "dungeon0", "dungeon1"):
            add_talk(docs[b.name], b, names)
    out.mkdir(parents=True, exist_ok=True)
    for name, doc in docs.items():
        with (out / f"{name}.json").open("x", encoding="utf-8", newline="\n") as dest:
            json.dump(doc, dest, ensure_ascii=False, indent=1)
            dest.write("\n")
    print(f"{len(docs)} files, {sum(len(d['entries']) for d in docs.values())} entries in {out}")


def refresh():
    """Set the fields add_pages reads off the scripts in the committed script/vm*.json; the English stays."""
    sources = {b.name: b for b in blocks()}
    names = speaker_names(document(sources["speakers"], codec(sources.values())))
    keys, changed = ("speaker", "voice", "page", "lines", "branch"), 0
    for name, block in sources.items():
        if not name.startswith("vm"):
            continue
        path = SCRIPT / f"{name}.json"
        old = json.loads(path.read_text(encoding="utf-8"))
        new = {**old, "entries": [{k: v for k, v in e.items() if k not in keys} for e in old["entries"]]}
        add_pages(new, block, names)
        if new != old:
            path.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
            changed += 1
    print(f"{changed} files changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", action="store_true", help="only refresh speaker, voice, page, lines and branch in script/")
    parser.add_argument("--out", type=Path, default=SCRIPT)
    parser.add_argument("--lang", default="en")
    args = parser.parse_args()
    refresh() if args.context else dump(args.out, args.lang)
