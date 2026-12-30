# English pilot (phase 6)

First look at the translation and the redraws in the running game, 30 Dec 2026. Disc: `python -X utf8 tools/english.py
build/english_pilot.iso` (whole script, font, graphics, icons, opening film; 551 pools read back). Shots are local, in
`work/qa/pilot/`, from cold boots of the pilot disc as it grew: `smoke/`, `tags/` and `d/` show the last build but for the
prologue fix, which only `smoke/` has; `a/`, `b/` and `c/` are earlier. This is a sample: the full tour is phase 8.

| What | Shots | Result |
|---|---|---|
| Cold boot to the prologue (1,668 frames, `emu.py --smoke`) | `smoke/final.png` | ok after a fix, see below |
| Menus: equip, item, skill, status, quest report | `a/`, `b/`; Japanese and English side by side, enlarged: `compare1.png`, `compare2.png` | same layout as the Japanese; `menu_equip` and `menu_item` no longer stop the CPU as the stress disc did |
| Town, inn, shop, reinforcement, guild quests, tutorial pages with the redrawn thumbnails | `a/`, `b/`, `c/tut.png` | ok, colours and badge below |
| Battle command, dungeon | `a/` | ok |
| Dialogue with name plates (scripts 145, 214) and the school sign | `c/tag_phantom/`, `c/sign/` | ok |
| Longest name plates, `town_0080c7` Scholar's Brother and `town_008352` Old Ex-Adventurer | `tags/sheet.png` | both fit inside the plate; the limit is the measured 12 columns (`docs/boxes.tsv`) |
| Event name plates with the full names (Sacred Princess Yiris, Phantom Thief Shuffle) | `r2/yiris/`; `../plate2/sheet.png` (names put into the Japanese disc) | the plate grows with the name |
| Status screen, "Sacred Treasure Skill" button | `r3/status/` | fits, no text cache miss; 21 plain columns stopped the game (`docs/re/font.md`, section 5) |
| Monster gallery | `d/gallery/` | ok; showed that the third copy of `ドロップ条件` (`t0052`) was missing from `gfx/index.json` |
| Opening film, whole | `c/movie/`, `c/movie_sheet.png` | English credits and logo, no broken frames |
| Staff credits | `b/credits/` | ok |

Fixed because of the pilot:
- The prologue text was cut: the game draws it as 304x16 strips, and the redraw was 7 px too low and too wide.
  `gfx.py check` now compares every redrawn animation texture with its strips.
- `gfx.py scan` groups copies by picture, not by bytes, so a copy with another palette order is found.

Left for phase 7:
- Tutorial pages: the highlight colours still cover the Japanese character ranges ("About Town Fa|cilities").
- Quest list: the EVENT badge touches a name of 18 columns ("Material Request 1").
- Talk list: squeezed names show faint seams between cells; the name plate does not.
