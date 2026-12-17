


import os
import re
from datetime import datetime, timezone

import duckdb
import pandas as pd


def load_monthly_complaints(
    csv_path: str = "KJSL_complaints_2025_11.csv",
    db_path: str = "complaints.duckdb",
    target_table: str = "complaints",
    run_log_table: str = "run_log",
) -> dict:

    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    started_at = datetime.now(timezone.utc).isoformat()

    match = re.search(
        r"(\d{4})[-_](\d{2})",
        os.path.basename(csv_path)
    )

    month_key = (
        f"{match.group(1)}-{match.group(2)}"
        if match else "unknown"
    )

    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    rows_read = len(df)

    # Validate complaint number
    if "COMP_NO" not in df.columns:
        raise ValueError("Required column COMP_NO is missing from CSV")

    empty_mask = df.isna().all(axis=1)

    missing_comp_no_mask = (
        df["COMP_NO"].isna()
        | (df["COMP_NO"].astype(str).str.strip() == "")
    )

    invalid_mask = empty_mask | missing_comp_no_mask

    # Assign rejection reason codes
    reason_codes = pd.Series("", index=df.index, dtype="object")

    reason_codes.loc[empty_mask] = "EMPTY_ROW"

    reason_codes.loc[
        ~empty_mask & missing_comp_no_mask
    ] = "MISSING_COMP_NO"

    # Preserve original rejected rows
    rejects_df = df[invalid_mask].drop(
    columns=["CONSUMER", "MOBILE"], errors="ignore"
).copy()
    rejects_df["reason_code"] = reason_codes.loc[invalid_mask]
    rejects_df["source_file"] = os.path.basename(csv_path)

    valid_df = df[~invalid_mask].drop(
    columns=["CONSUMER", "MOBILE"], errors="ignore"
).copy()
    rows_set_aside = len(rejects_df)

    # Verify every input row is accounted for
    if rows_read != len(valid_df) + rows_set_aside:
        raise ValueError("Row count reconciliation failed")

    con = duckdb.connect(db_path)

    try:
        con.execute(f"""
            CREATE TABLE IF NOT EXISTS {run_log_table} (
                run_id VARCHAR,
                started_at VARCHAR,
                source_file VARCHAR,
                month_key VARCHAR,
                rows_read INTEGER,
                rows_loaded INTEGER,
                rows_set_aside INTEGER,
                status VARCHAR
            )
        """)

        # Check whether this month was already loaded
        already_loaded = con.execute(
            f"""
            SELECT COUNT(*)
            FROM {run_log_table}
            WHERE month_key = ?
            AND status = 'SUCCESS'
            """,
            [month_key],
        ).fetchall()[0][0]

        if already_loaded:
            result = {
                "run_id": run_id,
                "month_key": month_key,
                "rows_read": rows_read,
                "rows_loaded": 0,
                "rows_set_aside": rows_set_aside,
                "status": "SKIPPED_ALREADY_LOADED",
            }

            con.execute(
                f"""
                INSERT INTO {run_log_table}
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    run_id,
                    started_at,
                    os.path.basename(csv_path),
                    month_key,
                    rows_read,
                    0,
                    rows_set_aside,
                    "SKIPPED_ALREADY_LOADED",
                ],
            )

            return result

        # Load valid rows
        if not valid_df.empty:
            con.register("valid_df_view", valid_df)

            con.execute(f"""
                CREATE TABLE IF NOT EXISTS {target_table}
                AS SELECT * FROM valid_df_view WHERE 1=0
            """)

            con.execute(f"""
                INSERT INTO {target_table}
                SELECT * FROM valid_df_view
            """)

            rows_loaded = len(valid_df)

        else:
            rows_loaded = 0

        # Save rejected rows with reason codes
        if not rejects_df.empty:
            con.register("rejects_view", rejects_df)

            con.execute("""
                CREATE TABLE IF NOT EXISTS rejects AS
                SELECT * FROM rejects_view WHERE 1=0
            """)

            # Add source_file to older rejects tables
            con.execute("""
                ALTER TABLE rejects
                ADD COLUMN IF NOT EXISTS source_file VARCHAR
            """)

            con.execute("""
                INSERT INTO rejects
                SELECT * FROM rejects_view
            """)

        status = "SUCCESS"

        # Record loader execution
        con.execute(
            f"""
            INSERT INTO {run_log_table}
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                run_id,
                started_at,
                os.path.basename(csv_path),
                month_key,
                rows_read,
                rows_loaded,
                rows_set_aside,
                status,
            ],
        )

        return {
            "run_id": run_id,
            "month_key": month_key,
            "rows_read": rows_read,
            "rows_loaded": rows_loaded,
            "rows_set_aside": rows_set_aside,
            "status": status,
        }

    finally:
        con.close()


if __name__ == "__main__":
    result = load_monthly_complaints(
        csv_path="KJSL_complaints_2025_11.csv",
        db_path="complaints.duckdb",
    )

    print("Loader Summary:", result)
