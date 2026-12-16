from nxrename import renamer
from nxrename.dedupe import find_identical

GOOD = "Game [0100AAAAAAAA0000][BASE][v0].nsp"


def files(tmp_path, **contents):
    out = []
    for name, data in contents.items():
        path = tmp_path / (GOOD if name == "good" else f"{name}.nsp")
        path.write_bytes(data)
        out.append(path)
    return out


def test_keeps_the_well_named_copy(tmp_path):
    a, good = files(tmp_path, a=b"same", good=b"same")
    assert find_identical([a, good]) == [(a, good)]


def test_prefers_the_current_tag_style_over_the_old_one(tmp_path):
    old = tmp_path / "Game [0100AAAAAAAA0000][BASE][v0][+1D].nsp"
    new = tmp_path / "Game [0100AAAAAAAA0000][BASE][v0][+1 DLC].nsp"
    for path in (old, new):
        path.write_bytes(b"same")
    assert find_identical([old, new]) == [(old, new)]


def test_same_size_but_different_content_is_kept(tmp_path):
    assert find_identical(files(tmp_path, a=b"1111", b=b"2222")) == []


def test_apply_deletes_one_copy_and_undo_survives_it(tmp_path):
    a, good = files(tmp_path, a=b"same", good=b"same")
    log, deleted, renamed, failed = renamer.apply_plan([], tmp_path, [(a, good)])
    assert (deleted, renamed, failed, a.exists(), good.exists()) == (1, 0, 0, False, True)
    assert renamer.undo(log) == 0
