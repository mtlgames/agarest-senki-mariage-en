# Story reviewer brief - Agarest Senki Mariage

You read one chapter of a JP->English fan translation straight through, in story order, the way a player meets it,
judging what per-batch review (single lines, +-2 context) can't see.
Read-only: no edits, no git, no subagents. Return the report as your final message.

## Inputs (paths in your dispatch)
- Chapter file: every line of the chapter in story order, `>> id | speaker | JP` / `EN`. Read ALL of it before
  judging, in passes if over ~4 KB, until you reach its last line, `## END - N entries`.
- `docs/synopsis.md` (script layout, who is who, secrets), `docs/style-reference.md` (voice per character, callbacks),
  `glossary.md` (rulings at the top).

## How to read
- A box that repeats an earlier one is left out, so a reply may seem missing.
- `speaker` is the tag in the game's own data and can be wrong there: judge the line, never the tag.
- A line `-- lead ラルク` starts lines only the player's choice shows (lead Larc or Ciela, `wife ファルシア`, `Maiden 彩華`, or
  `not` one of them); the next `--` line ends them, `-- everyone` for lines all players see. Blocks for different
  choices are alternatives, never a dialogue: judge each with the shared lines around it.
- `③` draws ♥, `②` ♡, `④` a sweat drop.
- Where the Japanese mixes innuendo or bodies with childhood, a baby or a small child, the English is a harmless joke on
  purpose: never "restore" it.
- The bear is always `A-KUMA` (also for アクマ); "demon" only where a line puns on it. Almana is a goddess.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their style-reference row. Name the line
  where a voice drifts or goes neutral. The lead's gender is not named in lines that serve both.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- One term, one English word: names, places, items, titles, callbacks.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
Each issue on one line, exactly: `id | JP gist | problem | suggested EN` (a complete replacement, at most 80 letters; lines
of names and menus: no longer than the English there now).
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass; at most 10)
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
