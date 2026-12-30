# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started (3. Identity build passed 2026-12-30). Last build matches the Japanese dump.
- **Done:**
  - Phase 0: repo wired (hook, guard, doctor gate), build/check/smoke commands, PPSSPP headless selfcheck, boot route to prologue text, owner's rulings in `docs/decisions.md`.
  - Phase 1: full verified RE in `docs/re/` (`disc-and-archives.md`, `compression.md`, `text.md`, `font.md`, `graphics.md`) and initial official English spellings in `glossary.md`:
    - `EBOOT.BIN`: `~PSP` PRX ELF (only the decrypted ELF roundtrips exactly through signing). 383 UTF-8 JP strings in `.rodata` (`0x17d7d0..0x185dc8`). `BOOT.BIN` all zeros.
    - `INSDIR/GAME.DAT`: PGD (drm_type=1, key_index=1, `mac80=True`) = exact concatenation `00.DAT || 01.DAT || 02.DAT || 03.DAT`.
    - `10.DAT`: master TOC for `00..03.DAT` and `SV00..03.DAT`, resident fonts/UI (`10.DAT[1] == 02.DAT[0]`), and 65 database tables (`10.DAT[13]`, 14 with UTF-8 text).
    - Compression (`01 03 00 10`, `EBOOT` `0x12a170`): custom XOR+LZSS with 4 keys (`0xc5ba`, `0x5e7a`, `0x9831`, `0xa9d2`), verified 776/776 files decompressed with 0 failures; `01xxxx10` header checksum (`+0x0c`) is exact `sum_u32` mod `2^32`.
    - Text: UTF-8 everywhere; 508 `00.DAT` VM scripts (`01 02 00 10`, `EBOOT` `0x12d9ac`) walked 508/508 with 0 bad ops, 37,893 strings, 0 uncovered bytes; all database/menu/gallery tables use 32-bit relative offsets to tail string pools (noted 3× duplicate speaker table in `02.DAT[59/64/68][0]` and 19× duplicate dungeon text in `02.DAT[723..741][20][0..1]`). Custom deity kanji/icons on `①` (`U+2460`), `②` (`♡`), `③` (`♥`), `④` (`💧`).
    - Font: native 4bpp 16×16 JP (`10.DAT[1][0]`, 3,712 glyphs, page table `0x192350`) + native 4bpp **8×16 half-width ASCII** (`10.DAT[1][1]`, 96 glyphs, table `0x192750`); `0x12e8cc` and `0x117d84` already render ASCII at 8 px width!
    - Graphics survey (`docs/re/graphics.md`): decoded all 4,742 standalone `32210010` textures (1,073 unique) + 1,107 embedded `0021ee03` textures (232 unique) + PNGs + 5 PSMF movies, visually inspected at 1:1 and backstopped with `ocr_jp.py`; catalogued every Japanese graphic element (incl. prologue `03.DAT[0][5]`, legal notice `03.DAT[7][0]`, 3 chapter cards `02.DAT[474..476]`, title logos, 13 party cards, menus, 18 dungeon banners, gallery/options).
  - Phase 2: PPSSPP WebSocket debug tool suite in `tools/debug/`:
    - `mariage.py`: EBOOT-relative WebSocket driver with breakpoints (`FN_BOOT_CHECK`, `FN_TITLE_EXIT`, `FN_NG_INIT_END`, `FN_TOWN_LOAD`, `FN_LOAD_SCRIPT_IDX`, `FN_ADD_DLG_LINE`, `FN_BLIT_UTF8`), `unlock_all()`, `set_god_mode()`, `set_dungeon_spawn()`, `set_battle_encounter()`, and post-slot wall-clock deadline.
    - `warp.py` + `scenes.tsv`: 50 cold-boot scenes (legal notice, title + submenus, prologue, chapter 1–3 cards, intro/choice/ending events, game over, scrolling credits, towns + all 5 facilities + open entries, main menu + all subscreens/galleries/monster detail/equip/quest report, dungeons, pre-battle menu, battle tutorial/command/skill/item) plus ad-hoc `--script-id`/`--dungeon-id`/`--town-id`/`--battle-id`, `--god`, `--text-log`; `warp.py regen` passed **52/52** (50/50 scenes with `.ppst` + unique non-blank `.png`, 0 duplicates, + 2/2 edited saves).
    - `save.py` + `save_layout.md` + `ppsspp-plain-save.ini`: mapped plain `DATA.BIN` (`0xBB90` B, no internal checksum) and verified edited saves (`work/saves/test_rich`, `work/saves/test_max`) cold-boot via Title -> Continue with matching RAM gold and party level.
    - `viewer.py`: injects arbitrary UTF-8 strings via `FN_ADD_DLG_LINE` (`0x008498`) into the game's real dialogue box, captures shots and `TEXT <id>` logs for `textcover.py` (verified 3/3 strings in-game).
    - `tests/test_debug_tools.py`: unit tests covering `scenes.tsv`, `save.py`, and `viewer.py` (`tools/check.py`: 5/5 passed).
  - Phase 3: `python -X utf8 -m pytest -q tests/test_identity.py` passed. `build.build_identity` rebuilds 821 inline packs and eight external indexes, recompresses 776/776 chunks and reinserts all 29 ISO files. The entire 1,640,071,168-byte ISO matches the verified dump (SHA-1 `ef4c61536ffbda170e9ff79213c61c41d2d9ff21`).
    - `tools/check.py` passed 15/15. The rebuilt ISO cold-booted in PPSSPP to the Japanese prologue (1,668 frames, `work/qa/smoke/final.png`).
    - Reuse `build.unpack`, `tools/mariage_dat.py` (`Index.read`, `unpack`, `pack`) and `tools/mariage_lz.py` (`decompress` returns bytes and seed). The encoder searches 255 bytes. `01010010` has a different size convention from `01010410`.
    - The no-edit path preserves the signed EBOOT and stored PGD extents. Updating these for changed executable strings or install data remains insertion work. Keep `build_identity` independent of translated builds.
- **Next:** phase 4 (Extract). Read `docs/re/text.md`, port the VM walker and table parsers from the recon notes to repo tools, extract the script and other text to `script/`, and prove byte roundtrips and full original-range coverage including duplicates, system strings and metadata.
- **Open bugs:** none.
- **Waiting on the user:**
  - Not blocking: windowed PPSSPP boots the game and its keyboard bindings are set, but no key press was tested: that needs the window in front, which takes over the desktop. Start `tools/ppsspp/PPSSPPWindows64.exe`, load the ISO, press X or Space once.
  - Not blocking: the dump's SHA-1 was not compared with Redump.
  - Not blocking: `08.DAT` (19.7 MB opening anime movie) contains Japanese song credits and `CV:` labels (no spoken dialogue); keeping it original to stay well under `patchaudit.py`'s 16 MB carry limit unless the owner requests an FMV redraw.
