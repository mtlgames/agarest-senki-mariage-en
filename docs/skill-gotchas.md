# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- `pipeline.md` §Extract: Mariage stores internal NULs between lines of database descriptions and even between a prompt and its answers. A single NUL scan also missed executable strings at 0x180f60 and 0x182fe8 immediately after binary constants.
- `platform-psp.md`: Numeric quest rewards and packed skill fields can fall inside valid UTF-8 string pools. Use the pointer columns of each record layout instead of relocating every in-range word.

- `pipeline.md` §Identity: Mariage's LZ decoder accepts a 256-byte distance but its encoder stops at 255. Restricting the search to 255 reproduced all 776 streams.
- `platform-psp.md`: re-signing an unchanged ELF with pyeboot gave identical decrypted bytes and a different signed EBOOT. Retain the original signed file for identity tests.

- `emulator-qa.md` §PPSSPP: `psp.py` starts its `--timeout` clock before it waits for an emulator slot (`emu.py`'s own path starts it after), so a queued run exits 124 with no shots as soon as it gets the slot. Worked around with `--timeout 3000`; skill not changed.
- `setup.md`: windowed PPSSPP v2.0.2 started minimized stops at "Failed initializing graphics ... No backbuffers" and writes `FailedGraphicsBackends.txt` (delete it); start it with SW_SHOWNOACTIVATE instead.
- `setup.md`: commit PPSSPP's `controls.ini`, not `ppsspp.ini`: the latter holds a MAC address and local paths.
- `emulator-qa.md` §PPSSPP: `psp.Run.wait_stop` resets the socket timeout on every incoming WebSocket event (such as game log messages), so a hung route never trips `s.settimeout`; track a wall-clock deadline inside `Game.run()` after `super().__init__` acquires the emulator slot.
- `platform-psp.md` §Image: verify by full ISO path. The firmware updater in SYSDIR/UPDATE has its own EBOOT.BIN and PARAM.SFO and can silently replace the game entries in a basename lookup.
- `pipeline.md` §Width gate: Mariage has 32 decoded glyph slots per dialogue line at 0x8f5a0 and 64 glyph objects per box at 0x8f598. The half-width font alone lets a single 42-letter probe look plausible and the second line crash.
- `pipeline.md` §Width gate: the menu width array at 0x136d8c has 31 entries before its count at +0x7c. Preserve tutorial gaps in screen cells too. The game draws NEW on top of the text.
- `emulator-qa.md` §PPSSPP: a frame-3 restore resets game RAM and leaves savedata on the memory stick. Put save-writing branches last and start each new tour on a clean stick.
- `pipeline.md` §Width gate: a marker string only proves the room it fills. Mariage's 12-column name plate and 36-column save text were the markers' own lengths; the plate grows with the name. Before shortening a term, read the code that places it.
- `assets/batches.py` `chapter_texts`: a repeat (`same`) was skipped even when its English differed from the first one's, so nobody read it. Compare the English, and make the phase check run `unseen()`.
- `emulator-qa.md` §PPSSPP: `cpu.breakpoint.add` takes a `condition` ("[s2+0xb4]==0") the emulator tests itself; a callback on a busy address is too slow to reach a scene.
- `platform-psp.md`: re-paletting partial-art indexed textures (e.g. 54 copies of 88x224 party cards) and shifting unchanged children inside inline packs blew up `INSDIR/GAME.DAT` PGD carry from 4.8 MB to 30.4 MB; preserving unchanged pixels' original palette indices and keeping inline pack children at their original offsets cut total patch carry from 47.2 MB to 15.4 MB.
- `pipeline.md` §Extract: Mariage's tutorial records (`02.DAT[1][0]`, stride 0x418) store a 256-entry `u32` colour array at `+0x18` indexed by flat character offset (excluding NULs) and carry stray template colours past the Japanese string end that bleed into longer English pages unless cleared.
- `platform-psp.md`: Mariage's ELF help-bar strings use double-NUL (`\x00\x00`) termination for an optional second line; relocating another string into the 4-byte-aligned tail of a `(4k-1)`-byte English string leaves only one NUL and draws the relocated string as a stale second footer line (`insert.py:patch_elf` must reserve `len(raw) + 2`).
- `emulator-qa.md` §Text coverage: on PPSSPP (no Lua), staging ~11 KB batches of NUL-separated UTF-8 strings into unused RAM and running a 25-word MIPS loop into the game's real `blit_utf8_to_cache` (`0x117d84`) exercises all 28,575 remaining in-game strings in 8.5 s (vs ~35 s per 500 strings over per-string WebSocket breakpoints).
- `emulator-qa.md` §Visual QA: `qa_gate.py snapshot()` hashes `git ls-files`; commit or `git add` new tool scripts (e.g. `tools/tour.py`) before the final `qa_gate.py init`, or adding them afterward makes `qa_gate.py scope` flag every sheet stale.
- `pipeline.md` §Release: `clean.py` deletes `work/re/` whole, even when the build or the pre-commit check reads files there (here `EBOOT.ELF` and the `tex_*index.tsv` survey tables). Look for `work/` paths in `tools/` before `--yes`; such inputs belong in a tracked folder.
- `pipeline.md` §Publish: creating the GitHub release right after switching the repo to public can return HTTP 404; the same command worked on a second try.
