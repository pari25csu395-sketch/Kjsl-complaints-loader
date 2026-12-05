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

                    # Run the same loader twice
                    for _ in range(2):
                        subprocess.run(
                            [sys.executable, str(folder / script)],
                            cwd=folder,
                            capture_output=True,
                            text=True,
                            check=True,
                        )

                    # Check the database after both runs
                    con = duckdb.connect(str(folder / database))

                    run_log_count = con.execute(
                        "SELECT count(*) FROM run_log"
                    ).fetchone()[0]

                    raw_count = con.execute(
                        "SELECT count(*) FROM raw_complaints"
                    ).fetchone()[0]

                    clean_count = con.execute(
                        "SELECT count(*) FROM complaints"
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

                    self.assertEqual(run_log_count, 1)
                    self.assertEqual(raw_count, 2)
                    self.assertEqual(clean_count, 2)
                    self.assertEqual(duplicate_count, 0)


if __name__ == "__main__":
    unittest.main()
