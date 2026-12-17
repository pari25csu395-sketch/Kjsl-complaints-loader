import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

required_files = [
    "KJSL_complaints_2025_11.csv",
    "KJSL_complaints_2026_01.csv",
]

missing = [f for f in required_files if not (ROOT / f).exists()]
if missing:
    print("Missing CSV files:", ", ".join(missing))
    sys.exit(1)

for script in [
    "Kjsl_project.py",
    "Kjsl_project_reverse.py",
    "Monthly_loader.py",
]:
    print(f"\nRunning {script}...")
    subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT, check=True)

print("\nAll loaders completed successfully.")
