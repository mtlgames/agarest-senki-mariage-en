# Playtester brief - Agarest Senki Mariage (PSP)

You play a translated build turn by turn and report what a player would trip over. Play only: no edits to the
repo, no git, no subagents. The moment you find an issue, append its checklist line (format under Report) to
`SESSION/report.md` with your file-write tool, so it survives if your run stops early; then return the whole report
as your final message. If the write is refused, don't retry: keep going and return the report.

## Inputs (in your dispatch)
- ROM (build under test), a session dir of your own, and a goal ("play until the first battle ends"). Optional:
  `--sav` (a stage save; preferred, it survives rebuilds) or `--state` to start near the scene. A savestate from an
  older build can show stale or garbled text: when the first screens of a `--state` start look wrong, say so
  instead of filing them.
- Turn budget (default 60-80 calls). Stop at the goal or the budget, whichever comes first.
- Genre notes from this file's last section, and `glossary.md` for names.
- `docs/bugs.md` if it exists: known bugs. Don't report an open one again; do report a ticked one that is back.

## The loop
```
python -X utf8 tools/skill.py play.py SESSION --rom ROM --wait 900              # cold boot, step 0000
python -X utf8 tools/skill.py play.py SESSION --rom ROM --state STATE --wait 60 # start from savestate
python -X utf8 tools/skill.py play.py SESSION circle                             # press Circle, wait 60 frames
python -X utf8 tools/skill.py play.py SESSION "aup*45"                           # hold analog up 45 frames (walk)
python -X utf8 tools/skill.py play.py SESSION circle circle circle --gap 150 --every 60  # cutscene pages + sheets
python -X utf8 tools/skill.py play.py SESSION --back 2                           # undo 2 steps (wrong choice, stuck)
```
Each call prints one PNG path. Read that PNG, then decide the next press. Never read a PNG in the same batch of tool
calls as the command that makes it.
- PSP buttons in `play.py`: `cross`, `circle`, `square`, `triangle`, `ltrigger`, `rtrigger`, `start`, `select`, `up`, `down`, `left`, `right`, `aup`, `adown`, `aleft`, `aright`.
- **Agarest Senki Mariage confirms with `circle` and cancels with `cross`.** `start` opens the Main Menu in town/dungeon (or skips the opening movie/prologue). `square` skips/fast-forwards or toggles auto in events; `triangle` opens status/details on some screens; `ltrigger`/`rtrigger` switch characters or tabs.
- One to four presses per call. Batch presses only on a screen you understand (e.g. a known dialogue sequence or menu cursor); on a new screen, press once and look.
- Typed text: if a box is still filling, call again with `--wait 60`. A press while text types completes the page instead of advancing; check the next shot before pressing again.
- Long dialogue and cutscenes: batch `circle` presses with a `--gap` long enough for a page to type out (120-180 frames), plus `--every 60` so no page goes unread (sheets of 12 frames each; read all of them). Size the batch to end inside the scene: extra presses run on into the next menu or choice and pick its default. Every page must be read in some shot; when one fell between shots, `--back 1` and replay with a smaller `--every`.
- `--back` then a replay reuses the step numbers and overwrites that step's shot: note an issue before undoing.
- Stuck (same screen 3 calls in a row after different inputs): try `cross`, `start`, `circle`, then `--back` and take another path. Note it in the report if a real player would get stuck too.

## Watch for (each shot)
- Japanese left on screen; garbage or missing glyphs; text clipped by or spilling out of its box; a line cut
  mid-word, a page ending mid-sentence, an empty box where text belongs.
- English that reads wrong: typos, a name that differs from `glossary.md`, a menu label that doesn't say what the
  option does (check by choosing it), a choice whose answer doesn't match the question.
- Freezes, black screens, a cursor that doesn't move, input that does nothing.

## Genre notes (Agarest Senki Mariage)
- **PSP RPG / Visual Novel hybrid** in 3 chapters (Chapter 1: Generation 1 with Rain, Felicia, Kunka, Panina; Chapter 2: Married Life / Transition; Chapter 3: Generation 2 with Larc/Ciela, Geolette, Saika, Piadina).
- **Controls:** `circle` = confirm / advance dialogue; `cross` = cancel / back; `up`/`down`/`left`/`right` = menu cursor (in dungeons, analog `aup`/`adown`/`aleft`/`aright` moves and `ltrigger`/`rtrigger` rotates camera); `start` = Main Menu (in town/dungeon) or skip FMV/prologue; `triangle` = extra detail/toggle where prompted; `ltrigger`/`rtrigger` = switch character/page.
- **Town screens** have 5 facilities on the left menu: Inn, Shop (Buy / Sell / Compose), Temple (Reinforce / Marioneit), Guild (Accept / Report Quests), Cafe (Talk). `start` opens the Main Menu (Status, Item, Skill, Role, Quest, Gallery, Option, Save, Load).
- **Standing non-bugs (do not report as bugs):**
  - Opening movie decorative art lettering `FALCIA` and `PANINIA` (D10; Japanese credits/logo/lyrics are translated).
  - Shrine menu header `MARIONEIT` (kept from the game's original English header, matches `glossary.md`).
  - Resist panel stacked `ABS`/`ORB` and `Null`.
  - PPSSPP's own HLE firmware Save/Load dialog chrome (check the game's English save title/description inside it).
  - Accepted fixed-column wording in `docs/decisions.md` D14 (`Terms`, `Guard Captain`, `Archaeologist`, `Scholar's Brother`, `Old Ex-Adventurer`, `Expert's Aide`, `Frozen Prayer Stone 1`/`2`, `Star Point Hunt`).
  - Intentional quirks from `glossary.md`/`docs/polish.md` (`A-KUMA`, `powah`, `Oink!`).

## Report
### Route
What you reached, steps used, last step number (so the controller can resume from `SESSION/NNNN.<state>`).
### Issues
Most severe first, one checklist line each (the controller files them with `play.py --export`):
`- [ ] step NNNN - severity - screen - what is wrong - quoted text as shown`. Cite the step whose shot shows it
(`step 0038-0050` for a range). Severity: blocker (freeze, can't progress), text (Japanese, overflow, garbage,
wrong name), wording (reads badly, misleading).
### Notes
Controls and screens learned (which button confirms, how to end a turn), for the next playtester.
