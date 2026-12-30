# Agarest Senki Mariage (NPJH-50639) Save Data Layout (`DATA.BIN`)

Verified from `EBOOT.ELF` (`serialize_save` @ `0x0E1148`, `deserialize_save` @ `0x0E1260`, `GameState::serialize` @ `0x018CDC`, `PartyState::serialize` @ `0x012728`) and a real game-written plain save (`tools/debug/ppsspp-plain-save.ini` with `EncryptSave = False`).

## Container & Crypto
- Folder: `PSP/SAVEDATA/NPJH50639DATA00` (slots `DATA00`..`DATA19`, clear/system slots `SYSDATA`).
- Payload file: `DATA.BIN`, fixed size **`0xBB90` (48,016 bytes)**.
- **No internal checksum**: integrity is handled by PSP firmware savedata encryption/MAC when `EncryptSave = True`. With `tools/debug/ppsspp-plain-save.ini` (`EncryptSave = False`), PPSSPP reads and writes plain `DATA.BIN` directly (plain saves only load with that config).
- Always edit a real game-written save folder (so `PARAM.SFO`, `ICON0.PNG`, `PIC1.PNG` stay valid); never construct from zeros.

## `DATA.BIN` Field Map (`0xBB90` bytes, little-endian)

| Save offset | Size | RAM mirror (`load + vaddr`) | Contents |
|---|---|---|---|
| `0x0000` | 2 | — | `u16 flags` (`0x0002` normal save) |
| `0x0002` | 2 | — | `s16 save_type` (`2`/`3` = normal/clear slot) |
| `0x0004` | 2 | — | `s16 clear_count` |
| `0x0006` | 2 | — | padding |
| `0x0008` | 4 | `0x1C4000` | `u32 play_time` (frames at 60 Hz; `3600` = `0:01:00`) |
| `0x000C` | 4 | — | `u32 payload_size` (`0xB678` constant) |
| `0x0010` | `0x400` | `0x1CF8F4` (`VM_GLOBALS`) | `s32 G[256]` (deserialize loads `G[0..223]`: `G[0]` mode, `G[20]` chapter/master `1..3`, `G[21]` event, `G[30]` dungeon, `G[31]` town/spawn, `G[40]` battle) |
| `0x0410` | `0x100` | `0x1CFCF4` (`VM_FLAGS`) | `s32 F[64]` VM flags |
| `0x0510` | `0x27D4` | `0x1C4110` (`GAME_STATE`) | Serialized `GameState` (see below) |
| `0x2CE4` | `0x8EA4` | `0x1C6A48` (`PARTY_STATE`) | Serialized `PartyState` (see below) |
| `0xBB88` | 8 | — | Trailing zero padding |

## `GameState` Inside `DATA.BIN` (`base = 0x0510`)

Note: RAM offsets past `0x1FCC` are shifted by `+0x154` relative to save offsets (due to non-serialized runtime pointers in RAM).

| Save rel (`+0x510`) | RAM rel (`+0x1C4110`) | Size | Contents |
|---|---|---|---|
| `+0x0000` | `+0x0000` | 3 | `u8` BGM, SE, VOICE volumes (`0..20`) |
| `+0x0003` | `+0x0003` | 1 | `u8` difficulty (`0`=Easy, `1`=Normal, `2`=Hard) |
| `+0x0004` | `+0x0004` | 1 | `u8` install-data toggle (`0`=Off, `1`=On) |
| `+0x0008` | `+0x0008` | 4 | `u32 gold` (`0..9,999,999`) |
| `+0x0044` | `+0x0044` | `0x22` | 17 × `(u8 count, u8 flag)` Weapons |
| `+0x0066` | `+0x0066` | `0x0A` | 5 × `(u8 count, u8 flag)` Robes / Outfits |
| `+0x0070` | `+0x0070` | `0x190` | 200 × `(u8 count, u8 flag)` Innerwear (186 used) |
| `+0x0200` | `+0x0200` | `0x324` | 402 × `(u8 count, u8 flag)` Items (398 used) |
| `+0x1FCC` | `+0x2120` | `0x640` | 200 × `(u32 flags, u32 kills)` Monsterpedia (182 used; `flags=0x1F` unlocks all entries & drops) |
| `+0x260C` | `+0x2770` | `0x18` | Illust Gallery (16 B bitset) + Ending Gallery (8 B bitset) |
| `+0x2624` | `+0x2788` | `0x41` | 65 × `u8` Quests (39 used: `0`=locked, `1`=orderable, `2`=active, `3`=reportable, `4`=cleared) |
| `+0x2768` | `+0x28CC` | `0x48` | 18 × `u32` Event/Story flag bitset |
| `+0x27B0` | `+0x2914` | `0x20` | 8 × `u32` Bitset flags |
| `+0x27D0` | — | 4 | `u32 play_time` copy (frames at 60 Hz) |

## `PartyState` Inside `DATA.BIN` (`base = 0x2CE4`)

| Party rel (`+0x2CE4`) | Size | Contents |
|---|---|---|
| `+0x0000` | 2 | `u16` header flags |
| `+0x0004` | `12 × 0xBE0` | 12 character records (`0x8E80` B total) |
| `+0x8E84` | `0x20` | `8 × s32` party formation / slot indices |

### Per-Character Record (`0xBE0` bytes)

| Char rel | Type | Contents |
|---|---|---|
| `+0x00` | `u32` | flags (`bit 0` = active/recruited) |
| `+0x04` | `u16` | unit/template id |
| `+0x06` | `u16` | level (mirror) |
| `+0x08` | `u16` | character id (`0`=Rain, ...) |
| `+0x0A` | `u8` | level (`1..99`) |
| `+0x30` | `u32` | max HP |
| `+0x34` | `u32` | max MP |
| `+0x38` | `u32` | EXP |
| `+0x3C..0x50` | `6 × u32` | base STR, VIT, AGI, INT, MND, LUK |
| `+0x68` | `u32` | current HP |
| `+0x6C` | `u32` | current MP |
| `+0x70` | `u32` | current GP |
| `+0x94` | `u32` | bonus GP |
| `+0xA2..0xA8` | `4 × u16` | bonus ATK, DEF, MAG, RES |
