"""Rebuild the verified disc. Keep the no-edit path available to the identity test."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import check_rom  # noqa: E402
import iso9660  # noqa: E402
import mariage_dat  # noqa: E402

ISO = ROOT / "rom" / "Agarest Senki Mariage.iso"
OUT = ROOT / "build" / "agarest_mariage_en.iso"


USRDIR = "/PSP_GAME/USRDIR/"


def unpack(iso):
    """Read the actual disc, never a potentially stale work/iso extraction."""
    files = {}
    with iso.open("rb") as f:
        for path, lba, size, _ in iso9660.listing(f):
            f.seek(lba * 2048)
            files[path] = f.read(size)
            if len(files[path]) != size:
                raise ValueError(f"truncated disc file {path}")
    return files


def repack_install(bundle, sizes):
    """Preserve the PGD header, four stored archive extents and block tags verbatim.

    Only valid for unchanged archive contents at the original offsets.
    """
    if bundle[:4] != b"\0PGD" or any(size % 1024 for size in sizes):
        raise ValueError("unexpected install container or block alignment")
    src = memoryview(bundle)
    end = 0x90 + sum(sizes)
    if len(src) != end + sum(sizes) // 1024 * 16:
        raise ValueError("install data and archive sizes disagree")
    pieces = [src[:0x90]]
    pos = 0x90
    for size in sizes:
        pieces.append(src[pos:pos + size])
        pos += size
    pieces.append(src[end:])
    return b"".join(pieces)


def identity_files():
    """Regenerate all archive payloads and indexes before ISO insertion."""
    files = unpack(ISO)
    dats = {name: files[USRDIR + name] for name in ("10.DAT", *mariage_dat.EXTERNAL)}
    with ProcessPoolExecutor(max_workers=6) as pool:
        counts = mariage_dat.rebuild(dats, pool)
    if counts != {"00.DAT": 508, "01.DAT": 232, "02.DAT": 36}:
        raise ValueError(f"unexpected compressed entry counts: {counts}")
    for name, data in dats.items():
        original = files[USRDIR + name]
        if original != data:
            first = next((i for i, (a, b) in enumerate(zip(original, data)) if a != b),
                         min(len(original), len(data)))
            raise ValueError(f"{name} differs at {first:#x} (sizes {len(original)}, {len(data)})")
        files[USRDIR + name] = data
    install = "/PSP_GAME/INSDIR/GAME.DAT"
    files[install] = repack_install(files[install], [len(dats[n]) for n in mariage_dat.EXTERNAL[:4]])
    # Re-signing the identical ELF changes the signed file. Keep its original wrapper.
    if not files["/PSP_GAME/SYSDIR/EBOOT.BIN"].startswith(b"~PSP"):
        raise ValueError("expected a signed EBOOT.BIN")
    return files


def build_identity(out):
    check_rom.check()
    if out.resolve() == ISO.resolve() or (out.exists() and out.samefile(ISO)):
        raise ValueError("refusing to overwrite the source disc")
    out.parent.mkdir(parents=True, exist_ok=True)
    iso9660.patch(ISO, out, identity_files())
    return out


def build(out=OUT):
    """The English disc."""
    check_rom.check()
    import english
    english.build(out)
    return out


if __name__ == "__main__":
    print(build())
