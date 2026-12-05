
import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import duckdb


PROJECT = Path(__file__).resolve().parent.parent

SAMPLE_CSV = """COMP_NO,REG_DT,CLOSE_DT,COMP_TYPE,ZONE,STATUS,SOURCE,CONSUMER,MOBILE,LOCALITY,RESOLVED_DT
TEST001,2026-01-01,2026-01-03,POWER,ZONE1,CLOSED,WEB,Consumer A,9999999991,Delhi,2026-01-03
TEST002,2026-01-02,2026-01-04,POWER,ZONE2,CLOSED,APP,Consumer B,9999999992,Delhi,2026-01-04
"""


class RepeatLoadTest(unittest.TestCase):

    def test_both_loaders_prevent_repeat_loading(self):

        loaders = [
            ("Kjsl_project.py", "kjsl.duckdb"),
            ("Kjsl_project_reverse.py", "kjsl_reverse.duckdb"),
        ]

        for script, database in loaders:

            with self.subTest(loader=script):

                with tempfile.TemporaryDirectory() as temp:

                    folder = Path(temp)

                    shutil.copy2(PROJECT / script, folder / script)

                    csv_file = folder / "KJSL_complaints_2026_01.csv"
                    csv_file.write_text(SAMPLE_CSV)

                    # FIRST LOAD
                    subprocess.run(
                        [sys.executable, str(folder / script)],
                        cwd=folder,
                        capture_output=True,
                        text=True,
                        check=True,
                    )

                    con = duckdb.connect(str(folder / database))

                    first_raw_count = con.execute(
                        "SELECT count(*) FROM raw_complaints"
                    ).fetchone()[0]

                    first_clean_count = con.execute(
                        "SELECT count(*) FROM complaints"
                    ).fetchone()[0]

                    con.close()

                    # SECOND LOAD
                    subprocess.run(
                        [sys.executable, str(folder / script)],
                        cwd=folder,
                        capture_output=True,
                        text=True,
                        check=True,
                    )

                    con = duckdb.connect(str(folder / database))

                    second_raw_count = con.execute(
                        "SELECT count(*) FROM raw_complaints"
                    ).fetchone()[0]

                    second_clean_count = con.execute(
                        "SELECT count(*) FROM complaints"
                    ).fetchone()[0]

                    run_log_count = con.execute(
                        "SELECT count(*) FROM run_log"
                    ).fetchone()[0]

                    duplicate_count = con.execute("""
                        SELECT count(*) FROM (
                            SELECT COMP_NO
                            FROM complaints
                            GROUP BY COMP_NO
                            HAVING count(*) > 1
                        )
                    """).fetchone()[0]

                    con.close()

                    print(f"\nLoader: {script}")
                    print(
                        f"Raw rows: first = {first_raw_count}, "
                        f"second = {second_raw_count}"
                    )
                    print(
                        f"Clean rows: first = {first_clean_count}, "
                        f"second = {second_clean_count}"
                    )

                    self.assertEqual(first_raw_count, second_raw_count)
                    self.assertEqual(first_clean_count, second_clean_count)
                    self.assertEqual(run_log_count, 1)
                    self.assertEqual(second_raw_count, 2)
                    self.assertEqual(second_clean_count, 2)
                    self.assertEqual(duplicate_count, 0)

    def test_november_monthly_loader_prevents_repeat_loading(self):

        with tempfile.TemporaryDirectory() as temp:

            folder = Path(temp)

            shutil.copy2(
                PROJECT / "Monthly_loader.py",
                folder / "Monthly_loader.py"
            )

            # Generate 2,101 synthetic November complaint rows
            csv_file = folder / "KJSL_complaints_2025_11.csv"

            with open(csv_file, "w", newline="") as file:
                writer = csv.writer(file)

                writer.writerow([
                    "COMP_NO", "REG_DT", "CLOSE_DT",
                    "COMP_TYPE", "ZONE", "STATUS"
                ])

                for i in range(2101):
                    writer.writerow([
                        f"TEST{i + 1:04d}",
                        "2025-11-01",
                        "2025-11-05",
                        "POWER",
                        "ZONE1",
                        "CLOSED"
                    ])

            command = (
                "from Monthly_loader import load_monthly_complaints; "
                "print(load_monthly_complaints("
                "csv_path='KJSL_complaints_2025_11.csv', "
                "db_path='november_test.duckdb'))"
            )

            # FIRST LOAD
            first_run = subprocess.run(
                [sys.executable, "-c", command],
                cwd=folder,
                capture_output=True,
                text=True,
                check=True,
            )

            # SECOND LOAD
            second_run = subprocess.run(
                [sys.executable, "-c", command],
                cwd=folder,
                capture_output=True,
                text=True,
                check=True,
            )

            con = duckdb.connect(
                str(folder / "november_test.duckdb")
            )

            final_count = con.execute(
                "SELECT COUNT(*) FROM complaints"
            ).fetchone()[0]

            run_log_count = con.execute(
                "SELECT COUNT(*) FROM run_log"
            ).fetchone()[0]

            con.close()

            print("\nLoader: Monthly_loader.py")
            print("First load:", first_run.stdout.strip())
            print("Second load:", second_run.stdout.strip())
            print("Final complaint rows:", final_count)

            # Verify repeat load was skipped
            self.assertIn("'rows_loaded': 2101", first_run.stdout)
            self.assertIn(
                "'status': 'SUCCESS'",
                first_run.stdout
            )

            self.assertIn("'rows_loaded': 0", second_run.stdout)
            self.assertIn(
                "'status': 'SKIPPED_ALREADY_LOADED'",
                second_run.stdout
            )

            self.assertEqual(final_count, 2101)
            self.assertEqual(run_log_count, 2)


if __name__ == "__main__":
    unittest.main()

