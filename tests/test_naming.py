from nxrename.naming import build_name, clean
from nxrename.titledb import pick_names

DB = {"0100AAAAAAAA0000": "Some Game™: Deluxe", "0100AAAAAAAA1001": "Extra Levels"}


def item(tid, kind, version=0):
    return {"id": tid, "type": kind, "version": version, "app": "0100AAAAAAAA0000"}


def test_clean_removes_symbols_and_illegal_characters():
    assert clean('A™: B? "C"') == "A - B C"


def test_base_and_update_use_game_name():
    name = build_name([item("0100AAAAAAAA0800", "UPD", 65536)], DB, ".NSP")
    assert name == "Some Game - Deluxe [0100AAAAAAAA0800][UPD][v65536].nsp"


def test_dlc_is_prefixed_with_game_name():
    name = build_name([item("0100AAAAAAAA1001", "DLC")], DB, ".nsp")
    assert name.startswith("Some Game - Deluxe - Extra Levels [")


def test_bundle_is_tagged():
    items = [item("0100AAAAAAAA0800", "UPD"), item("0100AAAAAAAA0000", "BASE")]
    assert build_name(items, DB, ".xci").endswith("[BASE][v0][+1U].xci")


def test_original_name_beats_switch_2_edition():
    entries = [{"id": "01", "name": "Game – Nintendo Switch™ 2 Edition"},
               {"id": "01", "name": "Game"}]
    assert pick_names(entries) == {"01": "Game"}
