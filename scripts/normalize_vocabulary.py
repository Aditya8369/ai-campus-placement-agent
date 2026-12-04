"""
CLI script to migrate existing free-text college and branch/department values in the
database into the canonical controlled vocabulary (#1149).

Usage:
  python scripts/normalize_vocabulary.py --dry-run
  python scripts/normalize_vocabulary.py --apply --db-path placement_agent.db
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Normalize existing free-text college and branch values into canonical vocabulary."
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Preview changes without modifying the database (default).",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="Apply normalized canonical values to matching database records.",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Optional path to SQLite database file (defaults to configured DATABASE_PATH).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="Output migration summary as JSON.",
    )
    args = parser.parse_args(argv)

    from utils.vocabulary_service import normalize_existing_profiles

    dry_run = not bool(args.apply)
    report = normalize_existing_profiles(dry_run=dry_run, db_path=args.db_path)

    if args.json_output:
        print(json.dumps(report, indent=2))
    else:
        mode_label = "DRY RUN (no changes written)" if dry_run else "APPLIED"
        print(f"Vocabulary Migration [{mode_label}]")
        print(f"  Profiles scanned : {report['profiles_scanned']}")
        print(f"  Updates planned  : {report['updates_planned']}")
        print(f"  Updates applied  : {report['updates_applied']}")
        for ch in report["changes"]:
            print(
                f"  - {ch['table']}({ch['record_id']}).{ch['field']}: "
                f"'{ch['old_value']}' -> '{ch['new_value']}'"
            )
        if report["unmatched"]:
            print(f"  Unmatched custom entries ({len(report['unmatched'])}):")
            for um in report["unmatched"]:
                print(f"    * {um['table']}({um['record_id']}).{um['field']}: '{um['value']}'")

    return 0


if __name__ == "__main__":
    sys.exit(main())
