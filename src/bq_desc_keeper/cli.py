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
        if name == "apply":
            cmd.add_argument(
                "-f",
                "--file",
                help="file to read (default: descriptions/<project.dataset.table>.yaml)",
            )
            cmd.add_argument(
                "--dry-run",
                action="store_true",
                help="show what would change without writing anything",
            )
    return parser


def report_error(command: str, e: Exception) -> int:
    if isinstance(e, (ValueError, FileNotFoundError)):
        print(f"bqdesckeeper {command}: {e}", file=sys.stderr)
        return 2
    if type(e).__name__ == "DefaultCredentialsError":
        print(
            f"bqdesckeeper {command}: no Google Cloud credentials found.\n"
            "Run: gcloud auth application-default login",
            file=sys.stderr,
        )
    else:  # not found, permission, network
        print(f"bqdesckeeper {command}: {type(e).__name__}: {e}", file=sys.stderr)
    return 1


def run_save(args: argparse.Namespace) -> int:
    from .bigquery import fetch_descriptions
    from .store import write_descriptions

    try:
        data = fetch_descriptions(args.target)
    except Exception as e:
        return report_error("save", e)
    path = write_descriptions(data, args.output)
    described = sum(1 for d in data["columns"].values() if d)
    print(f"Saved {len(data['columns'])} columns ({described} with a description) to {path}")
    return 0


def run_apply(args: argparse.Namespace) -> int:
    from .bigquery import apply_descriptions, parse_table_id
    from .store import default_path, read_descriptions

    try:
        parse_table_id(args.target)
        path = args.file or default_path(args.target)
        data = read_descriptions(path)
        result = apply_descriptions(args.target, data, dry_run=args.dry_run)
    except Exception as e:
        return report_error("apply", e)

    print(args.target)
    for column, old, new in result["changes"]:
        print(f"  ~ {column}: {old!r} -> {new!r}")
    for column in result["not_found"]:
        print(f"  ? {column}: not in the table, skipped")
    count = len(result["changes"])
    if count == 0:
        print("Nothing to update.")
    elif args.dry_run:
        print(f"Dry run: {count} description(s) would be updated. Nothing was changed.")
    else:
        print(f"Updated {count} description(s).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "save":
        return run_save(args)
    if args.command == "apply":
        return run_apply(args)
    print(f"bqdesckeeper {args.command}: not implemented yet", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
