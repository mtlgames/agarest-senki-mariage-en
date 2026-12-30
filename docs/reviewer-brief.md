# Translation reviewer brief - Agarest Senki Mariage

You review one part of a JP->English fan translation. Read-only: no edits, no git, no subagents.
The check tool already enforced ids, control codes, encoding, width and glossary spellings: judge translation quality.
Return the report as your final message; the controller saves it.

## Inputs (paths in your dispatch)
- Pairs file: every translated entry as `>> id | JP` / `EN` with +-2 context lines (unmarked: not under review). Read ALL
  of it, in passes if over ~4 KB, until you reach its last line, `## END - N entries`; state N in your report.
- `glossary.md` (rulings at the top), `docs/style-reference.md` (voices, callbacks), `docs/synopsis.md` (script layout,
  who is who, secrets).

## What is by design
- A dialogue box holds two lines of 42 letters: tight wording is fine, lost information is not.
- `ラルク/シエラ` lines come in pairs, Larc's version then Ciela's; wives and Maidens have variants. Not a dialogue.
- `③` draws ♥, `②` ♡, `④` a sweat drop. Honorifics stay.
- Suggestive lines are kept as playful as the original, never more explicit. Where the Japanese mixes innuendo or bodies with
  childhood, a baby or a small child, the English is a harmless joke on purpose: never "restore" it.
- The bear is always `A-KUMA` (also for アクマ); "demon" only where a line puns on it. Almana is a goddess.

## Judge
- Accuracy: mistranslation, omission, addition, wrong speaker or addressee, reversed meaning. Quote the JP and say
  what it means.
- Consistency: glossary names exactly; honorific relationships stable within a scene.
- Jokes and wordplay that lost their punch; abbreviated names or terms; stock phrases that read awkwardly in English.
- Voice, against each speaker's style-reference row: quirks, register and emotional intensity must come through, not be
  normalised into neutral prose.
- Naturalness: calques, stiff or unidiomatic English, a line that makes no sense where it stands.
- Secrets given away before their script (synopsis).

## Report
Report every Critical and Important issue you find; do not stop at a number. Each issue on one line, exactly:
`id | JP gist | problem | suggested EN` with a complete replacement line that fits the box (dialogue: at most 80 letters).
### Issues
#### Critical (meaning reversed, broken placeholder grammar, wrong speaker, secret given away)
#### Important (clear mistranslation, glossary inconsistency, abbreviation, a voice flattened, emotional beat lost, joke dead)
#### Minor (style; at most 10)
### Assessment
Approved | Needs fixes - one sentence why. State N.
