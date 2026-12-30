"""The game's 32210010 textures: export originals, write redrawn PNGs back into every copy (docs/re/graphics.md).

    python -X utf8 tools/gfx.py scan             gfx/index.json: survey id -> size and each place it sits on the disc
    python -X utf8 tools/gfx.py export [ID ..]   the originals as work/gfx/orig/<id>.png (default: every id)
    python -X utf8 tools/gfx.py check            every gfx/out/*/<id>.png fits its texture; lists ids still to redraw

A place is [archive number, slot, nested slots.., byte offset in that leaf]. A redraw keeps the size; it gets a palette of
its own (16 or 256 colours).
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import iso9660
import mariage_dat as dat
import mariage_lz as lz

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "gfx/index.json"
OUT = ROOT / "gfx/out"
ICONS = ROOT / "gfx/icons"
ORIG = ROOT / "work/gfx/orig"
TEXTURE = bytes.fromhex("01310010 32210010")
DEPTH = {3: 32, 4: 4, 5: 8}


class Texture:
    def __init__(self, chunk):
        self.raw = bytes(chunk)
        tiles, _, _, head, clut = struct.unpack_from("<5I", chunk, 16)
        _, self.w, self.h, _, _, self.at, size, psm = struct.unpack_from("<I4H3I", chunk, head)
        swizzle, stride = struct.unpack_from("<2H", chunk, head + 32)
        if tiles != 1 or psm not in DEPTH:
            raise ValueError(f"unsupported texture: {tiles} tiles, psm {psm}")
        self.bits = DEPTH[psm]
        self.row = stride * self.bits // 8
        self.rows = size // self.row
        self.size = self.row * self.rows
        self.swizzled = swizzle == 1 and self.row >= 16 and self.rows >= 8
        self.clut = struct.unpack_from("<I", chunk, clut + 4)[0] if self.bits < 32 else None

    def grid(self):
        """Stored bytes as rows."""
        flat = np.frombuffer(self.raw, np.uint8, self.size, self.at)
        if self.swizzled:
            return flat.reshape(self.rows // 8, self.row // 16, 8, 16).swapaxes(1, 2).reshape(self.rows, self.row).copy()
        return flat.reshape(self.rows, self.row).copy()

    def image(self):
        grid = self.grid()[:self.h]
        if self.bits == 32:
            return Image.fromarray(grid.reshape(self.h, -1, 4)[:, :self.w].copy())
        if self.bits == 4:
            grid = np.stack([grid & 15, grid >> 4], 2).reshape(self.h, -1)
        colours = np.frombuffer(self.raw, np.uint8, 4 << self.bits, self.clut).reshape(-1, 4)
        return Image.fromarray(colours[grid[:, :self.w]])

    def replace(self, image):
        """The chunk with this picture: same size, new pixels, palette and checksum."""
        image = image.convert("RGBA")
        if image.size != (self.w, self.h):
            raise ValueError(f"picture is {image.size}, texture {self.w}x{self.h}")
        out, grid, pixels = bytearray(self.raw), self.grid(), np.array(image)
        pixels[pixels[..., 3] == 0] = 0
        if self.bits == 32:
            grid[:self.h, :4 * self.w] = pixels.reshape(self.h, -1)
        else:
            colours, index = palette(pixels, 1 << self.bits)
            if self.bits == 4:
                wide = np.stack([grid & 15, grid >> 4], 2).reshape(self.rows, -1)
                wide[:self.h, :self.w] = index
                grid = wide[:, ::2] | wide[:, 1::2] << 4
            else:
                grid[:self.h, :self.w] = index
            out[self.clut:self.clut + colours.size] = colours.tobytes()
        if self.swizzled:
            grid = grid.reshape(self.rows // 8, 8, self.row // 16, 16).swapaxes(1, 2)
        out[self.at:self.at + self.size] = grid.astype(np.uint8).tobytes()
        struct.pack_into("<I", out, 12, lz.checksum(out[16:]))
        return bytes(out)


def palette(pixels, limit):
    """(limit x 4 colours, index per pixel): exact when the colours fit, else k-means weighted by alpha."""
    flat = pixels.reshape(-1, 4)
    seen, index, count = np.unique(flat, axis=0, return_inverse=True, return_counts=True)
    index = index.reshape(-1)
    if len(seen) > limit:
        points = seen.astype(np.float32)
        points[:, :3] *= points[:, 3:] / 255
        # start from the commonest colour, then the points farthest from any chosen one
        chosen = [int(count.argmax())]
        far = ((points - points[chosen[0]]) ** 2).sum(1)
        for _ in range(limit - 1):
            chosen.append(int((far * np.sqrt(count)).argmax()))
            far = np.minimum(far, ((points - points[chosen[-1]]) ** 2).sum(1))
        centres = points[chosen]
        for _ in range(12):
            near = nearest(points, centres)
            total = np.bincount(near, count, limit)
            for c in range(4):
                centres[:, c] = np.where(total, np.bincount(near, count * points[:, c], limit) / np.maximum(total, 1),
                                         centres[:, c])
        index = nearest(points, centres)[index]
        alpha = np.maximum(centres[:, 3:], 1) / 255
        seen = np.concatenate([centres[:, :3] / alpha, centres[:, 3:]], 1).round().clip(0, 255).astype(np.uint8)
    colours = np.zeros((limit, 4), np.uint8)
    colours[:len(seen)] = seen
    return colours, index.reshape(pixels.shape[:2]).astype(np.uint8)


def nearest(points, centres):
    out = np.empty(len(points), np.int64)
    for i in range(0, len(points), 4096):
        out[i:i + 4096] = ((points[i:i + 4096, None] - centres[None]) ** 2).sum(2).argmin(1)
    return out


def textures(part, path):
    """(place, chunk) of every texture in a part, through packs and animation leaves."""
    if part[:8] in dat.MAGICS:
        for i, child in enumerate(dat.Index.read(part).unpack(part)):
            if child:
                yield from textures(child, (*path, i))
        return
    data = bytes(part)
    at = data.find(TEXTURE)
    while at >= 0:
        size = 16 + struct.unpack_from("<I", data, at + 8)[0]
        yield (*path, at), data[at:at + size]
        at = data.find(TEXTURE, at + size)


def unpacked(name, i, part):
    return lz.decompress(part, lz.chunk_key(name, i)) if part[:8] == lz.MAGIC else (part, None)


def disc(files):
    """(archive number, slot, unpacked part) wherever textures sit."""
    slots = dat.Index.read(files["10.DAT"]).unpack(files["10.DAT"])
    yield 10, 1, slots[1]
    for n in (1, 2, 3):
        name = dat.EXTERNAL[n]
        for i, part in enumerate(dat.Index.read(slots[4 + n], external=True).unpack(files[name])):
            if part:
                yield n, i, unpacked(name, i, part)[0]


def scan():
    import extract
    wanted, found = {}, {}
    for table in ("tex_index", "tex_ee03_index", "tex_extra_index"):
        for line in (ROOT / f"work/re/{table}.tsv").read_text(encoding="utf-8").splitlines()[1:]:
            cells = line.split("\t")
            wanted[cells[6 if table == "tex_index" else 5]] = cells[0].split("_")[0]
    places = {}
    for n, i, part in disc(extract.read_disc()):
        for place, chunk in textures(part, (n, i)):
            head = struct.unpack_from("<I", chunk, 28)[0]
            tiles = struct.unpack_from("<I", chunk, 16)[0]
            size = struct.unpack_from("<2H", chunk, head + 4)
            places.setdefault((size, tiles, chunk[head + 16:]), []).append(place)
    for (size, tiles, _), copies in places.items():
        for place in copies:
            name = f"{place[0]:02}.DAT" + "".join(f"[{i}]" for i in place[1:-1])
            key = wanted.get(f"{name}@{place[-1]:#x}") or (wanted.get(name) if place[-1] == 0 else None)
            if key:
                found[key] = {"size": size, "tiles": tiles, "places": copies}
    INDEX.parent.mkdir(exist_ok=True)
    rows = [f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(found.items())]
    INDEX.write_text("{\n" + ",\n".join(rows) + "\n}\n", encoding="utf-8", newline="\n")
    print(f"{len(found)} of {len(wanted)} survey ids, {sum(len(v['places']) for v in found.values())} places")


def leaf_at(part, path):
    for i in path:
        part = dat.Index.read(part).unpack(part)[i]
    return part


def chunk_at(leaf, at):
    return leaf[at:at + 16 + struct.unpack_from("<I", leaf, at + 8)[0]]


def drawn():
    """id -> redrawn PNG."""
    out = {}
    for path in sorted(OUT.glob("*/*.png")):
        if path.stem in out:
            raise ValueError(f"{path.stem} drawn twice: {out[path.stem]} and {path}")
        out[path.stem] = path
    return out


def edits(files):
    """{(archive number, slot): {(nested slots.., offset): new chunk}} for every copy of every redraw."""
    index, out = json.loads(INDEX.read_text(encoding="utf-8")), {}
    slots = dat.Index.read(files["10.DAT"]).unpack(files["10.DAT"])
    parts = {10: slots}
    for n in (1, 2, 3):
        parts[n] = dat.Index.read(slots[4 + n], external=True).unpack(files[dat.EXTERNAL[n]])
    cache = {}
    for key, png in drawn().items():
        new = None
        for n, i, *path, at in index[key]["places"]:
            if (n, i) not in cache:
                cache[n, i] = parts[n][i] if n == 10 else unpacked(dat.EXTERNAL[n], i, parts[n][i])[0]
            if new is None:
                texture = Texture(chunk_at(leaf_at(cache[n, i], path), at))
                new = texture.replace(Image.open(png))
            out.setdefault((n, i), {})[*path, at] = new
    return out


def patch(part, changes):
    """A part with {(nested slots.., offset): chunk} written in; sizes never change."""
    if part[:8] not in dat.MAGICS:
        data = bytearray(part)
        for (at,), chunk in changes.items():
            if data[at:at + 8] != TEXTURE or len(chunk_at(data, at)) != len(chunk):
                raise ValueError(f"no such texture at {at:#x}")
            data[at:at + len(chunk)] = chunk
        return data
    pack = dat.Index.read(part)
    children = pack.unpack(part)
    for i in {path[0] for path in changes}:
        children[i] = patch(children[i], {p[1:]: c for p, c in changes.items() if p[0] == i})
    return pack.pack(children)[1]


def patch_packed(name, i, part, changes):
    raw, seed = unpacked(name, i, part)
    new = patch(raw, changes)
    return new if seed is None else lz.compress(bytes(new), lz.chunk_key(name, i), seed)


def export(ids):
    import extract
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    ORIG.mkdir(parents=True, exist_ok=True)
    want = {}
    for key in ids or index:
        n, i, *path = index[key]["places"][0]
        want.setdefault((n, i), []).append((key, path))
    done = 0
    for n, i, part in disc(extract.read_disc()):
        for key, (*path, at) in want.get((n, i), ()):
            if index[key]["tiles"] == 1:
                Texture(chunk_at(leaf_at(part, path), at)).image().save(ORIG / f"{key}.png")
                done += 1
    for key, data in icons().items():
        (ORIG / f"{key}.png").write_bytes(data)
    print(f"{done} originals and 4 icons in {ORIG}")


def icons():
    """The PNG files with the title logo: the disc's own icon, and those of its save, clear and install data."""
    import extract
    files = extract.read_disc()
    slots = dat.Index.read(files["10.DAT"]).unpack(files["10.DAT"])
    pack = dat.Index.read(slots[4], external=True).unpack(files[dat.EXTERNAL[0]])[70]
    pack = unpacked(dat.EXTERNAL[0], 70, pack)[0]
    out = dict(zip(("icon_save", "icon_clear", "icon_install"), dat.Index.read(pack).unpack(pack)))
    with extract.ISO.open("rb") as iso:
        for path, sector, size, _ in iso9660.listing(iso):
            if path == "/PSP_GAME/ICON0.PNG":
                iso.seek(2048 * sector)
                out["icon_game"] = iso.read(size)
    return {key: bytes(data) for key, data in out.items()}


def check():
    index, bad, out = json.loads(INDEX.read_text(encoding="utf-8")), [], drawn()
    for key, path in out.items():
        if key not in index or index[key]["tiles"] != 1:
            bad.append(f"{key}: no such texture")
        elif list(Image.open(path).size) != index[key]["size"]:
            bad.append(f"{key}: {Image.open(path).size}, texture {index[key]['size']}")
    survey = [line.split("\t")[:2] for line in (ROOT / "gfx/text.tsv").read_text(encoding="utf-8").splitlines()[1:]]
    left = [key for key, kind in survey if key not in out and not (kind.startswith("icon") and (ICONS / f"{key}.png").exists())]
    print(f"{len(out)} redrawn, {len(bad)} wrong {bad[:5]}, {len(left)} of the survey left {left[:20]}")
    return bool(bad or left)


if __name__ == "__main__":
    commands = {"scan": lambda _: scan(), "export": export, "check": lambda _: check()}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    sys.exit(commands[sys.argv[1]](sys.argv[2:]))
