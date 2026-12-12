"""Read and write descriptions in BigQuery."""
from __future__ import annotations

from typing import Any


def parse_table_id(target: str) -> tuple[str, str, str]:
    """Split ``project.dataset.table`` into its three parts."""
    parts = target.split(".")
    if len(parts) != 3 or not all(parts):
        raise ValueError(f"expected project.dataset.table, got: {target!r}")
    return parts[0], parts[1], parts[2]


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
    if client is None:
        from google.cloud import bigquery

        client = bigquery.Client(project=project)
    tbl = client.get_table(f"{project}.{dataset}.{table}")
    return {
        "table": f"{project}.{dataset}.{table}",
        "description": tbl.description or "",
        "columns": flatten_fields(tbl.schema),
    }


TABLE = "(table)"


def plan_schema_update(
    schema: list[dict[str, Any]], columns: dict[str, str], prefix: str = ""
) -> tuple[list[dict[str, Any]], list[tuple[str, str, str]]]:
    """Return a copy of ``schema`` with descriptions from ``columns`` filled in.

    ``schema`` is the API representation of a table schema (a list of field
    dicts). Columns are matched by dotted path. An empty description in
    ``columns`` is skipped, so a saved file never clears a description.
    The second value lists the changes as ``(path, old, new)``.
    """
    updated: list[dict[str, Any]] = []
    changes: list[tuple[str, str, str]] = []
    for field in schema:
        new_field = dict(field)
        path = f"{prefix}{field['name']}"
        old = field.get("description") or ""
        new = columns.get(path) or ""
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


def apply_descriptions(
    target: str, data: dict[str, Any], dry_run: bool = False, client: Any = None
) -> dict[str, Any]:
    """Put saved descriptions on a table or view.

    Returns ``{"changes": [(path, old, new), ...], "not_found": [path, ...]}``.
    The table description is reported under the path ``(table)``.
    Nothing is written when ``dry_run`` is true or there is nothing to change.
    """
    from google.cloud import bigquery

    project, dataset, table = parse_table_id(target)
    if client is None:
        client = bigquery.Client(project=project)
    tbl = client.get_table(f"{project}.{dataset}.{table}")

    columns = data.get("columns") or {}
    schema = [f.to_api_repr() for f in tbl.schema]
    new_schema, changes = plan_schema_update(schema, columns)
    known = schema_paths(schema)
    not_found = [path for path, desc in columns.items() if desc and path not in known]

    old_desc = tbl.description or ""
    new_desc = data.get("description") or ""
    table_changed = bool(new_desc) and new_desc != old_desc

    if not dry_run and (changes or table_changed):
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
    return {"changes": changes, "not_found": not_found}
