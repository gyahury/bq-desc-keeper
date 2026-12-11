# bq-desc-keeper

Keep BigQuery column descriptions when a table or view is recreated.

> **Work in progress.** Nothing useful works yet. This repository currently contains
> only the project skeleton and the command-line entry point.

## Motivation

Column descriptions in BigQuery are easy to lose:

- `CREATE OR REPLACE VIEW` resets the column descriptions of the view.
- `CREATE OR REPLACE TABLE ... AS SELECT` does the same for a table.
- A view does not inherit descriptions from the tables it reads.

The idea is a small tool that saves the descriptions to a file and puts them back afterwards.

## Roadmap

- [x] Project skeleton and CLI entry point
- [ ] `save`: write the column descriptions of a table or view to a file
- [ ] `apply`: put saved descriptions back, matching columns by name
- [ ] `check`: list columns that have no description
- [ ] Tests on CI
- [ ] First release on PyPI

The command names and behavior may change while this is being built.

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
