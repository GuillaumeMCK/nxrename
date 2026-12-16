from nxrename import output


def test_only_differences_are_coloured(monkeypatch):
    monkeypatch.setattr(output, "use_color", lambda: True)
    old, new = output.highlight("Game [AA] [1.0].nup", "Game [AA][BASE].nup")
    assert old == "Game [AA]\033[31m [1.0]\033[0m.nup"
    assert new == "Game [AA]\033[32m[BASE]\033[0m.nup"


def test_plain_output_when_not_a_terminal(capsys):
    output.show_rename("a.nup", "b.nup", from_file=True, warning="careful")
    assert capsys.readouterr().out == "old  a.nup\nnew  b.nup *\n     careful\n\n"
