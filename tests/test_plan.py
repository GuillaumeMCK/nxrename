from test_nup import make_nup, tlv

from nxrename.renamer import Namer, make_plan

NAMED = "Game [0400AAAAAAAA0000][BASE][v0].nup"


def game(path, name=b"Game"):
    return make_nup(path, [(0x0400AAAAAAAA0000, 0, 0)], tlv(5, name))


def test_name_source_is_reported(tmp_path):
    path = game(tmp_path / "a.nup")
    [stored] = make_plan([path], Namer({}))
    [official] = make_plan([path], Namer({"0400AAAAAAAA0000": "Official"}))
    assert (stored.target.name, stored.from_file) == (NAMED, True)
    assert (official.target.name.split(" [")[0], official.from_file) == ("Official", False)


def test_second_file_with_the_same_target_is_skipped(tmp_path):
    first, second = make_plan([game(tmp_path / "a.nup"), game(tmp_path / "b.nup")], Namer({}))
    assert not first.error
    assert "same Title ID and version as a.nup" in second.error


def test_existing_target_is_skipped_unless_it_will_be_deleted(tmp_path):
    path, existing = game(tmp_path / "a.nup"), game(tmp_path / NAMED)
    [blocked] = make_plan([path], Namer({}))
    [free] = make_plan([path], Namer({}), doomed={existing})
    assert blocked.error and not free.error


def test_unreadable_file_needs_the_fallback_and_is_marked(tmp_path):
    path = tmp_path / "x [0400AAAAAAAA0000].nup"
    path.write_bytes(b"junk")
    db = {"0400AAAAAAAA0000": "Game"}
    [skipped] = make_plan([path], Namer(db))
    [guessed] = make_plan([path], Namer(db, filename_fallback=True))
    assert skipped.error
    assert (guessed.target.name, guessed.verified) == (NAMED, False)
