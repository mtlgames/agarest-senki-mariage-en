# Graphics Formats & Graphics-Text Survey

**Verified** by decoding **100%** of textures across `10.DAT`, `00.DAT`–`03.DAT`, `PSP_GAME/*.PNG`, and `04.DAT`–`08.DAT` PSMF movies:
- **4,742** standalone `01 31 00 10 / 32 21 00 10` textures -> **1,073** unique images (`721` power-of-2 + `352` padded-height), 0 decode failures.
- **1,107** embedded `32 21 00 10` textures inside **841** `00 00 00 00 00 21 ee 03` 2D animation packs -> **232** unique images.
- **4** XMB/Save PNGs (`ICON0.PNG`, `PIC1.PNG`, `INSDIR/ICON0.PNG`, `INSDIR/PIC1.PNG`, plus duplicates in `00.DAT[70]`).
- **5** PSMF movies (`04.DAT`–`08.DAT`).
- Every UI/label/banner/card texture was visually inspected at 1:1 on contact sheets AND backstopped by local RapidOCR (`ocr_jp.py`).

## 1. Texture Format (`01 31 00 10 / 32 21 00 10`, verified)

- `0x00..0x0f`: 16-byte chunk header (`01 31 00 10  32 21 00 10  <payload_sz> <sum_u32>`).
- `0x10`: `num_tiles` (`1`, `2`, `4`, or `6`), `cols`, `rows`, `tex_hdr_off` (`0x60` for `num_tiles=1`), `clut_hdr_off` (`0xFFFFFFFF` for 32bpp).
- At `tex_hdr_off`: `u32 count_or_flags`, then per tile (32 bytes):
  - `+0x04..+0x0b`: `u16 w, h, bw, bh` (`bw`/`bh` = power-of-2 PSP GU dimensions)
  - `+0x0c`: `u32 pix_off` (from chunk start `0x00`)
  - `+0x10`: `u32 pix_sz` (**Note:** `stored_h = pix_sz // row_bytes`, where `row_bytes = stride * bpp // 8`; `stored_h` is padded to 8-row swizzle blocks and may be smaller than `bh`!)
  - `+0x14`: `u32 psm`: `4` = 4bpp indexed (`T4`, 16 colors), `5` = 8bpp indexed (`T8`, 256 colors), `3` = 32bpp RGBA8888
  - `+0x1c..+0x1f`: `u16 log2_bw, log2_bh`
  - `+0x20..+0x23`: `u16 swiz` (`1` = standard PSP 16-byte × 8-row swizzle), `u16 stride` (pixels)
- At `clut_hdr_off` (when indexed): `u32 u0, clut_data_off, clut_sz, clut_fmt (3 = RGBA8888), num_colors`.
- **Re-import:** Overwrite pixels & CLUT at the exact same byte size, re-swizzle, update `u32[0x0c]` (`sum_u32`). For embedded textures inside `00000000 0021ee03`, same-size replacement keeps all surrounding animation offsets intact!

## 2. Graphics-Text Survey (Every Japanese Graphic Element)

Per D5, all Japanese graphics text is in scope (including logos, since an official English title *Record of Agarest War Mariage* exists). Items already English in the original ROM (`10.DAT[1]` menu headers, `03.DAT[0][1]` title menu `NEW GAME / CONTINUE / OPTION / INSTALL`, `01.DAT[0]` battle popups `CRITICAL!! / MISS!! / TRAP ACTION!!`, `03.DAT[6][0]` `GAME OVER`, `02.DAT[1][4..8]` `Attack / Skill / Item / Guard / Escape`) need no redraw.

### A. Cold-Boot, Title, Prologue, Chapter Cards, & XMB (12 unique graphics)

| Group | ID / Location | Size | Format | Original Japanese / Notes | Action |
|---|---|---|---|---|---|
| Legal notice | `03.DAT[7][0]` (`x0351`) | 480×272 | 8bpp | `～ご注意～` anti-piracy notice shown on cold boot | Redraw EN |
| Title logo (Title screen) | `03.DAT[0][4]@0xf0` (`e0226`) | 480×288 | 8bpp (`ee03`) | `アガレスト戦記 Mariage` logo + white glow mask below | Redraw EN (*Record of Agarest War Mariage*) |
| Title logo (Credits) | `02.DAT[66][2]@0xc4240` (`e0219`) | 480×288 | 8bpp (`ee03`) | Second copy of `アガレスト戦記 Mariage` logo + glow mask | Redraw EN (same art as `e0226`) |
| Opening prologue text (1) | `03.DAT[0][5]@0x1c0` (`e0227`) | 512×512 | 8bpp (`ee03`) | `アガレスト…… それは、光の神々の手によって封じられし…` (18 lines) | Redraw EN |
| Opening prologue text (2) | `03.DAT[0][5]@0x40740` (`e0228`) | 512×128 | 8bpp (`ee03`) | `魔物を操り、世界に憎悪をまき散らし続ける…` (4 lines) | Redraw EN |
| Chapter 1 card | `02.DAT[474]` (`x0191`) | 512×304 | 8bpp | `1章 虹の剣の勇者と羽衣の乙女たち` | Redraw EN |
| Chapter 2 card | `02.DAT[475]` (`x0192`) | 512×304 | 8bpp | `2章 蜜月の時 ～ひとときの安らぎ～` | Redraw EN |
| Chapter 3 card | `02.DAT[476]` (`x0193`) | 512×304 | 8bpp | `3章 希望の虹をかける者` | Redraw EN |
| XMB Game Icon | `PSP_GAME/ICON0.PNG` | 144×80 | PNG | `アガレスト戦記 Mariage` logo | Redraw EN |
| Save Data Icon | `00.DAT[70][0]` | 144×80 | PNG | Logo + `SAVE DATA` | Redraw EN logo |
| Clear Data Icon | `00.DAT[70][1]` | 144×80 | PNG | Logo + `CLEAR DATA` | Redraw EN logo |
| Install Data Icon | `PSP_GAME/INSDIR/ICON0.PNG` & `00.DAT[70][2]` | 144×80 | PNG | Logo + `INSTALL DATA` (2 copies!) | Redraw EN logo |

### B. Main Menu, Status, Roles, & Party Cards (`02.DAT`, 37 unique graphics)

| Group | IDs / Locations | Size | Count | Original Japanese / Notes |
|---|---|---|---|---|
| Main Menu header & buttons | `t0245` (`Main Menu メニュー`), `t0247..t0255` (`ステータス STATUS`, `アイテム ITEM`, `スキル SKILL`, `ロール設定 ROLE`, `クエストメモ QUEST`, `ギャラリー GALLERY`, `セーブ SAVE`, `オプション OPTION`, `ロード LOAD`) | 120×24 / 152×24 | 10 | Bilingual JP+EN — remove/replace JP with clean EN |
| Role badges (Menu) | `t0256..t0259` (`アタッカー`, `ディフェンダー`, `サポーター`, `コンダクター` + `Lv`) | 56×24 | 4 | Redraw EN (`Attacker`, `Defender`, `Supporter`, `Conductor`) |
| Role badges (Tutorial) | `x0011..x0014` (`02.DAT[1][13..16]`) | 88×40 | 4 | Same 4 role badges with `Lv 2` for tutorial |
| Sub-screen headers & prompts | `t0280..t0285` (`Status ステータス`, `Equip 装備変更`, `Character 鑑賞`, `Role ロール設定`, `Sacred treasures 神器`, `Reinforcement 強化`), `t0288` (`[SELECT] 画像切替 [START] 鑑賞`) | various | 7 | Redraw EN |
| Party character status cards | `x0034..x0046` (`02.DAT[2..7][1][1..13]`: `レイン`, `ファルシア`, `薫華`, `パニーニャ`, `ラルク`×3, `ジオレット`, `彩華`, `ピアディナ`, `シエラ`×3) | 88×224 | 13 | Character name at top of portrait card — redraw EN names |

### C. Towns, Facilities, Shops, Guild, Shrine, & Cafe (`02.DAT`, 39 unique graphics)

| Group | IDs / Locations | Count | Original Japanese / Notes |
|---|---|---|---|
| Town headers | `t0266` (`Alcor アルコル`), `t0273..t0279` (`Dubhe ドゥーベ`, `Merak メラク`, `Phekda フェクダ`, `Megrez メグレス`, `Alioth アリオト`, `Mizar ミザール`, `Benetnasch ベルトナーシェ`) | 8 | Bilingual — keep EN star names cleanly centered/aligned |
| Town facility menu | `t0268..t0272` (`宿 INN`, `ショップ SHOP`, `神殿 SHRINE`, `ギルド GUILD`, `カフェ CAFE`) | 5 | Redraw EN |
| Facility headers | `t0295..t0299` (`INN 宿屋`, `Shop ショップ`, `Buy 購入`, `Sell 売却`, `Composition 合成`), `t0307..t0313` (`Shrine 神殿`, `MARIONETT 入れ替え`, `Guild ギルド`, `Quest クエストメモ`, `Order 受注`, `Report 報告`, `Cancel 受注取り消し`), `t0321` (`Cafe カフェ`) | 13 | Bilingual — redraw clean EN (also fix `MARIONETT` -> `Marionette`) |
| Shop/Guild/Reinforce labels | `t0301..t0306` (`購入個数`, `売却個数`, `合成個数`, `合計金額`, `必要素材`, `合成費用`), `t0314..t0317` (`依頼人`, `依頼内容`, `達成条件`, `報酬`), `t0324..t0327` (`強化数`, `強化内容`, `必要好感度`, `必要金額`) | 14 | Pure Japanese labels — redraw EN |

### D. Dungeons, Battle UI, & Results (`01.DAT` & `02.DAT`, 28 unique graphics)

| Group | IDs / Locations | Count | Original Japanese / Notes |
|---|---|---|---|
| Dungeon HUD prompts | `t0555` (`[□]+[D-pad] マップ確認 [START] メニュー`), `t0556` (`[L]+[R] 強制エンカウント`), `t0576` (`エリア`), `x0264` (`属性効果`) | 4 | Note: `02.DAT[723..741]` has up to 19 copies of dungeon UI — replace all copies |
| Dungeon area banners | `t0579..t0596` (18 dungeon names: `うたたねの森`, `奈落の顎`, `ラスタ・バレー`, `メルネ湖沼`, `ズーラ砂漠`, `ラウエア山`, `堕ちたる聖域`, `怨望の玉座`, `虹織の神殿`, `クリーユの森`, `ゲデヒト台地`, `ベルデ岩洞`, `槍氷連峰`, `星の岩棚`, `ゲルシア樹海`, `賢しき愚者の塔`, `嘆きのゆりかご`, `虹の尖塔`) | 18 | Pure Japanese banners — redraw EN matching `glossary.md` |
| Battle Result & Inheritance | `t0597` (`Battle Result 戦闘結果`), `t0599` (`取得EXP`), `t0603` (`Inheritance スキル継承`), `e0224` (`Levl up!` typo in `02.DAT[742][15]`) | 4 | Redraw EN (fix `Levl up!` -> `Level Up!`) |
| Battle Resist & Drop Condition | `t0050` (`01.DAT[0][18]`, `Resist` panel with `無 吸` = Null/Absorb), `t0052` (`01.DAT[0][20]`, `ドロップ条件`) | 2 | 3 copies each in `01.DAT` — replace all copies |

### E. Gallery, Monsterpedia, & Options (`03.DAT`, 13 unique graphics)

| Group | IDs / Locations | Count | Original Japanese / Notes |
|---|---|---|---|
| Gallery headers & buttons | `t0610..t0616` (`Gallery ギャラリー`, `Ending Gallery エンディングギャラリー`, `Illust Gallery イラストギャラリー`, `Monster Gallery モンスター図鑑` + 3 tab buttons) | 7 | Redraw EN |
| Monsterpedia labels | `t0620..t0623` (`出現Lv.`, `生息地域`, `取得EXP`, `取得金額`), `t0626` (`Resist` panel with `無 吸`) | 5 | Redraw EN |
| Option header | `t0655` (`Option オプション`) | 1 | Redraw EN |

### F. Tutorial Mini-Screenshots & Movies (review/special handling)

| Group | IDs / Locations | Count | Notes |
|---|---|---|---|
| Tutorial mini-screenshots | `x0015..x0027` (`02.DAT[1][19..33]`, 152×96), `x0028`/`x0029` (`ダミー` unused dummy) | 13 (+2 dummy) | Small in-game UI preview thumbnails inside tutorials (`x0015`, `x0018`, `x0019`, `x0020`, `x0023`, `x0024`, `x0025` contain tiny screenshots of JP menus/dialogue). Can recapture from the translated game in Phase 6/7! |
| Event CG background sign | `t0665` (`03.DAT[17]`, `02.DAT[495]` `x0204`) | 1 (2 copies) | Diegetic background school sign (`超立 アガレスト学園`) painted into an event CG illustration — art background, keep unless trivial. |
| PSMF Movies | `04.DAT` (IF), `05.DAT` (Compile Heart JP+EN corporate logo), `06.DAT` (Felistella), `07.DAT` (RED), `08.DAT` (96s OP anime movie with song credits & `CV:` VA credits, no spoken dialogue) | 5 | `04/06/07` are English; `05` is corporate logo; `08` is a 19.7 MB music OP video (re-encoding a 20 MB FMV exceeds `patchaudit.py`'s 16 MB carry threshold — keep original `08.DAT` unless owner requests otherwise). |
