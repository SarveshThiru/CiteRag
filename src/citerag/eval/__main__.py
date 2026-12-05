"""CLI for the CiteRAG evaluation harness."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from citerag.eval.runner import run_eval, write_baseline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="citerag.eval")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--config", type=Path, default=Path("eval/config.tier1.yaml"))
    run_parser.add_argument("--tier2", action="store_true", help="also run answer evaluation")
    run_parser.add_argument(
        "--no-baseline",
        action="store_true",
        help="skip the reference-machine latency baseline (CI uses this)",
    )

    baseline_parser = subparsers.add_parser("baseline")
    baseline_parser.add_argument("--config", type=Path, default=Path("eval/config.tier1.yaml"))
    baseline_parser.add_argument("--justification", required=True)

    args = parser.parse_args(argv)
    if args.command == "run":
        return asyncio.run(
            run_eval(args.config, tier2=args.tier2, use_baseline=not args.no_baseline)
        )
    if args.command == "baseline":
        return asyncio.run(write_baseline(args.config, args.justification))
    return 2


if __name__ == "__main__":
    sys.exit(main())
