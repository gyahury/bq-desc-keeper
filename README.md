# bq-desc-keeper

Keep BigQuery column descriptions when a table or view is recreated.

> **Work in progress.** `save` and `apply` work. See the roadmap below.

## Motivation

Column descriptions in BigQuery are easy to lose:

- `CREATE OR REPLACE VIEW` resets the column descriptions of the view.
- `CREATE OR REPLACE TABLE ... AS SELECT` does the same for a table.
- A view does not inherit descriptions from the tables it reads.

The idea is a small tool that saves the descriptions to a file and puts them back afterwards.

## Roadmap

- [x] Project skeleton and CLI entry point
- [x] `save`: write the column descriptions of a table or view to a file
- [x] `apply`: put saved descriptions back, matching columns by name
- [ ] `check`: list columns that have no description
- [ ] Tests on CI
- [x] First release on PyPI

The command names and behavior may change while this is being built.

## Installation

```bash
pip install bq-desc-keeper
```

Requires Python 3.9 or later.

## Usage

### save

```bash
$ bqdesckeeper save my_project.my_dataset.orders
Saved 6 columns (4 with a description) to descriptions/my_project.my_dataset.orders.yaml
```

The file lists every column, including the ones without a description.
Nested fields are written as dotted paths.

```yaml
table: my_project.my_dataset.orders
description: Orders by customer
columns:
  customer_id: Customer identifier
  amount: ''
  address: Shipping address
  address.city: City name
  address.zip: ''
  ordered_at: Order timestamp
```

Use `-o` to choose the file. Views work the same way as tables.

### apply

After the view (or table) has been recreated, put the saved descriptions back.
`--dry-run` shows the changes without writing anything.

```bash
$ bqdesckeeper apply my_project.my_dataset.v_orders --dry-run
my_project.my_dataset.v_orders
  ~ (table): '' -> 'Orders view'
  ~ customer_id: '' -> 'Customer identifier'
  ~ amount: '' -> 'Order amount'
Dry run: 3 description(s) would be updated. Nothing was changed.

$ bqdesckeeper apply my_project.my_dataset.v_orders
...
Updated 3 description(s).
```

- Columns are matched by name. Nested fields use dotted paths.
- An empty description in the file is skipped, so applying a file never clears a description.
- A column in the file that is not in the table is reported and skipped.
- Use `-f` to apply another file, for example the file saved from a base table to a view
  that selects the same columns.

### Authentication

The tool uses Application Default Credentials, like the `bq` command and the BigQuery
client libraries. It does not ask for or store credentials.

```bash
gcloud auth application-default login
```

## Development

```bash
git clone https://github.com/gyahury/bq-desc-keeper.git
cd bq-desc-keeper
pip install -e ".[dev]"
pytest
bqdesckeeper --help
```

## License

MIT
