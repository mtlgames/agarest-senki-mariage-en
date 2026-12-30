# Fonts

Every font or glyph sheet the build reads ends up inside the released patch, so its licence must allow that. One row
per file; a font with no known licence doesn't go into a release.

| File | Source (URL, version) | Licence | Redistributable in a patch | Used for | Changes made |
|---|---|---|---|---|---|
| the game's 8x16 half-width font, `10.DAT[1][1]` | the game's own data, already on the player's disc | game data | not shipped as a font | all English text | letters repacked into 16x16 cells, two per cell or squeezed (`tools/cells.py`) |
| `fonts/LiberationSerif-Bold.ttf`, `fonts/LiberationSerif-BoldItalic.ttf`, `fonts/LiberationSans-Bold.ttf` | Liberation Fonts 2.1.5, https://github.com/liberationfonts/liberation-fonts | SIL OFL 1.1, `fonts/LICENSE-Liberation.txt` | yes, as rendered pixels | `tools/gen_gfx.py`: buttons, badges, cards, prologue, notice | none |
| `fonts/LiberationSansNarrow-Bold.ttf` | Liberation Sans Narrow 1.07.5, https://github.com/liberationfonts/liberation-sans-narrow | GPL v2 with the font exception, `fonts/LICENSE-LiberationNarrow.txt` | yes, as rendered pixels | `tools/gen_gfx.py`: narrow labels and prompts | none |
| `fonts/Cinzel.ttf` | Cinzel 2.000, https://github.com/NDISCOVER/Cinzel | SIL OFL 1.1, `fonts/Cinzel-OFL.txt` | yes, as rendered pixels | `tools/gen_gfx.py`: title logo | none |

The 5x3 letters of `NUL` and `ABS` on the Resist panel are drawn in `tools/gen_gfx.py`.
