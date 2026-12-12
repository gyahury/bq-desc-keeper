"""Read and write descriptions in BigQuery."""
from __future__ import annotations

from typing import Any

TABLE = "(table)"


def parse_target(target: str) -> tuple[str, str, str | None]:
    """Split ``project.dataset`` or ``project.dataset.table``."""
    parts = target.split(".")
    if len(parts) not in (2, 3) or not all(parts):
        raise ValueError(f"expected project.dataset or project.dataset.table, got: {target!r}")
    return parts[0], parts[1], parts[2] if len(parts) == 3 else None


def parse_table_id(target: str) -> tuple[str, str, str]:
    """Split ``project.dataset.table`` into its three parts."""
    parts = target.split(".")
    if len(parts) != 3 or not all(parts):
        raise ValueError(f"expected project.dataset.table, got: {target!r}")
    return parts[0], parts[1], parts[2]


def _client(project: str, client: Any = None) -> Any:
    if client is not None:
        return client
    from google.cloud import bigquery

    return bigquery.Client(project=project)


def flatten_fields(fields: Any, prefix: str = "") -> dict[str, str]:
    """Return ``{column path: description}`` for a schema.

    Nested fields (RECORD/STRUCT) are written as dotted paths such as
    ``address.city``. A column without a description gets an empty string,
    so the saved file lists every column.
    """
    columns: dict[str, str] = {}
    for field in fields:
        path = f"{prefix}{field.name}"
        columns[path] = field.description or ""
        if getattr(field, "fields", None):
            columns.update(flatten_fields(field.fields, prefix=f"{path}."))
    return columns


def fetch_descriptions(target: str, client: Any = None) -> dict[str, Any]:
    """Read the table (or view) description and its column descriptions."""
    project, dataset, table = parse_table_id(target)
    tbl = _client(project, client).get_table(f"{project}.{dataset}.{table}")
    return {
        "table": f"{project}.{dataset}.{table}",
        "description": tbl.description or "",
        "columns": flatten_fields(tbl.schema),
    }


def plan_schema_update(
    schema: list[dict[str, Any]], columns: dict[str, str], prefix: str = ""
) -> tuple[list[dict[str, Any]], list[tuple[str, str, str]]]:
    """Return a copy of ``schema`` with descriptions from ``columns`` filled in.

    ``schema`` is the API representation of a table schema (a list of field
    dicts). Columns are matched by dotted path, ignoring case, because
    BigQuery column names are case-insensitive. An empty description in
    ``columns`` is skipped, so a saved file never clears a description.
    The second value lists the changes as ``(path, old, new)``.
    """
    if not prefix:
        columns = {path.lower(): desc for path, desc in columns.items()}
    updated: list[dict[str, Any]] = []
    changes: list[tuple[str, str, str]] = []
    for field in schema:
        new_field = dict(field)
        path = f"{prefix}{field['name']}"
        old = field.get("description") or ""
        new = columns.get(path.lower()) or ""
        if new and new != old:
            new_field["description"] = new
            changes.append((path, old, new))
        if field.get("fields"):
            new_field["fields"], nested = plan_schema_update(
                field["fields"], columns, prefix=f"{path}."
            )
            changes.extend(nested)
        updated.append(new_field)
    return updated, changes


def schema_paths(schema: list[dict[str, Any]], prefix: str = "") -> set[str]:
    paths: set[str] = set()
    for field in schema:
        path = f"{prefix}{field['name']}"
        paths.add(path)
        paths |= schema_paths(field.get("fields") or [], prefix=f"{path}.")
    return paths


def missing_descriptions(schema: list[dict[str, Any]], prefix: str = "") -> list[str]:
    """Return the paths of the columns that have no description, in schema order."""
    missing: list[str] = []
    for field in schema:
        path = f"{prefix}{field['name']}"
        if not field.get("description"):
            missing.append(path)
        missing.extend(missing_descriptions(field.get("fields") or [], prefix=f"{path}."))
    return missing


def apply_descriptions(
    target: str,
    data: dict[str, Any],
    dry_run: bool = False,
    columns_only: bool = False,
    strict: bool = False,
    client: Any = None,
) -> dict[str, Any]:
    """Put saved descriptions on a table or view.

    Returns a dict with:

    - ``changes``: ``[(path, old, new), ...]``; the table description is
      reported under the path ``(table)``
    - ``not_found``: columns in the file that are not in the table
    - ``missing``: columns that still have no description afterwards
    - ``blocked``: true when ``strict`` stopped the update

    Nothing is written when ``dry_run`` is true, when there is nothing to
    change, or when ``strict`` is true and ``not_found`` is not empty.
    With ``columns_only`` the table description is left alone.
    """
    from google.cloud import bigquery

    project, dataset, table = parse_table_id(target)
    client = _client(project, client)
    tbl = client.get_table(f"{project}.{dataset}.{table}")

    columns = data.get("columns") or {}
    schema = [f.to_api_repr() for f in tbl.schema]
    new_schema, changes = plan_schema_update(schema, columns)
    known = {path.lower() for path in schema_paths(schema)}
    not_found = [path for path, desc in columns.items() if desc and path.lower() not in known]

    old_desc = tbl.description or ""
    new_desc = "" if columns_only else (data.get("description") or "")
    table_changed = bool(new_desc) and new_desc != old_desc
    blocked = strict and bool(not_found)

    if not dry_run and not blocked and (changes or table_changed):
        fields = []
        if changes:
            tbl.schema = [bigquery.SchemaField.from_api_repr(f) for f in new_schema]
            fields.append("schema")
        if table_changed:
            tbl.description = new_desc
            fields.append("description")
        client.update_table(tbl, fields)

    if table_changed:
        changes = [(TABLE, old_desc, new_desc)] + changes
    return {
        "changes": changes,
        "not_found": not_found,
        "missing": missing_descriptions(new_schema),
        "blocked": blocked,
    }


def find_missing(target: str, client: Any = None) -> dict[str, Any]:
    """List what has no description in a table, or in every table of a dataset.

    Returns ``{"tables": number of tables checked, "missing": {table id: entry}}``
    where each entry is a dict with:

    - ``columns``: paths of the columns without a description
    - ``total``: number of columns in the table
    - ``table_description``: true when the table itself has no description

    Tables with nothing missing are left out of ``missing``.
    """
    project, dataset, table = parse_target(target)
    client = _client(project, client)
    if table:
        table_ids = [f"{project}.{dataset}.{table}"]
    else:
        table_ids = sorted(
            f"{project}.{dataset}.{item.table_id}"
            for item in client.list_tables(f"{project}.{dataset}")
        )
    missing: dict[str, dict[str, Any]] = {}
    for table_id in table_ids:
        tbl = client.get_table(table_id)
        columns = flatten_fields(tbl.schema)
        paths = [path for path, desc in columns.items() if not desc]
        no_table_description = not tbl.description
        if paths or no_table_description:
            missing[table_id] = {
                "columns": paths,
                "total": len(columns),
                "table_description": no_table_description,
            }
    return {"tables": len(table_ids), "missing": missing}
