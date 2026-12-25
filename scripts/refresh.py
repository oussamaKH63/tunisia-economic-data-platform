"""Refresh everything: download BCT and IMF data, ingest, load, build dbt.

Stops at the first step that fails. Postgres must be running. INS files have
no download script: put new ones in data/raw/ins/ before running this.

Usage:
    python scripts/refresh.py
    python scripts/refresh.py --skip-download
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ingestion.db import _connect, _load_env_file

DOWNLOADS = [
    ("Download BCT data", ["scripts/download_bct_data.py"]),
    ("Download IMF data", ["scripts/download_imf_data.py"]),
]
BUILD = [
    ("Ingest raw files", ["-m", "ingestion.pipeline"]),
    ("Load Postgres", ["-m", "ingestion.db"]),
    ("Build and test dbt models", [
        "-m", "dbt.cli.main", "build", "--project-dir", "dbt", "--profiles-dir", "dbt",
    ]),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh the whole data platform.")
    parser.add_argument(
        "--skip-download", action="store_true", help="Rebuild from the files on disk."
    )
    args = parser.parse_args()

    # dbt does not read .env itself; the child processes inherit it from here.
    _load_env_file()
    try:
        _connect().close()
    except Exception as exc:
        sys.exit(f"Cannot reach Postgres: {exc}\nStart it with: docker compose up -d --wait postgres")

    for name, command in ([] if args.skip_download else DOWNLOADS) + BUILD:
        print(f"\n=== {name}", flush=True)
        start = time.monotonic()
        if subprocess.run([sys.executable, *command], cwd=PROJECT_ROOT).returncode:
            sys.exit(f"\nStopped: '{name}' failed. Later steps did not run.")
        print(f"=== {name}: done in {time.monotonic() - start:.0f}s", flush=True)

    print("\nRefresh complete. After a new IMF Fiscal Monitor edition, check "
          "fiscal_last_actual_year in dbt/dbt_project.yml.")


if __name__ == "__main__":
    main()
