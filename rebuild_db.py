#!/usr/bin/env python3
"""
Rebuild the SQLite analytics database from existing session exports.
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import db_manager


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Rebuild the SQLite analytics database from exported session data."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Root directory containing exported session folders.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/f1_data.db"),
        help="SQLite database path to recreate.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

    db_manager.DB_PATH = args.db_path
    summary = db_manager.rebuild_database_from_exports(args.data_dir)
    logging.info(
        "Rebuild complete: %d sessions, %d telemetry samples",
        summary["sessions"],
        summary["telemetry_samples"],
    )


if __name__ == "__main__":
    main()
