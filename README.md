# bq-desc-keeper

Keep BigQuery column descriptions when a table or view is recreated.

> **Alpha.** The commands work, but names and behavior may still change before 1.0.

## Motivation

Column descriptions in BigQuery are easy to lose:

- `CREATE OR REPLACE VIEW` resets the column descriptions of the view.
- `CREATE OR REPLACE TABLE ... AS SELECT` does the same for a table.
- A view does not inherit descriptions from the tables it reads.

The idea is a small tool that saves the descriptions to a file and puts them back afterwards.

## Why not just `bq`?

You can save and restore descriptions with the `bq` command alone:

```bash
bq show --schema --format=prettyjson my_dataset.my_table > schema.json
bq update my_dataset.my_table schema.json
```

That works well when nothing else has changed. The schema file replaces the whole schema,
though, which makes it awkward for this particular job:

| | `bq show --schema` / `bq update` | bq-desc-keeper |
|---|---|---|
| A column was added, removed or changed type | The update is rejected until the file matches the schema again | Matching columns are updated, the rest are reported and skipped |
| A column is in the file without a description | Its description is cleared | Skipped; an empty value never clears a description |
| An extra column is in the file (tables) | The column is added to the table | Reported and skipped; the schema is never changed |
| Table or view description | Not part of the schema file | Saved and restored (or left alone with `--columns-only`) |
| Preview | None | `--dry-run` |
| Base table to view | Only if both have exactly the same columns | Columns are matched by name |
| File format | Full schema as JSON | Column names and descriptions as YAML |

bq-desc-keeper only ever touches descriptions. It uses the same BigQuery API as `bq`.

## Roadmap

- [x] Project skeleton and CLI entry point
- [x] `save`: write the column descriptions of a table or view to a file
- [x] `apply`: put saved descriptions back, matching columns by name
- [x] `check`: list columns that have no description
- [x] `whoami`: show which account and credentials are used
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

- Columns are matched by name, ignoring case. Nested fields use dotted paths.
- An empty description in the file is skipped, so applying a file never clears a description.
- A column in the file that is not in the table is reported and skipped.
- Use `-f` to apply another file, for example the file saved from a base table to a view
  that selects the same columns. Add `--columns-only` to leave the view's own description alone.
- `--strict` changes nothing and exits with an error if a column in the file is not in the table.
- The account in use is printed first, and columns that still have no description are listed at the end.

### check

List the columns that have no description, for one table or for every table in a dataset.
A table or view that has no description of its own is reported too.
The exit code is 1 when something is missing, so it can be used in CI.

```bash
$ bqdesckeeper check my_project.my_dataset
Columns without a description:

my_project.my_dataset.orders (2 of 8 columns)
  - amount
  - address.zip
  - (table description is missing)

2 column(s) without a description in 1 of 2 table(s). 1 table description(s) missing.
```

### whoami

Show which account the tool is going to use and where the credentials come from.

```bash
$ bqdesckeeper whoami
Account:      someone@example.com (user)
Credentials:  /home/someone/.config/gcloud/application_default_credentials.json
Project:      my_project
```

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
