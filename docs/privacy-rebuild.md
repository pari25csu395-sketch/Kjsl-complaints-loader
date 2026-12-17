# Privacy and Rebuild

## Personal data protection

The source CSV files may contain `CONSUMER` and `MOBILE`.
These fields are excluded before complaint records are stored in
the complaints, raw_complaints, and rejects tables.

The dashboard database contains only:
REG_DT, COMP_TYPE, ZONE, LOCALITY, STATUS.

Raw CSV files and local DuckDB databases must not be committed
to version control. The sanitized dashboard database is retained.

## Rebuild from source files

1. Place the required source CSV files in the repository root.
2. Install the project's Python dependencies.
3. Run:

   `python rebuild.py`

The script runs both legacy loaders and the monthly loader.
It stops if a loader fails.

## Tests

Run:

`python -m unittest discover -s tests -v`

The tests verify repeat-load behaviour and ensure personal-data
columns are not retained in complaint or reject tables.
