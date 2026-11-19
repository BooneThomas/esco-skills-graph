"""Check (NOT download) the ESCO CSV files in data/: present, with the expected columns.

Despite its name (kept from the project plan), this script downloads nothing.
ESCO cannot be downloaded automatically: the official site asks for an email address
and sends a download link. The script prints those manual download steps and checks
that the files you placed in data/ are the ones the import needs.

Usage (from the repository root):
    python scripts/download_esco.py

Exit code 0 = all required files found with the expected columns, 1 = something missing.
Only the Python standard library is used, so no virtual environment is needed.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ESCO_VERSION = "v1.2.1"
LANGUAGE = "en"

# Repository root = parent of the scripts/ folder. Resolving from __file__ makes the
# script work no matter which directory it is started from.
REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

# The 8 files the Neo4j import needs, with the columns we rely on.
# Column names were taken from the real ESCO v1.2.1 English CSV headers (Phase 1).
# A file may contain more columns; only these must be present.
REQUIRED_FILES: dict[str, list[str]] = {
    "occupations": ["conceptType", "conceptUri", "iscoGroup", "preferredLabel", "description"],
    "skills": [
        "conceptType",
        "conceptUri",
        "skillType",
        "reuseLevel",
        "preferredLabel",
        "description",
    ],
    "occupationSkillRelations": ["occupationUri", "relationType", "skillType", "skillUri"],
    "skillSkillRelations": [
        "originalSkillUri",
        "originalSkillType",
        "relationType",
        "relatedSkillType",
        "relatedSkillUri",
    ],
    "broaderRelationsSkillPillar": ["conceptType", "conceptUri", "broaderType", "broaderUri"],
    "broaderRelationsOccPillar": ["conceptType", "conceptUri", "broaderType", "broaderUri"],
    "ISCOGroups": ["conceptType", "conceptUri", "code", "preferredLabel", "description"],
    "skillGroups": ["conceptType", "conceptUri", "preferredLabel", "description", "code"],
}

DOWNLOAD_INSTRUCTIONS = f"""
How to get the ESCO data (manual, the site requires an email address):
  1. Open https://esco.ec.europa.eu/en/use-esco/download
  2. Choose: Version = ESCO {ESCO_VERSION}, Content = full classification,
     Language = English ({LANGUAGE}), File type = CSV.
  3. Click "Add to your package", accept the privacy statement, enter your email.
  4. Download the zip from the link in the email and extract it (7-Zip recommended).
  5. Put all *_{LANGUAGE}.csv files directly in: {DATA_DIR}
  6. Run this script again.
"""


def csv_path(name: str) -> Path:
    """ESCO CSV files carry a language suffix, e.g. skills_en.csv."""
    return DATA_DIR / f"{name}_{LANGUAGE}.csv"


def read_header(path: Path) -> list[str]:
    """Return the first row (column names). utf-8-sig strips a byte-order mark if present."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


def verify_files() -> list[str]:
    """Check every required file. Returns a list of problems (empty list = all good)."""
    problems: list[str] = []
    for name, expected_columns in REQUIRED_FILES.items():
        path = csv_path(name)
        if not path.is_file():
            problems.append(f"missing file: {path.name}")
            continue
        header = read_header(path)
        missing = [col for col in expected_columns if col not in header]
        if missing:
            problems.append(f"{path.name}: missing columns {missing}")
    return problems


def main() -> int:
    print(f"Checking ESCO {ESCO_VERSION} ({LANGUAGE}) CSV files in {DATA_DIR}")
    problems = verify_files()
    if problems:
        for problem in problems:
            print(f"  FAIL  {problem}")
        print(DOWNLOAD_INSTRUCTIONS)
        return 1
    for name in REQUIRED_FILES:
        print(f"  OK    {csv_path(name).name}")
    print("All required files are present with the expected columns.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
