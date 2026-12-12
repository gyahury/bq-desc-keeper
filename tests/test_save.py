from types import SimpleNamespace

import pytest
import yaml

from bq_desc_keeper import cli
from bq_desc_keeper.bigquery import fetch_descriptions, flatten_fields, parse_table_id
from bq_desc_keeper.store import write_descriptions


def field(name, description=None, fields=()):
    return SimpleNamespace(name=name, description=description, fields=tuple(fields))


class FakeClient:
    def __init__(self, table):
        self.table = table
        self.requested = None

    def get_table(self, table_id):
        self.requested = table_id
        return self.table


FAKE_TABLE = SimpleNamespace(
    description="Orders by customer",
    schema=[
        field("customer_id", "Customer identifier"),
        field("amount"),
        field("address", "Shipping address", [field("city", "City name"), field("zip")]),
    ],
)


def test_parse_table_id():
    assert parse_table_id("p.d.t") == ("p", "d", "t")


@pytest.mark.parametrize("bad", ["p.d", "p.d.t.x", "p..t", ""])
def test_parse_table_id_rejects_other_shapes(bad):
    with pytest.raises(ValueError):
        parse_table_id(bad)


def test_flatten_fields_uses_dotted_paths_and_keeps_empty_columns():
    assert flatten_fields(FAKE_TABLE.schema) == {
        "customer_id": "Customer identifier",
        "amount": "",
        "address": "Shipping address",
        "address.city": "City name",
        "address.zip": "",
    }


def test_fetch_descriptions():
    client = FakeClient(FAKE_TABLE)
    data = fetch_descriptions("p.d.orders", client=client)
    assert client.requested == "p.d.orders"
    assert data["table"] == "p.d.orders"
    assert data["description"] == "Orders by customer"
    assert list(data["columns"])[:2] == ["customer_id", "amount"]


def test_write_descriptions_round_trip(tmp_path):
    data = fetch_descriptions("p.d.orders", client=FakeClient(FAKE_TABLE))
    data["columns"]["customer_id"] = "顧客ID"
    path = write_descriptions(data, tmp_path / "out" / "orders.yaml")
    text = path.read_text(encoding="utf-8")
    assert "顧客ID" in text
    assert yaml.safe_load(text) == data


def test_save_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        "bq_desc_keeper.bigquery.fetch_descriptions",
        lambda target: fetch_descriptions(target, client=FakeClient(FAKE_TABLE)),
    )
    out = tmp_path / "orders.yaml"
    assert cli.main(["save", "p.d.orders", "-o", str(out)]) == 0
    assert "Saved 5 columns (3 with a description)" in capsys.readouterr().out
    assert yaml.safe_load(out.read_text(encoding="utf-8"))["columns"]["address.city"] == "City name"


def test_save_command_rejects_bad_target(capsys):
    assert cli.main(["save", "only.two"]) == 2
    assert "expected project.dataset.table" in capsys.readouterr().err
