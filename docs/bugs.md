# Bugs

Tick `- [x] (fixed in <build>)` once re-checked from the cited state.

## 2027-01-01 playtest - agarest_mariage_en.iso sha1 d9f47da9fcc5
Evidence: `work/playtest/pt_ch1_boot-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in 8b5711fc: rewrote `tutorial_006466` to "A healing/support Role. Learns recovery, support and magic attack skills."; verified in `work/qa/tour/tutorials_all/pages_01_12.png`) step 0039 - wording - Battle Tutorial (About Roles 3/5) - repetitive phrasing ("healing" three times and "aid" twice in two short sentences; e.g., "healing, support, and magic attacks" would read more naturally) - "A healing and aid Role. Learns healing, healing aids and magic attacks."
- [x] (waived: original English art texture in the Japanese game, matching `MARIONEIT` and `Anti body`; see `docs/decisions.md` D15) step 0045 - wording - Battle Link Skill submenu header - header says "Chain" while the parent Skill menu option says "Link", the tutorial calls them "Link Skills", and the description says "2-person Link attack" (inconsistent terminology if editable) - "Chain"

## 2027-01-01 playtest - agarest_mariage_en.iso sha1 d9f47da9fcc5
Evidence: `work/playtest/pt_ch1_town-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in 8b5711fc: widened Character View hint slot 24->36 px and shifted strip left 24 px in `tools/insert.py:HINTS`, plus fixed sibling `Select` and `Details` hint offsets; verified in `work/qa/tour/menu_core/sheet.png`) step 0027 - text - Main Menu > Status > Character View - top-right control prompt "Rotate" collides with the Square button icon ("Rotat[□]+"), hiding the final "e" - "Rotat□+ Zoom Move"
- [x] (fixed in 8b5711fc: changed `system_1816b8` `強化情報` from cramped "Reinforcing" to un-squeezed "Info"; verified in `work/qa/tour/menu_core/sheet.png` and `work/qa/tour/town_shrine/sheet.png`) step 0010-0013 - wording - Temple > Reinforcement - top-right prompt "Reinforcing" is horizontally cramped and misleading; pressing Square actually hides/shows the Reinforce info panel (e.g. "Details" or "Info" would describe what it does) - "Reinforcing"
- [x] (waived: original Japanese game behaviour — verified on `rom/Agarest Senki Mariage.iso` in `work/qa/jp_quest_check/proof.png`, which also displays `□ 報酬・条件` while Objective/Reward is shown; see `docs/decisions.md` D15) step 0033 - wording - Main Menu > Quest - top-right prompt says "□ Terms" while the right panel is already displaying Objective/Reward (the Terms page), unlike Guild > Accept (steps 0015-0016) where "□ Terms" displays on the Request text page and flips to "□ Request" on Objective/Reward - "□ Terms"

## 2027-01-01 playtest - agarest_mariage_en.iso sha1 d9f47da9fcc5
Evidence: `work/playtest/pt_battle-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (waived: original English art texture in the Japanese game, verified in `work/qa/tour_jp/battle_combat/sheet.png`; see `docs/decisions.md` D15) step 0001-0003 - wording - Battle > Status (Party/Enemy) - ailment resistance panel header says "Anti body" (unnatural Engrish for ailment immunity/resistance, likely original texture; consider "Immunity" or "Ailment Resist" if localized) - "Anti body"

## 2027-01-01 playtest - agarest_mariage_en.iso sha1 d9f47da9fcc5
Evidence: `work/playtest/pt_ch3-bugs/NNNN.png|.sheetK.png|.<state>`, presses in `log.tsv`.

- [x] (fixed in 8b5711fc: changed `ド‥‥‥` -> "Do..." in both `vm375_000e66` and `vm375_000ea6`; verified in `work/qa/verify_vm375/sess/0001.sheet2.png`) step 0003 - wording - dialogue - single letter "D..." at the end of Larc's line reads abruptly and momentarily looks like a stray/cut-off character (line 2 is empty, so it is not box truncation—likely an interrupted "Doze!"/"Don't!" when Doze hits him, which would read more clearly as "D--" or "Do--" or similar) - "C'mon, I can't help it if I'm tired! D..."
