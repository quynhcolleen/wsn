"""Plan, resume, or analyze the Sprint 7 routing experiments."""

import argparse
import json
import os
from pathlib import Path

from .config import load_config
from .sprint7_batch import ROOT, SCENARIOS, SEEDS, counts, run_batch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("plan", "run", "analyze", "all"))
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results/sprint7")
    parser.add_argument("--seeds", nargs="+", type=int, default=list(SEEDS))
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=list(SCENARIOS))
    args = parser.parse_args()
    output = args.output_dir.resolve()
    scenarios = {name: SCENARIOS[name] for name in args.scenarios}
    if args.seeds != list(SEEDS) or scenarios != SCENARIOS:
        if output == ROOT / "results/sprint7" and args.command != "plan":
            parser.error("Use a separate --output-dir for a partial batch")
    if args.workers < 1 or len(set(args.seeds)) != len(args.seeds) or min(args.seeds) < 0:
        parser.error("workers must be positive and seeds must be distinct and nonnegative")
    base = load_config(ROOT / "configs/base.yaml")
    if args.command == "plan":
        print(json.dumps(dict(base=base, seeds=args.seeds, scenarios=scenarios,
                              counts=counts(len(scenarios), len(args.seeds), "default" in scenarios)), indent=2))
    if args.command in ("run", "all"):
        run_batch(base, scenarios, args.seeds, output, args.workers)
    if args.command in ("analyze", "all"):
        from .sprint7_analysis import analyze
        figures = ROOT / "figures/sprint7" if output == ROOT / "results/sprint7" else output / "figures"
        analyze(output, figures)


if __name__ == "__main__":
    main()
