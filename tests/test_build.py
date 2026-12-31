"""Build inputs: the dump check refuses a wrong file, and the disc listing finds the files the patch works on."""
import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402
import check_rom  # noqa: E402
import iso9660  # noqa: E402
import pgd  # noqa: E402


def test_pgd_block_macs_matches_scalar_mac_with():
    vkey = bytes(range(16))
    bs = 64
    data = bytes((i * 37 + 11) & 0xff for i in range(bs * 5 + 19))
    want = b"".join(pgd.mac_with(data[i:i + bs], vkey) for i in range(0, len(data), bs))
    assert pgd.block_macs(data, bs, vkey) == want
    exact = data[:bs * 5]
    want_exact = b"".join(pgd.mac_with(exact[i:i + bs], vkey) for i in range(0, len(exact), bs))
    assert pgd.block_macs(exact, bs, vkey) == want_exact


def test_check_rom_refuses_wrong_dump(tmp_path, monkeypatch):
    monkeypatch.setattr(check_rom, "ROOT", tmp_path)
    (tmp_path / "game.iso").write_bytes(b"good")
    listing = tmp_path / "rom.sha1"
    listing.write_text(f"{hashlib.sha1(b'good').hexdigest()}  game.iso\n")
    check_rom.check(listing)
    (tmp_path / "game.iso").write_bytes(b"bad")
    with pytest.raises(SystemExit):
        check_rom.check(listing)


@pytest.mark.skipif(not build.ISO.exists(), reason="no dump in rom/")
def test_dump_listing():
    with open(build.ISO, "rb") as f:
        files = {p: size for p, _, size, _ in iso9660.listing(f)}
    assert files["/PSP_GAME/SYSDIR/EBOOT.BIN"] == 2084960
    assert files["/PSP_GAME/INSDIR/GAME.DAT"] == 481378704


@pytest.mark.skipif(not (ROOT / "work/re/EBOOT.ELF").exists(), reason="no EBOOT.ELF")
def test_elf_help_strings_double_nul_terminated():
    import english
    import insert
    import mariage_text as mt
    docs = english.load()
    font = english.make_font(docs, *insert.fonts(insert.extract.read_disc()))
    texts = english.finish(docs, font)
    elf = insert.patch_elf(docs["system"], texts)
    for sid in ("system_1825d0", "system_1818b0"):
        row = next(r for r in docs["system"]["entries"] if r["id"] == sid)
        raw = insert.payload(row, texts[sid])
        start = mt.PH0 + row["offset"]
        assert elf[start:start + len(raw) + 2] == raw + b"\0\0", f"{sid} missing double-NUL terminator"
