from aurora_xai.cli import main

def test_cli_help(capsys):
    try: main(['analyze','--help'])
    except SystemExit as exc: assert exc.code==0
    assert '--input' in capsys.readouterr().out
