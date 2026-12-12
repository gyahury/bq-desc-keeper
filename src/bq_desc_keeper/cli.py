"""Command-line interface for bq-desc-keeper."""
from __future__ import annotations

import argparse
import sys

from . import __version__

COMMANDS = {
    "save": "Save the column descriptions of a table or view to a file",
    "apply": "Apply saved column descriptions to a table or view",
    "check": "List columns that have no description",
    "whoami": "Show which Google Cloud account and credentials will be used",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bqdesckeeper",
        description="Keep BigQuery column descriptions when a table or view is recreated.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    save = sub.add_parser("save", help=COMMANDS["save"], description=COMMANDS["save"])
    save.add_argument("target", help="project.dataset.table")
    save.add_argument(
        "-o",
        "--output",
        help="file to write (default: descriptions/<project.dataset.table>.yaml)",
    )

    apply = sub.add_parser("apply", help=COMMANDS["apply"], description=COMMANDS["apply"])
    apply.add_argument("target", help="project.dataset.table")
    apply.add_argument(
        "-f",
        "--file",
        help="file to read (default: descriptions/<project.dataset.table>.yaml)",
    )
    apply.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would change without writing anything",
    )
    apply.add_argument(
        "--columns-only",
        action="store_true",
        help="apply column descriptions only and leave the table description alone",
    )
    apply.add_argument(
        "--strict",
        action="store_true",
        help="change nothing and fail if a column in the file is not in the table",
    )

    check = sub.add_parser("check", help=COMMANDS["check"], description=COMMANDS["check"])
    check.add_argument("target", help="project.dataset.table, or project.dataset for every table")

    sub.add_parser("whoami", help=COMMANDS["whoami"], description=COMMANDS["whoami"])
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


def format_account(info: dict) -> str:
    return f"{info.get('account') or 'unknown'} ({info.get('kind')})"


def print_account() -> None:
    """Print the account in use before a command that writes. Best effort."""
    from . import auth

    try:
        print(f"Account: {format_account(auth.describe_credentials())}")
    except Exception:
        pass  # the command itself reports credential problems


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
        print_account()
        result = apply_descriptions(
            args.target,
            data,
            dry_run=args.dry_run,
            columns_only=args.columns_only,
            strict=args.strict,
        )
    except Exception as e:
        return report_error("apply", e)

    print(args.target)
    for column, old, new in result["changes"]:
        print(f"  ~ {column}: {old!r} -> {new!r}")
    for column in result["not_found"]:
        print(f"  ? {column}: not in the table, skipped")

    count = len(result["changes"])
    if result["blocked"]:
        print(
            f"Strict mode: {len(result['not_found'])} column(s) in the file are not in the table."
            " Nothing was changed."
        )
        return 1
    if count == 0:
        print("Nothing to update.")
    elif args.dry_run:
        print(f"Dry run: {count} description(s) would be updated. Nothing was changed.")
    else:
        print(f"Updated {count} description(s).")
    if result["missing"]:
        print(
            f"{len(result['missing'])} column(s) still have no description: "
            + ", ".join(result["missing"])
        )
    return 0


def run_check(args: argparse.Namespace) -> int:
    from .bigquery import find_missing

    try:
        result = find_missing(args.target)
    except Exception as e:
        return report_error("check", e)
    missing = result["missing"]
    if not missing:
        print(f"Checked {result['tables']} table(s). Every column has a description.")
        return 0

    print("Columns without a description:")
    for table_id, entry in missing.items():
        print()
        print(f"{table_id} ({len(entry['columns'])} of {entry['total']} columns)")
        for column in entry["columns"]:
            print(f"  - {column}")
        if entry["table_description"]:
            print("  - (table description is missing)")
    print()

    total = sum(len(entry["columns"]) for entry in missing.values())
    with_columns = sum(1 for entry in missing.values() if entry["columns"])
    summary = (
        f"{total} column(s) without a description in {with_columns}"
        f" of {result['tables']} table(s)."
    )
    no_table_description = sum(1 for entry in missing.values() if entry["table_description"])
    if no_table_description:
        summary += f" {no_table_description} table description(s) missing."
    print(summary)
    return 1


def run_whoami(args: argparse.Namespace) -> int:
    from . import auth

    try:
        info = auth.describe_credentials()
    except Exception as e:
        return report_error("whoami", e)
    print(f"Account:      {format_account(info)}")
    print(f"Credentials:  {info['source']}")
    print(f"Project:      {info['project'] or 'not set'}")
    return 0


RUNNERS = {"save": run_save, "apply": run_apply, "check": run_check, "whoami": run_whoami}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    return RUNNERS[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
