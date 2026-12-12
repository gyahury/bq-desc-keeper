import pytest

from bq_desc_keeper import __version__
from bq_desc_keeper.cli import COMMANDS, RUNNERS, build_parser, main


def test_no_command_prints_help(capsys):
    assert main([]) == 0
    assert "bqdesckeeper" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_every_command_has_a_runner():
    assert set(RUNNERS) == set(COMMANDS)


@pytest.mark.parametrize("command", ["save", "apply", "check"])
def test_commands_parse_target(command):
    args = build_parser().parse_args([command, "my_project.my_dataset.my_table"])
    assert args.command == command
    assert args.target == "my_project.my_dataset.my_table"


def test_whoami(capsys):
    assert main(["whoami"]) == 0
    out = capsys.readouterr().out
    assert "tester@example.com (user)" in out
    assert "/fake/application_default_credentials.json" in out
    assert "my_project" in out
