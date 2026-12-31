# Visual-QA reviewer brief - Agarest Senki Mariage (PSP)

You review contact sheets from a translated build's QA tour and give each one a verdict. Read-only on everything
except your one verdict file: no edits to the repo, no git, no subagents.

## Inputs (in your dispatch)
- A chunk file: one `id<TAB>path` line per sheet. Read every sheet in it; none may be skipped.
- Your verdict file: `work/qa/verdicts/<chunk>.tsv`.
- Optional: the original ROM's sheets (`work/qa/tour_jp/`, same ids) and `glossary.md`.

## How to look
- Read each sheet whole first. If you can't read a line letter by letter, the sheet is too small: `issue`
  "unreadable at sheet scale", so it gets re-shot, rather than a guess at the text. Where text is small, zoom into it with
  `python -X utf8 tools/skill.py sheet.py SHEET.png --crop x,y,w,h --zoom 3 --out work/qa/scratch/<your chunk>/crop.png` and read that. Keep every file you write in
  your chunk's own folder: parallel reviewers overwrote each other's helper scripts in a shared one.
- When something looks wrong, open the same id from `tour_jp/` (`sheet.py EN.png --compare JP.png`). If the
  original shows the same thing, it is the game's own behaviour: `ok`, with a note.
- Zoom into every Yes/No prompt, selection box, menu row and speech bubble: a few pixels of misalignment don't show
  at sheet scale. To measure one: `python -X utf8 tools/skill.py inkbox.py SHOT.png x,y,w,h`.

## Judge
An `issue` is any of:
- Japanese still visible;
- text overflowing a box, clipped by a frame, or running off screen;
- text off-centre where the original centres it: an option in its selection box or cursor brackets, a label, a bubble;
- garbage tiles, wrong or missing glyphs, a strike or stray pixels across letters;
- broken line breaks: a word split mid-line, a page ending mid-sentence, a one-word last line;
- an empty box where text belongs;
- layout a player reported after release, every one passed by sheet reviewers: a cursor or icon covering a letter;
  two choices joined on one line or under one cursor; a page whose first row is blank; text left over from the
  previous entry or screen (a name plate or line end not erased); a credits or list line cut at a page edge;
  Japanese pixels left beside English;
- a list whose entries open a detail view (mail, quest, item or card description, log page) with no opened entry
  on the sheet: the tour never showed that box, so nobody has checked it (`issue`: "detail view not toured");
- a name that differs from `glossary.md`.

A defect that repeats across lines or sheets is an `issue` on every sheet it shows on. "Looks systematic", "minor"
or "nit" is never a reason for `ok`: a systematic defect is the most important kind to report.

Standing non-bugs, `ok`:
- text still typing out, a box mid-fade or mid-scroll, a cursor caught mid-blink;
- a map or scene still loading after a warp;
- anything identical in the original's sheet;
- in the opening movie (`08.DAT`) artwork, the original decorative English lettering `FALCIA` and `PANINIA` stays as drawn (D10), while all Japanese credits/lyrics/logo are translated;
- the Temple facility (`神殿`) is intentionally translated as `Temple` everywhere across town menus, headers, tutorials and dialogue (matching `gfx/text.tsv` and `script/tutorial.json`);
- the Temple swap header spells `MARIONEIT` (kept from the game's own original English header; matches `glossary.md`);
- the Resist panel labels `Null` and `ABS/ORB` (stacked `ABS`/`ORB` inside the narrow original column);
- PSP firmware Save/Load/Install system dialogs are rendered by PPSSPP's HLE firmware UI (English text inside the game's save description/title is checked, while firmware buttons/frames belong to the emulator);
- fixed-column whole-word wording recorded in `docs/decisions.md` D14 (`Terms` on 8-col button, `Guard Captain` / `Archaeologist` / `Scholar's Brother` / `Old Ex-Adventurer` / `Expert's Aide` on 12-col town plates, `Frozen Prayer Stone 1` / `2` and `Star Point Hunt` on 17-col quest list titles);
- `...` dialogue lines or intentional character quirks in `glossary.md` / `docs/polish.md` (e.g. `A-KUMA`, `powah`, `Oink!`).

## Verdicts
Write your verdict file once you have read every sheet, one line per id in the chunk:
`id<TAB>ok|issue<TAB>what and where` (for an issue: which tile, which text, what is wrong).
Then return a short summary: counts, and the issues one per line.
