import pytest
from test_nup import make_nup, tlv

from nxrename import cli, config, renamer

NAMED = "Game [0400AAAAAAAA0000][BASE][v0].nup"


@pytest.fixture
def roms(monkeypatch, tmp_path):
    """A folder with one badly named game, and an empty offline TitleDB."""
    cache, folder = tmp_path / "cache", tmp_path / "roms"
    cache.mkdir()
    folder.mkdir()
    for region in config.DEFAULT_REGIONS.split(","):
        (cache / f"{region}.names-v1.json").write_text("{}")
    monkeypatch.setattr(config, "CACHE", cache)
    make_nup(folder / "a.nup", [(0x0400AAAAAAAA0000, 0, 0)], tlv(5, b"Game"))
    return folder


def test_dry_run_changes_nothing(roms, capsys):
    assert cli.main([str(roms)]) == 0
    assert [p.name for p in roms.iterdir()] == ["a.nup"]
    assert "1 to rename" in capsys.readouterr().out


def test_apply_renames_and_undo_restores(roms):
    assert cli.main([str(roms), "--apply"]) == 0
    assert (roms / NAMED).exists()
    [log] = roms.glob("rename-log-*.jsonl")
    assert cli.main(["--undo", str(log)]) == 0
    assert (roms / "a.nup").exists()


def test_failed_rename_sets_the_exit_code(roms, monkeypatch):
    def fail(*_):
        raise OSError("disk error")

    monkeypatch.setattr(renamer, "rename", fail)
    assert cli.main([str(roms), "--apply"]) == 1
