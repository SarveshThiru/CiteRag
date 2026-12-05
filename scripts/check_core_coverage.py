"""Fail if the core modules are below 90% line coverage (G2)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

CORE = {
    "src/citerag/chunking.py": 90.0,
    "src/citerag/fusion.py": 90.0,
    "src/citerag/citations.py": 90.0,
}


def main() -> int:
    path = Path("coverage.json")
    if not path.exists():
        print("coverage.json missing; run pytest with --cov-report=json", file=sys.stderr)
        return 1
    files = json.loads(path.read_text(encoding="utf-8"))["files"]
    failed = False
    for filename, threshold in CORE.items():
        entry = files.get(filename) or files.get(filename.replace("/", "\\"))
        if entry is None:
            print(f"MISSING {filename}", file=sys.stderr)
            failed = True
            continue
        summary = entry["summary"]
        percent = float(summary["percent_covered"])
        status = "PASS" if percent >= threshold else "FAIL"
        print(f"{status} {filename}: {percent:.1f}% (threshold {threshold:.0f}%)")
        failed = failed or percent < threshold
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
