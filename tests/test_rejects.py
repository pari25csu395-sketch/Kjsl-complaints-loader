import csv
import os
import tempfile
import unittest
import duckdb

from Monthly_loader import load_monthly_complaints


class RejectsTableTest(unittest.TestCase):

    def test_invalid_rows_are_saved_with_reason_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            csv_path = os.path.join(folder, "test_2025_12.csv")
            db_path = os.path.join(folder, "test.duckdb")

            columns = [
                "COMP_NO", "REG_DT", "CLOSE_DT", "COMP_TYPE",
                "ZONE", "STATUS", "SOURCE", "CONSUMER",
                "MOBILE", "LOCALITY", "RESOLVED_DT"
            ]

            rows = [
                ["KJ100001", "01-12-2025", "", "SEWER",
                 "ZONE 1", "CLOSED", "APP", "Test User",
                 "9999999999", "Delhi", ""],

                ["", "02-12-2025", "", "WATER",
                 "ZONE 2", "OPEN", "APP", "Test User",
                 "9999999998", "Delhi", ""],

                [""] * 11
            ]

            with open(csv_path, "w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(columns)
                writer.writerows(rows)

            result = load_monthly_complaints(
                csv_path=csv_path,
                db_path=db_path
            )

            self.assertEqual(result["rows_read"], 3)
            self.assertEqual(result["rows_loaded"], 1)
            self.assertEqual(result["rows_set_aside"], 2)
            self.assertEqual(result["status"], "SUCCESS")

            # Every input row must be accounted for
            self.assertEqual(
                result["rows_read"],
                result["rows_loaded"] + result["rows_set_aside"]
            )

            con = duckdb.connect(db_path)

            try:
                rejects = con.execute("""
                    SELECT COMP_NO, reason_code, source_file
                    FROM rejects
                    ORDER BY reason_code
                """).fetchall()

                self.assertEqual(len(rejects), 2)

                reason_codes = {row[1] for row in rejects}

                self.assertEqual(
                    reason_codes,
                    {"EMPTY_ROW", "MISSING_COMP_NO"}
                )

                source_files = {row[2] for row in rejects}

                self.assertEqual(
                    source_files,
                    {"test_2025_12.csv"}
                )

                complaint_count = con.execute(
                    "SELECT COUNT(*) FROM complaints"
                ).fetchone()[0]

                self.assertEqual(complaint_count, 1)

            finally:
                con.close()


if __name__ == "__main__":
    unittest.main()
