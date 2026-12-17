import io
import struct
import zlib
from pathlib import Path

import pytest

from nxrename import renamer
from nxrename.containers import list_files
from nxrename.metadata import guess_from_filename, parse_cnmt, parse_nacp


def pfs0(name, data):
    names = name.encode() + b"\0"
    return (b"PFS0" + struct.pack("<II4x", 1, len(names))
            + struct.pack("<QQI4x", 0, len(data), 0) + names + data)


def test_reads_pfs0_table():
    blob = pfs0("a.cnmt.nca", b"xyz")
    [(name, offset, size)] = list_files(io.BytesIO(blob))
    assert (name, blob[offset:offset + size]) == ("a.cnmt.nca", b"xyz")


def test_junk_is_rejected():
    with pytest.raises(ValueError):
        list_files(io.BytesIO(b"junk" * 100))


def test_update_cnmt_points_at_base_game():
    data = bytearray(0x30)
    struct.pack_into("<QIB", data, 0, 0x0100AAAAAAAA0800, 65536, 0x81)
    struct.pack_into("<Q", data, 0x20, 0x0100AAAAAAAA0000)
    assert parse_cnmt(bytes(data))["app"] == "0100AAAAAAAA0000"


def test_filename_fallback_needs_a_version_for_updates(tmp_path):
    with pytest.raises(ValueError):
        guess_from_filename(tmp_path / "0100152000022800.nsp")


@pytest.mark.parametrize("name, kind, app", [
    ("G [0100AAAAAAAA0800][v65536].nsp", "UPD", "0100AAAAAAAA0000"),
    ("G [0100AAAAAAAA1001][v0].nsp", "DLC", "0100AAAAAAAA0000"),
    ("G [0400AAAAAAAA0000].nup", "BASE", "0400AAAAAAAA0000"),
    ("G [0400AAAAAAAA0001][BASE][v65536].nup", "BASE", "0400AAAAAAAA0001"),
    ("G [0400AAAAAAAA0000][UPD][v65536].nup", "UPD", "0400AAAAAAAA0000"),
    ("G [0400AAAAAAAA0800][v65536].nup", "UPD", "0400AAAAAAAA0000"),
    ("G [0400AAAAAAAA1001][v0].nup", "DLC", "0400AAAAAAAA0000"),
])
def test_filename_fallback_types(tmp_path, name, kind, app):
    [item] = guess_from_filename(tmp_path / name)
    assert (item["type"], item["app"]) == (kind, app)


def test_filename_fallback_keeps_the_display_version(tmp_path):
    [item] = guess_from_filename(tmp_path / "G [0400AAAAAAAA0000][1.1.10][BASE][v0].nup")
    assert item["display"] == "1.1.10"


def test_filename_fallback_leaves_bundles_alone(tmp_path):
    with pytest.raises(ValueError, match="bundle"):
        guess_from_filename(tmp_path / "G [0400AAAAAAAA0000][BASE][v0][+1 DLC].nup")


def test_filename_fallback_refuses_unclear_switch_2_names(tmp_path):
    with pytest.raises(ValueError, match="game or an update"):
        guess_from_filename(tmp_path / "G [0400AAAAAAAA0000][v65536].nup")


def test_apply_then_undo(tmp_path):
    source, target = tmp_path / "a.nsp", tmp_path / "b.nsp"
    source.write_bytes(b"1")
    log, _, done, failed = renamer.apply_plan([(source, target)], tmp_path)
    assert (done, failed, target.exists()) == (1, 0, True)
    assert renamer.undo(log) == 0 and source.exists()


def test_never_overwrites(tmp_path):
    (tmp_path / "a.nsp").write_bytes(b"1")
    (tmp_path / "b.nsp").write_bytes(b"2")
    with pytest.raises(FileExistsError):
        renamer.rename(tmp_path / "a.nsp", tmp_path / "b.nsp")


def test_reads_english_title_from_nacp_plain_or_compressed():
    table = bytearray(0x3000)
    table[0x300:0x307] = b"My Game"  # British entry only
    plain = bytes(table) + bytes(0x1000)
    assert parse_nacp(plain) == "My Game"

    deflate = zlib.compressobj(wbits=-15)
    packed = deflate.compress(bytes(table)) + deflate.flush()
    data = bytearray(0x4000)
    data[:2 + len(packed)] = struct.pack("<H", len(packed)) + packed
    data[0x3215] = 1
    assert parse_nacp(bytes(data)) == "My Game"


def test_undo_renames_a_symlink_and_not_its_target(tmp_path):
    real, link = tmp_path / "real.bin", tmp_path / "old.nsp"
    real.write_bytes(b"1")
    link.symlink_to(real)
    log, *_ = renamer.apply_plan([(link, tmp_path / "new.nsp")], tmp_path)
    assert renamer.undo(log) == 0
    assert real.exists() and link.is_symlink() and link.exists()


def test_failed_case_only_rename_restores_the_name(tmp_path, monkeypatch):
    source = tmp_path / "GAME.nsp"
    source.write_bytes(b"1")
    real_rename = Path.rename

    def fail_on_target(self, target):
        if Path(target).name == "game.nsp":
            raise OSError("disk error")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", fail_on_target)
    with pytest.raises(OSError, match="disk error"):
        renamer.rename(source, tmp_path / "game.nsp")
    assert [p.name for p in tmp_path.iterdir()] == ["GAME.nsp"]


def test_undo_skips_damaged_lines(tmp_path):
    source, target = tmp_path / "a.nsp", tmp_path / "b.nsp"
    source.write_bytes(b"1")
    log, *_ = renamer.apply_plan([(source, target)], tmp_path)
    with open(log, "a", encoding="utf-8") as f:
        f.write('["/cut/off')
    assert renamer.undo(log) == 1  # reported, but the rest is still restored
    assert source.exists()


def test_undo_reports_a_missing_log(tmp_path):
    assert renamer.undo(tmp_path / "missing.jsonl") == 1
