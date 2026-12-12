# Changelog

## 0.2.1 - 2026-12-12

### Changed
- `check` output says what the list is, shows how many columns of each table are affected,
  and reports a missing table description on its own line.

## 0.2.0 - 2026-12-12

### Added
- `check`: list columns that have no description in a table or a whole dataset.
- `whoami`: show the account, the source of the credentials and the project.
- `apply --columns-only`: leave the table description alone.
- `apply --strict`: change nothing and fail if a column in the file is not in the table.
- `apply` prints the account in use and lists the columns that still have no description.

### Fixed
- `apply` now matches column names ignoring case, as BigQuery does.

## 0.1.0 - 2026-12-12

- First release: `save` and `apply`.
