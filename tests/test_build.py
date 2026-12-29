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
