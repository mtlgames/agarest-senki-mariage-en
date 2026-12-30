"""Full no-edit rebuild. The phase gate requires the supported dump."""
from tempfile import TemporaryDirectory
from pathlib import Path

import build


def test_disc_identity():
    build.OUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=build.OUT.parent) as folder:
        out = build.build_identity(Path(folder) / "identity.iso")
        assert out.stat().st_size == build.ISO.stat().st_size
        with build.ISO.open("rb") as source, out.open("rb") as rebuilt:
            while block := source.read(1 << 20):
                if rebuilt.read(len(block)) != block:
                    raise AssertionError(f"ISO differs in MiB starting at {source.tell() - len(block):#x}")
