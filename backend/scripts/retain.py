"""Export a compact copy of an offline data checkout."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wxc.retention import snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--as-of", type=dt.date.fromisoformat, required=True)
    parser.add_argument("--raw-days", type=int, default=30)
    args = parser.parse_args()
    sizes = snapshot(args.source, args.destination, args.as_of, args.raw_days)
    print("type files original_bytes retained_bytes")
    for key, row in sizes.items():
        print(key, row.files, row.original, row.retained)


if __name__ == "__main__":
    main()
