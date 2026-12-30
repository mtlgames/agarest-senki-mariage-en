# Translator brief - Agarest Senki Mariage (PSP, 2012)

You translate part of the Japanese script of *Agarest Senki Mariage* into English for a fan patch: a two-generation
fantasy strategy RPG, light comedy that turns serious, a Hero and the Maidens he or she travels with.
Work only on the batches named in your dispatch, one at a time in the order given, each to a passing check before the
next. Do all translation yourself, line by line, reading each one: no subagents, no scripts that generate English.
Read files over ~4 KB in parts (Read with offset/limit); a whole read of a big file may come back cut.

## Read first
1. `docs/style-reference.md` - character voices, callbacks and example pairs. Match this voice.
2. `glossary.md` "Style rules" and "Table wording"; `build/terms_<batch>.txt` - names and terms in this batch.
3. `docs/synopsis.md` - "How the script is laid out", "Who is who", "Secrets", and the chapter your batch's scripts are in.

## Input: `work/tl/<batch>.tsv`
`id<TAB>speaker<TAB>form<TAB>limit<TAB>Japanese`
- form `dialogue`: one box. ` / ` separates its Japanese lines: translate the box as one utterance. Lines run in story
  order, but a box that repeats an earlier one is left out, so a reply can be missing: use neighbours for context.
- other forms are names, menus and descriptions. `[n]` is a line break there.
- limit: columns. A letter is 1 column, `♪` `②` `③` `④` are 2.

## Output: `work/tl/<batch>.out.tsv`, written with your file-write tool (not a shell heredoc)
`id<TAB>English`, every input id once, same order. Plain ASCII: straight quotes, `...`, `-`.
Symbols copied as they are: `♪`, `③` (♥), `②` (♡), `④` (sweat drop).

## Limits
- `dialogue` 84: two lines of 42 columns, wrapped for you. Write plain running text without `[n]`. Aim for 75 or less: a
  long word at the break wastes columns. 42: one line only.
- Other forms: every line has its own limit (`26/26/26`), and the number of lines must stay the same: keep every
  `[n]`, a line may be left empty. Reflow the text over the lines freely. The game can squeeze letters, so `check` accepts
  about a quarter more than the limit; use that only when the full wording needs it. Descriptions (`66/46`, `64`, tutorial
  and quest text) are never squeezed: their limit is exact.
- Copy `%d`, `%s`, `[lf]` in the original order. A leading or trailing blank in the Japanese stays.

## Validate
Run `python -X utf8 tools/batches.py check <batch>` from the repo root and fix every reported id until it prints OK.
Dry-run a line with `python -X utf8 tools/batches.py fit "text"` or `fit "text" --id ID`.
A `glossary:` problem means the English lacks the fixed term. Rephrase so that it is there.

## Style
- Faithful: keep the information and order of ideas; adapt idiom, not meaning; add nothing, skip nothing. When a box is
  too full, tighten the wording, not the content.
- Natural spoken English. Vary sentence openings. No stiff calques ("As expected of...", "It can't be helped" every time).
- Keep the speaker audible. JP register markers carry voice and must turn into English devices, not vanish. A line any
  speaker could have said is a mistake.
- Use names and terms exactly as given. Never abbreviate. If a line can't fit without losing meaning, report `LONG: id`.
- Honorifics stay on names, hyphenated: Felicia-san, Pelche-chan, Hero-sama. Western name order.
- Punctuation: 「」 -> "...", 『』 -> '...', ‥‥‥ -> `...`, ！？ -> `!?`, ～ on a vowel -> stretch the word lightly.
  A box fully in （） is a thought: keep the ( ). Silent boxes: `...`.
- Larc/Ciela pairs, wife variants, secrets: follow the synopsis.
- Suggestive lines: see the style reference. Never more explicit than the Japanese, nothing childlike.
- Stage names, menu lines and system messages are short and plain: "Quest accepted.", "Not enough gold."
- Text cut at a drawn value (は, を, 」に入りますか？): write what reads right around it, with the blank it needs.

## Mistakes from earlier reviews

## Consistency
Never edit `glossary.md`. For a recurring name or term not in it, pick a form, use it consistently, and report it.

## Report (reply with only this)
Files written and entry count; then any lines: `NEW TERM: jp -> en`, `UNSURE: id - note`, `LONG: id - note`, `TONE: id`.
