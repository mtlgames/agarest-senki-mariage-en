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
| D8 | 2026-12-30 | Review agent | claude, codex, opencode, antigravity | `codex` (harness setting; wins over this file) — replaced by D13. |
| D9 | 2026-12-30 | Publishing | - | Push to main. Never `gh release create`, never change the repo's visibility; stop at a built and verified release zip. |
| D10 | 2026-12-30 | Names where the PC release and the opening movie differ | PC release, movie | Not asked; follows D2: the 2019 PC release's Steam achievements and store page (Felicia, Kunka, Panina, Yiris, dungeon names). The untouched movie still shows FALCIA and PANINIA. |
| D11 | 2026-12-30 | Suggestive scenes | - | Not asked; as playful as the original, never more explicit. The publisher states every character is 18+. A line that itself mixes innuendo with childhood (vm214) gets a harmless joke instead. |
| D12 | 2026-12-30 | Graphics kept as they are | redraw, keep | Not asked; follows D3 and D5: nothing with Japanese text is kept. `gfx/text.tsv` lists every redraw, `gfx/kept.tsv` every surveyed graphic left alone and why (no Japanese, unused placeholder, company logo film). The first version of this ruling kept the school sign, the opening film's credits and seven tutorial screenshots; the phase 6 review rejected that and all are redrawn. The film still spells the names FALCIA and PANINIA in its own lettering (D10). |
| D13 | 2026-12-31 | Review agent (replaces D8) | claude, codex, opencode, antigravity | `claude:claude-sonnet-5-6` (harness setting; wins over this file). |
| D14 | 2026-12-31 | Player-visible wording waivers under fixed-column limits (`docs/polish.md`) | Engine widening vs concise whole-word English | Not asked; recorded here for the owner's review (D4 requires full names with engine work first; no abbreviations used, whole words only): (1) 8-col button `system_181688` "Terms" (報酬・条件; `system_1816b8` now uses un-squeezed "Info", `system_1816d0/e8` use full labels Mother Skill / Father Skill); (2) 12-col town speaker plates `town_00aa2d` "Guard Captain", `town_007ee3` "Archaeologist", `town_0080c7` "Scholar's Brother", `town_008352` "Old Ex-Adventurer", `town_009124` "Expert's Aide"; (3) 18-col squeezed item/skill names `db06_000728/09ae/0b94/0d10` (4 weapons), `db14_003f1c..452b` (11 late-game weapons), `db15_001e36..28fb` (7 dance skills); (4) 17-col quest list titles `quests_001990/1ab9` "Frozen Prayer Stone 1"/"2" (the 26-col notice uses full "Craft a Frozen Prayer Stone 1") and `quests_002c9d` "Star Point Hunt". |
| D15 | 2027-01-01 | Original English UI art (`Chain`, `Anti body`) and Quest `Terms` button behaviour (`docs/bugs.md`) | Leave original English art / game behaviour as-is vs alter | Not asked; follows D5/D12: original English textures (`Chain` Link Skill header, `Anti body` ailment panel header, `MARIONEIT`, `GET MONEY`/`Get item`) carry no Japanese and stay untouched; Main Menu > Quest displaying `□ Terms` while Objective/Reward is open matches the original Japanese ISO (`□ 報酬・条件`, verified in `work/qa/jp_quest_check/proof.png`). |
| D16 | 2027-01-01 | Publish v1.0 with the waivers of D10, D14 and D15 (replaces D9 for this release) | ship as is, fix first | The owner asked to publish and chose to ship as is: concise labels and squeezed names, `FALCIA`/`PANINIA` in the opening movie, and the game's own English art stay. All are listed as known issues in the zip's README. |
