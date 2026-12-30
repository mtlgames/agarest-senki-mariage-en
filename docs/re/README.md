# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [markers.md](markers.md) | Test disc, text readback, width probes and emulator routes | **verified** (551 pools and copies, executable stamp, title, 32 layout groups in PPSSPP) |
| [disc-and-archives.md](disc-and-archives.md) | ISO9660 layout, `EBOOT.BIN` PRX ELF & `pyeboot` roundtrip, `INSDIR/GAME.DAT` PGD, `10.DAT` master index, `01xxxx10` container & `sum_u32` checksum | **verified** |
| [compression.md](compression.md) | `01 03 00 10` XOR+LZSS algorithm (`0x12a170`) and all 4 XOR keys (`0xc5ba`, `0x5e7a`, `0x9831`, `0xa9d2`) | **verified** (776/776 files decompressed, 0 failures) |
| [text.md](text.md) | UTF-8 encoding, custom glyphs `①..④`, control codes, 508 `00.DAT` VM scripts (`0x12d9ac`), `10.DAT[13]` / `02.DAT` / `03.DAT` / `EBOOT.ELF` tables & duplicate copies | **verified** (508/508 VM scripts walked, 37,893 strings, 0 uncovered bytes) |
| [font.md](font.md) | Native 16×16 JP (`10.DAT[1][0]`) and 8×16 half-width ASCII (`10.DAT[1][1]`) 4bpp bitmap fonts, EBOOT lookup tables (`0x192350`, `0x192750`), width & cache blitter (`0x12e8cc`, `0x117d84`) | **verified** |
| [graphics.md](graphics.md) | `32210010` texture format, `0021ee03` animation packs, complete graphics-text survey (1,073 standalone + 232 embedded unique textures, PNGs, PSMF movies) | **verified** |
| [save_layout.md](../../tools/debug/save_layout.md) | Plain `DATA.BIN` (`0xBB90` B) layout, `VM_GLOBALS`/`VM_FLAGS`, `GameState`, `PartyState` character records, RAM mirrors (`tools/debug/mariage.py` hooks) | **verified** (in-game save + edited cold-boot load verified) |
