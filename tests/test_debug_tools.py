"""Unit tests for Phase 2 debug tools: scenes.tsv schema, save.py editor, and viewer.py loader."""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools", "debug"))

import save as save_mod  # noqa: E402
import viewer as viewer_mod  # noqa: E402
import warp as warp_mod  # noqa: E402


def test_scenes_tsv_schema():
    rows = warp_mod.read_scenes(os.path.join(ROOT, "tools", "debug", "scenes.tsv"))
    assert len(rows) >= 45
    names = [r["name"] for r in rows]
    assert len(names) == len(set(names)), "duplicate scene names in scenes.tsv"
    required = {
        "legal_notice", "title", "prologue", "card_ch1", "card_ch2", "card_ch3",
        "event_ch1_intro", "event_choice", "event_ch3_ending", "game_over", "credits",
        "town_alcor", "town_shop_buy", "town_guild_quest", "town_cafe_talk",
        "menu_main", "menu_status", "menu_equip", "menu_quest", "menu_gallery_monster",
        "menu_gallery_ending", "menu_option", "dungeon_slumber", "dungeon_spire",
        "battle_tutorial", "battle_command", "battle_skill", "battle_item",
    }
    assert required.issubset(set(names))


def test_save_editor_apply_edits():
    buf = bytearray(save_mod.SAVE_SIZE)
    struct.pack_into("<HhhHII", buf, 0, 2, 2, 0, 0, 600, 0xB678)
    struct.pack_into("<I", buf, save_mod.OFF_PS + 4, 1)  # Char 0 active
    struct.pack_into("<H", buf, save_mod.OFF_PS + 4 + 6, 1)
    buf[save_mod.OFF_PS + 4 + 0xA] = 1

    class Args:
        gold = 123456
        playtime = 3661
        difficulty = "hard"
        clear_count = 3
        chapter = 2
        town = 1
        unlock_all = True
        item_qty = 50
        quests = 2
        level = 55
        max_stats = True
        g = ["21=100"]
        f = ["3=7"]

    save_mod.apply_edits(buf, Args)
    info = save_mod.read_summary(bytes(buf))
    assert info["gold"] == 123456
    assert info["playtime_frames"] == 3661 * 60
    assert info["difficulty"] == 2
    assert info["clear_count"] == 3
    assert info["chapter"] == 2
    assert info["town"] == 1
    assert info["mode"] == 18
    assert info["chars"] == [(0, 0, 55, 9999, 999)]
    assert struct.unpack_from("<i", buf, save_mod.OFF_G + 21 * 4)[0] == 100
    assert struct.unpack_from("<i", buf, save_mod.OFF_F + 3 * 4)[0] == 7
    assert buf[save_mod.OFF_GS + 0x2624] == 2


def test_viewer_load_entries(tmp_path):
    from types import SimpleNamespace
    tsv_file = tmp_path / "lines.tsv"
    tsv_file.write_text("id\ttext\n0001\tHello world\n# comment\n0002\tSecond line\n", encoding="utf-8")
    args = SimpleNamespace(tsv=str(tsv_file), text=["0003:Third line"], limit=0)
    got = viewer_mod.load_entries(args)
    assert got == [("0001", "Hello world"), ("0002", "Second line"), ("0003", "Third line")]
