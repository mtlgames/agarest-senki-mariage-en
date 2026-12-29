# Glossary - Agarest Senki Mariage

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (Name-san). Name order: Western (given name first).
- Romanisation source: official English names (Record of Agarest War series, incl. the English PC release *Record of Agarest War Mariage* and the game's own in-game English graphics/OP), else an earlier fan patch, else Hepburn without macrons.
- Credits: English.
- Register / flavour: keep light JP flavour. Sound effects: *Slam!*.
- Abbreviations: full names and terms everywhere, prefer engine changes over shortening.

## Style rules
- Punctuation map: 「」 -> "...", 『』 -> '...', ‥‥‥ / …… -> ..., ！？ -> !?, ♪ -> ♪ (supported by font), ③ -> ♥ (rendered as solid heart by font), ② -> ♡ (hollow heart).
- Custom deity kanji `①` (`U+2460`): never leave as `①` or `1`! Translate as God/Goddess/Archdemon/Sacred according to compound (`姫①` -> Princess God, `輝①` -> Radiant God, `魔①` -> Archdemon, `①器` -> Sacred Treasure).

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| レイン | Rain | - | 1st-gen protagonist | Rein, Lane |
| ファルシア | Falcia | - | 1st-gen heroine (OP: `FALCIA`) | Felicia, Farcia |
| 薫華 | Cauca | - | 1st-gen heroine (official PC release; OP shows `KUNKA`) | Kunka |
| パニーニャ | Paninia | - | 1st-gen heroine (OP: `PANINIA`) | Panina |
| ラルク | Larc | - | 2nd-gen male protagonist (OP: `LARC`) | Lark |
| シエラ | Ciela | - | 2nd-gen female protagonist (OP: `CIELA`) | Sierra, Ciel |
| ジオレット | Geolette | - | 2nd-gen heroine (OP: `GEOLETTE`) | Ziolette, Ceolette |
| 彩華 | Saika | - | 2nd-gen heroine (OP: `SAIKA`) | - |
| ピアディナ | Piadina | - | 2nd-gen heroine (OP: `PIADINA`) | - |
| キュプラ | Cupra | - | Party member | - |
| ドーズ | Doze | - | Party member | - |
| リフル | Riffle | - | Party member | Lifre |
| ティタニア | Titania | - | Party member (OP: `TITANIA`) | - |
| ペルチェ | Pelche | - | Supporting character / heroine | Peltier |
| Ａ－ＫＵＭＡ | A-KUMA | - | Mascot/automaton | Akuma |
| ノーヴァ | Nova | - | Antagonist / character | - |
| ルグレ | Regret | - | Verify against PC script in Phase 4/6 | - |
| エギーユ | Aiguille | - | Verify against PC script in Phase 4/6 | - |
| 魔①エクリプス | Archdemon Eclipse | - | `魔①` = Archdemon (`①` = custom deity kanji) | - |
| 首領・リベロス | Boss Riberos | - | Butcher leader | - |
| 隊長・パストラム | Captain Pastram | - | Butcher captain | - |
| ブッチャー戦闘員 | Butcher Trooper | - | Enemy grunts | - |
| イーリス | Iris | - | Radiant God from prologue (`輝①、イーリス`) | Eeris |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| アガレスト | Agarest | - | World name | - |
| アルコル | Alcor | - | Town (confirmed in game texture `t0266`) | - |
| ドゥーベ | Dubhe | - | Town (confirmed in game texture `t0273`) | - |
| メラク | Merak | - | Town (confirmed in game texture `t0274`) | - |
| フェクダ | Phekda | - | Town (confirmed in game texture `t0275`) | - |
| メグレス | Megrez | - | Town (confirmed in game texture `t0276`) | - |
| アリオト | Alioth | - | Town (confirmed in game texture `t0277`) | - |
| ミザール | Mizar | - | Town (confirmed in game texture `t0278`) | - |
| ベルトナーシェ | Benetnasch | - | Town (confirmed in game texture `t0279`) | - |

## Items / skills / terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| アガレスト戦記 Mariage | Record of Agarest War Mariage | - | Official English title | - |
| 虹剣サーウェル | Ciel Blade | - | Hero's rainbow sword (official EN; verify exact weapon table forms in Phase 6) | - |
| ①器 / 神器 | Sacred Treasure | - | Confirmed in game texture `t0024` / `t0284` (`Sacred treasures`) | - |
| アタッカー | Attacker | - | Role (confirmed in `t0028`) | - |
| ディフェンダー | Defender | - | Role (confirmed in `t0029`) | - |
| サポーター | Supporter | - | Role (confirmed in `t0030`) | - |
| コンダクター | Conductor | - | Role (confirmed in `t0031`) | - |
| 姫①の羽衣 | Princess God's Robe | - | Lore term (refine in Phase 6) | - |
| 衣心念身の儀 | Unification | - | Ritual/ceremony (refine in Phase 6) | - |
| インナー | Innerwear | - | Equipment slot (in-game texture `t0021` uses `Inner`) | - |

## Decisions from earlier batches
- Phase 1: Town names (`Alcor`, `Dubhe`, `Merak`, `Phekda`, `Megrez`, `Alioth`, `Mizar`, `Benetnasch`), roles (`Attacker`, `Defender`, `Supporter`, `Conductor`), and `Sacred treasures` taken verbatim from the game's own English UI textures. Character names taken from official English PC localization (*Record of Agarest War Mariage*) and opening movie (`08.DAT`).
