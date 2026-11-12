"""Regression meta-models that predict MLP-minus-GBDT performance advantage."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

from model_recommender.artifacts import atomic_json, canonical_hash
from model_recommender.features import FEATURE_SCHEMA_VERSION, META_FEATURES
from model_recommender.meta_dataset import META_TARGET, validate_general_meta_dataset


@dataclass
class TrainedRecommender:
    name: str
    estimator: object
    features: list[str]
    margin: float = 0.01
    training_ranges: dict | None = None
    fallback: str = "GBDT"
    sampling: str = "stratified-v1"
    training_datasets: list[str] | None = None

    def predict_gap(self, frame: pd.DataFrame) -> np.ndarray:
        if not set(self.features) <= set(frame):
            raise ValueError("Input does not contain the saved model's feature schema.")
        if not np.isfinite(frame[self.features].to_numpy(dtype=float)).all():
            raise ValueError("Recommendation descriptors must be finite numeric values.")
        values = np.asarray(self.estimator.predict(frame[self.features]), dtype=float)
        if not np.isfinite(values).all():
            raise ValueError("Recommender produced non-finite predictions.")
        return values

    def recommend(self, frame: pd.DataFrame) -> list[str]:
        return ["DNN" if value > self.margin else "GBDT" for value in self.predict_gap(frame)]

    def infer(self, frame: pd.DataFrame) -> list[dict]:
        gaps = self.predict_gap(frame)
        results = []
        for (_, row), gap in zip(frame.iterrows(), gaps, strict=True):
            outside = [
                name
                for name, (low, high) in (self.training_ranges or {}).items()
                if not low <= float(row[name]) <= high
            ]
            results.append(
                {
                    "predicted_gap": float(gap),
                    "recommendation": self.fallback
                    if outside
                    else ("DNN" if gap > self.margin else "GBDT"),
                    "fallback_reason": "outside_training_ranges" if outside else None,
                    "out_of_domain_features": outside,
                    "margin": self.margin,
                    "feature_schema": FEATURE_SCHEMA_VERSION,
                    "sampling": self.sampling,
                }
            )
        return results


def make_meta_estimator(name: str, *, random_state: int = 42):
    if name == "dummy_mean":
        return DummyRegressor(strategy="mean")
    if name == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    if name == "decision_tree":
        return DecisionTreeRegressor(max_depth=3, min_samples_leaf=2, random_state=random_state)
    if name == "random_forest":
        return RandomForestRegressor(
            n_estimators=300,
            max_depth=5,
            min_samples_leaf=2,
            random_state=random_state,
            n_jobs=1,
        )
    raise ValueError(f"Unknown recommender model: {name!r}")


def train_recommender(
    frame: pd.DataFrame,
    *,
    name: str = "ridge",
    random_state: int = 42,
    margin: float = 0.01,
    sampling: str = "stratified-v1",
) -> TrainedRecommender:
    if META_TARGET not in frame:
        raise ValueError(f"Meta-dataset is missing target column {META_TARGET!r}.")
    features = validate_general_meta_dataset(frame)
    if not np.isfinite(margin) or margin < 0:
        raise ValueError("Recommendation margin must be finite and nonnegative.")
    if len(frame) < 2:
        raise ValueError("Need at least two datasets to fit a recommender.")
    X = frame[features]
    y = frame[META_TARGET]
    if X.isna().any().any() or y.isna().any():
        raise ValueError("Meta-dataset contains missing values.")
    estimator = make_meta_estimator(name, random_state=random_state)
    estimator.fit(X, y)
    fallback = "DNN" if y.mean() > 0 else "GBDT"
    return TrainedRecommender(
        name=name,
        estimator=estimator,
        features=features,
        margin=margin,
        training_ranges={f: [float(X[f].min()), float(X[f].max())] for f in features},
        fallback=fallback,
        sampling=sampling,
        training_datasets=frame["dataset"].tolist(),
    )


class JsonRegressor:
    """Predict from inert numeric JSON. Loading never executes Python or pickle content."""

    def __init__(self, state):
        self.state = state

    def predict(self, frame):
        X = np.asarray(frame, dtype=float)
        state = self.state
        if state["kind"] == "linear":
            return ((X - state["mean"]) / state["scale"]) @ np.array(state["coef"]) + state[
                "intercept"
            ]
        if state["kind"] == "constant":
            return np.full(len(X), state["value"])
        predictions = []
        for tree in state["trees"]:
            values = []
            for row in X:
                node = 0
                while tree["left"][node] != -1:
                    node = (
                        tree["left"][node]
                        if np.float32(row[tree["feature"][node]]) <= tree["threshold"][node]
                        else tree["right"][node]
                    )
                values.append(tree["value"][node])
            predictions.append(values)
        return np.mean(predictions, axis=0)


def save_recommender(model: TrainedRecommender, path: Path) -> dict:
    estimator = model.estimator
    if isinstance(estimator, JsonRegressor):
        state = estimator.state
    elif model.name == "ridge":
        scaler, ridge = estimator.steps[0][1], estimator.steps[1][1]
        state = {
            "kind": "linear",
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
            "coef": ridge.coef_.tolist(),
            "intercept": float(ridge.intercept_),
        }
    elif model.name == "dummy_mean":
        state = {"kind": "constant", "value": float(estimator.constant_.ravel()[0])}
    else:
        trees = estimator.estimators_ if model.name == "random_forest" else [estimator]
        state = {
            "kind": "trees",
            "trees": [
                {
                    "left": t.tree_.children_left.tolist(),
                    "right": t.tree_.children_right.tolist(),
                    "feature": t.tree_.feature.tolist(),
                    "threshold": t.tree_.threshold.tolist(),
                    "value": t.tree_.value.ravel().tolist(),
                }
                for t in trees
            ],
        }
    payload = {
        "artifact_version": 1,
        "feature_schema": FEATURE_SCHEMA_VERSION,
        "model": model.name,
        "features": model.features,
        "margin": model.margin,
        "training_ranges": model.training_ranges,
        "fallback": model.fallback,
        "sampling": model.sampling,
        "training_datasets": model.training_datasets,
        "clinical_training_rows": 0,
        "state": state,
    }
    payload["sha256"] = canonical_hash(payload)
    atomic_json(path, payload)
    return payload


def load_recommender(path: Path) -> TrainedRecommender:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Model artifact must be a JSON object.")
    fingerprint = payload.pop("sha256", None)
    if canonical_hash(payload) != fingerprint:
        raise ValueError("Model artifact checksum mismatch.")
    if (
        payload.get("artifact_version") != 1
        or payload.get("feature_schema") != FEATURE_SCHEMA_VERSION
    ):
        raise ValueError("Unsupported model artifact/feature schema version.")
    if payload.get("clinical_training_rows") != 0 or not payload.get("training_datasets"):
        raise ValueError("Model must carry a general-only training manifest.")
    if not set(payload["features"]) <= set(META_FEATURES) or len(set(payload["features"])) != len(
        payload["features"]
    ):
        raise ValueError("Invalid saved feature schema.")
    if payload["state"].get("kind") not in {"linear", "constant", "trees"}:
        raise ValueError("Unsupported inert model representation.")
    if payload.get("sampling") not in {"stratified-v1", "grouped-v1"}:
        raise ValueError("Unsupported descriptor sampling contract.")
    if not payload["features"] or payload.get("fallback") not in {"GBDT", "DNN"}:
        raise ValueError("Invalid model feature/fallback contract.")
    if (
        not isinstance(payload.get("margin"), (int, float))
        or not np.isfinite(payload["margin"])
        or payload["margin"] < 0
    ):
        raise ValueError("Invalid saved decision margin.")
    state, width = payload["state"], len(payload["features"])
    try:
        if state["kind"] == "linear":
            for key in ("mean", "scale", "coef"):
                values = np.asarray(state[key], dtype=float)
                if values.shape != (width,) or not np.isfinite(values).all():
                    raise ValueError("Invalid saved linear dimensions/values.")
            if min(state["scale"]) <= 0 or not np.isfinite(state["intercept"]):
                raise ValueError("Invalid saved linear scale/intercept.")
        elif state["kind"] == "constant":
            if not np.isfinite(state["value"]):
                raise ValueError("Invalid saved constant.")
        else:
            if not state["trees"]:
                raise ValueError("Saved tree ensemble is empty.")
            for tree in state["trees"]:
                size = len(tree["left"])
                if not size or any(
                    len(tree[k]) != size for k in ("right", "feature", "threshold", "value")
                ):
                    raise ValueError("Invalid saved tree dimensions.")
                if not np.isfinite(tree["threshold"]).all() or not np.isfinite(tree["value"]).all():
                    raise ValueError("Non-finite saved tree values.")
                seen, pending = set(), [0]
                while pending:
                    node = pending.pop()
                    if type(node) is not int or node in seen or not 0 <= node < size:
                        raise ValueError("Invalid/cyclic saved tree graph.")
                    seen.add(node)
                    left, right = tree["left"][node], tree["right"][node]
                    if left == -1 and right == -1:
                        continue
                    if not 0 <= tree["feature"][node] < width:
                        raise ValueError("Invalid saved split feature.")
                    pending.extend([left, right])
                if len(seen) != size:
                    raise ValueError("Unreachable saved tree nodes.")
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Malformed inert model state.") from exc
    return TrainedRecommender(
        name=payload["model"],
        estimator=JsonRegressor(payload["state"]),
        features=payload["features"],
        margin=payload["margin"],
        training_ranges=payload["training_ranges"],
        fallback=payload["fallback"],
        sampling=payload["sampling"],
        training_datasets=payload["training_datasets"],
    )
