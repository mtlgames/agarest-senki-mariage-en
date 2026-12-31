"""The game's 32210010 textures: export originals, write redrawn PNGs back into every copy (docs/re/graphics.md).

    python -X utf8 tools/gfx.py scan             gfx/index.json: survey id -> size and each place it sits on the disc
    python -X utf8 tools/gfx.py export [ID ..]   the originals as work/gfx/orig/<id>.png (default: every id)
    python -X utf8 tools/gfx.py check            every gfx/out/*/<id>.png fits its texture; lists ids still to redraw

A place is [archive number, slot, nested slots.., byte offset in that leaf]. A redraw keeps the size; it gets a palette of
its own (16 or 256 colours).
"""
import json
import re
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
RECTS = ROOT / "gfx/rects.tsv"
OUT = ROOT / "gfx/out"
ICONS = ROOT / "gfx/icons"
ORIG = ROOT / "work/gfx/orig"
TEXTURE = bytes.fromhex("01310010 32210010")
DEPTH = {3: 32, 4: 4, 5: 8}
ICON_SLOT = 70  # 00.DAT: the PNG icons of the game's save data
SAVE_ICONS = "icon_save", "icon_clear", "icon_install"
ICON_SIZE = 144, 80


class Texture:
    """A picture, or the first tile of one stored in several (t0665, whose sign lies in it)."""

    def __init__(self, chunk):
        self.raw = bytes(chunk)
        _, _, _, head, clut = struct.unpack_from("<5I", chunk, 16)
        _, self.w, self.h, _, _, self.at, size, psm = struct.unpack_from("<I4H3I", chunk, head)
        swizzle, stride = struct.unpack_from("<2H", chunk, head + 32)
        if psm not in DEPTH:
            raise ValueError(f"unsupported texture: psm {psm}")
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
        """The chunk with this picture: same size, new pixels, palette and checksum.

        When >= 40% of pixels are unchanged on an indexed texture, keep their original palette indices and CLUT
        entries so unchanged art stays byte-identical (cutting PGD and xdelta carry size dramatically)."""
        image = image.convert("RGBA")
        if image.size != (self.w, self.h):
            raise ValueError(f"picture is {image.size}, texture {self.w}x{self.h}")
        out, grid, pixels = bytearray(self.raw), self.grid(), np.array(image)
        pixels[pixels[..., 3] == 0] = 0
        if self.bits == 32:
            grid[:self.h, :4 * self.w] = pixels.reshape(self.h, -1)
        else:
            limit = 1 << self.bits
            if self.bits == 4:
                wide = np.stack([grid & 15, grid >> 4], 2).reshape(self.rows, -1)
                orig_idx = wide[:self.h, :self.w].copy()
            else:
                orig_idx = grid[:self.h, :self.w].copy()
            orig_clut = np.frombuffer(self.raw, np.uint8, 4 * limit, self.clut).reshape(-1, 4).copy()
            orig_rgba = orig_clut[orig_idx].copy()
            orig_rgba[orig_rgba[..., 3] == 0] = 0
            same = (pixels == orig_rgba).all(2)
            if same.mean() >= 0.40:
                colours, index = preserve_palette(pixels, orig_clut, orig_idx, same)
            else:
                colours, index = palette(pixels, limit)
            if self.bits == 4:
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


def preserve_palette(pixels, orig_clut, orig_idx, same):
    """Keep orig_idx and orig_clut for unchanged pixels; fit changed pixels into unused CLUT slots + existing colours."""
    limit = len(orig_clut)
    colours = orig_clut.copy()
    index = orig_idx.copy()
    changed = ~same
    if not changed.any():
        return colours, index
    used = set(np.unique(orig_idx[same]).tolist())
    free = [i for i in range(limit) if i not in used]
    # Exact matches already in used CLUT entries need no new slot
    used_list = sorted(used)
    chg_px = pixels[changed]
    if free:
        uniq = np.unique(chg_px, axis=0)
        # Filter out colours already present verbatim in used CLUT slots
        used_set = {tuple(colours[i].tolist()) for i in used_list}
        novel = np.array([c for c in uniq if tuple(c.tolist()) not in used_set], np.uint8)
        if len(novel):
            if len(novel) <= len(free):
                chosen = novel
            else:
                # k-means only on pixels whose colour is not already in used_set
                novel_mask = np.array([tuple(p.tolist()) not in used_set for p in chg_px])
                chosen, _ = palette(chg_px[novel_mask].reshape(-1, 1, 4), len(free))
                chosen = chosen[:len(free)]
            for slot, col in zip(free, chosen):
                colours[slot] = col
    # Map every changed pixel to nearest entry in the updated CLUT (alpha-weighted)
    pal_f = colours.astype(np.float32)
    pal_f[:, :3] *= pal_f[:, 3:] / 255
    pts = chg_px.astype(np.float32)
    pts[:, :3] *= pts[:, 3:] / 255
    index[changed] = nearest(pts, pal_f).astype(np.uint8)
    return colours, index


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


def disc(files, only=None):
    """(archive number, slot, unpacked part) wherever textures sit, or in the slots of only."""
    slots = dat.Index.read(files["10.DAT"]).unpack(files["10.DAT"])
    yield 10, 1, slots[1]
    for n in (1, 2, 3):
        name = dat.EXTERNAL[n]
        for i, part in enumerate(dat.Index.read(slots[4 + n], external=True).unpack(files[name])):
            if part and (only is None or (n, i) in only):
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
            # By picture, not bytes: copies of one picture can order their palettes differently.
            picture = Texture(chunk).image().tobytes() if tiles == 1 else chunk[head + 16:]
            places.setdefault((size, tiles, picture), []).append(place)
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
        new = {}
        for n, i, *path, at in index[key]["places"]:
            if (n, i) not in cache:
                cache[n, i] = parts[n][i] if n == 10 else unpacked(dat.EXTERNAL[n], i, parts[n][i])[0]
            chunk = bytes(chunk_at(leaf_at(cache[n, i], path), at))
            if chunk not in new:
                new[chunk] = Texture(chunk).replace(Image.open(png))
            out.setdefault((n, i), {})[*path, at] = new[chunk]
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
    return pack.pack(children, keep=True)[1]


def patch_packed(name, i, part, changes):
    raw, seed = unpacked(name, i, part)
    new = patch(raw, changes)
    return new if seed is None else lz.compress(bytes(new), lz.chunk_key(name, i), seed)


def patch_icons(part):
    raw, seed = unpacked(dat.EXTERNAL[0], ICON_SLOT, part)
    pack = dat.Index.read(raw)
    icons = pack.unpack(raw)
    icons[:len(SAVE_ICONS)] = [(ICONS / f"{name}.png").read_bytes() for name in SAVE_ICONS]
    new = pack.pack(icons)[1]
    return new if seed is None else lz.compress(bytes(new), lz.chunk_key(dat.EXTERNAL[0], ICON_SLOT), seed)


def export(ids):
    import extract
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    ORIG.mkdir(parents=True, exist_ok=True)
    want = {}
    for key in ids or index:
        n, i, *path = index[key]["places"][0]
        want.setdefault((n, i), []).append((key, path))
    done = 0
    for n, i, part in disc(extract.read_disc(), want):
        for key, (*path, at) in want.get((n, i), ()):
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
    pack = dat.Index.read(slots[4], external=True).unpack(files[dat.EXTERNAL[0]])[ICON_SLOT]
    pack = unpacked(dat.EXTERNAL[0], ICON_SLOT, pack)[0]
    out = dict(zip(SAVE_ICONS, dat.Index.read(pack).unpack(pack)))
    with extract.ISO.open("rb") as iso:
        for path, sector, size, _ in iso9660.listing(iso):
            if path == "/PSP_GAME/ICON0.PNG":
                iso.seek(2048 * sector)
                out["icon_game"] = iso.read(size)
    return {key: bytes(data) for key, data in out.items()}


def survey():
    """Every texture, film and icon the graphics survey names in docs/re/graphics.md, ranges spelled out."""
    text, ids = (ROOT / "docs/re/graphics.md").read_text(encoding="utf-8"), set()
    for first, last in re.findall(r"`([tex]\d{4})(?:`?\.\.`?[tex]?(\d{4}))?`", text):
        ids |= {f"{first[0]}{n:04}" for n in range(int(first[1:]), int(last or first[1:]) + 1)}
    return ids | {f"{n:02}.DAT" for n in range(4, 9)} | {"icon_game", *SAVE_ICONS}


def strips(leaf, at):
    """[(x, y, w, h)] an animation leaf draws from its texture at this offset."""
    count = struct.unpack_from("<I", leaf, 128)[0]
    for head in struct.unpack_from(f"<{count}I", leaf, 140):
        if struct.unpack_from("<I", leaf, head + 8)[0] == at:
            return [struct.unpack_from("<4h", leaf, head + 32 + 12 * i)
                    for i in range(struct.unpack_from("<I", leaf, head + 20)[0])]
    raise ValueError(f"no strips for the texture at {at:#x}")


def cropped(index, out):
    """Redraws of animation textures with ink the game's strips leave out, where the original has none."""
    import extract
    want, bad = {}, []
    for key in (k for k in out if k[0] == "e" and k in index):
        n, i, *path = index[key]["places"][0]
        want.setdefault((n, i), []).append((key, path))
    for n, i, part in disc(extract.read_disc(), want):
        for key, (*path, at) in want.get((n, i), ()):
            leaf = bytes(leaf_at(part, path))
            old, new = (np.asarray(im.convert("RGBA"))[..., 3] > 40
                        for im in (Texture(chunk_at(leaf, at)).image(), Image.open(out[key])))
            for x, y, w, h in strips(leaf, at):
                old[y:y + h, x:x + w] = new[y:y + h, x:x + w] = False
            # a part-used texture such as e0219 has other drawing code: its original is outside the strips too
            if old.mean() < 0.01 and (new & ~old).sum() > 16:
                bad.append(f"{key}: {(new & ~old).sum()} pixels outside the strips the game draws")
    return bad


def rect_bounds(index, out):
    """Compare each redrawn texture and icon against its original outside its declared rects in gfx/rects.tsv."""
    import extract
    if not RECTS.exists():
        return ["missing gfx/rects.tsv"]
    rects = {}
    for line in RECTS.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        key, spec = line.split("\t")
        rects[key] = [tuple(int(v) for v in r.split(",")) for r in spec.split(";")]
    all_new = dict(out)
    for path in sorted(ICONS.glob("*.png")):
        all_new[path.stem] = path
    bad = []
    missing_orig = [k for k in all_new if not (ORIG / f"{k}.png").exists()]
    orig_map = {}
    if missing_orig:
        want = {}
        for k in missing_orig:
            if k in index:
                n, i, *path = index[k]["places"][0]
                want.setdefault((n, i), []).append((k, path))
        if want:
            for n, i, part in disc(extract.read_disc(), want):
                for k, (*path, at) in want.get((n, i), ()):
                    orig_map[k] = Texture(chunk_at(leaf_at(part, path), at)).image().convert("RGBA")
        if any(k not in index for k in missing_orig):
            import io
            for k, raw in icons().items():
                if k in missing_orig:
                    orig_map[k] = Image.open(io.BytesIO(raw)).convert("RGBA")
    for key, path in sorted(all_new.items()):
        if key not in rects:
            bad.append(f"{key}: missing from gfx/rects.tsv")
            continue
        new_im = Image.open(path).convert("RGBA")
        orig_im = Image.open(ORIG / f"{key}.png").convert("RGBA") if (ORIG / f"{key}.png").exists() else orig_map.get(key)
        if orig_im is None:
            bad.append(f"{key}: missing original image for rectcover check")
            continue
        if new_im.size != orig_im.size:
            continue  # size error already reported by check()
        w, h = orig_im.size
        a, b = np.array(orig_im), np.array(new_im)
        a[a[..., 3] == 0] = 0
        b[b[..., 3] == 0] = 0
        diff = (a != b).any(2)
        for rx, ry, rw, rh in rects[key]:
            if rx < 0 or ry < 0 or rx + rw > w or ry + rh > h:
                bad.append(f"{key}: rect {(rx, ry, rw, rh)} outside {w}x{h}")
            else:
                diff[ry:ry + rh, rx:rx + rw] = False
        if (outside := int(diff.sum())):
            bad.append(f"{key}: {outside} pixels changed outside gfx/rects.tsv")
    return bad


def check():
    index, bad, out = json.loads(INDEX.read_text(encoding="utf-8")), [], drawn()
    bad += cropped(index, out)
    bad += rect_bounds(index, out)
    for key, path in out.items():
        if key not in index:
            bad.append(f"{key}: no such texture")
        elif list(Image.open(path).size) != index[key]["size"]:
            bad.append(f"{key}: {Image.open(path).size}, texture {index[key]['size']}")
    for path in ICONS.glob("*.png"):
        if (size := Image.open(path).size) != ICON_SIZE:
            bad.append(f"{path.stem}: {size}, icon {ICON_SIZE}")
    listed, kept = ({line.split("\t")[0]: line.split("\t")[1] for line in (ROOT / f"gfx/{name}.tsv").read_text(encoding="utf-8").splitlines()[1:]}
                    for name in ("text", "kept"))
    bad += [f"{key}: kept without a reason" for key, reason in kept.items() if not reason.strip()]
    bad += [f"{key}: both redrawn and kept" for key in listed.keys() & kept.keys()]
    made = {"icon": lambda key: (ICONS / f"{key}.png").exists(), "movie": lambda key: movie_made()}
    left = [key for key, kind in listed.items() if not made.get(kind.split(":")[0], out.__contains__)(key)]
    left += sorted(survey() - listed.keys() - kept.keys())
    print(f"{len(out)} redrawn, {len(kept)} kept, {len(bad)} wrong {bad[:5]}, {len(left)} of the survey left {left[:20]}")
    return bool(bad or left)


def movie_made():
    import extract
    import opmovie
    return opmovie.target(extract.read_disc()[opmovie.MOVIE]).exists()


if __name__ == "__main__":
    commands = {"scan": lambda _: scan(), "export": export, "check": lambda _: check()}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    sys.exit(commands[sys.argv[1]](sys.argv[2:]))
