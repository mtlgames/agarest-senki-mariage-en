"""Agarest Senki Mariage (PSP) debug driver: PPSSPPHeadless session with RAM R/W and breakpoint hooks.

    from mariage import Game
    g = Game('build/agarest_mariage_en.iso', 'work/qa/x')
    g.watch_files()
    g.boot_to_title()
    g.shot('title.png')

Addresses passed to hook(), rd_ph1(), wr_ph1() are EBOOT vaddrs (docs/re/disc-and-archives.md);
self.load (from hle.module.list, typically 0x08804000) is added automatically.
"""
import base64
import json
import os
import shutil
import struct
import sys
import time

TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS_DIR not in sys.path:
    sys.path.append(TOOLS_DIR)
from skill import SKILL  # noqa: E402

SKILL_SCRIPTS = os.path.join(SKILL, "scripts")
if SKILL_SCRIPTS not in sys.path:
    sys.path.append(SKILL_SCRIPTS)
import psp  # noqa: E402

ORIG = "build/agarest_mariage_en.iso"
PLAIN_SAVE_INI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ppsspp-plain-save.ini")

# EBOOT PH[0] code vaddrs (add self.load for RAM address)
FN_BOOT_CHECK = 0x00A88C       # inside SYS 0x0200 right before sw $v0, 0x14($s0): $v0=1 skips legal+movies!
FN_TITLE_EXIT = 0x00D46C       # SYS 0x1036 Title cleanup: overwrite G[0] here for Game Over (3) / Credits (25)
FN_NG_PARTY_INIT = 0x00DF78    # SYS 0x1017 in mode 8 (before SYS 0x2008): overwrite G[0] here for Battle (17)
FN_NG_INIT_END = 0x00671C      # SYS 0x2008 at end of mode 8: overwrite G[0] here for Town (18) / Dungeon (16) / PreBattle (24)
FN_TOWN_LOAD = 0x023ACC        # Town asset loader right after lw $a0, 0x40($s0): $a0 = 1..8 (Alcor..Benetnasch)
FN_ASYNC_LOAD = 0x127A34       # async_load(dat_idx=$a0, entry_idx=$a1, dst=$a2, $a3, $t0)
FN_SYNC_LOAD = 0x127C48        # sync_load(dat_idx=$a0, entry_idx=$a1, dst=$a2, $a3, $t0)
FN_LOAD_SCRIPT = 0x006098      # load_event_script(vm=$a0, script_code=$a1)
FN_LOAD_SCRIPT_IDX = 0x0060E8  # right after $s0 = dat00_entry_idx; hook here to override $s0!
FN_ADD_DLG_LINE = 0x008498     # inside cmd 0x4040 right after $v0 = utf8_str; hook here to inspect/swap $v0!
FN_BLIT_UTF8 = 0x117D84        # blit_utf8_to_cache(mgr=$a0, rect=$a1, utf8_str=$a2)
FN_VM_DISPATCH = 0x006528      # vm_syscall(this=$a0, cmd_id=$a1)
FN_SAVE_SER = 0x0E1148         # serialize_save(flags=$a0, type=$a1, clear_cnt=$a2) -> PH1 0x20A100
FN_SAVE_DESER = 0x0E1260       # deserialize_save() <- PH1 0x20A100

# EBOOT PH[1] data/bss vaddrs (add self.load for RAM address)
VM_MGR = 0x1CF8F0              # VM manager struct
VM_GLOBALS = VM_MGR + 0x004    # u32 G[256] (0x1CF8F4..0x1CFCF3)
VM_FLAGS = VM_MGR + 0x404      # u32 F[64]  (0x1CFCF4..0x1CFDF3)
VM_CUR_SCRIPT = VM_MGR + 0x1008  # u32 last loaded 00.DAT script entry index
GAME_STATE = 0x1C4110          # Game state struct (0x27D4 bytes serialized to save+0x510)
PARTY_STATE = 0x1C6A48         # Party/items/skills struct (0x8EA4 bytes serialized to save+0x2CE4)
SAVE_BUF = 0x20A100            # 0xBB90-byte DATA.BIN staging buffer
SAVE_SIZE = 0xBB90

# Key VM globals (G[i] at VM_GLOBALS + i*4) — verified against 00.DAT[72]/[73] & live RAM
G_NEXT_MODE = 0      # Top-level mode: 1=Title, 2=NewGame, 3=GameOver, 16=Dungeon, 17=Battle, 18=Town, 19=Ceremony, 24=WorldMap, 25=Credits, 32=Event
G_MASTER_ID = 20     # Master script id (1=00.DAT[72], 2=00.DAT[73], 3=00.DAT[74])
G_EVENT_ID = 21      # Event script code (mode 32)
G_TITLE_ARG = 29     # Title entry flag (0=first boot, 1=return)
G_DUNGEON_ID = 30    # Dungeon ID (mode 16)
G_TOWN_ID = 31       # Town ID (mode 18)
G_BATTLE_ID = 40     # Battle group ID (mode 17)
G_BOOT_STATE = 224   # Boot sequencer (0=init, 6=legal, 1=logos, 2=OP, 5->3=main loop)
G_CUR_MODE = 225     # Active top-level mode (mirrors G[0] once entered)
G_BGM_ID = 227       # Current BGM track id


class _Json:
    """Tolerate non-UTF-8 Shift-JIS log events emitted by PSP games."""
    dumps = staticmethod(json.dumps)

    @staticmethod
    def loads(data):
        try:
            return json.loads(data.decode("utf-8", "replace"))
        except ValueError:
            return {"event": "garbled"}


psp.json = _Json


class Game(psp.Run):
    """Headless PPSSPP session with EBOOT-relative RAM access, hooks, and scheduled callbacks."""

    def __init__(self, iso=ORIG, out="work/qa/debug", state=None, sav=None,
                 plain_save=False, memstick=None, extra=(), timeout=120):
        ms = os.path.abspath(memstick or os.path.join(out, "memstick"))
        if not memstick:
            shutil.rmtree(ms, ignore_errors=True)
        if sav:
            psp.seed_saves(ms, sav)
        emu_extra = list(extra)
        if plain_save and not any(x.startswith("--appendconfig") for x in emu_extra):
            emu_extra.append(f"--appendconfig={PLAIN_SAVE_INI}")
        super().__init__(psp.find_emu(None), iso, out, state, memstick=ms, extra=emu_extra)
        self.ws.s.settimeout(min(timeout, 90))
        self.deadline = time.monotonic() + timeout
        self.hooks = {}
        self.later = []
        self.files = []
        self.base = self.ws.call("cpu.status")["us"]
        mods = self.ws.call("hle.module.list")["modules"]
        # Pick the user game module (last module, typically 0x08804000)
        self.load = mods[-1]["address"]
        self.f = 0

    def hook(self, vaddr, fn, condition=None):
        """Register a breakpoint callback fn(game, regs) at EBOOT vaddr (not a delay slot). condition: a PPSSPP expression
        such as "[s2+0xb4]==0"; the emulator tests it itself, so a busy address stays fast."""
        addr = self.load + vaddr
        self.hooks[addr] = fn
        self.ws.call("cpu.breakpoint.add", address=addr, enabled=True, **({"condition": condition} if condition else {}))

    def unhook(self, vaddr):
        addr = self.load + vaddr
        self.hooks.pop(addr, None)
        try:
            self.ws.call("cpu.breakpoint.remove", address=addr)
        except RuntimeError:
            pass

    def regs(self):
        r = self.ws.call("cpu.getAllRegs")["categories"][0]
        return dict(zip(r["registerNames"], r["uintValues"]))

    def setreg(self, name, val):
        self.ws.call("cpu.setReg", name=name, value=val & 0xFFFFFFFF)

    def rd(self, addr, size):
        return self.ws.mem(addr, size)

    def rd32(self, addr):
        return struct.unpack("<I", self.rd(addr, 4))[0]

    def rd16(self, addr):
        return struct.unpack("<H", self.rd(addr, 2))[0]

    def wr(self, addr, data):
        self.ws.call("memory.write", address=addr, base64=base64.b64encode(data).decode())

    def wr32(self, addr, val):
        self.wr(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def wr16(self, addr, val):
        self.wr(addr, struct.pack("<H", val & 0xFFFF))

    def rd_cstr(self, addr, max_len=256):
        raw = self.rd(addr, max_len)
        return raw.split(b"\x00", 1)[0]

    # EBOOT-relative helpers (VM globals, flags, etc.)
    def g_addr(self, idx):
        return self.load + VM_GLOBALS + idx * 4

    def get_g(self, idx):
        return struct.unpack("<i", self.rd(self.g_addr(idx), 4))[0]

    def set_g(self, idx, val):
        self.wr(self.g_addr(idx), struct.pack("<i", val))

    def get_f(self, idx):
        return struct.unpack("<i", self.rd(self.load + VM_FLAGS + idx * 4, 4))[0]

    def set_f(self, idx, val):
        self.wr(self.load + VM_FLAGS + idx * 4, struct.pack("<i", val))

    def boot_state(self):
        return self.get_g(G_BOOT_STATE)

    def cur_mode(self):
        return self.get_g(G_CUR_MODE)

    def next_mode(self):
        return self.get_g(G_NEXT_MODE)

    def cur_script(self):
        return self.rd32(self.load + VM_CUR_SCRIPT)

    def run(self, frames):
        """Advance FRAMES 60Hz frames, dispatching breakpoint hooks and scheduled self.later callbacks."""
        self.f += frames
        last_stop = None
        repeats = 0
        while True:
            if time.monotonic() > self.deadline:
                raise TimeoutError(f"Game.run exceeded wall deadline at frame {self.f}")
            stop = min([x[0] for x in self.later] + [self.f])
            target = self.base + round(stop * psp.FRAME_US)
            st = self.ws.call("cpu.status")
            if st["us"] >= target - 100:
                due = [x for x in self.later if x[0] <= stop]
                for item in due:
                    self.later.remove(item)
                    item[1](self)
                if stop < self.f:
                    continue
                return
            if st["stepping"]:
                try:
                    self.ws.call("cpu.runUntilTime", us=target)
                except RuntimeError:
                    continue
            self.wait_stop(target)
            st2 = self.ws.call("cpu.status")
            if st2["stepping"]:
                pc = st2.get("pc")
                here = (pc, st2["us"])
                repeats = repeats + 1 if here == last_stop else 0
                last_stop = here
                if repeats >= 12:
                    raise RuntimeError(f"CPU stuck at {pc:#x} f={self.f}, files={self.files[-8:]}")
                if pc in self.hooks:
                    r = self.regs()
                    fn = self.hooks.get(r["pc"])
                    if fn:
                        fn(self, r)

    def tap(self, keys, hold=6, gap=30):
        self.press(set(keys.split("+")) if keys and keys != "-" else set())
        self.run(hold)
        self.press(set())
        if gap:
            self.run(gap)

    def until(self, pred, limit=3000, key=None, step=30):
        """Run (optionally tapping KEY) until PRED(self) holds or LIMIT frames elapse."""
        end = self.f + limit
        while self.f < end:
            if pred(self):
                return True
            if key:
                self.tap(key, 6, max(12, step - 6))
            else:
                self.run(step)
        return pred(self)

    def watch_files(self):
        """Record every (dat_idx, entry_idx) loaded through async/sync DAT loaders into self.files."""
        self.files = []
        self.hook(FN_ASYNC_LOAD, lambda g, r: g.files.append((r["a0"], r["a1"])))
        self.hook(FN_SYNC_LOAD, lambda g, r: g.files.append((r["a0"], r["a1"])))

    def log_text(self, path, shots=False, shot_after=30):
        """Hook blit_utf8_to_cache (0x117d84) to log every unique UTF-8 string drawn to PATH (TSV)."""
        seen = set()
        f = open(path, "w", encoding="utf-8")
        f.write("frame\tx\ty\ttext\tshot\n")
        cnt = [0]

        def hit(g, r):
            try:
                raw = g.rd_cstr(r["a2"], 256)
                if not raw:
                    return
            except RuntimeError:
                return
            if not r["a1"]:
                raise RuntimeError(f"null text cache rectangle from {r['ra'] - g.load:#x} "
                                   f"for {r['a2']:#x} {raw!r}")
            rx, ry = struct.unpack("<HH", g.rd(r["a1"], 4))
            if raw in seen:
                return
            seen.add(raw)
            txt = raw.decode("utf-8", "replace").replace("\t", " ").replace("\n", "\\n")
            sname = ""
            if shots:
                sname = f"t{cnt[0]:03d}.png"
                cnt[0] += 1
                g.later.append((g.f + shot_after, lambda g, nm=sname: g.shot(nm)))
            f.write(f"{g.f}\t{rx}\t{ry}\t{txt}\t{sname}\n")
            f.flush()

        self.hook(FN_BLIT_UTF8, hit)
        return f

    def fast_boot_to_title(self, skip_movies=True, stop_at_prologue=False):
        """Boot cold and land on the Title Screen (G[224]=3, G[225]=1, 03.DAT[0] loaded).
        With skip_movies=True, hooks SYS 0x0200 (0xA88C) to return 1, skipping legal & all 5 movies.
        With stop_at_prologue=True, skips legal+logos+OP via Start/Circle (same as boot.txt) so the opening prologue plays."""
        if stop_at_prologue:
            self.run(640)
            for _ in range(5):
                self.tap("start", 8, 120)
            self.run(80)
            self.tap("circle", 8, 0)
            return True
        if skip_movies:
            self.hook(FN_BOOT_CHECK, lambda g, r: g.setreg("v0", 1))
        ok = self.until(lambda g: g.boot_state() == 3 and g.cur_mode() == 1 and (3, 0) in g.files,
                        2400, None, step=15)
        if skip_movies:
            self.unhook(FN_BOOT_CHECK)
        if not ok:
            raise RuntimeError(f"failed to reach title: boot={self.boot_state()} cur={self.cur_mode()} next={self.next_mode()} files={self.files[-5:]}")
        self.run(360)  # allow title logo flash & menu fade-in to complete
        return True

    def unlock_all(self, quests=1, gold=999999, qty=10):
        """Populate GameState with max gold, all equipment/items, Monsterpedia, Gallery, and Quests."""
        gs = self.load + GAME_STATE
        self.wr32(gs + 0x0008, gold)
        self.wr(gs + 0x0044, bytes([qty, 1] * 17))    # 17 weapons
        self.wr(gs + 0x0066, bytes([qty, 1] * 5))     # 5 robes
        self.wr(gs + 0x0070, bytes([qty, 1] * 186))   # 186 innerwear
        self.wr(gs + 0x0200, bytes([qty, 1] * 398))   # 398 items
        self.wr(gs + 0x2120, b"".join(struct.pack("<II", 0x1F, 5) for _ in range(182)))
        self.wr(gs + 0x2770, b"\xff" * 24)            # Illust + Ending Gallery
        self.wr(gs + 0x2788, bytes([quests] * 39))    # Quests

    def set_god_mode(self):
        """Opt-in GOD mode: max level, HP/MP/GP, and stats on all active party characters."""
        ps = self.load + PARTY_STATE
        for ci in range(12):
            base = ps + 4 + ci * 0xBE0
            if not (self.rd32(base) & 1):
                continue
            self.wr16(base + 0x06, 99)
            self.wr(base + 0x0A, bytes([99]))
            self.wr(base + 0x30, struct.pack("<III", 9999, 999, 999999))
            self.wr(base + 0x3C, struct.pack("<6I", 999, 999, 999, 999, 999, 999))
            self.wr(base + 0x68, struct.pack("<III", 9999, 999, 999))

    def set_dungeon_spawn(self, dungeon_id, spawn_id=2):
        """Mirror SYS 0x301a (0x00bd5c): write GameState+0x1FA0 spawn struct + G[30]/G[31]."""
        gs = self.load + GAME_STATE
        buf = struct.pack("<iiiiifiifi",
                          3, dungeon_id, spawn_id, dungeon_id, spawn_id,
                          0.0, -1, -1, 0.0, -1)
        self.wr(gs + 0x1FA0, buf)
        self.set_g(G_DUNGEON_ID, dungeon_id)
        self.set_g(G_TOWN_ID, spawn_id)

    def set_battle_encounter(self, battle_id):
        """Mirror SYS 0x101d (0x00cb7c): populate GameState+0x1FCC (0x38 B) from battle table at PH1 0x209344."""
        tbl_ptr = self.rd32(self.load + 0x209344)
        rec = self.rd(tbl_ptr + battle_id * 24, 24)
        buf = bytearray(0x38)
        struct.pack_into("<H", buf, 0, battle_id)
        buf[2:10] = rec[0:8]
        cnt = 0
        for i in range(4):
            eid, epos = struct.unpack_from("<HH", rec, 8 + i * 4)
            if eid != 0:
                struct.pack_into("<H", buf, 0x0C + cnt * 2, eid)
                struct.pack_into("<H", buf, 0x14 + cnt * 2, epos)
                cnt += 1
        struct.pack_into("<H", buf, 0x0A, cnt)
        self.wr(self.load + GAME_STATE + 0x1FCC, bytes(buf))
        self.set_g(35, 0)
        self.set_g(G_BATTLE_ID, battle_id)

    def dismiss_tutorial(self, pages=3):
        """Dismiss an N-page tutorial popup (Circle x N -> Up -> Circle)."""
        for _ in range(pages):
            self.tap("circle", 6, 22)
        self.tap("up", 6, 18)
        self.tap("circle", 6, 60)

    def get_gold(self):
        return self.rd32(self.load + GAME_STATE + 0x0008)

    def get_char0_level(self):
        return self.rd(self.load + PARTY_STATE + 4 + 0x0A, 1)[0]
