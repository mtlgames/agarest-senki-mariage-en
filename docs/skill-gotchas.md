# Skill gotchas

One line each: the skill reference file it belongs in, then the fact.

- `emulator-qa.md` §PPSSPP: `psp.py` starts its `--timeout` clock before it waits for an emulator slot (`emu.py`'s own path starts it after), so a queued run exits 124 with no shots as soon as it gets the slot. Worked around with `--timeout 3000`; skill not changed.
- `setup.md`: windowed PPSSPP v2.0.2 started minimized stops at "Failed initializing graphics ... No backbuffers" and writes `FailedGraphicsBackends.txt` (delete it); start it with SW_SHOWNOACTIVATE instead.
- `setup.md`: commit PPSSPP's `controls.ini`, not `ppsspp.ini`: the latter holds a MAC address and local paths.
- `emulator-qa.md` §PPSSPP: `psp.Run.wait_stop` resets the socket timeout on every incoming WebSocket event (such as game log messages), so a hung route never trips `s.settimeout`; track a wall-clock deadline inside `Game.run()` after `super().__init__` acquires the emulator slot.
