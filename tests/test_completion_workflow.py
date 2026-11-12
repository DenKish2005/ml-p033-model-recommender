"""Contracts across data fences, grouped partitions, portable models and transfer."""

import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from sklearn.datasets import make_classification

from model_recommender.artifacts import canonical_hash
from model_recommender.clinical import evaluate_clinical_dataset
from model_recommender.datasets import LoadedDataset, read_registry
from model_recommender.evaluation import bootstrap_regret_difference, evaluate_recommender
from model_recommender.features import characterize_for_recommendation
from model_recommender.meta_dataset import META_TARGET, build_meta_dataset
from model_recommender.recommender import load_recommender, save_recommender, train_recommender
from model_recommender.result_validation import validate_benchmark_result
from model_recommender.runner import BenchmarkProtocol, run_benchmark
from model_recommender.splitting import checked_group_splits, predictor_groups, temporal_holdout


@pytest.fixture
def meta():
    return pd.DataFrame(
        {
            "dataset": [f"test:{i}" for i in range(6)],
            "family": ["a", "a", "b", "c", "d", "e"],
            "clinical": [False] * 6,
            "n_samples": [60, 120, 240, 480, 600, 900],
            "missing_fraction": [0, 0.01, 0.02, 0.03, 0.1, 0.2],
            "mean_balanced_accuracy_gbdt": [0.8, 0.7, 0.6, 0.8, 0.7, 0.8],
            "mean_balanced_accuracy_mlp": [0.7, 0.8, 0.7, 0.7, 0.8, 0.7],
            META_TARGET: [-0.1, 0.1, 0.1, -0.1, 0.1, -0.1],
        }
    )


@pytest.mark.parametrize("where", ["train", "evaluate"])
@pytest.mark.parametrize("bad", [True, "false", None, 0])
def test_clinical_flags_cannot_bypass_general_fence(meta, where, bad):
    meta["clinical"] = meta["clinical"].astype(object)
    meta.loc[0, "clinical"] = bad
    with pytest.raises(ValueError, match="clinical=false"):
        (train_recommender if where == "train" else evaluate_recommender)(meta)


@pytest.mark.parametrize("column", ["numeric_outcome", "development_only", "result_mode"])
def test_feature_and_development_injection_rejected(meta, column):
    meta[column] = 1
    with pytest.raises(ValueError):
        train_recommender(meta)


@pytest.mark.parametrize("model", ["ridge", "dummy_mean", "decision_tree", "random_forest"])
def test_inert_json_roundtrip_and_corruption(meta, tmp_path, model):
    trained = train_recommender(meta, name=model, sampling="grouped-v1")
    path = tmp_path / "model.json"
    save_recommender(trained, path)
    loaded = load_recommender(path)
    assert loaded.predict_gap(meta) == pytest.approx(trained.predict_gap(meta), abs=1e-12)
    assert loaded.recommend(meta) == trained.recommend(meta)
    payload = json.loads(path.read_text())
    payload["margin"] = 100
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="checksum"):
        load_recommender(path)


def test_ood_fallback_and_nonfinite_input(meta):
    model = train_recommender(meta)
    unseen = meta.iloc[[0]].copy()
    unseen["n_samples"] = 100000
    prediction = model.infer(unseen)[0]
    assert prediction["fallback_reason"] == "outside_training_ranges"
    assert prediction["recommendation"] == model.fallback
    unseen["n_samples"] = np.inf
    with pytest.raises(ValueError, match="finite"):
        model.infer(unseen)


def test_entire_meta_family_is_held_out(meta):
    predictions, summary = evaluate_recommender(meta)
    family_map = meta.set_index("dataset")["family"]
    for _, row in predictions.iterrows():
        assert all(family_map[d] != row["family"] for d in row["training_datasets"].split("|"))
    assert len(predictions) == meta["dataset"].nunique()
    assert summary["uncertainty"]["n_families"] == 5


def test_bootstrap_preserves_paired_constant_difference():
    table = pd.DataFrame(
        {
            "family": ["a", "a", "b", "c"],
            "regret": [0.15, 0.25, 0.35, 0.45],
            "regret_best_fixed": [0.1, 0.2, 0.3, 0.4],
        }
    )
    a = bootstrap_regret_difference(table)
    assert a == bootstrap_regret_difference(table)
    assert a["ci95"] == pytest.approx([0.05, 0.05])


def test_duplicate_and_board_symmetry_groups():
    X = pd.DataFrame({"a": [0, 0, 1, 1, 2, 2, 3, 3] * 4})
    y = pd.Series([0, 0, 1, 1, 0, 0, 1, 1] * 4)
    groups = predictor_groups(X)
    for train, test in checked_group_splits(X, y, groups, folds=2, seed=42):
        assert not set(groups.iloc[train]) & set(groups.iloc[test])
    board = np.array(list("xoboxobxo")).reshape(3, 3)
    boards = pd.DataFrame(
        [board.ravel(), np.rot90(board).ravel()], columns=[f"{i}-square" for i in range(9)]
    )
    assert predictor_groups(boards).nunique() == 1


def test_temporal_split_purges_patients_at_boundary():
    times = pd.Series(pd.date_range("2026-01-01", periods=8))
    groups = pd.Series([1, 2, 3, 4, 5, 6, 1, 7])
    train, test = temporal_holdout(times, groups)
    assert times.iloc[train].max() < times.iloc[test].min()
    assert not set(groups.iloc[train]) & set(groups.iloc[test])


@pytest.fixture
def grouped_data():
    values, target = make_classification(
        n_samples=64, n_features=4, n_informative=3, n_redundant=0, random_state=7
    )
    X, y = pd.DataFrame(values, columns=["a", "b", "c", "d"]), pd.Series(target)
    spec = replace(
        read_registry()["credit-g"],
        name="test-grouped",
        openml_id=900500,
        expected_rows=64,
        numeric_features=list(X.columns),
        categorical_features=[],
        split_strategy="grouped",
    )
    return LoadedDataset(spec, X, y)


def test_grouped_smoke_evidence_and_matched_descriptors(grouped_data):
    protocol = BenchmarkProtocol.grouped(smoke=True)
    result = run_benchmark(grouped_data, protocol=protocol)
    validate_benchmark_result(result, protocol)
    assert result["research_valid"] is False
    assert all(s["group_overlap"] == 0 for s in result["outer_splits"])
    descriptors = characterize_for_recommendation(grouped_data.X, grouped_data.y, grouped=True)
    # Full sampler uses three seeds; compare its first seed directly to saved smoke data.
    assert result["outer_splits"][0]["meta_features"]["n_features"] == descriptors["n_features"]
    result["outer_splits"][0]["group_overlap"] = 1
    with pytest.raises(ValueError, match="group_overlap"):
        validate_benchmark_result(result, protocol)


def test_unsupported_split_never_silently_falls_back(grouped_data):
    grouped_data.spec = replace(grouped_data.spec, split_strategy="temporal")
    with pytest.raises(ValueError, match="Unsupported split"):
        run_benchmark(grouped_data)


def test_clinical_prediction_written_before_benchmark(meta, grouped_data, tmp_path, monkeypatch):
    from model_recommender import clinical

    model_path = tmp_path / "model.json"
    save_recommender(train_recommender(meta, sampling="grouped-v1"), model_path)
    before = model_path.read_bytes()
    grouped_data.spec = replace(grouped_data.spec, clinical=True)
    out = tmp_path / "transfer"

    def interrupted(*args, **kwargs):
        assert (out / "predictions" / "test-grouped.json").exists()
        raise RuntimeError("Interrupted after prospective prediction")

    monkeypatch.setattr(clinical, "run_benchmark", interrupted)
    with pytest.raises(RuntimeError, match="Interrupted"):
        evaluate_clinical_dataset(grouped_data, model_path, out)
    assert model_path.read_bytes() == before


def test_corrupt_evidence_never_becomes_grouped_meta(tmp_path):
    from benchmark_artifacts import complete_result

    result = complete_result()
    result["protocol"]["name"] = "grouped-full"
    path = tmp_path / "spoof.json"
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError):
        build_meta_dataset([path], protocol_name="grouped-full")


def test_saved_schema_rejects_numeric_outcome_even_with_new_checksum(meta, tmp_path):
    path = tmp_path / "model.json"
    payload = save_recommender(train_recommender(meta), path)
    payload.pop("sha256")
    payload["features"] = [META_TARGET]
    payload["sha256"] = canonical_hash(payload)
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="feature schema"):
        load_recommender(path)


def test_patient_and_signature_connections_are_both_protected():
    from model_recommender.splitting import effective_groups

    X = pd.DataFrame({"measurement": [1, 2, 2, 3, 4]})
    patients = pd.Series(["a", "a", "b", "b", "c"])
    groups = effective_groups(X, patients)
    assert groups.iloc[:4].nunique() == 1
    assert groups.iloc[4] != groups.iloc[0]


def test_matching_group_sampler_exactly_reconstructs_full_training_descriptors(grouped_data):
    from model_recommender.features import characterize

    expected = []
    groups = predictor_groups(grouped_data.X)
    for seed in (42, 137, 2026):
        train, _ = checked_group_splits(grouped_data.X, grouped_data.y, groups, folds=4, seed=seed)[
            0
        ]
        expected.append(characterize(grouped_data.X.iloc[train], grouped_data.y.iloc[train]))
    result = characterize_for_recommendation(grouped_data.X, grouped_data.y, grouped=True)
    assert result == {key: np.mean([r[key] for r in expected]) for key in expected[0]}


def test_cyclic_inert_tree_is_rejected(meta, tmp_path):
    path = tmp_path / "tree.json"
    payload = save_recommender(train_recommender(meta, name="decision_tree"), path)
    payload.pop("sha256")
    payload["state"]["trees"][0]["left"][0] = 0
    payload["sha256"] = canonical_hash(payload)
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="cyclic"):
        load_recommender(path)


@pytest.mark.parametrize("test_fraction", [0, 1, -0.1, 1.1])
def test_invalid_temporal_fraction_is_rejected(test_fraction):
    with pytest.raises(ValueError, match="test_fraction"):
        temporal_holdout(pd.Series([1, 2]), pd.Series([1, 2]), test_fraction=test_fraction)


def test_raw_source_cache_tampering_is_rejected(tmp_path):
    import gzip
    import hashlib

    from model_recommender.datasets import source_cache_integrity

    content = b"released ARFF source bytes"
    spec = replace(
        read_registry()["credit-g"],
        md5_checksum=hashlib.md5(content, usedforsecurity=False).hexdigest(),
    )
    path = tmp_path / "credit-g.arff.gz"
    path.write_bytes(gzip.compress(content))
    assert (
        source_cache_integrity(spec, tmp_path)["raw_arff_sha256"]
        == hashlib.sha256(content).hexdigest()
    )
    path.write_bytes(gzip.compress(b"tampered bytes"))
    with pytest.raises(ValueError, match="checksum"):
        source_cache_integrity(spec, tmp_path)


def test_unavailable_raw_bytes_are_never_claimed_as_verified(tmp_path):
    from model_recommender.datasets import source_cache_integrity

    spec = read_registry()["credit-g"]
    assert source_cache_integrity(spec, tmp_path, required=False) is None
    with pytest.raises(ValueError, match="No downloaded"):
        source_cache_integrity(spec, tmp_path)
