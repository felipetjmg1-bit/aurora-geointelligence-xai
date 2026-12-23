import pytest

from aurora_xai.cli import main


def test_cli_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["analyze", "--help"])
    assert exc.value.code == 0
    output = capsys.readouterr().out
    assert "--input" in output
    assert "--resolution" not in output


def test_cli_rejects_unapplied_resolution_option():
    with pytest.raises(SystemExit) as exc:
        main([
            "analyze",
            "--input", "scene.tif",
            "--output", "report.json",
            "--resolution", "30",
        ])
    assert exc.value.code == 2
