# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started (0. Setup done 2026-12-30). Last build: no edits yet, equals the dump.
- **Done:** repo wired (hook, guard, doctor gate), build/check/smoke commands, PPSSPP headless selfcheck on the original dump, boot route to the prologue text, owner's rulings in `docs/decisions.md`.
- **Next:** phase 1. Starting points, all from a first look only:
  - Disc unpacked in `work/iso/` (`tools/iso9660.py x`). `BOOT.BIN` is 2 MB beside the encrypted `EBOOT.BIN`: check whether it is the plain ELF or zeros.
  - `INSDIR/GAME.DAT` (481 MB) is `\0PGD` (data install): `gloria-union-en/tools/pgd.py` handles that format. An installed copy may override the disc's, as in gloria.
  - `USRDIR/01,02,03,10.DAT` share a header starting `01 01 04 10 01 00 00 10`; `04`-`08.DAT` are PSMF movies; `00.DAT` and `SV00`-`SV03.DAT` start with a RIFF/WAVE ATRAC3 file (sound, voices).
  - An official English version exists: Record of Agarest War Mariage (PC, Steam, 2019). Collect its character, place and term spellings for `glossary.md`. One quick web search found no earlier PSP fan patch; look again.
- **Open bugs:** none.
- **Waiting on the user:**
  - Not blocking: windowed PPSSPP boots the game and its keyboard bindings are set, but no key press was tested: that needs the window in front, which takes over the desktop. Start `tools/ppsspp/PPSSPPWindows64.exe`, load the ISO, press X or Space once.
  - Not blocking: the dump's SHA-1 was not compared with Redump.
