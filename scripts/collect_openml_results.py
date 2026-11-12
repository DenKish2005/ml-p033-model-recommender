#!/usr/bin/env python3
"""Run public benchmarks with atomic outputs, a failure ledger and validated resume."""

from __future__ import annotations

# Thread limits must precede NumPy imports in spawned benchmark processes.
# ruff: noqa: E402
import os

for variable in (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
):
    os.environ.setdefault(variable, "1")

import argparse
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from model_recommender.artifacts import atomic_json, canonical_hash
from model_recommender.audit import audit_dataset
from model_recommender.datasets import DEFAULT_CACHE, DEFAULT_REGISTRY, load_dataset, read_registry
from model_recommender.result_validation import validate_benchmark_result
from model_recommender.runner import protocol_by_name, run_benchmark


def run_one(spec, mode, cache_dir, output_dir, resume):
    from dataclasses import asdict

    from threadpoolctl import threadpool_limits

    output = output_dir / f"{spec.name}.{mode}.json"
    protocol = protocol_by_name(mode)
    try:
        if output.exists():
            if not resume:
                raise ValueError(
                    "Existing result preserved; use --resume or a new output directory."
                )
            result = json.loads(output.read_text())
            validate_benchmark_result(result, protocol)
            if result.get("provenance", {}).get("dataset_spec_sha256") != canonical_hash(
                asdict(spec)
            ):
                raise ValueError("Existing result has a different registered source specification.")
            return {
                "dataset": spec.name,
                "status": "success",
                "resumed": True,
                "research_valid": result["research_valid"],
                "result": str(output),
            }
        loaded = load_dataset(spec, cache_dir)
        atomic_json(output_dir.parent / "audits" / f"{spec.name}.json", audit_dataset(loaded))
        with threadpool_limits(limits=1):
            result = run_benchmark(loaded, protocol=protocol)
        atomic_json(output, result)
        if result["status"] == "success":
            validate_benchmark_result(result, protocol)
        return {
            "dataset": spec.name,
            "status": result["status"],
            "research_valid": result["research_valid"],
            "result": str(output),
        }
    except Exception as exc:
        return {
            "dataset": spec.name,
            "status": "failure",
            "research_valid": False,
            "reason": f"{type(exc).__name__}: {exc}",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*")
    parser.add_argument(
        "--mode", choices=("smoke", "full", "grouped-smoke", "grouped-full"), default="smoke"
    )
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    registry = read_registry(args.registry)
    names = args.names or [n for n, s in registry.items() if not s.clinical]
    if set(names) - set(registry) or len(set(names)) != len(names):
        parser.error("Names must be unique registered datasets.")
    if any(registry[n].clinical for n in names):
        parser.error("Clinical sources use the separate frozen-model transfer command.")
    output_dir = args.output_dir or Path(
        "results/development/smoke" if "smoke" in args.mode else "results/raw_model_runs"
    )
    summary = args.summary or output_dir.parent / f"{args.mode}_index.json"
    outcomes = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        pending = [
            executor.submit(
                run_one, registry[n], args.mode, args.cache_dir, output_dir, args.resume
            )
            for n in names
        ]
        for future in as_completed(pending):
            outcome = future.result()
            outcomes.append(outcome)
            outcomes.sort(key=lambda x: x["dataset"])
            atomic_json(summary, outcomes)
            print(json.dumps(outcome), flush=True)
    if any(o["status"] != "success" for o in outcomes):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
