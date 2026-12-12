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
    "p.d.logs": [field("id", "Log id")],
}
TABLE_DESCRIPTIONS = {"p.d.orders": "Orders", "p.d.users": "Users", "p.d.v_orders": "Orders view"}


class FakeClient:
    def list_tables(self, dataset):
        assert dataset == "p.d"
        return [SimpleNamespace(table_id=t.split(".")[-1]) for t in TABLES]

    def get_table(self, table_id):
        return SimpleNamespace(
            schema=TABLES[table_id], description=TABLE_DESCRIPTIONS.get(table_id)
        )


def entry(columns, total, table_description=False):
    return {"columns": columns, "total": total, "table_description": table_description}


def test_parse_target():
    assert parse_target("p.d") == ("p", "d", None)
    assert parse_target("p.d.t") == ("p", "d", "t")
    with pytest.raises(ValueError):
        parse_target("p")


def test_find_missing_in_one_table():
    assert find_missing("p.d.orders", client=FakeClient()) == {
        "tables": 1,
        "missing": {"p.d.orders": entry(["amount", "addr.zip"], 4)},
    }


def test_find_missing_in_dataset_skips_complete_tables():
    result = find_missing("p.d", client=FakeClient())
    assert result["tables"] == 4
    assert result["missing"] == {
        "p.d.logs": entry([], 1, table_description=True),
        "p.d.orders": entry(["amount", "addr.zip"], 4),
        "p.d.v_orders": entry(["id", "amount"], 2),
    }


def patch_find_missing(monkeypatch):
    monkeypatch.setattr(
        "bq_desc_keeper.bigquery.find_missing",
        lambda target: find_missing(target, client=FakeClient()),
    )


def test_check_command_fails_when_something_is_missing(monkeypatch, capsys):
    patch_find_missing(monkeypatch)
    assert cli.main(["check", "p.d"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("Columns without a description:\n\n")
    assert "p.d.orders (2 of 4 columns)\n  - amount\n  - addr.zip\n" in out
    assert "p.d.logs (0 of 1 columns)\n  - (table description is missing)\n" in out
    assert out.endswith(
        "\n4 column(s) without a description in 2 of 4 table(s)."
        " 1 table description(s) missing.\n"
    )


def test_check_command_fails_when_only_the_table_description_is_missing(monkeypatch, capsys):
    patch_find_missing(monkeypatch)
    assert cli.main(["check", "p.d.logs"]) == 1
    out = capsys.readouterr().out
    assert "0 column(s) without a description in 0 of 1 table(s)." in out
    assert "1 table description(s) missing." in out


def test_check_command_does_not_mention_table_descriptions_when_present(monkeypatch, capsys):
    patch_find_missing(monkeypatch)
    assert cli.main(["check", "p.d.orders"]) == 1
    out = capsys.readouterr().out
    assert "table description" not in out
    assert out.endswith("\n2 column(s) without a description in 1 of 1 table(s).\n")


def test_check_command_passes_when_complete(monkeypatch, capsys):
    patch_find_missing(monkeypatch)
    assert cli.main(["check", "p.d.users"]) == 0
    assert "Every column has a description." in capsys.readouterr().out
