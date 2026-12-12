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
        if name == "save":
            cmd.add_argument(
                "-o",
                "--output",
                help="file to write (default: descriptions/<project.dataset.table>.yaml)",
            )
    return parser


def run_save(args: argparse.Namespace) -> int:
    from .bigquery import fetch_descriptions
    from .store import write_descriptions

    try:
        data = fetch_descriptions(args.target)
    except ValueError as e:
        print(f"bqdesckeeper save: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # credentials, not found, permission
        if type(e).__name__ == "DefaultCredentialsError":
            print(
                "bqdesckeeper save: no Google Cloud credentials found.\n"
                "Run: gcloud auth application-default login",
                file=sys.stderr,
            )
        else:
            print(f"bqdesckeeper save: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    path = write_descriptions(data, args.output)
    described = sum(1 for d in data["columns"].values() if d)
    print(f"Saved {len(data['columns'])} columns ({described} with a description) to {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "save":
        return run_save(args)
    print(f"bqdesckeeper {args.command}: not implemented yet", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
