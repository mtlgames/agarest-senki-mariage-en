"""The player's choice behind a line, read off the script code (mariage_text.vm_branches)."""
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools"))
import extract
import mariage_text as mt

SAY, JUMP, UNLESS, CASE, STORE, IS, EQUAL = 0x172, 0x37, 0x39, 0x38, 0x1f3, 0x14, 0xc
VARIABLE, NUMBER, ZERO = 0x32, 0x2b2, 0x12f2


def test_if_else_and_switch():
    code = [VARIABLE, 0x3e, ZERO, EQUAL, UNLESS, 20,  # word 10: the lead is Larc, else to 20
            SAY, 0, JUMP, 22,                         # 16: Larc's line, then past Ciela's
            SAY, 0,                                   # 20: Ciela's
            SAY, 0,                                   # 22: everyone's
            VARIABLE, 0x3c, STORE,                    # 24: the wife
            NUMBER, 4, IS, CASE, 39,                  # 27: Felicia to 39
            NUMBER, 7, IS, CASE, 43,                  # 32: Kunka to 43
            JUMP, 45,                                 # 37: anyone else to 45
            SAY, 0, JUMP, 45,                         # 39
            SAY, 0,                                   # 43
            SAY, 0]                                   # 45
    data = bytes(16) + struct.pack("<I", 10 + len(code)) + struct.pack(f"<{len(code)}H", *code)
    names = {4: "ファルシア", 7: "薫華"}
    labels = {at // 2: extract.branch(tests, names) for at, tests in mt.vm_branches(data).items()}
    assert labels == {16: "lead ラルク", 20: "lead シエラ", 22: "", 39: "wife ファルシア", 43: "wife 薫華", 45: ""}
