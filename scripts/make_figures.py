"""Create final figures/tables only from saved machine-readable results."""

import argparse
from pathlib import Path

from model_recommender.reporting import analyze_saved_results, make_figures


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=Path("results/study/raw_model_runs"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/study"))
    parser.add_argument("--clinical-dir", type=Path, default=Path("results/clinical_transfer"))
    parser.add_argument(
        "--analyze", action="store_true", help="Recompute meta-model evaluation before plotting"
    )
    args = parser.parse_args()
    if args.analyze:
        analyze_saved_results(args.results_dir, args.output_dir)
    paths = make_figures(
        args.output_dir, results_dir=args.results_dir, clinical_dir=args.clinical_dir
    )
    print(f"Generated {len(paths)} figures from saved evidence")


if __name__ == "__main__":
    main()
