import numpy as np
import pandas as pd

FEATURE_SCHEMA_VERSION = "raw-training-v1"
META_FEATURES = (
    "n_samples",
    "n_features",
    "n_classes",
    "samples_per_feature",
    "categorical_fraction",
    "missing_fraction",
    "rows_with_missing_fraction",
    "constant_feature_fraction",
    "minority_class_fraction",
    "imbalance_ratio",
)


def characterize(X: pd.DataFrame, y: pd.Series) -> dict[str, int | float]:
    if X.empty:
        raise ValueError("Dataset must have at least one row and one feature.")
    if len(X) != len(y) or not X.index.equals(y.index):
        raise ValueError("Features and target must have matching rows and indices.")
    if y.isna().any():
        raise ValueError("Target contains missing values.")
    counts = y.value_counts()
    if len(counts) < 2:
        raise ValueError("Classification requires at least two target classes.")
    numeric = X.select_dtypes(include="number")
    if np.isinf(numeric.to_numpy(dtype=float)).any():
        raise ValueError("Numeric features contain infinite values.")
    return {
        "n_samples": len(X),
        "n_features": X.shape[1],
        "n_classes": len(counts),
        "samples_per_feature": len(X) / X.shape[1],
        "categorical_fraction": 1 - numeric.shape[1] / X.shape[1],
        "missing_fraction": float(X.isna().to_numpy().mean()),
        "rows_with_missing_fraction": float(X.isna().any(axis=1).mean()),
        "constant_feature_fraction": float((X.nunique(dropna=False) <= 1).mean()),
        "minority_class_fraction": float(counts.min() / len(y)),
        "imbalance_ratio": float(counts.max() / counts.min()),
    }


def characterize_for_recommendation(
    X: pd.DataFrame, y: pd.Series, *, grouped: bool = False, groups: pd.Series | None = None
) -> dict[str, float]:
    """Match the full benchmark's three raw outer-training descriptor samples."""
    from sklearn.model_selection import train_test_split

    characterize(X, y)
    if y.nunique() != 2 or y.value_counts().min() < 4:
        raise ValueError("Recommendation requires binary development labels and >=4 per class.")
    samples = []
    for seed in (42, 137, 2026):
        if grouped:
            from model_recommender.splitting import checked_group_splits, effective_groups

            source_groups = effective_groups(X, groups)
            train, _ = checked_group_splits(X, y, source_groups, folds=4, seed=seed)[0]
            train_X, train_y = X.iloc[train], y.iloc[train]
        else:
            train_X, _, train_y, _ = train_test_split(
                X, y, test_size=0.25, random_state=seed, stratify=y
            )
        samples.append(characterize(train_X, train_y))
    return {key: float(np.mean([sample[key] for sample in samples])) for key in META_FEATURES}
