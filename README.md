# Agarest Senki Mariage (PSP) English translation

Unofficial English fan translation of **Agarest Senki Mariage** (アガレスト戦記 Mariage, PSP, Compile Heart, 2012): the
source text and tools that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own unmodified dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue / story (Generations 1 & 2, 508 scripts) | Translated |
| Towns, dungeons, quests, tutorials, bestiary | Translated |
| Menus, items, skills, roles, system messages, XMB / save metadata | Translated |
| Title screen, logos, graphics with text (137 textures + icons) | Translated |
| Opening movie (`08.DAT`) credits, song title and logo | Translated (original decorative lettering `FALCIA` / `PANINIA` kept) |
| Staff credits roll | Translated |
| Data Install bundle (`INSDIR/GAME.DAT`) | Updated in English |

### Base ISO

Requires an unmodified dump of the Japanese UMD (**NPJH-50639**, disc version 1.01; see `rom.sha1`):

- **Size:** 1,640,071,168 bytes
- **CRC32:** `38885619`
- **MD5:** `cbd5bf773cd630afc61d36ecc09fa423`
- **SHA-1:** `ef4c61536ffbda170e9ff79213c61c41d2d9ff21`

### Notes and known issues

- **Cold boot:** Boot the patched ISO fresh; do not load savestates created on the Japanese ISO.
- **Data Install:** If you previously installed data from the Japanese ISO, delete `PSP/SAVEDATA/NPJH50639INSTALL` before playing (or re-install from the patched ISO).
- **Testing:** Tested in PPSSPP (v2.0.2 and headless QA fork, clean default settings, signed `~PSP` EBOOT, no texture packs or cheats). Tested in PPSSPP only — not yet verified on real PSP/PS Vita hardware.
- **Accepted wording notes:** The opening movie keeps its original decorative English art lettering (`FALCIA`, `PANINIA`), original English UI textures (`MARIONEIT`, `Chain`, `Anti body`) are left as drawn, and a handful of narrow fixed-column labels use concise whole-word phrasing (`docs/decisions.md` D10, D14, D15).
- Open bug reports: see [Issues](../../issues).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `tools/` | Python build chain: extract, insert, lint, verify, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+ and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/agarest-senki-mariage-en
cd agarest-senki-mariage-en
# copy your dump (NPJH-50639) to: rom/Agarest Senki Mariage.iso
#   (1640071168 bytes, SHA-1 ef4c61536ffbda170e9ff79213c61c41d2d9ff21; the build refuses any other dump, see rom.sha1)
python -X utf8 build.py                                # -> build/agarest_mariage_en.iso
python -X utf8 tools/check.py                          # tests + text lint
python -X utf8 tools/release.py --version 1.0          # full release gate + xdelta3 patch zip
```

The full extraction checks also need the original plaintext `work/re/EBOOT.ELF` from this disc revision.
See [Text extraction](docs/re/text.md#4-extraction-and-verification) for its hash, the dump command and the script format.

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Compile Heart's and is included only so
the translation can be checked against it. Agarest Senki Mariage is (c) Compile Heart; this project is not affiliated with them.
Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
