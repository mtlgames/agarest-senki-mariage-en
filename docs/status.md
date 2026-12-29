# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started (1. Research and recon done 2026-12-30). Last build: no edits yet, equals the dump.
- **Done:**
  - Phase 0: repo wired (hook, guard, doctor gate), build/check/smoke commands, PPSSPP headless selfcheck, boot route to prologue text, owner's rulings in `docs/decisions.md`.
  - Phase 1: full verified RE in `docs/re/` (`disc-and-archives.md`, `compression.md`, `text.md`, `font.md`, `graphics.md`) and initial official English spellings in `glossary.md`:
    - `EBOOT.BIN`: `~PSP` PRX ELF (`pyeboot.decrypt` / `sign` byte-exact roundtrip); 383 UTF-8 JP strings in `.rodata` (`0x17d7d0..0x185dc8`); `BOOT.BIN` all zeros.
    - `INSDIR/GAME.DAT`: PGD (drm_type=1, key_index=1, `mac80=True`) = exact concatenation `00.DAT || 01.DAT || 02.DAT || 03.DAT`.
    - `10.DAT`: master TOC for `00..03.DAT` and `SV00..03.DAT`, resident fonts/UI (`10.DAT[1] == 02.DAT[0]`), and 65 database tables (`10.DAT[13]`, 14 with UTF-8 text).
    - Compression (`01 03 00 10`, `EBOOT` `0x12a170`): custom XOR+LZSS with 4 keys (`0xc5ba`, `0x5e7a`, `0x9831`, `0xa9d2`), verified 776/776 files decompressed with 0 failures; `01xxxx10` header checksum (`+0x0c`) is exact `sum_u32` mod `2^32`.
    - Text: UTF-8 everywhere; 508 `00.DAT` VM scripts (`01 02 00 10`, `EBOOT` `0x12d9ac`) walked 508/508 with 0 bad ops, 37,893 strings, 0 uncovered bytes; all database/menu/gallery tables use 32-bit relative offsets to tail string pools (noted 3× duplicate speaker table in `02.DAT[59/64/68][0]` and 19× duplicate dungeon text in `02.DAT[723..741][20][0..1]`). Custom deity kanji/icons on `①` (`U+2460`), `②` (`♡`), `③` (`♥`), `④` (`💧`).
    - Font: native 4bpp 16×16 JP (`10.DAT[1][0]`, 3,712 glyphs, page table `0x192350`) + native 4bpp **8×16 half-width ASCII** (`10.DAT[1][1]`, 96 glyphs, table `0x192750`); `0x12e8cc` and `0x117d84` already render ASCII at 8 px width!
    - Graphics survey (`docs/re/graphics.md`): decoded all 4,742 standalone `32210010` textures (1,073 unique) + 1,107 embedded `0021ee03` textures (232 unique) + PNGs + 5 PSMF movies, visually inspected at 1:1 and backstopped with `ocr_jp.py`; catalogued every Japanese graphic element (incl. prologue `03.DAT[0][5]`, legal notice `03.DAT[7][0]`, 3 chapter cards `02.DAT[474..476]`, title logos, 13 party cards, menus, 18 dungeon banners, gallery/options).
- **Next:** phase 2 (Debug tool). Build a PPSSPP WebSocket warp/scene-state tool (`tools/debug/warp.py` + `tools/debug/scenes.tsv`, following `gloria-union-en/tools/debug/warp.py`) that reaches any scenario script (`00.DAT[72..620]`), menu, battle, dungeon, chapter card, ending, and credits from a cold boot, plus save-editing test cases and a string viewer. Starting points in `EBOOT.ELF`: script loader at `0x0059b4..0x005c00`, VM at `0x12d72c..0x12e808`, game state / font manager in `PH[1]`.
- **Open bugs:** none.
- **Waiting on the user:**
  - Not blocking: windowed PPSSPP boots the game and its keyboard bindings are set, but no key press was tested: that needs the window in front, which takes over the desktop. Start `tools/ppsspp/PPSSPPWindows64.exe`, load the ISO, press X or Space once.
  - Not blocking: the dump's SHA-1 was not compared with Redump.
  - Not blocking: `08.DAT` (19.7 MB opening anime movie) contains Japanese song credits and `CV:` labels (no spoken dialogue); keeping it original to stay well under `patchaudit.py`'s 16 MB carry limit unless the owner requests an FMV redraw.
