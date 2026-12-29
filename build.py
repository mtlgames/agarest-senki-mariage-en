"""build.py: rom/ dump + translated files -> build/agarest_mariage_en.iso. No edits yet, so the output equals the dump."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import check_rom  # noqa: E402
import iso9660  # noqa: E402

ISO = ROOT / "rom" / "Agarest Senki Mariage.iso"
OUT = ROOT / "build" / "agarest_mariage_en.iso"


def replacements():
    """{path on the disc: new bytes} for every file the patch changes."""
    return {}


def build(out=OUT):
    check_rom.check()
    out.parent.mkdir(parents=True, exist_ok=True)
    iso9660.patch(ISO, out, replacements())
    return out


if __name__ == "__main__":
    print(build())
