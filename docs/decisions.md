# Decisions

The user's rulings on scope, style and trade-offs, newest last. Read before asking the user anything; if a later
decision replaces one, mark the old one "replaced by D<n>" instead of deleting it. Binding term spellings live in
`glossary.md`; this file holds the why.

D1-D9 come from the owner's standing answers, injected into the harness prompt on 2026-12-30.

| # | Date | Question | Options offered | Decision and reason |
|---|---|---|---|---|
| D1 | 2026-12-30 | Honorifics and name order | keep (-san), drop; JP or Western order | Keep honorifics; Western name order (given name first). |
| D2 | 2026-12-30 | Romanization source for names | official, earlier patch, Hepburn | Official English names where they exist, else an earlier fan patch, else Hepburn without macrons. |
| D3 | 2026-12-30 | Credits | stay Japanese, translate | English. |
| D4 | 2026-12-30 | Abbreviations | engine work first (default), abbreviate | Not asked; skill default: full names, engine work first. |
| D5 | 2026-12-30 | Graphics text left in Japanese | none (default), list | Translate all of it (titles, menus, banners, cards); the Japanese logo stays only if it has no official English version. |
| D6 | 2026-12-30 | Specs and plans | need approval, pre-approved | Pre-approved, every checkpoint included. |
| D7 | 2026-12-30 | Existing saves or savestates | - | None provided; build the debug tool. |
| D8 | 2026-12-30 | Review agent | claude, codex, opencode, antigravity | `codex` (harness setting; wins over this file). |
| D9 | 2026-12-30 | Publishing | - | Push to main. Never `gh release create`, never change the repo's visibility; stop at a built and verified release zip. |
| D10 | 2026-12-30 | Names where the PC release and the opening movie differ | PC release, movie | Not asked; follows D2: the 2019 PC release's Steam achievements and store page (Felicia, Kunka, Panina, Yiris, dungeon names). The untouched movie still shows FALCIA and PANINIA. |
| D11 | 2026-12-30 | Suggestive scenes | - | Not asked; as playful as the original, never more explicit. The publisher states every character is 18+. A line that itself mixes innuendo with childhood (vm214) gets a harmless joke instead. |
| D12 | 2026-12-30 | Graphics kept as they are | redraw, keep | Not asked; `gfx/text.tsv` lists every redraw. Kept: the painted school sign in one event picture (`t0665`, `x0204`), as part of the drawing; the opening movie `08.DAT` with its song and voice credits (a 19.7 MB re-encode for text on screen for seconds). The seven tutorial thumbnails with menus (`x0015` `x0018`-`x0020` `x0023`-`x0025`) are recaptured from the English build in phase 7. |
