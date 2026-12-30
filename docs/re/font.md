# Font & Text Rendering Engine

All findings below are **verified** from `EBOOT.ELF` disassembly (`0x004d40..0x004fbc`, `0x101d50..0x102eb4`, `0x1176e0..0x117f80`, `0x12e8cc..0x12ef28`) and rendered font sheets.

## 1. Bitmap Font Assets (`01 22 10 10`)

Both fonts live inside **`10.DAT[1]`** AND are **duplicated identically in `02.DAT[0]`** (build must update both if edited):

| Asset | Location | Header (`+0x10`) | Format | Glyphs | Data offset |
|---|---|---|---|---|---|
| Full-width JP font | `10.DAT[1][0]` & `02.DAT[0][0]` | `04 10 10 00  00 40 07 00` | 4bpp linear, 16×16 px (128 B/glyph) | 3,712 (`0x74000` B) | `+0x18` |
| Half-width ASCII font | `10.DAT[1][1]` & `02.DAT[0][1]` | `04 08 10 00  00 18 00 00` | 4bpp linear, **8×16 px** (64 B/glyph) | 96 (`0x1800` B, `0x20..0x7F`) | `+0x18` |

- Pixel encoding: 4-bit grayscale alpha (low nibble = left pixel, high nibble = right pixel; `0` = transparent, `0xF` = opaque).
- The built-in 8×16 ASCII font (`10.DAT[1][1]`) is crisp, antialiased, and includes full uppercase, lowercase, digits, and punctuation (note: `0x5C` is `¥`).

## 2. Character Mapping Tables in `EBOOT.ELF` (verified)

- **Full-width Unicode lookup (`0x192350`, 256 × `u32` pointers):**
  - Indexed by `cp >> 8`; non-null entry points to a 256-entry `u16` sub-table in `0x186350..0x19234f` indexed by `cp & 0xFF`.
  - Returns 1-based glyph index (`1..3712`); `0` falls back to default glyph (`0x3000` or `0x2605`).
- **Half-width ASCII lookup (`0x192750`, 96 bytes):**
  - Used for codepoints `<= 0x80` (`0x117e70`: `slti $a1, $s1, 0x81`).
  - Reads `table[cp - 0x20]` -> `0x01..0x5F` (1-based glyph index into `10.DAT[1][1]`).

## 3. Rendering & Width Calculation (verified)

- **`0x12e8cc` (`utf8_halfwidth_cols(const char *s)`):**
  - Walks UTF-8 bytes and returns column count in **half-width (8 px) units**:
    - 1-byte ASCII (`< 0x80`): `+1` column (**8 px**)
    - 2-byte (`0xC0..0xDF`) or 3-byte (`0xE0..0xEF`): `+2` columns (**16 px**)
- **`0x101d50` / `0x101e88`:** Allocates a strip in the 512×512 4bpp dynamic glyph cache texture sized from `utf8_halfwidth_cols(s) * (full_w / 2)` = `cols * 8` pixels.
- **`0x117d84` (`blit_utf8_to_cache`):**
  - Decodes each UTF-8 codepoint via `0x12ef28`.
  - If `cp <= 0x80`: copies 8×16 glyph (4 bytes/row) from `10.DAT[1][1]` and advances cursor by **4 bytes (8 px)**.
  - If `cp > 0x80`: copies 16×16 glyph (8 bytes/row) from `10.DAT[1][0]` and advances cursor by **8 bytes (16 px)**.
- **`0x102cb8`:** Also pre-uploads all 96 half-width glyphs into a 128×128 4bpp texture (`0x2000` B) for direct single-char ASCII/numeric draws (`0x1178d8`).

## 4. Implications for Phase 5 (Font / VWF Spike)

- **Native 8×16 half-width ASCII works out of the box everywhere** — giving 2× the character capacity of 16×16 Japanese with zero engine changes!
- If any narrow UI fields (menus, item/skill names, equipment restrictions) still benefit from proportional **VWF**, every cached string passes through `0x12e8cc` (width) and `0x117d84` (blit), making a VWF hook straightforward if Phase 5 box measurements call for it.
- Keep `U+2460` (`①`), `U+2461` (`②`), `U+2462` (`③`), `U+2463` (`④`) mapped cleanly in `tbl` / text tools (for English, `①` becomes words like "God"/"Archdemon"/"Sacred", while `②`=`♡`, `③`=`♥` can stay as `②`/`③` or standard `♥`).

## 5. Boxes that follow their text (verified in the running game)

- **Event name plate, `0x8dc34` and `0x8ed60`:** the plate is `max(columns, 10) * 8 + 33` px wide, so it grows with the name.
  21 columns ("Phantom Thief Shuffle", 201 px) fit beside a portrait on either side. The town talk list has a fixed width.
- **Button hints in the header, `0x9ddfc`:** each hint has its place written in the code, with the room its Japanese needs, at 6 px a
  column. A longer label needs its icon moved: `insert.HINTS`.
- **Text cache strips, `0x101ce8`:** a string takes the first free strip at least as wide as itself. The Status
  screen's header draws from a pool of 16 px (268) and 144 px (84) strips: a string over 18 columns finds none, the game
  writes to a null rectangle and stops. Other pools have wider ones (descriptions, events). `python -X utf8 tools/debug/text_cache.py SCENE --iso ISO` names such strings.
