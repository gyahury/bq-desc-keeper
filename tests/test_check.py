from types import SimpleNamespace

import pytest

from bq_desc_keeper import cli
from bq_desc_keeper.bigquery import find_missing, parse_target


def field(name, description=None, fields=()):
    return SimpleNamespace(name=name, description=description, fields=tuple(fields))


TABLES = {
    "p.d.orders": [field("id", "Order id"), field("amount"), field("addr", "A", [field("zip")])],
    "p.d.users": [field("id", "User id")],
    "p.d.v_orders": [field("id"), field("amount")],
}


class FakeClient:
    def list_tables(self, dataset):
        assert dataset == "p.d"
        return [SimpleNamespace(table_id=t.split(".")[-1]) for t in TABLES]

    def get_table(self, table_id):
        return SimpleNamespace(schema=TABLES[table_id], description="")


def test_parse_target():
    assert parse_target("p.d") == ("p", "d", None)
    assert parse_target("p.d.t") == ("p", "d", "t")
    with pytest.raises(ValueError):
        parse_target("p")


def test_find_missing_in_one_table():
    assert find_missing("p.d.orders", client=FakeClient()) == {
        "tables": 1,
        "missing": {"p.d.orders": ["amount", "addr.zip"]},
    }


def test_find_missing_in_dataset_skips_complete_tables():
    result = find_missing("p.d", client=FakeClient())
    assert result["tables"] == 3
    assert result["missing"] == {
        "p.d.orders": ["amount", "addr.zip"],
        "p.d.v_orders": ["id", "amount"],
    }


def test_check_command_fails_when_something_is_missing(monkeypatch, capsys):
    monkeypatch.setattr(
        "bq_desc_keeper.bigquery.find_missing",
        lambda target: find_missing(target, client=FakeClient()),
    )
    assert cli.main(["check", "p.d"]) == 1
    out = capsys.readouterr().out
    assert "p.d.orders\n  amount\n  addr.zip" in out
    assert "4 column(s) without a description in 2 of 3 table(s)." in out


def test_check_command_passes_when_complete(monkeypatch, capsys):
    monkeypatch.setattr(
        "bq_desc_keeper.bigquery.find_missing",
        lambda target: find_missing(target, client=FakeClient()),
    )
    assert cli.main(["check", "p.d.users"]) == 0
    assert "Every column has a description." in capsys.readouterr().out
