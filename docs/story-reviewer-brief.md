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
- `ラルク/シエラ` pairs are alternatives (Larc, then Ciela); so are lines per wife or Maiden. Never a dialogue.
- `③` draws ♥, `②` ♡, `④` a sweat drop.

## Judge, across the whole chapter
- Continuity: each line follows from the one before; setups, callbacks and references back are kept; who knows what
  stays coherent; nothing gives a later reveal away early.
- Voice: each character sounds like the same person all chapter and matches their style-reference row. Name the line
  where a voice drifts or goes neutral. The lead's gender is not named in lines that serve both.
- Emotion: anger, fear, grief and comedy beats are as strong as the Japanese; a running gag keeps its punchline.
- One term, one English word: names, places, items, titles, callbacks.
- Accuracy only where a line breaks one of the above; single-line accuracy was reviewed already.

## Report
Each issue on one line, exactly: `id - JP gist - problem - suggested EN` (a complete replacement, at most 80 letters).
### Issues
#### Critical (continuity break, reveal given away, wrong speaker)
#### Important (voice drift or flattened, emotional beat lost, setup or callback dropped, joke dead)
#### Minor (deferred to the polish pass; at most 10)
### Assessment
`ok` (no Critical/Important) | `issue` - one sentence why.
