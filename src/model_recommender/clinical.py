"""Frozen general-model transfer to separately registered retrospective clinical tasks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from model_recommender.artifacts import atomic_json, canonical_hash
from model_recommender.datasets import LoadedDataset
from model_recommender.evaluation import recommendation_regret
from model_recommender.features import characterize_for_recommendation
from model_recommender.recommender import load_recommender
from model_recommender.result_validation import validate_benchmark_result
from model_recommender.runner import BenchmarkProtocol, run_benchmark


def evaluate_clinical_dataset(
    loaded: LoadedDataset,
    model_path: Path,
    output_dir: Path,
    *,
    smoke: bool = False,
    resume: bool = False,
) -> dict:
    if not loaded.spec.clinical:
        raise ValueError("Clinical transfer requires an explicitly registered clinical holdout.")
    frozen = hashlib.sha256(model_path.read_bytes()).hexdigest()
    model = load_recommender(model_path)
    if loaded.spec.name in model.training_datasets:
        raise ValueError("Clinical holdout overlaps the model's training manifest.")
    if model.sampling != "grouped-v1":
        raise ValueError("Clinical grouped transfer requires matching grouped-v1 descriptors.")
    features = characterize_for_recommendation(
        loaded.X, loaded.y, grouped=True, groups=loaded.groups
    )
    prediction = {
        "dataset": loaded.spec.name,
        "openml_id": loaded.spec.openml_id,
        "clinical": True,
        "frozen_model_sha256": frozen,
        "descriptors": features,
        **model.infer(pd.DataFrame([features]))[0],
    }
    # The recommendation is committed before base-model outcomes are available.
    prediction_path = output_dir / "predictions" / f"{loaded.spec.name}.json"
    if prediction_path.exists():
        if not resume or json.loads(prediction_path.read_text()) != prediction:
            raise ValueError(
                "Existing clinical prediction preserved; resume must match the frozen model."
            )
    else:
        atomic_json(prediction_path, prediction)
    protocol = BenchmarkProtocol.grouped(smoke=smoke)
    path = output_dir / "raw_model_runs" / f"{loaded.spec.name}.{protocol.name}.json"
    if path.exists():
        if not resume:
            raise ValueError("Existing clinical benchmark preserved; use matching resume.")
        result = json.loads(path.read_text())
    else:
        result = run_benchmark(loaded, protocol=protocol)
        atomic_json(path, result)
    validate_benchmark_result(result, protocol)
    if hashlib.sha256(model_path.read_bytes()).hexdigest() != frozen:
        raise ValueError("The frozen general model changed during clinical evaluation.")
    row = {**prediction, **result["aggregate"]}
    row["regret"] = recommendation_regret(pd.Series(row), row["recommendation"])
    row["raw_model_recommendation"] = "DNN" if row["predicted_gap"] > model.margin else "GBDT"
    row["regret_raw_model"] = recommendation_regret(pd.Series(row), row["raw_model_recommendation"])
    row["regret_always_gbdt"] = recommendation_regret(pd.Series(row), "GBDT")
    row["regret_always_dnn"] = recommendation_regret(pd.Series(row), "DNN")
    row["research_valid"] = result["research_valid"]
    row["protocol"] = protocol.name
    row["prediction_sha256"] = canonical_hash(prediction)
    row["limitation"] = (
        "Retrospective public task. No patient/session/time keys are supplied; "
        "signature grouping does not establish independence of unseen patients or hospitals."
    )
    atomic_json(output_dir / "outcomes" / f"{loaded.spec.name}.json", row)
    return row
