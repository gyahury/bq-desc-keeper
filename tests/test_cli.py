import pytest

from bq_desc_keeper import __version__
from bq_desc_keeper.cli import COMMANDS, build_parser, main

NOT_IMPLEMENTED = sorted(set(COMMANDS) - {"save", "apply"})


def test_no_command_prints_help(capsys):
    assert main([]) == 0
    assert "bqdesckeeper" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_commands_parse_target(command):
    args = build_parser().parse_args([command, "my_project.my_dataset.my_table"])
    assert args.command == command
    assert args.target == "my_project.my_dataset.my_table"


@pytest.mark.parametrize("command", NOT_IMPLEMENTED)
def test_commands_are_not_implemented_yet(command, capsys):
    assert main([command, "my_project.my_dataset.my_table"]) == 1
    assert "not implemented yet" in capsys.readouterr().err
