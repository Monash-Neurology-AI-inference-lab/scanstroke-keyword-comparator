#!/usr/bin/env python3
"""Write or check FREEZE.json, the SHA-256 record of the frozen comparator.

    python scripts/freeze.py            # write FREEZE.json (do this once, when the list is final)
    python scripts/freeze.py --check    # exit 1 if any frozen file has changed since
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from keyword_comparator.hashing import combined_hash, frozen_hashes  # noqa: E402

FREEZE = ROOT / "FREEZE.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    hashes = frozen_hashes()
    combined = combined_hash(hashes)
    if args.check:
        if not FREEZE.exists():
            print("No FREEZE.json: the comparator has not been frozen.")
            return 1
        recorded = json.loads(FREEZE.read_text())
        changed = [f for f, h in hashes.items() if recorded["file_hashes"].get(f) != h]
        if changed:
            print("CHANGED since freeze:", ", ".join(changed))
            return 1
        print(f"Matches freeze {recorded['combined_hash']}")
        return 0
    FREEZE.write_text(json.dumps({
        "frozen_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "combined_hash": combined,
        "file_hashes": hashes,
    }, indent=2) + "\n")
    print(f"Frozen. Combined SHA-256: {combined}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
