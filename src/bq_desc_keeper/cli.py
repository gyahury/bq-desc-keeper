"""Command-line interface for bq-desc-keeper."""
from __future__ import annotations

import argparse
import sys

from . import __version__

COMMANDS = {
    "save": "Save the column descriptions of a table or view to a file",
    "apply": "Apply saved column descriptions to a table or view",
    "check": "List columns that have no description",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bqdesckeeper",
        description="Keep BigQuery column descriptions when a table or view is recreated.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    for name, help_text in COMMANDS.items():
        cmd = sub.add_parser(name, help=help_text, description=help_text)
        cmd.add_argument(
            "target",
            help="project.dataset.table (or project.dataset for 'check')",
        )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    print(f"bqdesckeeper {args.command}: not implemented yet", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
