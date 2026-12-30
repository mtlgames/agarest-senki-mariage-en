# Marker build and width probes

Run these commands from the repository root. Keep the original ELF from phase 4 in `work/re/EBOOT.ELF`. The local Python environment must provide pyeboot for signing. This development build tests the UMD data paths with a fresh memstick. It does not update the optional install bundle. Do not use installed data with it.

1. `python -X utf8 tools/markers.py build` writes `build/agarest_mariage_markers.iso` and `work/qa/markers/index.tsv`. This leaves `build.py` and the identity output independent.
2. `python -X utf8 tools/markers.py verify` follows the rebuilt ISO directory, DAT indexes, VM word pointers, table byte pointers and XMB title slot. Build runs this too and compares the on-disc signed executable with the signer's output. The signature wrapper can differ between runs.
3. `python -X utf8 tools/debug/box_routes.py --tour` captures 19 routes under `work/qa/markers/tour`. The tour branches from frame 3 of a new boot on this ISO. For an independent cold boot use `--one SCENE`. The affinity route advances script 182 to its responses. The notice route shows the four diagnostic strings in script 385. They are visible text.
4. `python -X utf8 tools/debug/box_routes.py --out work/qa/markers/details --tour help restriction save_info` tests the town help line, long equipment restriction and PSP save dialog. Only the restriction branch redirects the loaded pointer for Rain at offset 0x17e78c to the longer Falcia/Geolette string at 0x17e858. This affects RAM for that route only. Saving must come last because restoring a state leaves the memory stick intact.
5. `python -X utf8 tools/debug/box_routes.py --one glyphs --out work/qa/markers/alphabet` puts all printable ASCII, double spaces and odd-length names through the dialogue viewer.
6. `python -X utf8 tools/markers.py check` repeats disc verification, compares the marker index and EBOOT hashes with the build record, checks widths and proof files, then cold-boots via emu.py. Rebuilds require new captures. Review changed layouts using sheet.py. The automated checks look for current PNGs and the expected PPSSPP title, so they cannot decide whether the ink looks right.

## Reading the probes

The first column of the index maps a compact three-digit base-36 code to a source ID. A final vertical bar tests the right edge. Very short fixed ELF fields show only the suffix that fits. Search the last column for the literal marker. The regression suite verifies global uniqueness, including these short forms. A marker can occupy fewer cells than the proposed width if the original executable slot is smaller. Budget for both until a string is relocated. Each embedded NUL or LF is preserved, as are the printf conversions in order. The 11 whitespace constants and six punctuation constants remain byte-exact.

Use `markers.group(row)` to resolve the extracted provisional box. Seven response strings in scripts 492 and 504 use a two-word argument before VM call 4008. These are choices. The other event rows include group speaker names and GP or affection notices. VM dialogue rows each occupy one line. The VM queues several of them for a two-line box. Table descriptions instead store NUL-separated lines. Tutorial indents occupy space beside the pictures.

## Font and fitting

Keep the original 8×16 half-width font. A full dialogue line spans 256 px at native resolution. Other screens scale these letters to roughly 6–8 px. The glyph viewer shows a yen sign at 0x5c, so avoid ASCII backslash in English. No VWF patch or font import is needed for the tested layouts. Preserve full names. If a name exceeds the 12-cell speaker plate, widen or adjust the plate and re-test it before accepting the line.

[The window table](../boxes.tsv) lists measured budgets and representative 480×272 shots. Each line_max counts half-width cells, including in rows labelled `px`. Those layouts have scaled or variable spacing, overlaid icons or separate character limits. The Japanese glyph count alone does not predict their English capacity. `markers.check_fit` enforces the cell budget on **all** groups, including those skipped by boxes.py, and expands printf fields using `SUBSTITUTIONS`. Count non-ASCII as two cells. Keep each stored line break. Avoid automatic reflow. Specific limits include the following.

- Use at most 32 decoded characters per dialogue line and two lines per page. The nameplate has a separate budget.
- Bestiary descriptions fit 66 cells then 46. Item details use two 64-cell lines. Quests have room for seven lines of 26. Keep titles clear of the EVENT badge.
- Tutorials can show 50 cells with the original full-width indents, subject to a 30-character probe limit. Reserve gaps for separately drawn sprites. Page 3K0 needs cells 22 through 27 clear on the last line for NEW.
- Credit rows use either 18 and 26 cells side by side or 46 cells alone. The next pointer slot distinguishes a paired row.
- Both gallery title strips fit 26 cells at x160..323. The Japanese illustration titles reach 14 full-width characters, but a 28-cell English probe lost its last character without wrapping. Compare `work/qa/markers/gallery-crop.png` and `gallery-recheck.png`. Use the pixel measurement for both strips. The English length check still applies.
- The executable has fixed byte slots. Leave room for numbers, party names, quest titles and other fragments supplied by the caller. Prompt answers have six cells each. The 29-cell title appears in the save dialog. PPSSPP reads the separate PARAM.SFO title through `game.status`. Headless PPSSPP cannot render the PSP XMB.

These are working limits for the tested windows. A shorter marker may reflect a byte slot, memory budget or composite message. In particular the resident skill probes in DB16, DB19 and DB20 use at most 40 cells, and map fragments use at most 10. Recheck archive growth, assembled messages, the longest English names and any relocated executable fields on the English build. Japanese UI textures and other graphic text are catalogued separately in [graphics.md](graphics.md).

## Japanese text audit

The phase check runs jp_left.py with a UTF-8 table, `--kanji-runs --min 2` and no pointer filter. It scans the reconstructed pre-sign ELF separately from the disc's SFO, 508 decompressed VM scripts and 81 physical tables, including binary prefixes. Both returned zero runs. `work/qa/markers/scan/map.tsv` identifies the block at each offset of the joined scan file. The executable on disc is compared by hash to the signed output recorded at build time.

A separate survey on 30 December included the other 268 decompressed packs. The 49 hits in `work/qa/markers/scan/extra.bin` were all two characters inside 01310010 texture data. The scan concatenated 01.DAT then 02.DAT compressed entries in index order, decompressing each and adding a NUL separator. Walking the nested indexes identified each leaf by its magic. All five kana-bearing pairs in the wider external archive scan occurred inside RIFF WAVE data at 00.DAT entries 1 and 50 and 01.DAT entries 2843, 2869 and 2884. These are binary coincidences. No offsets were added to an ignore list. Texture lettering still needs the separate graphics pass.

## Pilot findings

The first image, `build/markers.iso`, is obsolete. Its Options frame at `work/qa/markers/pilot/title_option.png` showed the signed executable's help marker 2TM. The text occupies roughly 7 screen pixels per ASCII character here. The quest route stalled on a repeated read at PC 0x0893c598. Its log is `work/qa/markers/extra/menu_quest/ppsspp.log`. The first image grew 10.DAT by 4096 bytes. The second experiment shortens probes for three skill description tables to 40 cells to keep the resident archive below its original size. This is a diagnostic change. It does not establish a safe translation limit.

The second image, `build/marker-test.iso` (SHA-1 `04348760de918baa7ea773f75ceb22cc29820f37`), passed emu.py smoke at 1,668 frames and reached chapter 1 dialogue. It still failed at PC 0x0893c598 as the town tutorial loaded (DAT 2:1), ruling out resident file growth as the sole cause. In addition, script 171 failed at PC 0x0893cc6c with two full lines. The first 42-character ASCII viewer pass showed the yen glyph at 0x5c and gaps in the third line. Do not use that image for translation or for proof of fit.

### Dialogue buffers

Disassembly of the original v1.01 ELF at 0x8f590..0x8f624 shows a two-line window. The 64 glyph objects occupy 0x110..0x410f (0x100 bytes each). Each line points to a 32-element decoded character array at 0x4628, then 0x46a8, with the next object at 0x4728. The decoder at 0x139304..0x139468 writes one four-byte record per decoded character, with a one- or two-cell advance at +3. At 0x13a670..0x13a68c the renderer indexes a glyph object by the running count, then 0x138c6c loads its virtual table. Two full 42-character lines exceed both arrays. The pixel width and the character count are independent limits.

For a longer line budget, enlarge both the decoded arrays and the constructed glyph objects. Merely changing the immediate counts would overwrite the adjacent objects.

### Menu buffers and cache

The width loop around 0x136d8c has space for 31 four-byte entries before the count at s2+0x7c. A 32nd entry overwrites it. Keep a margin in tutorial and assembled prompt lines. A separate failure in the dungeon involved a null rectangle on the UTF-8 cache path. The nine-question-mark placeholder is a label. Expanding it to prompt length caused the failure. Use the 18-cell label limit and keep the dungeon load in the proof set.
