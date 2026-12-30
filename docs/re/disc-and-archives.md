# Disc layout, EBOOT, PGD, and archive formats

All findings below are **verified** against `rom/Agarest Senki Mariage.iso` (NPJH-50639, disc v1.01) and decrypted `EBOOT.ELF` disassembly unless marked **guess**.

## 1. Disc layout (ISO9660)

Unpacked with `tools/iso9660.py x "rom/Agarest Senki Mariage.iso" work/iso`:

| Path | Size | Format | Role |
|---|---|---|---|
| `PSP_GAME/PARAM.SFO` | 560 B | PSF | XMB metadata (`TITLE` = `アガレスト戦記 Mariage`, 128-byte UTF-8 slot) |
| `PSP_GAME/ICON0.PNG` | 23,900 B | PNG 144×80 | XMB icon (Japanese title logo) |
| `PSP_GAME/PIC1.PNG` | 256,764 B | PNG 480×272 | XMB wallpaper (art only, no text) |
| `PSP_GAME/INSDIR/GAME.DAT` | 481,378,704 B | `\0PGD` | Data Install bundle (see §3) |
| `PSP_GAME/INSDIR/ICON0.PNG` | 24,073 B | PNG 144×80 | Install Data icon (logo + `INSTALL DATA`) |
| `PSP_GAME/INSDIR/PIC1.PNG` | 142,698 B | PNG 480×272 | Install Data wallpaper (art only) |
| `PSP_GAME/SYSDIR/BOOT.BIN` | 2,084,617 B | All `0x00` | Verified all zero; unused |
| `PSP_GAME/SYSDIR/EBOOT.BIN` | 2,084,960 B | `~PSP` PRX | Encrypted main executable (see §2) |
| `PSP_GAME/USRDIR/10.DAT` | 1,783,808 B | `01010410` | Master TOC for all `.DAT` files + resident SE, font, UI, database tables |
| `PSP_GAME/USRDIR/00.DAT` | 59,396,096 B | Raw blocks | BGM (58 RIFF), 4 save/install PNGs (`[70]`), **508 compressed VM scripts** |
| `PSP_GAME/USRDIR/01.DAT` | 145,594,368 B | Raw blocks | 3D models/animations, battle SE (440 RIFF), battle HUD/cut-ins (`[0]`, `[2]`, `[1773..2337]`) |
| `PSP_GAME/USRDIR/02.DAT` | 227,702,784 B | Raw blocks | UI packs, Live2D portraits, backgrounds, chapter cards, 25 UTF-8 text archives |
| `PSP_GAME/USRDIR/03.DAT` | 41,279,488 B | Raw blocks | Title screen (`[0]`), prologue (`[0][5]`), gallery (`[1..4]`, `[8..72]` CGs), options (`[5]`), Game Over (`[6]`), legal notice (`[7]`) |
| `PSP_GAME/USRDIR/04..07.DAT` | 0.2–0.9 MB | `PSMF0015` | Publisher/developer logo movies (Idea Factory, Compile Heart, Felistella, RED) |
| `PSP_GAME/USRDIR/08.DAT` | 19,736,576 B | `PSMF0015` | Opening anime movie (96.5 s, 480×272 H.264 + ATRAC3+) |
| `PSP_GAME/USRDIR/SV00..03.DAT` | 3.6–297 MB | Raw blocks | Voice audio (RIFF/WAVE ATRAC3+) |

## 2. EBOOT.BIN (verified)

- Encrypted `~PSP` header, tag `0xD91613F0`, type 2.
- `pyeboot.decrypt` yields a **2,084,617-byte** relocatable PSP PRX ELF (`e_type = 0xFFA0`, `e_machine = 0x08` MIPS Allegrex, `e_entry = 0xF7FF4`).
- `pyeboot.sign(elf, out, "1")` followed by `pyeboot.decrypt` yields the same **ELF** (both SHA-1 `a33cfaa0c03c62db34c0159387bd286485be28ac`). The two 2,084,960-byte **signed files differ** (original SHA-1 starts `b739c97d`, re-signed sample `2e68f789`). The identity build retains the original signed file.
- Program headers:
  - `PH[0]` (`PT_LOAD`, RXW): file `0x0000c0`, vaddr `0x000000`, `filesz = memsz = 0x19905c`
    - `SH[1]` `.text`: vaddr `0x000000..0x17cab4` (file `0xc0..0x17cb74`)
    - `SH[39]` `.rodata` (strings): vaddr `0x17d7d0..0x185dc8` (file `0x17d890..0x185e88`) — contains 383 UTF-8 Japanese strings
    - `SH[41]` `.rodata` (tables): vaddr `0x185e00..0x198fd5` (file `0x185ec0..0x199095`) — contains the font Unicode page table (`0x186350..0x19274f`), ASCII lookup (`0x192750`), `.DAT` filename table (`0x1933c8`), and VM opcode dispatch table (`0x195760`)
  - `PH[1]` (`PT_LOAD`, RW): file `0x199140`, vaddr `0x199060`, `filesz = 0x3ccc`, `memsz = 0x81f6c` (`.bss` = `0x7e28c` bytes)
  - `PH[2]` (`0x700000A0` PRX relocations): file `0x19da88`, `filesz = 0x5f470` (48,782 8-byte relocation entries).
- **Free space / expansion:** No unused zero-filled space inside `PH[0]` is needed as a guess; if English strings or code hooks exceed in-place slots, extend `PH[1]` (giving `.bss` file bytes for a new blob), move `PH[2]` back, and extend both the last `.rel` section and `PH[2]` (`gloria-union-en/tools/eboot.py` pattern).
- **PSP library imports:** `sceAtrac3plus`, `sceAudio`, `sceCtrl`, `sceDisplay`, `sceGe_user`, `sceImpose`, `sceMpeg`, `scePower`, `scePsmfPlayer`, `sceRtc`, `sceSasCore`, `sceUmdUser`, `sceUtility` + kernel/IO/thread libs. **No `sceFont`** — the game renders its own bitmap font.

## 3. Data Install `INSDIR/GAME.DAT` (verified)

- `\0PGD` container (`key_index = 1`, `drm_type = 1`, `block_size = 0x400`, `data_offset = 0x90`, `blocks = 462,864`, `mac80_ok = True`), handled cleanly by the `gloria-union-en/tools/pgd.py` KIRK/AES-CMAC routine.
- Plaintext size `data_size = 0x1c404000` (473,972,736 bytes) = **exact concatenation** of:
  - `00.DAT` (`0x00000000`, size `0x038a5000`)
  - `01.DAT` (`0x038a5000`, size `0x08ad9800`)
  - `02.DAT` (`0x0c37e800`, size `0x0d927800`)
  - `03.DAT` (`0x19ca6000`, size `0x0275e000`)
- Verified: first and last 4,096 bytes of all four `.DAT` files match the decrypted PGD byte-for-byte; `EBOOT.ELF` (`0x004ac8..0x004ae8` and `0x127808..0x12783c`) computes each archive's install offset by summing `total_units << 11` for archives with `flags & 2` (`00..03.DAT`).
- **Patch size / `patchaudit.py` constraint:** Because PGD encryption uses a counter/offset-dependent keystream, shifting bytes inside `00..03.DAT` re-encrypts everything after them inside `INSDIR/GAME.DAT` and would bloat an xdelta patch with hundreds of MB of re-encrypted original data. **Strategy for Phase 3/7:** keep every unchanged entry inside `00..03.DAT` at its exact original sector offset (fit edited entries in place, or append enlarged entries to the end of their `.DAT` file and update `10.DAT`'s TOC), and reflect only the modified sector ranges in `INSDIR/GAME.DAT` (or keep `INSDIR/GAME.DAT` byte-aligned to the same offsets). Also warn players in the README to delete any previously installed `ms0:/PSP/SAVEDATA/NPJH50639INSTALL/GAME.DAT`.

## 4. `10.DAT` master index and `01 xx xx 10` chunk container (verified)

### 16-byte chunk header (`01 xx xx 10`)

Every major resource block starts with a 16-byte header:

| Offset | Size | Meaning |
|---|---|---|
| `0x00` | 4 B | Magic/type: `01 01 04 10` or `01 01 00 10` (archive), `01 02 00 10` (VM script), `01 03 00 10` (compressed), `01 22 10 10` (bitmap font), `01 31 00 10` (texture/model) |
| `0x04` | 4 B | Subtype: `01 00 00 10` (archive), `02 00 00 10` (VM), `03 00 00 10` (LZSS), `22 00 00 10` (font), `32 21 00 10` (2D texture), `33/35/36 21 00 10` (3D model/anim) |
| `0x08` | u32 | Size including header for `01010410`, `0102` and `0103`. For `01010010`, physical size **plus 16**. For `0122`/`0131`, payload size excluding header. |
| `0x0C` | u32 | For archives (`0101`), value at `0x08` minus 16. For `0122`/`0131`/`0103`/`0102`, **little-endian `u32` sum mod `2^32`** (verified 0-diff): `sum_u32(buf[0x10 : 0x10 + sz])` for `0122`/`0131`, `sum_u32(buf[0x10 : psz])` for `0103`, `sum_u32(buf[0x14 : dsz])` for `0102` |

### Archive TOC format (`01 01 04 10` / `01 01 00 10`, verified at `EBOOT` `0x12bd80`)

Immediately following the 16-byte header (or at offset `0x00` for standalone TOCs inside `10.DAT[4..11]`):

- `+0x02` (`u16`): `shift` (alignment unit = `1 << shift`; typically `0x800` for disc `.DAT`s, `0x20` or `0x10` for nested packs)
- `+0x04` (`u32`): `total_units` (archive size in `1 << shift` units). Zero for all 159 `01010010` packs. Use the physical size from chunk offset `0x0C` for those, including the header.
- `+0x10` (`u32`): `entry_count`
- `+0x14` (`u32`): `table_offset` (relative to archive start, i.e. `0x38` when preceded by the 16-byte chunk header, `0x28` in standalone TOCs)
- Each TOC entry is **8 bytes**:
  - bytes `0..2`: 24-bit **big-endian** `start_unit` (byte offset = `start_unit << shift`; `0` = empty if size is `0`)
  - bytes `3..5`: 24-bit **big-endian** `size`
  - byte `6`: flags — **if `(byte[6] & 1) == 0`, byte size = `size << shift`; if `(byte[6] & 1) == 1`, byte size = `size` exact bytes** (verified at `0x12bdf8..0x12be08` and on `00.DAT[70]` PNGs!)
  - byte `7`: `0x00`

### Master `.DAT` TOC RAM packing limit (verified at `EBOOT` `0x127864..0x1278ec`)

When `EBOOT.ELF` loads `10.DAT[4..11]` into RAM, it packs each entry into a single 32-bit word:
- bits `0..18` (19 bits): `start_unit` (max `0x7FFFF * 0x800 = 1 GiB`)
- bits `19..31` (13 bits): `size_units` (max `0x1FFF * 0x800 = 16 MiB` per individual `.DAT` entry)

### `10.DAT` top-level entries (15 slots, unit `0x800`)

| Index | Offset | Size | Contents |
|---|---|---|---|
| `0` | `0x000800` | `0x0a8000` | Resident SE sound bank (`PPHD` + ADPCM waveform) |
| `1` | `0x0a8800` | `0x09f000` | Resident fonts (`[0]` 16×16 JP, `[1]` 8×16 ASCII) + common UI textures (**byte-identical to `02.DAT[0]`**) |
| `2` | `0x147800` | `0x000800` | Size/buffer table (u32s) |
| `4..11` | `0x148000..0x169fff` | various | Master TOCs for `00.DAT` (622), `01.DAT` (3,393), `02.DAT` (745), `03.DAT` (74), `SV00.DAT` (133), `SV01.DAT` (3,955), `SV02.DAT` (1,386), `SV03.DAT` (5,894) |
| `13` | `0x16a000` | `0x049800` | Master game database archive (65 sub-tables; 14 contain UTF-8 text) |
| `3, 12, 14` | — | 0 | Empty |

## 5. No-edit rebuild (verified by `tests/test_identity.py`)

`build.build_identity` reads all 29 files directly from the verified ISO. `tools/mariage_dat.py` rebuilds 821 inline packs (including `10.DAT`) and eight external indexes, regenerating offsets, lengths, alignment and size fields. Empty entries keep their index. Each rebuilt DAT must match its source before insertion. The two size conventions above are visible in `01.DAT[2132]` and its child `[0]`.

The install bundle is split at its 0x90-byte header, the four stored DAT boundaries and the 16-byte-per-block tag table. The build preserves those bytes verbatim and checks the extent sizes. This tests placement only. Later changes to installed assets need a corresponding install update. Keep the no-edit comparison separate when adding translation edits.

The ISO9660 writer reinserts every file and rewrites the directory locations, file lengths and volume size. The regression compares the entire disc including inter-file gaps. Run `python -X utf8 -m pytest -q tests/test_identity.py` with the original dump in `rom/`.
