"""The batch adapter: whole dialogue boxes, repeats translated once, box widths."""
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import batches


def row(id, jp, box="dialogue", **more):
    return {"id": id, "offset": 0, "ptr": [4], "jp": jp, "en": "", "box": box, "status": "todo", **more}


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name, path in (("ROOT", ""), ("TL", "work/tl"), ("SCRIPT", "script"), ("GLOSSARY", "glossary.md")):
        monkeypatch.setattr(batches, name, tmp_path / path)
    monkeypatch.setattr(batches, "_ink", {chr(c): (1, 6) for c in range(33, 127)} | {" ": (0, 3)})
    batches.SCRIPT.mkdir()
    batches.GLOSSARY.write_text("| JP | EN | max | notes | Avoid |\n|---|---|---|---|---|\n| レイン | Rain | | | Rein |\n",
                                encoding="utf-8")
    vm = [row("vm001_a", "レインが", speaker="レイン"), row("vm001_b", "来た", page="vm001_a"),
          row("vm001_c", "うん", speaker="ドーズ", lines=1), row("vm001_d", "うん", speaker="レイン", lines=1)]
    batches.write_doc(batches.SCRIPT / "vm001.json", {"entries": vm})
    batches.write_doc(batches.SCRIPT / "vm002.json", {"entries": [
        row("vm002_a", "レインが", speaker="レイン"), row("vm002_b", "来た", page="vm002_a")]})
    batches.write_doc(batches.SCRIPT / "db06.json", {"entries": [row("db06_a", "剣", "db06_name")]})
    return tmp_path


def out(name, rows):
    (batches.TL / f"{name}.out.tsv").write_text("".join(f"{i}\t{en}\n" for i, en in rows), encoding="utf-8")


def test_boxes_repeats_and_merge(repo, capsys):
    batches.main(["split", "--files", "db"])
    batches.main(["split"])
    assert batches.read_tsv(batches.TL / "b001.tsv") == [["db06_a", "", "item", "18", "剣"]]
    assert batches.read_tsv(batches.TL / "b002.tsv") == [
        ["vm001_a", "Rain", "dialogue", "84", "レインが / 来た"],
        ["vm001_c", "ドーズ", "dialogue", "42", "うん"], ["vm001_d", "Rain", "dialogue", "42", "うん"]]
    assert batches.main(["lint"]) == 1
    out("b002", [("vm001_a", "He came."), ("vm001_c", "Yeah."), ("vm001_d", "Yes.")])
    assert batches.main(["check", "b002"]) == 1 and "レイン -> Rain" in capsys.readouterr().out
    out("b002", [("vm001_a", "Rain came."), ("vm001_c", "Yeah."), ("vm001_d", "Yes.")])
    out("b001", [("db06_a", "Sword")])
    assert batches.main(["merge", "b001", "b002"]) == 0
    assert batches.index()["vm002_a"]["en"] == "Rain came."
    assert batches.main(["lint"]) == 0
    (repo / "fix.tsv").write_text("vm001_a\tRain is here.\n", encoding="utf-8")
    assert batches.main(["fix", "fix.tsv"]) == 0
    assert batches.index()["vm002_a"]["en"] == "Rain is here."
    stored = json.loads((batches.SCRIPT / "vm002.json").read_bytes())["entries"]
    assert [e["en"] for e in stored] == ["Rain is here.", ""]


def test_width(repo):
    entries = batches.index()
    talk, item = entries["vm001_a"], entries["db06_a"]
    assert not batches.width_problems(talk, "x" * 42 + " " + "y" * 42)
    assert batches.width_problems(talk, "x" * 42 + " " + "y" * 43)
    assert batches.width_problems(entries["vm001_c"], "two[n]lines")
    assert not batches.width_problems(item, "x" * 36)  # 36 * 4 - 1 px at the narrowest squeeze in 144
    assert batches.width_problems(item, "x" * 37)
