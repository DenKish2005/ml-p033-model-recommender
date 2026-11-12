#!/usr/bin/env python3
"""Supplementary five-fold classification evaluation for the course submission."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from threadpoolctl import threadpool_limits

from model_recommender.artifacts import atomic_json
from model_recommender.datasets import load_dataset, read_registry
from model_recommender.model_families import build_estimator, candidates_for_family
from model_recommender.preprocessing import (
    fit_transform_checked,
    make_preprocessor,
    transform_checked,
)
from model_recommender.splitting import checked_group_splits, predictor_groups


def main():
    loaded = load_dataset(read_registry(Path("configs/datasets/study.toml"))["credit-g"])
    groups = predictor_groups(loaded.X)
    splits = checked_group_splits(loaded.X, loaded.y, groups, folds=5, seed=42)
    output = {
        "dataset": "credit-g",
        "purpose": (
            "Supplementary course five-fold evaluation of fixed defaults; not "
            "meta-learning labels or primary HPO results"
        ),
        "folds": 5,
        "seed": 42,
        "models": {},
    }
    for family in ("GBDT", "DNN"):
        candidate = candidates_for_family(family, count=1)[0]
        rows = []
        for fold, (train, test) in enumerate(splits):
            preprocessor = make_preprocessor(loaded.X.iloc[train], scale_numeric=family == "DNN")
            train_X = fit_transform_checked(preprocessor, loaded.X.iloc[train])
            test_X = transform_checked(preprocessor, loaded.X.iloc[test])
            model = build_estimator(candidate, random_state=42)
            with threadpool_limits(limits=1):
                model.fit(train_X, loaded.y.iloc[train])
            true = loaded.y.iloc[test]
            predicted, probabilities = model.predict(test_X), model.predict_proba(test_X)[:, 1]
            rows.append(
                {
                    "fold": fold,
                    "accuracy": float(accuracy_score(true, predicted)),
                    "balanced_accuracy": float(balanced_accuracy_score(true, predicted)),
                    "precision": float(precision_score(true, predicted, zero_division=0)),
                    "recall": float(recall_score(true, predicted, zero_division=0)),
                    "f1": float(f1_score(true, predicted, zero_division=0)),
                    "roc_auc": float(roc_auc_score(true, probabilities)),
                    "group_overlap": 0,
                }
            )
        output["models"][family] = {
            "folds": rows,
            "mean": {
                k: float(np.mean([r[k] for r in rows]))
                for k in ("accuracy", "balanced_accuracy", "precision", "recall", "f1", "roc_auc")
            },
        }
    atomic_json(Path("results/study/course_five_fold.json"), output)
    print("Saved supplementary credit-g five-fold evaluation")


if __name__ == "__main__":
    main()
