# Synopsis - Agarest Senki Mariage

From a full read of the Japanese script (30 Dec 2026). Names follow `glossary.md`. Read "How the script is laid out",
"Secrets" and the chapter your batch is in.

## How the script is laid out
- Script numbers (`vmNNN`) follow the story within each generation; optional heroine events sit in their own ranges.
- **Two leads in generation 2.** The player picks Larc (boy) or Ciela (girl). Speaker `ラルク/シエラ` lines often come in
  pairs: Larc's version (俺, ぜ, だろ), then Ciela's (あたし, だよ, もん) of the same line. They are alternatives, not a
  dialogue: translate each in its own voice, never as a reply to the other. A single line serves both: keep the lead's
  gender out of it (no "boy", "he", "sis").
- **Variants by wife or mother.** Near-identical lines in a row are often one per wife (Felicia, Kunka, Panina, in that
  order) or per second-generation Maiden (Geolette, Saika, Piadina).
- **Run-time speakers.** `var51` = the partner of the scene: Felicia vm182, Kunka vm183, Panina vm184, Geolette vm605,
  Saika vm606, Piadina vm607, Titania vm620. In vm606 and vm607 a `var51` line and a named line in a pair are the Larc
  and the Ciela version. `var3c` = the wife Rain chose, `var3d` = the Maiden the lead chose: neutral voice, no quirks.
- Some speaker tags are wrong in the original: vm172 `ううん、そんな大層な‥‥‥` (tag Rain) is Felicia; vm489 `おやすみ、薫華` (tag
  Kunka) is Rain.
- Texts such as `S3_58_2`, `ウェディングVer開始会話`, `ダミー`, `エラー` or `notice` are developer leftovers: translate plainly.

## Who is who
Everyone in a romantic or suggestive scene is an adult: the publisher's English release states all characters are 18 or
older. Riffle and Pelche are never in one.

- **Rain** (M), Hero of generation 1. Orphan raised by the Church, only child. 俺.
- **Felicia** (F), nun of Almana, healer, Rain's childhood friend. 私. Calls him Hero-sama in public, Rain in private.
- **Kunka** (F), Neocolom (cat ears, tail) from Yiris Island, self-styled samurai. Says "Kunka" for "I".
- **Panina** (F), dancer raised by the Troupe, oldest of the three, older than Rain, sees spirits. 私.
- **Cupra** (F), adult, winged Harpuia, dressmaker of Dubhe. Motherly. With Doze she raises Rain's child.
- **Doze** (F), automaton over a thousand years old, わらわ. **A-KUMA**, her bear-shaped butler machine.
- **Riffle** (F), Lemurorian (butterfly wings), stage illusionist, once the thief Shuffle; big sister to Pelche.
- **Pelche** (F), a little girl without memories, says "Pelche" for "I".
- **Larc** (M) / **Ciela** (F), Rain's child, Hero of generation 2. Parents: 父さん/母さん (Larc: Dad, Mom), パパ/ママ (Ciela:
  Papa, Mama).
- **Geolette** (F), ranch girl and Church fighter, tall, strong, shy. ボク. Daughter of Felicia's friend Arietta.
- **Saika** (F), swordswoman of Yiris Island, adopted by Hiogi, Kunka's junior pupil. Prim. 私. Half Neocolom.
- **Piadina** (F), dancer of the Troupe, half Oneltes; looks the youngest, is much older than the lead. Says "Pia".
  Panina is her お姉さま, a sister in affection only.
- **Titania** (F), moon elf, queen of NEO-BUTCHER, daughter of Riberos; joins the party. **Pastram** (M), orc, her
  retainer, once Riberos's captain. **Riberos** (M), dark elf boss of BUTCHER, a fallen healer.
- **Yiris** (F), goddess, the Sacred Princess, who gives Hero and Maidens their power.
- **Archdemon Eclipse** (M voice). Generation 1: archaic tyrant (我). Later: a sing-song child who snaps into thug
  speech (ボク). Both must stay audible.

## Secrets (never hint before the script named)
- **Passing on the Soul kills both parents** on the child's first birthday: said in vm135, then lived in vm288-vm293.
  Before that, wistful lines ("the time we're given") stay soft.
- Eclipse is not dead after vm180; his soul takes new vessels. **Pelche becomes the vessel** (vm499). Her fits, the fever
  at the wedding and Cupra's silences stay innocent.
- **Eclipse is the child of Yiris and the first Hero** (vm499, vm521). vm187, vm289, vm452 and vm487 only brush it: keep
  "this child", "that one" and "mother" unnamed.
- The Sacred Princess's Robe is the baby clothes Yiris wove for him (vm531).
- Shuffle is Riffle (vm146); the kind "doctor" is Pastram (vm148); the grumpy man at the roadblock is Pastram (vm397).
- Saika is half Neocolom and her birth name means "calamity" (災禍, read like 彩華): vm408. She hides her love for Kunka.
- Piadina is far older than she looks (vm557); her true name is Pia Di'Ana (ピア・ディ＝アーナ, vm508).
- Riberos chose his own death (vm432), and Eclipse made him a dark elf (vm454).
- Titania as fourth Maiden and her wedding (vm599, vm620) are a dream; vm602 is the awakening. Play vm599 straight.
- Panina is dead in generation 2 whichever wife Rain chose.

## 01 Rain and the three Maidens
scripts: vm072-vm107 vm196-vm198
Rain, Felicia, Kunka and Panina flee a monster and wake the Rainbow Sword and the Robes. Alcor, Dozy Forest, Dubhe,
Hell Maw: they fetch gold thread for the dressmaker Cupra, who joins. First clash with BUTCHER (Pastram), first meeting with
Eclipse, a projection, and the boss Regret in Raster Valley. vm196-vm198: talks after the first battles.

## 02 The desert in flames
scripts: vm108-vm141
Magic fire bars Zula Desert. They seek the Rainprayer Drop in Meren Marsh, meet Riberos, and put Doze together from
parts: a doll built to end the world. Boss Nova; Eclipse calls the Heroes' Succession a curse and them cogs. Rain breaks
down; one Maiden (three variants, vm136-vm138) brings him back.

## 03 Phekda
scripts: vm142-vm161
Guard duty against the thief Shuffle, who is Riffle, stealing to cure Pelche. The doctor is Pastram. Mt. Rauea erupts;
Cupra freezes the lava. BUTCHER's base is blown up; Riberos and Pastram seem to die together. The Mirage Mirror is lent.

## 04 The Throne of Ire
scripts: vm162-vm181
Fell Sanctum, home of Yiris before the fall. Past Heroes' souls ask for unshakable feelings: Rain confesses to one
Maiden (vm172-vm174). Climb, final battle, Eclipse falls; his soul slips away, childlike.

## 05 Unification and the Rainbow Spire
scripts: vm182-vm195 vm246-vm260 vm549-vm551
The rite before marriage: magic that works by touch (menu barks, one Maiden per script) and the wedding night, fading
out. vm185-vm187 and vm549-vm551: the optional Rainbow Spire, its guardian Neprina and a memory of Yiris with child.

## 06 Generation 1 events
scripts: vm199-vm228
Optional comedy and character scenes: Felicia (diet, jealousy, ear cleaning), Kunka (fish, bananas, training), Panina
(spirits, dancing, cards), school dream (vm214), body measuring (vm225).

## 07 Generation 1 events, continued
scripts: vm229-vm245
More of the same: Kunka's banana contest and knitting, Panina's quiz and cream puffs, padding prank (vm238), Riffle's
escape trick (vm239).

## 08 Married to Felicia
scripts: vm261-vm282
A quiet year in the forest house: optional daily scenes picked from a menu. Newly-wed warmth, mild innuendo.

## 09 The first birthday
scripts: vm283-vm292
All three wives in parallel lines. Rain only stopped the Archdemon. Pregnancy, a trip home, Yiris's prophecy (the one
who bridges the rainbow), the child's sex and name, the eve of the first birthday, Eclipse's attack, Rain's fall.

## 10 Rain's last fight; married to Kunka
scripts: vm293-vm341
vm293: his wife's soul bids farewell, Rain scatters the Orbs to save the Hero souls and dies; the child lives, wrapped
in the Robe. The rest is the Kunka marriage: daily scenes, homecoming to Yiris Island and master Hiogi, Saika's letter.

## 11 Married to Panina
scripts: vm342-vm374
Daily scenes, homecoming to the Troupe, Piadina's jealous outburst.

## 12 The new Hero
scripts: vm375-vm398
Years later. Monsters attack Megrez; Larc or Ciela, raised by Doze and Cupra, meets Saika, Piadina and Geolette. The
sword is incomplete: six Orbs must be found. Rainbow Loom Temple. NEO-BUTCHER: Pastram alive, and his queen Titania.

## 13 Creyu Forest and Alioth
scripts: vm399-vm414
Each Orb shows a memory of Rain and his wife with the baby (one version per mother). Saika's past: vm408.

## 14 Gedecht Plateau and Verde Cave
scripts: vm415-vm434
Geolette's origin; the reborn Eclipse; Nova; the green-pepper plot; trapped in a cave with Titania, who learns how her
father died and joins.

## 15 Frost Mountains and Star Point
scripts: vm435-vm462
Doze recognises an ancient weapon. The World's Memory shows how Eclipse was condemned. Riberos's fall. Doze's resting
place, gold rush in Dubhe, welcome in Alcor.

## 16 Geluire Woodland and Fool's Tower
scripts: vm463-vm488
Side visits, the ghost story, Pastram's home, the last Orbs. Eclipse breaks the Maidens' spirit: they are "breeding stock".

## 17 Comfort and truth
scripts: vm489-vm505
Memory of the birth. The lead lifts each Maiden (vm493-vm495). Yiris tells who Eclipse is; Riffle, cursed into a
monster, is saved; the Mirror; the choice of partner.

## 18 The eve of battle
scripts: vm506-vm508
One evening with Geolette, Saika or Piadina. With Larc a confession of love, with Ciela a vow of lifelong friendship.

## 19 Cradle of Lament and the endings
scripts: vm509-vm548
Last dungeon. Normal route: Eclipse beaten, comic aftermath, harem ending (Larc), school ending (Ciela). True route:
Pelche freed, Eclipse talked down and sent home over the rainbow, parents' farewell, weddings.

## 20 Generation 2 events: first talks
scripts: vm552-vm568
Optional scenes with Geolette, Saika and Piadina, in Larc and Ciela versions.

## 21 Generation 2 events
scripts: vm569-vm585
Optional, mostly comic. Serious: vm578, vm579 (Panina's death), vm571.

## 22 Generation 2 events, continued
scripts: vm586-vm602
Banana contest, hot spring, hypnosis, Pastram's village, Titania's dream (vm599, then vm620, then vm602).

## 23 Unification, second generation
scripts: vm603-vm620
As chapter 05, with Geolette, Saika, Piadina; vm620 is Titania's dream.

## 24 Towns, dungeons and quests
scripts: town dungeon0 dungeon1 quests tutorial
Townspeople, wanderers in dungeons, Guild requests, the tutorial.

## 25 Tables and menus
scripts: bestiary credits db* endings events map* speakers system title
Names, descriptions, menus, credits.
