"""One command to get the demo running (Phase 11).

Steps:
  1. `docker compose up -d --build` (all services; the test Neo4j is not started).
  2. Wait until Neo4j accepts connections and the API answers /api/v1/health.
  3. If Neo4j holds no skills yet: check data/ (ESCO CSVs), import, verify.
     If it already holds the data: skip (the import is idempotent anyway, but slow).
  4. Wait until the frontend answers, then open http://localhost:3000 in the browser.

Usage (from the repository root; Python 3.12 + `pip install neo4j==5.27.0` on the host):
    python scripts/demo_setup.py               # everything
    python scripts/demo_setup.py --no-browser  # e.g. on a server or in a test
    python scripts/demo_setup.py --no-build    # reuse the existing images

Exit code 0 = demo ready, 1 = something is missing (the message says what).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import import_neo4j
import verify_import
from download_esco import DOWNLOAD_INSTRUCTIONS, verify_files
from neo4j.exceptions import Neo4jError, ServiceUnavailable

REPO_ROOT = Path(__file__).resolve().parent.parent
API_HEALTH = "http://localhost:8000/api/v1/health"
FRONTEND = "http://localhost:3000"
TIMEOUT_S = 240  # first start: image builds + Neo4j start-up


def wait_for(description: str, check, timeout: float = TIMEOUT_S) -> None:
    """Call `check()` every 3 s until it returns True; stop with an error after `timeout`."""
    print(f"Waiting for {description}…", end="", flush=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if check():
            print(" ready")
            return
        print(".", end="", flush=True)
        time.sleep(3)
    print()
    raise SystemExit(f"{description} did not become ready within {timeout} s")


def http_ok(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


def neo4j_ready() -> bool:
    try:
        with import_neo4j.connect() as driver:  # verify_connectivity inside
            driver.execute_query("RETURN 1")
        return True
    except (ServiceUnavailable, Neo4jError, OSError):
        return False


def skill_count() -> int:
    with import_neo4j.connect() as driver:
        return driver.execute_query("MATCH (s:Skill) RETURN count(s) AS n").records[0]["n"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the demo in one command.")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.add_argument("--no-build", action="store_true", help="skip --build")
    args = parser.parse_args()

    command = ["docker", "compose", "up", "-d"] + ([] if args.no_build else ["--build"])
    print("$", " ".join(command))
    subprocess.run(command, cwd=REPO_ROOT, check=True)

    wait_for("Neo4j", neo4j_ready)
    wait_for("the API", lambda: http_ok(API_HEALTH))

    skills = skill_count()
    if skills == 0:
        print("Neo4j is empty: importing the ESCO data.")
        problems = verify_files()
        if problems:
            print("\n".join(f"  FAIL {p}" for p in problems))
            print(DOWNLOAD_INSTRUCTIONS)
            return 1
        if import_neo4j.main() != 0 or verify_import.main() != 0:
            print("Import or verification failed, see the output above.")
            return 1
    else:
        print(f"Neo4j already holds {skills} skills: import skipped.")

    wait_for("the frontend", lambda: http_ok(FRONTEND))
    print(f"\nDemo ready: {FRONTEND}  (API docs: http://localhost:8000/docs)")
    if not args.no_browser:
        webbrowser.open(FRONTEND)
    return 0


if __name__ == "__main__":
    sys.exit(main())
