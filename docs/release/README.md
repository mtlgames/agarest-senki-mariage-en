# Agarest Senki Mariage (PSP) — English Translation Patch v{VERSION}

Unofficial English fan translation of **Agarest Senki Mariage** (アガレスト戦記 Mariage, PSP, Compile Heart, 2012).
This archive contains an xdelta3 patch only — no game data or pre-patched ROMs are included.

## Translation status

| Part | Status |
|---|---|
| Dialogue and story (Generations 1 & 2, all 508 event scripts) | Translated |
| Towns, dungeons, quests, tutorials, bestiary | Translated |
| Menus, items, skills, roles, system messages, XMB / save metadata | Translated |
| Graphics with text (title, prologue, notices, chapter cards, banners, buttons, icons, tutorial thumbnails) | Translated (137 textures redrawn) |
| Opening movie (`08.DAT`) credits, song title and logo | Translated (original decorative art lettering `FALCIA` and `PANINIA` kept) |
| Staff credits roll | Translated |
| Data Install bundle (`INSDIR/GAME.DAT`) | Updated in English (PGD re-encrypted & verified) |

## Base ISO required

You need an unmodified dump of the Japanese UMD (**NPJH-50639**, disc version 1.01):

- **Base ISO:** {BASE} (MD5 `cbd5bf773cd630afc61d36ecc09fa423`)
- **Patched ISO:** {PATCHED}

## How to patch

Apply `Agarest_Senki_Mariage_EN_v{VERSION}.xdelta` to your clean Japanese ISO using **Delta Patcher** (GUI) or **xdelta3** (CLI):

```sh
xdelta3 -d -s "Agarest Senki Mariage.iso" Agarest_Senki_Mariage_EN_v{VERSION}.xdelta "Agarest Senki Mariage (EN).iso"
```

Verify that the resulting ISO matches the patched size, CRC32 and SHA-1 above.

## Important notes before playing

- **Cold boot:** Start the patched ISO from a fresh boot. Do not load savestates created on the Japanese ISO (they carry old code, font tables and VRAM).
- **Data Install (`NPJH50639INSTALL`):** If you previously used the game's Data Install option on the Japanese ISO, **delete `PSP/SAVEDATA/NPJH50639INSTALL`** from your memory stick before playing — the game loads installed data ahead of the UMD. You can re-run Data Install from the patched ISO's Title Screen to install the English data.
- **Testing:** Tested in **PPSSPP** (v2.0.2 and headless QA fork, default clean settings, signed `~PSP` EBOOT, no texture packs, no cheats). Tested in PPSSPP only; not yet verified on real PSP/PS Vita hardware.

## Known issues and notes

- In the opening movie (`08.DAT`), the original animated decorative lettering `FALCIA` and `PANINIA` is left as drawn while all Japanese credits, lyrics and logos are translated; in-game text uses the official English PC spellings `Felicia` and `Panina`.
- Original English UI art textures in the Japanese game (`MARIONEIT`, `Chain`, `Anti body`, `GET MONEY`, `Get item`) are left as drawn.
- A small number of fixed-column UI labels use concise whole-word phrasing to fit narrow original boxes without abbreviations (e.g., `Terms` on the 8-column reward/conditions button; `Guard Captain`, `Archaeologist`, `Scholar's Brother`, `Old Ex-Adventurer`, `Expert's Aide` on 12-column town talk plates; `Frozen Prayer Stone 1`/`2` and `Star Point Hunt` on 17-column quest titles; and concise whole-word weapon/dance names in 18-column item/skill lists).
- Found a bug? Report it on GitHub: https://github.com/mtlgames/agarest-senki-mariage-en/issues (attaching a save or screenshot helps).

## Credits and licence

- Source tools and English translation: MIT licence (https://github.com/mtlgames/agarest-senki-mariage-en).
- Fonts used for redrawn graphics: Liberation Fonts (SIL OFL 1.1), Liberation Sans Narrow (GPL v2 with font exception), Cinzel (SIL OFL 1.1); in-game text uses the disc's own 8×16 font repacked into 16×16 cells.
- The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
- *Agarest Senki Mariage* is (c) Compile Heart / Felistella / RED. This is an unofficial fan translation and is not affiliated with the copyright holders. Do not share pre-patched ROMs.
