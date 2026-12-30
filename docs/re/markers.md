# Marker build and width probes

Run these commands from the repository root. Keep the original ELF from phase 4 in `work/re/EBOOT.ELF`. The local Python environment must provide pyeboot for signing. This development build tests the UMD data paths with a fresh memstick. It does not update the optional install bundle. Do not use installed data with it.

1. `python -X utf8 tools/markers.py build` writes `build/marker3.iso` and `work/qa/markers/index.tsv`. This leaves `build.py` and the identity output independent.
2. `python -X utf8 tools/markers.py verify` follows the rebuilt ISO directory, DAT indexes, VM word pointers, table byte pointers and XMB title slot. Build runs this too and compares the on-disc signed executable with the signer's output. The signature wrapper can differ between runs.
3. `python -X utf8 tools/debug/box_routes.py --tour town_guild_quest town_cafe_talk town_tutorial menu_skill town_shrine_reinforce menu_item menu_gallery_monster menu_gallery_ending menu_gallery_illust menu_status menu_equip battle_command battle_skill menu_save town_inn dungeon_slumber credits affinity title_option` captures successive views under `work/qa/markers/tour`. The tour makes a new frame-3 snapshot for this boot and branches from it. For an individual independent cold boot use `--one SCENE`. The separate `glyphs` route uses the dialogue viewer. The `choices` route advances script 171 to its three responses. Script 265, used by the phase 2 scene named event_choice, starts on dialogue.
4. `python -X utf8 tools/markers.py check` checks the stamped build, runs the skill's boxes.py and cold-boots via emu.py. Keep phase 5 open while any measurements or shots are missing.

## Reading the probes

The first column of the index maps a compact three-digit base-36 code to a source ID. A final vertical bar tests the right edge. Very short fixed ELF fields show only the suffix that fits. Search the last column for the literal marker. The regression suite verifies global uniqueness, including these short forms. A marker can occupy fewer cells than the proposed width if the original executable slot is smaller. Budget for both until a string is relocated. Each embedded NUL or LF is preserved, as are the printf conversions in order. The 11 whitespace constants and six punctuation constants remain byte-exact.

Use `markers.group(row)` to resolve the extracted provisional box. Seven response strings in scripts 492 and 504 use a two-word argument before VM call 4008. These are choices. The other event rows include group speaker names and GP or affection notices. VM dialogue rows each occupy one line. The VM queues several of them for a two-line box. Table descriptions instead store NUL-separated lines. Tutorial indents occupy space beside the pictures.

## Pilot findings

The first image, `build/markers.iso`, is obsolete. Its Options frame at `work/qa/markers/pilot/title_option.png` showed the signed executable's help marker 2TM. The text occupies roughly 7 screen pixels per ASCII character here. The quest route stalled on a repeated read at PC 0x0893c598. Its log is `work/qa/markers/extra/menu_quest/ppsspp.log`. The first image grew 10.DAT by 4096 bytes. The second experiment shortens probes for three skill description tables to 40 cells to keep the resident archive below its original size. This is a diagnostic change. It does not establish a safe translation limit.

The second image, `build/marker-test.iso` (SHA-1 `04348760de918baa7ea773f75ceb22cc29820f37`), passed emu.py smoke at 1,668 frames and reached chapter 1 dialogue. It still failed at PC 0x0893c598 as the town tutorial loaded (DAT 2:1), ruling out resident file growth as the sole cause. In addition, script 171 failed at PC 0x0893cc6c with two full lines. The first 42-character ASCII viewer pass showed the yen glyph at 0x5c and gaps in the third line. Do not use that image for translation or for proof of fit.

### Dialogue buffers

Disassembly of the original v1.01 ELF at 0x8f590..0x8f624 shows a two-line window. The 64 glyph objects occupy 0x110..0x410f (0x100 bytes each). Each line points to a 32-element decoded character array at 0x4628, then 0x46a8, with the next object at 0x4728. The decoder at 0x139304..0x139468 writes one four-byte record per decoded character, with a one- or two-cell advance at +3. At 0x13a670..0x13a68c the renderer indexes a glyph object by the running count, then 0x138c6c loads its virtual table. Two full 42-character lines exceed both arrays. The pixel width and the character count are independent limits.

The third experiment uses at most 32 characters per line, shortens the tutorial probes, retains their original full-width indents and splits staff credits by column. For a longer line budget, enlarge both the decoded arrays and the constructed glyph objects. Merely changing the immediate counts would overwrite the adjacent objects.
