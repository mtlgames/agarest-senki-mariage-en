# Agarest Senki Mariage (PSP) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: SKILL.md in the folder `python tools/skill.py` prints). Read it before ROM, text or QA work.

Run `git config core.hooksPath tools/hooks` once per clone.

## Commands (run from repo root)
- Build:    `python -X utf8 build.py` -> build/agarest_mariage_en.iso (full English disc + updated `INSDIR/GAME.DAT`; ~40 s). Identity test: `python -X utf8 -m pytest -q tests/test_identity.py`.
- Markers: `python -X utf8 tools/markers.py build`, capture the three routes in `docs/re/markers.md`, then `python -X utf8 tools/markers.py check`. Box limits in `docs/boxes.tsv`.
- Check:    `python -X utf8 tools/check.py` (pre-commit hook: tests, `batches.py lint`, `gfx.py check` incl. `rectcover`, `verify_build.py --static`). Full build audit: `python -X utf8 tools/verify_build.py`.
- Script and graphics: `python -X utf8 tools/batches.py check` is the whole phase 6 (lint, story chapters and verdicts, review reports, graphics survey). After an edit: `batches.py chapters`, `qa_gate.py init work/qa/story/manifest.tsv work/qa/story/chapters --glob "*.txt"`, `review.py recheck CHAPTER ..` for what `qa_gate.py todo` lists (with no chapter named it re-reads all 25).
- English:  `python -X utf8 tools/english.py OUT.iso` (script, font, graphics, icons, opening film; ~35 s). `tools/gen_gfx.py [CLASS]` redraws from `gfx/text.tsv`; `tools/opmovie.py` makes the film once per change (~2 min, needs ffmpeg and opencv-python).
- Smoke:    `python -X utf8 tools/skill.py emu.py build/agarest_mariage_en.iso --out work/qa/smoke --timeout 3000 --route tools/routes/boot.txt --smoke` (ends on the prologue text, 1,668 frames, ~10 s)
- Warp:     `python -X utf8 tools/debug/warp.py regen tools/debug/scenes.tsv --iso build/agarest_mariage_en.iso --out work/states --jobs 4 --resume --sav-cases "work/saves/test_*"` (single scene: `warp.py SCENE`; ad-hoc: `--script-id`/`--dungeon-id`/`--town-id`/`--battle-id`; viewer: `tools/debug/viewer.py`; save editor: `tools/debug/save.py`). Never ask the user to play to a scene.
- Release:  `python -X utf8 tools/release.py --version 1.0` (full release gate, xdelta3 patch, audit, zip; never publish without the user)
- Clean:    `python -X utf8 tools/skill.py clean.py` (published projects: lists rebuildable/downloadable files; `--yes` deletes)
- Unpack for RE: `python -X utf8 tools/iso9660.py x "rom/Agarest Senki Mariage.iso" work/iso`

## Paths
- Original ROM: `rom/Agarest Senki Mariage.iso` (NPJH-50639, disc version 1.01; gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`).
- Emulator: PPSSPPHeadless QA fork qa-4 (`fetch_emu.py ppsspp-headless`, one install per machine in `%LOCALAPPDATA%\translate-retro-game\ppsspp-headless\`); windowed PPSSPP v2.0.2 in `tools/ppsspp/` (https://github.com/hrydgard/ppsspp/releases/download/v2.0.2/PPSSPP-v2.0.2-Windows-x64.zip; gitignored) for people to play in. Patcher: xdelta3 v3.1.0 in `tools/xdelta3/`.
- Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (phase 4). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Emulator slots are shared machine-wide (8): a run can wait minutes in the queue, and PSP runs count that wait against `--timeout`, so always pass `--timeout 3000`. Start long runs in the background, keep routes short, never raise `EMU_SLOTS`.
- Windowed PPSSPP: key bindings in `tools/emu-config/controls.ini` (copy to `tools/ppsspp/memstick/PSP/SYSTEM/`; arrows, X = circle, Z = cross, Space = Start). Never start it minimized: "No backbuffers" graphics error.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
