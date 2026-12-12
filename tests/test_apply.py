from types import SimpleNamespace

import pytest
import yaml
from google.cloud import bigquery as bq

from bq_desc_keeper import cli
from bq_desc_keeper.bigquery import TABLE, apply_descriptions, plan_schema_update, schema_paths
from bq_desc_keeper.store import read_descriptions


def make_table(description=None):
    return SimpleNamespace(
        description=description,
        schema=[
            bq.SchemaField("customer_id", "INT64"),
            bq.SchemaField("amount", "NUMERIC", description="Old amount text"),
            bq.SchemaField(
                "address",
                "RECORD",
                fields=[bq.SchemaField("city", "STRING"), bq.SchemaField("zip", "STRING")],
            ),
        ],
    )


class FakeClient:
    def __init__(self, table):
        self.table = table
        self.updated = None

    def get_table(self, table_id):
        return self.table

    def update_table(self, table, fields):
        self.updated = (table, fields)
        return table


SAVED = {
    "table": "p.d.orders",
    "description": "Orders by customer",
    "columns": {
        "customer_id": "Customer identifier",
        "amount": "Order amount",
        "address": "",
        "address.city": "City name",
        "gone": "Column that no longer exists",
    },
}

SCHEMA = [
    {"name": "a", "type": "STRING", "description": "keep"},
    {"name": "b", "type": "RECORD", "fields": [{"name": "c", "type": "STRING"}]},
]


def test_plan_fills_matching_columns_and_reports_changes():
    new, changes = plan_schema_update(SCHEMA, {"a": "new a", "b.c": "nested"})
    assert new[0]["description"] == "new a"
    assert new[1]["fields"][0]["description"] == "nested"
    assert changes == [("a", "keep", "new a"), ("b.c", "", "nested")]
    assert SCHEMA[0]["description"] == "keep"  # input is not modified


def test_plan_skips_empty_and_unchanged_descriptions():
    new, changes = plan_schema_update(SCHEMA, {"a": "", "b": "", "b.c": ""})
    assert changes == []
    assert new[0]["description"] == "keep"
    _, changes = plan_schema_update(SCHEMA, {"a": "keep"})
    assert changes == []


def test_schema_paths():
    assert schema_paths(SCHEMA) == {"a", "b", "b.c"}


def test_apply_updates_schema_and_table_description():
    client = FakeClient(make_table())
    result = apply_descriptions("p.d.orders", SAVED, client=client)
    assert result["changes"] == [
        (TABLE, "", "Orders by customer"),
        ("customer_id", "", "Customer identifier"),
        ("amount", "Old amount text", "Order amount"),
        ("address.city", "", "City name"),
    ]
    assert result["not_found"] == ["gone"]
    table, fields = client.updated
    assert fields == ["schema", "description"]
    by_name = {f.name: f for f in table.schema}
    assert by_name["customer_id"].description == "Customer identifier"
    assert by_name["address"].fields[0].description == "City name"
    assert by_name["address"].fields[1].description is None
    assert table.description == "Orders by customer"


def test_apply_dry_run_writes_nothing():
    client = FakeClient(make_table())
    result = apply_descriptions("p.d.orders", SAVED, dry_run=True, client=client)
    assert len(result["changes"]) == 4
    assert client.updated is None


def test_apply_with_nothing_to_change_writes_nothing():
    client = FakeClient(make_table(description="Orders by customer"))
    data = {"description": "Orders by customer", "columns": {"amount": "Old amount text"}}
    assert apply_descriptions("p.d.orders", data, client=client)["changes"] == []
    assert client.updated is None


def test_apply_matches_columns_ignoring_case():
    client = FakeClient(make_table())
    data = {"columns": {"CUSTOMER_ID": "Customer identifier", "Address.City": "City name"}}
    result = apply_descriptions("p.d.orders", data, client=client)
    assert [c[0] for c in result["changes"]] == ["customer_id", "address.city"]
    assert result["not_found"] == []


def test_apply_reports_columns_still_missing():
    client = FakeClient(make_table())
    data = {"columns": {"customer_id": "Customer identifier"}}
    result = apply_descriptions("p.d.orders", data, client=client)
    assert result["missing"] == ["address", "address.city", "address.zip"]


def test_apply_columns_only_leaves_table_description():
    client = FakeClient(make_table(description="View text"))
    result = apply_descriptions("p.d.orders", SAVED, columns_only=True, client=client)
    assert all(c[0] != TABLE for c in result["changes"])
    table, fields = client.updated
    assert fields == ["schema"]
    assert table.description == "View text"


def test_apply_strict_changes_nothing_when_a_column_is_not_found():
    client = FakeClient(make_table())
    result = apply_descriptions("p.d.orders", SAVED, strict=True, client=client)
    assert result["blocked"] is True
    assert result["not_found"] == ["gone"]
    assert client.updated is None


def test_apply_strict_writes_when_everything_matches():
    client = FakeClient(make_table())
    data = {"columns": {"customer_id": "Customer identifier"}}
    result = apply_descriptions("p.d.orders", data, strict=True, client=client)
    assert result["blocked"] is False
    assert client.updated is not None


def test_read_descriptions_rejects_other_files(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read_descriptions(path)


def test_apply_command(tmp_path, monkeypatch, capsys):
    client = FakeClient(make_table())
    monkeypatch.setattr(
        "bq_desc_keeper.bigquery.apply_descriptions",
        lambda target, data, **options: apply_descriptions(
            target, data, client=client, **options
        ),
    )
    path = tmp_path / "orders.yaml"
    path.write_text(yaml.safe_dump(SAVED, sort_keys=False), encoding="utf-8")

    assert cli.main(["apply", "p.d.orders", "-f", str(path), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "~ customer_id: '' -> 'Customer identifier'" in out
    assert "? gone: not in the table, skipped" in out
    assert "Dry run: 4 description(s) would be updated" in out
    assert client.updated is None

    assert cli.main(["apply", "p.d.orders", "-f", str(path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Account: tester@example.com (user)\n")
    assert "Updated 4 description(s)." in out
    assert "2 column(s) still have no description: address, address.zip" in out
    assert client.updated is not None


def test_apply_command_strict_fails(tmp_path, monkeypatch, capsys):
    client = FakeClient(make_table())
    monkeypatch.setattr(
        "bq_desc_keeper.bigquery.apply_descriptions",
        lambda target, data, **options: apply_descriptions(
            target, data, client=client, **options
        ),
    )
    path = tmp_path / "orders.yaml"
    path.write_text(yaml.safe_dump(SAVED, sort_keys=False), encoding="utf-8")
    assert cli.main(["apply", "p.d.orders", "-f", str(path), "--strict"]) == 1
    assert "Strict mode: 1 column(s) in the file are not in the table." in capsys.readouterr().out
    assert client.updated is None


def test_apply_command_missing_file(tmp_path, capsys):
    assert cli.main(["apply", "p.d.orders", "-f", str(tmp_path / "none.yaml")]) == 2
    assert "none.yaml" in capsys.readouterr().err
