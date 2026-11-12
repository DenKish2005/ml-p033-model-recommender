"""Held-out-dataset-family evaluation and recommendation regret metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import LeaveOneGroupOut

from model_recommender.meta_dataset import META_TARGET, validate_general_meta_dataset
from model_recommender.recommender import train_recommender


def recommendation_regret(row: pd.Series, selected: str) -> float:
    if selected not in {"GBDT", "DNN"}:
        raise ValueError("Selected pipeline must be GBDT or DNN.")
    gbdt = float(row["mean_balanced_accuracy_gbdt"])
    dnn = float(row["mean_balanced_accuracy_mlp"])
    selected_score = dnn if selected == "DNN" else gbdt
    return max(gbdt, dnn) - selected_score


def evaluate_recommender(
    frame: pd.DataFrame,
    *,
    model_name: str = "ridge",
    random_state: int = 42,
    margin: float = 0.01,
) -> tuple[pd.DataFrame, dict[str, object]]:
    required = {
        "dataset",
        "family",
        META_TARGET,
        "mean_balanced_accuracy_gbdt",
        "mean_balanced_accuracy_mlp",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Meta-dataset is missing columns: {sorted(missing)}")
    validate_general_meta_dataset(frame)
    if frame["family"].nunique() < 2:
        raise ValueError("Need at least two held-out dataset families for evaluation.")

    splitter = LeaveOneGroupOut()
    rows: list[dict[str, object]] = []
    for train_index, test_index in splitter.split(frame, groups=frame["family"]):
        train = frame.iloc[train_index]
        test = frame.iloc[test_index]
        if set(train["family"]) & set(test["family"]):
            raise ValueError("Meta-training and held-out source families overlap.")
        recommender = train_recommender(
            train,
            name=model_name,
            random_state=random_state,
            margin=margin,
        )
        predicted_gaps = recommender.predict_gap(test)
        recommendations = ["DNN" if value > margin else "GBDT" for value in predicted_gaps]
        operational = recommender.infer(test)

        training_mean_gbdt = float(train["mean_balanced_accuracy_gbdt"].mean())
        training_mean_dnn = float(train["mean_balanced_accuracy_mlp"].mean())
        best_fixed = "DNN" if training_mean_dnn > training_mean_gbdt else "GBDT"

        for position, (_, item) in enumerate(test.iterrows()):
            recommendation = recommendations[position]
            actual_gap = float(item[META_TARGET])
            oracle = "DNN" if actual_gap > 0 else "GBDT"
            rows.append(
                {
                    "dataset": item["dataset"],
                    "family": item["family"],
                    "actual_gap": actual_gap,
                    "predicted_gap": float(predicted_gaps[position]),
                    "recommendation": recommendation,
                    "actual_best_pipeline": oracle,
                    "correct_best_pipeline": recommendation == oracle,
                    "operational_recommendation": operational[position]["recommendation"],
                    "fallback_reason": operational[position]["fallback_reason"],
                    "regret_operational": recommendation_regret(
                        item, operational[position]["recommendation"]
                    ),
                    "near_tie": abs(actual_gap) <= margin,
                    "training_datasets": "|".join(sorted(train["dataset"])),
                    "regret": recommendation_regret(item, recommendation),
                    "regret_always_gbdt": recommendation_regret(item, "GBDT"),
                    "regret_always_dnn": recommendation_regret(item, "DNN"),
                    "best_fixed_from_training": best_fixed,
                    "regret_best_fixed": recommendation_regret(item, best_fixed),
                    "regret_oracle": 0.0,
                }
            )

    predictions = pd.DataFrame(rows).sort_values("dataset").reset_index(drop=True)
    summary = {
        "model": model_name,
        "margin": margin,
        "n_datasets": len(predictions),
        "n_families": int(frame["family"].nunique()),
        "best_pipeline_accuracy": float(predictions["correct_best_pipeline"].mean()),
        "mean_regret": float(predictions["regret"].mean()),
        "mean_regret_always_gbdt": float(predictions["regret_always_gbdt"].mean()),
        "mean_regret_always_dnn": float(predictions["regret_always_dnn"].mean()),
        "mean_regret_best_fixed": float(predictions["regret_best_fixed"].mean()),
        "rmse_gap": float(
            np.sqrt(np.mean((predictions["predicted_gap"] - predictions["actual_gap"]) ** 2))
        ),
        "mae_gap": float(np.abs(predictions["predicted_gap"] - predictions["actual_gap"]).mean()),
        "mean_regret_operational": float(predictions["regret_operational"].mean()),
        "n_near_ties": int(predictions["near_tie"].sum()),
        "primary": model_name == "ridge",
        "uncertainty": bootstrap_regret_difference(predictions),
        "interpretation": (
            "Exploratory small-corpus estimate; no broad superiority claim."
            if len(predictions) < 20
            else "Conditional held-out-family estimate for the registered corpus."
        ),
    }
    return predictions, summary


def bootstrap_regret_difference(
    predictions: pd.DataFrame, *, samples: int = 2000, seed: int = 42
) -> dict:
    """Resample complete families; preserve paired losses and equal dataset weighting."""
    if samples < 2 or predictions.empty:
        raise ValueError("Bootstrap requires nonempty predictions and >=2 resamples.")
    delta = predictions["regret"].to_numpy() - predictions["regret_best_fixed"].to_numpy()
    if not np.isfinite(delta).all() or predictions["family"].isna().any():
        raise ValueError("Bootstrap needs complete finite paired family outcomes.")
    families = predictions["family"].unique()
    blocks = [delta[predictions["family"].to_numpy() == f] for f in families]
    rng = np.random.default_rng(seed)
    means = [
        float(np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))]).mean())
        for _ in range(samples)
    ]
    low, high = np.quantile(means, [0.025, 0.975])
    return {
        "method": "paired family-cluster percentile bootstrap",
        "samples": samples,
        "seed": seed,
        "mean_regret_difference": float(delta.mean()),
        "ci95": [float(low), float(high)],
        "n_families": len(families),
        "reliable_for_population_claim": len(families) >= 20,
        "limitation": (
            "Conditional on fixed OOF predictions; does not include retraining uncertainty."
        ),
    }


def margin_sensitivity(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for margin in (0.0, 0.005, 0.01, 0.02):
        # Loss under the other pipeline is fixed by the sign and magnitude of the paired gap.
        choose_mlp = predictions["predicted_gap"].to_numpy() > margin
        gap = predictions["actual_gap"].to_numpy()
        regret = np.where(choose_mlp, np.maximum(-gap, 0), np.maximum(gap, 0))
        rows.append(
            {"margin": margin, "mean_regret": float(regret.mean()), "primary": margin == 0.01}
        )
    return pd.DataFrame(rows)


def feature_ablations(frame: pd.DataFrame) -> pd.DataFrame:
    from model_recommender.meta_dataset import meta_feature_columns

    features = meta_feature_columns(frame)
    groups = {
        "size": {"n_samples", "n_features", "samples_per_feature"},
        "missingness": {"missing_fraction", "rows_with_missing_fraction"},
        "class_balance": {"minority_class_fraction", "imbalance_ratio"},
    }
    rows = []
    for group, excluded in groups.items():
        if not (excluded & set(features)):
            continue
        _, summary = evaluate_recommender(frame.drop(columns=list(excluded & set(frame))))
        rows.append(
            {
                "excluded_group": group,
                "mean_regret": summary["mean_regret"],
                "mae_gap": summary["mae_gap"],
                "interpretation": "secondary, noncausal",
            }
        )
    return pd.DataFrame(rows)
