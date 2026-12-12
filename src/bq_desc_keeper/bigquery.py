"""Read descriptions from BigQuery."""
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
