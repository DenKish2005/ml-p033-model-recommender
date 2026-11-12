#!/usr/bin/env python3
"""Pin the prospectively selected public study pool from live OpenML metadata."""

from __future__ import annotations

import argparse
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from model_recommender.artifacts import atomic_json, canonical_hash
from model_recommender.audit import audit_dataset
from model_recommender.datasets import load_dataset, read_registry

GENERAL_IDS = [
    3,
    31,
    40,
    44,
    50,
    59,
    333,
    334,
    335,
    1049,
    1050,
    1063,
    1067,
    1068,
    1462,
    1467,
    1479,
    1489,
    1494,
    1504,
    40983,
]
CLINICAL_IDS = [37, 43, 53]


def metadata(source_id):
    cache = Path(f"artifacts/source_metadata/{source_id}.json")
    if cache.exists():
        return json.loads(cache.read_text())
    result = {}
    for key, suffix in (
        ("description", str(source_id)),
        ("features", f"features/{source_id}"),
        ("qualities", f"qualities/{source_id}"),
    ):
        with urllib.request.urlopen(
            f"https://www.openml.org/api/v1/json/data/{suffix}", timeout=60
        ) as r:
            result[key] = json.load(r)
    atomic_json(cache, result)
    return result


def spec_from_metadata(source_id):
    raw = metadata(source_id)
    description = raw["description"]["data_set_description"]
    features = raw["features"]["data_features"]["feature"]
    quality = {q["name"]: q["value"] for q in raw["qualities"]["data_qualities"]["quality"]}
    target = next(f for f in features if f["is_target"] == "true")
    labels = target["nominal_value"]
    if len(labels) != 2:
        raise ValueError(f"{source_id}: not binary")
    excluded = [
        f["name"]
        for f in features
        if f.get("is_ignore") == "true" or f.get("is_row_identifier") == "true"
    ]
    if source_id == 1467:
        excluded += ["V1", "V2"]  # Study and simulation identifiers, not model parameters.
    if source_id == 1504:
        excluded += [f"V{i}" for i in range(28, 34)]  # Other fault labels leak the target.
    predictors = [f for f in features if f["is_target"] != "true" and f["name"] not in excluded]
    family = (
        "nasa-mdp-software"
        if source_id in {1049, 1050, 1063, 1067, 1068}
        else "uci-monks"
        if source_id in {333, 334, 335}
        else f"openml-source-{source_id}"
    )
    positive = {31: "bad", 37: "tested_positive", 40: "Mine", 43: "2", 53: "present"}.get(
        source_id, labels[-1]
    )
    return dict(
        name=description["name"],
        openml_id=source_id,
        version=int(description["version"]),
        md5_checksum=description["md5_checksum"],
        source_url=f"https://www.openml.org/d/{source_id}",
        original_source_url=description.get(
            "original_data_url", f"https://www.openml.org/d/{source_id}"
        ),
        license=description.get("licence", "not reported"),
        family=family,
        clinical=source_id in CLINICAL_IDS,
        target=target["name"],
        positive_class=positive,
        class_labels=labels,
        expected_rows=int(float(quality["NumberOfInstances"])),
        numeric_features=[
            f["name"] for f in predictors if f["data_type"] in {"numeric", "integer", "real"}
        ],
        categorical_features=[f["name"] for f in predictors if f["data_type"] == "nominal"],
        excluded_features=excluded,
        split_strategy="grouped",
        split_notes=(
            "Grouped-v1 keeps identical predictor signatures together; tic-tac-toe "
            "also groups D4 board symmetries. No unavailable subject/session/time "
            "identifiers are inferred. These are retrospective benchmark tasks, not "
            "longitudinal clinical deployment evaluations."
        ),
        selection_reason=(
            "Prospective binary public tabular pool, selected by size/domain before "
            "model outcomes; original source attribution retained in metadata "
            "snapshot."
        ),
    )


def write_registry(path, specs):
    lines = ["schema_version = 1", ""]
    for spec in specs:
        lines.append("[[datasets]]")
        for key, value in spec.items():
            lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=6) as pool:
        specs = list(pool.map(spec_from_metadata, [*GENERAL_IDS, *CLINICAL_IDS]))
    for clinical, path in (
        (False, Path("configs/datasets/study.toml")),
        (True, Path("configs/datasets/clinical.toml")),
    ):
        write_registry(path, [s for s in specs if s["clinical"] == clinical])
    freeze = {
        "registered_utc": datetime.now(UTC).isoformat(),
        "protocol": "grouped-full",
        "base_protocol": (
            "grouped-v1: three shuffled stratified 4-group-fold outer holdouts, three"
            " inner group folds, 20 candidates per pipeline"
        ),
        "outer_seeds": [42, 137, 2026],
        "primary_meta_model": "scaled Ridge alpha=1",
        "feature_schema": "raw-training-v1",
        "margin": 0.01,
        "meta_evaluation": "leave one complete source family out",
        "primary_metric": (
            "equal-dataset mean regret difference: Ridge minus training-selected best fixed"
        ),
        "secondary": [
            "dummy_mean",
            "decision_tree",
            "random_forest",
            "operational OOD fallback",
            "feature-group ablations",
            "margin sensitivity",
        ],
        "uncertainty": {
            "method": (
                "paired family-cluster percentile bootstrap conditional on fixed OOF predictions"
            ),
            "samples": 2000,
            "seed": 42,
        },
        "source_selection": (
            "Binary tasks <=6000 rows and <=100 predictors. Adult excluded "
            "prospectively for cost; related NASA and MONK tasks share families. "
            "Clinical sources never enter general selection/training."
        ),
        "general_sources": [s for s in specs if not s["clinical"]],
        "clinical_sources": [s for s in specs if s["clinical"]],
        "source_exclusions": {
            "climate-model-simulation-crashes": ["V1", "V2"],
            "steel-plates-fault": [f"V{i}" for i in range(28, 34)],
        },
        "limits": (
            "Public OpenML metadata is not an independent permission grant; raw data "
            "are not redistributed. No external cohort/temporal independence or "
            "population superiority is claimed. Secondary comparisons do not replace "
            "primary Ridge."
        ),
    }
    freeze["sha256"] = canonical_hash(freeze)
    manifest = Path("results/manifests/study_freeze.json")
    if manifest.exists():
        existing = json.loads(manifest.read_text())
        if (
            existing["general_sources"] != freeze["general_sources"]
            or existing["clinical_sources"] != freeze["clinical_sources"]
        ):
            raise SystemExit(
                "Pinned sources differ. Existing freeze preserved; review a new study identity."
            )
        print("Existing prospective freeze preserved.", flush=True)
    else:
        atomic_json(manifest, freeze)
    atomic_json(
        Path("docs/sources/study_metadata.json"),
        {str(i): metadata(i) for i in [*GENERAL_IDS, *CLINICAL_IDS]},
    )
    if args.fetch:
        registry = {
            **read_registry(Path("configs/datasets/study.toml")),
            **read_registry(Path("configs/datasets/clinical.toml")),
        }

        def fetch(spec):
            try:
                loaded = load_dataset(spec)
                audit = audit_dataset(loaded)
                atomic_json(Path(f"results/summaries/dataset_audits/{spec.name}.json"), audit)
                print(f"Fetched {spec.name}: {len(loaded.X)} rows", flush=True)
                return {"dataset": spec.name, "status": "success", "audit": audit}
            except Exception as exc:
                print(f"Failed {spec.name}: {exc}", flush=True)
                return {"dataset": spec.name, "status": "failure", "reason": str(exc)}

        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(fetch, registry.values()))
        atomic_json(Path("results/manifests/data_acquisition.json"), outcomes)
        if any(o["status"] != "success" for o in outcomes):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
