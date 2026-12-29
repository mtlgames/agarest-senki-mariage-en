# Text encoding, custom glyphs, control codes, and text locations

All findings below are **verified** from `EBOOT.ELF` disassembly, font bitmap rendering, and full-disc extraction scans.

## 1. Encoding & Custom Glyphs (verified)

- **UTF-8 everywhere** (NUL-terminated). No Shift-JIS or UTF-16 text exists in the game.
- Printable ASCII (`0x20..0x7E`) is natively rendered using the game's 8×16 half-width bitmap font (`10.DAT[1][1]`); note `0x5C` renders as `¥`.
- **Custom font glyphs mapped onto circled numbers `U+2460..U+2463`** (verified by rendering `10.DAT[1][0]` via EBOOT page table `0x192350`):

| Codepoint | Raw char | Rendered glyph | Usage & counts |
|---|---|---|---|
| `U+2460` | `①` | Custom kanji `礻+人+申` (Agarest "God / Deity") | 493× in `00.DAT`, plus `10.DAT[13]` (`①器` = Divine Vessel / Sacred Treasure) and `02.DAT[59]` (`魔①エクリプス` = Archdemon Eclipse, `姫①` = Princess God, `輝①` = Radiant God) |
| `U+2461` | `②` | Hollow heart `♡` | UI / dialogue |
| `U+2462` | `③` | Solid heart `♥` | 233× in `00.DAT`, plus `03.DAT[3]` (`マリアージュ③ジオレット`) |
| `U+2463` | `④` | Sweatdrop `💧` | 4× in `00.DAT` |
| `U+2464..2473` | `⑤..⑳` | Normal circled numbers 5–20 | Standard |

- Other frequent symbols in `00.DAT` scripts: `‥` (`U+2025`, 55,343×, typically `‥‥‥` for ellipsis), `♪` (`U+266A`, 855×), `☆` (`U+2606`, 6×), fullwidth space `\u3000` (2,818× — keep leading/trailing spaces when used for layout/alignment).

## 2. Control Codes (verified)

- **`00.DAT` VM scripts:** **0 bytes `< 0x20`** across all 37,893 strings. Multi-line dialogue boxes pass each line as a separate NUL-terminated string argument to the VM!
- **`EBOOT.ELF` `.rodata`:**
  - `\n` (`0x0A`): 10 strings (system/save/install prompts).
  - C `printf` conversions: 6 strings (`%dG 盗んだ！`, `クリア回数 %d回`, `%sと%s%s`, `%sの旅立ち`, `%s Lv%d　所持金 %dG`, `プレイ時間 %3d:%02d:%02d`). Must preserve conversion count and order.
- **`02.DAT[1][0]` (tutorials):** Uses `◆` as heading marker and leading `\u3000` (6 fullwidth spaces) to indent body text around tutorial screenshots.

## 3. Complete Map of Text Sources

Every piece of text on the disc lives in **five** locations (all verified; `01.DAT` has 0 text strings):

### A. `00.DAT` — Scenario & Event VM Scripts (508 files, 37,893 strings)
- Stored compressed (`01 03 00 10`, XOR key `0xc5ba`) in `00.DAT` entries `72..620`.
- Decompresses to `01 02 00 10 02 00 00 10` (`total_size` at `0x08`, `sum_u32(dec[0x14:total_size])` at `0x0c`).
- Header `u32[0x10]` = `str_base_word` (16-bit word offset from byte `0x00` to the start of the string pool; bytecode runs from word `0x0a` = byte `0x14` to `str_base_word`).
- **VM instruction format (verified at `EBOOT` `0x12da04..0x12e808`, 64-entry table at `0x195760`):**
  - Each instruction starts with a 16-bit LE word `w`: `op = w & 0x3f`, `mode = (w >> 6) & 0x3f`, `hi4 = (w >> 12) & 0xf`.
  - Extra 16-bit words:
    - `op in 0x00..0x16, 0x30, 0x31, 0x36, 0x3f`: 0 words
    - `op in 0x34, 0x35, 0x37, 0x38, 0x39, 0x3a`: 1 word
    - `op == 0x32` (PUSH operand, `0x12dbe8`, jump table `0x1848b8`):
      - `mode == 4`: 2 words (u32 imm)
      - `mode in (0, 1, 2, 3, 5, 6, 10)`: 1 word
      - `mode in (7, 8, 9, 11)`: 0 words
      - **`mode == 5` (`0x12dccc`) = STRING POINTER:** reads `lo16`, computes `off20 = (hi4 << 16) | lo16`, pointer = `script_base + (str_base_word + off20) * 2`. Strings are 2-byte aligned inside the pool (up to 2 MB addressable per script!).
    - `op == 0x33` (POP operand, `0x12dafc`, jump table `0x184890`): `mode in (0..3)` = 1 word, `mode in (4..9)` = 0 words.
- **Verification:** Walking all 508 scripts reached `end_pc == str_base_word` on **508/508** files, 0 bad opcodes, **37,893** strings, **0 uncovered non-zero bytes** in any string pool.

### B. `10.DAT[13]` — Master Game Database (14 text sub-tables of 65)
All 14 tables store fixed-size record arrays with **32-bit relative byte offsets** pointing to a NUL-terminated UTF-8 string pool at the end of the sub-table (no fixed-length string buffers):
- `[0]` Party characters (18 records, string pool `@0x4cc`)
- `[1]` Monsters / enemies (182 records)
- `[6]` Weapons (17 records, name + description)
- `[8]` Special outfits / robes (5 records)
- `[10]` Innerwear / outfits (186 records)
- `[12]` Items (398 records, name + description)
- `[14]` Base/weapon skills (156 records)
- `[15]` Attack skills (69 records)
- `[16]` Defense/guard skills (69 records)
- `[17]` Magic/item skills (120 records)
- `[18]` Support/tactical skills (81 records)
- `[19]` Passive / crest skills (139 records)
- `[20]` All/enemy skills (442 records)
- `[62]` Weapon evolution & reinforcement traits (159 records)

### C. `02.DAT` — System, Menu, Quest, Credits, Town & Dungeon Tables (25 archives)
All use 32-bit relative byte offsets to tail UTF-8 string pools:
- `02.DAT[1][0]`: Tutorial / Help pages (`行動順について◆`, etc.)
- `02.DAT[59][0]` == `02.DAT[64][0]` == `02.DAT[68][0]`: **3 byte-identical copies** (`0x29c0` B, 257 entries, stride `0x28`, pool `@0x282c`) of speaker names & UI/affinity strings — **build must update all 3 copies!**
- `02.DAT[63][0]`: Guild quests (39 entries, title/client/description/conditions)
- `02.DAT[64][1]`: Town / Inn / NPC conversations (108 entries)
- `02.DAT[66][0]`: **Staff credits** (266 entries, `声の出演` ... `(C)2012 COMPILE HEART / FELISTELLA / RED`)
- `02.DAT[723..741][0]`: 19 dungeon & world-map area/portal name tables
- `02.DAT[723..741][20][0]` & `[20][1]`: **19 byte-identical copies** (`0x5ca0` and `0x1c60` B) of dungeon system/event messages — **build must update all 19 copies!**

### D. `03.DAT` — Extra / Gallery Tables (3 archives)
All use 32-bit relative byte offsets to tail UTF-8 string pools:
- `03.DAT[2][15]`: Monster Encyclopedia (178 entries, names + lore descriptions)
- `03.DAT[3][0]`: Event Gallery titles (41 entries, stride `0x1c`)
- `03.DAT[4][0]`: Ending / CG Gallery titles (11 entries, stride `0x1c`)

### E. `EBOOT.ELF` — Hardcoded System & Battle Strings (383 UTF-8 JP strings)
- Located in `SH[39]` `.rodata` (`vaddr 0x17d7d0..0x185dc8`): battle popups (`クリティカル`, `ランクアップ`, `%dG 盗んだ！`), equip restrictions (`レイン専用`, `第一世代ヒロイン専用`), menu/shop/guild prompts, save/load/install messages, save-slot titles.
- Referenced via PRX relocations (`R_MIPS_HI16`/`R_MIPS_LO16` and `R_MIPS_32` in `PH[2]`). Can patch in place (within NUL padding) or relocate into an appended `PH[1]` blob by rewriting the PRX relocations.
