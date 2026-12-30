# Compression (`01 03 00 10`)

**Verified** from `EBOOT.ELF` disassembly (`0x12a170`, `0x12a320`, `0x12a358`) and tested across **776 / 776** compressed entries on the disc with **0 failures** and exact byte-length consumption.

## Header

A compressed chunk starts with the 16-byte header:
- `0x00..0x07`: `01 03 00 10  03 00 00 10`
- `0x08..0x0b`: `u32` `total_size` (compressed stream end offset including this 16-byte header, padded to 4-byte alignment)
- `0x0c..0x0f`: `u32` checksum = little-endian `u32` sum mod `2^32` of `raw[0x10 : total_size]` (verified exact on `00.DAT[72]` and `00.DAT[77]`)

## 16-bit XOR Keys (verified from all callers of `0x12a170` and `0x12a358`)

Every caller in `EBOOT.ELF` passes a 16-bit `key` (`$a3`); if `key == 0`, `0x12a170` substitutes `0x9831`:

| Key | Archive | Count | Contents |
|---|---|---|---|
| `0xc5ba` | `00.DAT` | 508 / 508 | Scenario VM scripts (`01 02 00 10`) |
| `0x5e7a` | `01.DAT` | 231 / 232 | 3D battle/field packs (`01 01 04 10`) |
| `0x9831` | `01.DAT[1]` | 1 / 232 | Battle/system archive (`01 01 04 10`) |
| `0xa9d2` | `02.DAT` | 36 / 36 | Live2D character portrait packs (`01 01 04 10`) |

## Algorithm (`0x12a170`)

Let `hi = (key >> 8) & 0xFF`, `lo = key & 0xFF`, `kxor = hi ^ lo`.

### 1. Scrambled 32-bit decompressed size (`src[0x10..0x14]`)
```python
b0  = src[0x10] ^ hi ^ lo
sz0 = src[0x12] ^ b0 ^ lo   # bits 0..7
sz1 = src[0x14] ^ b0 ^ lo   # bits 8..15
sz2 = src[0x11] ^ b0 ^ hi   # bits 16..23
sz3 = src[0x13] ^ b0 ^ hi   # bits 24..31
out_size = (sz3 << 24) | (sz2 << 16) | (sz1 << 8) | sz0
```

### 2. LZSS + position-dependent XOR stream (`in_pos = 0x15`, `out_pos = 0`)
- Maintain `bit_idx = 0`, `flags = 0`, `nib_tog = 0`, `len_byte = 0`.
- While `out_pos < out_size`:
  - If `(bit_idx & 7) == 0`: `flags = src[in_pos++] ^ kxor`, else `flags >>= 1`. Increment `bit_idx`.
  - **If `(flags & 1) == 0` (literal):**
    ```python
    out[out_pos] = src[in_pos++] ^ hi ^ ((~out_pos) & 0xFF)
    out_pos += 1
    ```
  - **If `(flags & 1) == 1` (back-reference):**
    - Length nibble (two back-refs share one length byte, low nibble first):
      - If `nib_tog == 0`: `len_byte = src[in_pos++] ^ lo`
      - Else: `len_byte >>= 4`
      - `nib_tog ^= 1`
      - `length = (len_byte & 0xF) + 2` (range **2..17 bytes**)
    - Distance byte (window **1..256 bytes**):
      ```python
      dist = ((src[in_pos++] ^ kxor) ^ (out_pos & 0xFF)) + 1
      ```
    - Copy `length` bytes from `out[out_pos - dist]` one byte at a time (supports overlapping RLE copies).

## Recompression (verified by `tests/test_identity.py`)

- The decoder accepts distances 1–256. The original **encoder searches 1–255**. Including distance 256 changes a match at unpacked offset 6939 in `00.DAT[72]`.
- Use greedy longest-match (2–17 bytes), prefer nearest on ties and allow overlapping matches. Keep the original `b0` seed per chunk. An unused upper length nibble and unused flag bits are zero before masking.
- Pad with zeros to a multiple of four, then write `total_size` and the sum of the little-endian words from offset 16 to that end. Sector padding belongs to the parent archive.
- `tools/mariage_lz.py` regenerated all **776/776** compressed chunks byte for byte. The full rebuild also repacks the nested archives inside the 268 compressed non-script entries before compression.
