# Polish list

Minor review findings: `- [ ] id - note`, ticked when fixed or `waived: reason`. `qa_gate.py check --polish` and the release
script fail while a line is open. Findings fixed the day they were raised are not listed.

- [x] vm137_0026ac - waived: "strike while the iron is nude" already lands Kunka's nude/naked slip.
- [x] vm151_003514, vm151_003580 - waived: the two boxes read as one comparison, and the terms belong in the first.
- [x] vm408_0049ca - waived: the Japanese says Saika was abandoned by her parents.
- [x] vm408_0050ec, vm408_005118 - waived: the Japanese asks what Saika is.
- [x] vm489_001582, vm172_001812 - waived: the wrong speaker tag is in the original game's data; the English line is right.
- [x] vm607_0041ec - waived: the Japanese says 勇者くん in this line for both leads.
- [x] vm601_004e46 - waived: "powah" follows the Japanese パゥワー.
- [x] vm605_003a44 - waived: kept adult on purpose (`docs/decisions.md` D11).
- [x] town_00d0ab - waived: the Japanese names the mountains in this box.
- [x] vm214_00238e, vm214_002598, vm214_0027ca, vm214_00282e, vm214_00292a, vm214_002a02, vm219_00281a - waived: harmless
  on purpose (`docs/decisions.md` D11).
- [x] vm119_000b38, vm122_0027d6, vm131_0010c0, vm168_0014be - waived: the bear is A-KUMA everywhere (`glossary.md`).
- [x] vm481_001682 - waived: Almana's title follows in the next box.
- [x] town_00aa2d - waived: "Captain of the Guard" needs 14 of 12 columns; "Guard Captain" says the same.
- [x] system_181688, system_1816b8, system_1816d0, system_1816e8 - waived/fixed: buttons of 8 columns; "Terms" covers reward and
  conditions (`system_1816b8` updated in 8b5711fc to un-squeezed "Info").
- [x] town_007ee3, town_0080c7, town_008352, town_009124 - waived: name plates of 12 columns; whole words, no abbreviation.

Item and skill names where the suggested one does not fit 18 columns even at the narrowest letters. Each is complete words
and keeps the image of the Japanese:
- [x] db06_000728, db06_0009ae, db06_000b94, db06_000d10 - waived: Rainbow Sword Pluvius, Holy Princess's Sky Staff, Sky
  Sakura Blade Usuzumi, Holy Blade Ame-no-Murakumo.
- [x] db14_003f1c, db14_003f82, db14_003feb, db14_00404e, db14_0040ba, db14_0041ad, db14_00420e, db14_00427a, db14_0043ed,
  db14_0044bf, db14_00452b - waived: the "infinity, seven sins, doom" weapon set, shortened the same way throughout.
- [x] db15_001e36, db15_001eb8, db15_001f3a, db15_0020c0, db15_00286f, db15_0028b5, db15_0028fb - waived: Ice Queen's and
  Undine Queen's War, Duel and Arms Dance; Undine Princess's Medley, Waltz and Rondo.
- [x] quests_001990, quests_001ab9, quests_002c9d - waived: quest titles of 18 columns. The log says "Frozen Prayer Stone 1"
  and "2"; the notice of quest 1, with 26 columns, says "Craft a Frozen Prayer Stone 1" (vm072_007244, vm115_001e8a,
  vm122_00189e).
