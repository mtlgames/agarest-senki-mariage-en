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


def test_a_repeat_with_other_english_is_read_too(repo):
    synopsis = repo / "synopsis.md"
    synopsis.write_text("## One\nscripts: vm001-vm002 db06\n", encoding="utf-8")
    (repo / "fix.tsv").write_text("vm001_a\tRain came.\nvm001_c\tYeah.\nvm001_d\tYes.\ndb06_a\tSword\n", encoding="utf-8")
    assert batches.main(["fix", "fix.tsv"]) == 0
    (text,), lost = batches.chapter_texts(synopsis)[0].values(), batches.chapter_texts(synopsis)[1]
    assert "vm002_a" not in text and "END - 4 entries" in text and not lost
    batches.pairs([], repo / "work/review/b001.txt", ids=("vm001_a", "vm001_c", "vm001_d", "db06_a"))
    report = repo / "work/review/b001.md"
    for said in ("", "### Assessment\nok, 3 entries read"):  # no report to the end: its pairs file counts for nothing
        report.write_text(said, encoding="utf-8")
        assert batches.unreported() and len(batches.unseen()) == 4
    report.write_text("### Assessment\nok, 4 entries read", encoding="utf-8")
    assert not batches.unreported() and not batches.unseen()
    (repo / "fix.tsv").write_text("vm002_a\tRain left.\n", encoding="utf-8")
    assert batches.main(["fix", "fix.tsv"]) == 0
    text, = batches.chapter_texts(synopsis)[0].values()
    assert ">> vm002_a |" in text and "END - 5 entries" in text
    assert batches.unseen() == {"vm002_a"}


def test_a_manifest_on_a_copy_of_a_chapter_is_refused(repo, capsys):
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs/synopsis.md").write_text("## One\nscripts: vm001-vm002 db06\n", encoding="utf-8")
    story = repo / "work/qa/story"
    story.mkdir(parents=True, exist_ok=True)
    for folder, refused in (("work/qa/old", True), ("work/qa/story/chapters", False)):
        (story / "manifest.tsv").write_text(f"01_one\t{folder}/01_one.txt\tx\t0\n", encoding="utf-8")
        batches.check_reviews()
        assert ("manifest points at" in capsys.readouterr().out) == refused


def test_width(repo):
    entries = batches.index()
    talk, item = entries["vm001_a"], entries["db06_a"]
    assert not batches.width_problems(talk, "x" * 42 + " " + "y" * 42)
    assert batches.width_problems(talk, "x" * 42 + " " + "y" * 43)
    assert batches.width_problems(entries["vm001_c"], "two[n]lines")
    assert not batches.width_problems(item, "x" * 36)  # 36 * 4 - 1 px at the narrowest squeeze in 144
    assert batches.width_problems(item, "x" * 37)
