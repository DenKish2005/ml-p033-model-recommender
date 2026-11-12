"""Evaluate clinical holdouts after freezing a general-only JSON recommender."""

from __future__ import annotations

import argparse
from pathlib import Path

from threadpoolctl import threadpool_limits

from model_recommender.artifacts import atomic_json
from model_recommender.clinical import evaluate_clinical_dataset
from model_recommender.datasets import load_dataset, read_registry


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=Path("configs/datasets/clinical.toml"))
    parser.add_argument("--model", type=Path, default=Path("artifacts/recommender/model.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/clinical_transfer"))
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    outcomes = []
    for spec in read_registry(args.registry).values():
        try:
            with threadpool_limits(limits=1):
                row = evaluate_clinical_dataset(
                    load_dataset(spec),
                    args.model,
                    args.output_dir,
                    smoke=args.smoke,
                    resume=args.resume,
                )
            outcomes.append({"dataset": spec.name, "status": "success", "regret": row["regret"]})
            print(f"{spec.name}: completed", flush=True)
        except Exception as exc:
            outcomes.append({"dataset": spec.name, "status": "failure", "reason": str(exc)})
            print(f"{spec.name}: {exc}", flush=True)
        atomic_json(args.output_dir / "index.json", outcomes)
    if any(o["status"] != "success" for o in outcomes):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
