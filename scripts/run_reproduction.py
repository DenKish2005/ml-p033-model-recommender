#!/usr/bin/env python3
"""Capture a bounded upstream source audit without executing submission code."""

from __future__ import annotations

import argparse
import hashlib
import platform
import subprocess
from pathlib import Path

from model_recommender.artifacts import atomic_json, environment_evidence


def audit_upstream(repo: Path) -> dict:
    required = [
        "README.md",
        "run_experiment.py",
        "modeling_helpers.py",
        "datasets.py",
        "configs/example.yaml",
        "requirements.txt",
    ]
    if any(not (repo / p).is_file() for p in required):
        raise ValueError("Expected a complete dc_tabeval source checkout.")
    matches = []
    for name in ("configs/example.yaml", "modeling_helpers.py", "datasets.py"):
        for number, line in enumerate((repo / name).read_text().splitlines(), 1):
            if any(
                token in line for token in ("direct_submit", "competitions submit", "submit_data(")
            ):
                matches.append({"file": name, "line": number, "code": line.strip()})
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True
    ).stdout.strip()
    return {
        "project": "CSCI447P033",
        "upstream": "https://github.com/atschalz/dc_tabeval",
        "upstream_commit": head,
        "scope": "source/configuration audit only",
        "numerical_reproduction": False,
        "remote_submissions": 0,
        "execution_policy": (
            "The upstream experiment is not invoked; its default enables Kaggle submission."
        ),
        "platform": platform.system(),
        "required_platform": "Linux and Python 3.11.7",
        "external_requirements": [
            "Kaggle-authenticated competition data and accepted competition rules",
            "Separate pinned upstream environment",
            "Reviewed local-only scoring adapter",
        ],
        "outbound_paths": matches,
        "source_sha256": {p: hashlib.sha256((repo / p).read_bytes()).hexdigest() for p in required},
        "environment": environment_evidence(),
        "interpretation": (
            "Source audit does not reproduce paper metrics. New OpenML experiments "
            "are an independent extension."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, default=Path("results/checkpoint1/upstream_reproduction.json")
    )
    args = parser.parse_args()
    result = audit_upstream(args.repo.resolve())
    atomic_json(args.output, result)
    print(f"Recorded source audit at {result['upstream_commit']}; numerical reproduction not run.")


if __name__ == "__main__":
    main()
