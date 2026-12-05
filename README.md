# KJSL Complaints Loader

Loads 12 monthly complaint CSV files into DuckDB with a run log,
and builds a clean table with no duplicate complaint numbers.

## How to run
1. Put the 12 monthly CSV files in the same folder as the scripts.
2. pip install duckdb
3. python Kjsl_project.py

## Checks
- Run log shows 12 files, each once
- Raw rows: 31845, clean rows: 30945, duplicate COMP_NO: 0
- Kjsl_reverse.py loads files in reverse order and gives the same result

Note: data files are not included (client data).
