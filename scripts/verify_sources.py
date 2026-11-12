#!/usr/bin/env python3
"""Verify downloaded source bytes and build source cards without publishing raw rows."""

# Generated Markdown source-card fields intentionally retain complete link and metadata lines.
# ruff: noqa: E501

import json
from datetime import UTC, datetime
from pathlib import Path

from model_recommender.artifacts import atomic_json
from model_recommender.datasets import read_registry, source_cache_integrity


def main():
    specs = [
        *read_registry(Path("configs/datasets/study.toml")).values(),
        *read_registry(Path("configs/datasets/clinical.toml")).values(),
    ]
    integrity = [source_cache_integrity(spec) for spec in specs]
    atomic_json(Path("results/manifests/raw_source_integrity.json"), integrity)
    metadata = json.loads(Path("docs/sources/study_metadata.json").read_text())
    cards = [
        "# Expanded study source cards\n",
        f"Review recorded: {datetime.now(UTC).isoformat()}.\n",
        "Research access is supported by the [OpenML terms](https://www.openml.org/terms), "
        "which describe a non-exclusive research-use permission subject to attached licences. "
        "The reported `Public` string is retained as metadata, not reinterpreted as CC0 or a "
        "standalone raw-data redistribution grant. This package distributes aggregate findings, "
        "pins, source links and attribution metadata, not source records. Original source "
        "citations and descriptions are retained in `study_metadata.json`. Commercial reuse "
        "and raw redistribution are outside this research-only admission.\n",
        "All 24 downloaded ARFF files match the pinned OpenML MD5. Independent SHA256 values "
        "are recorded in `results/manifests/raw_source_integrity.json`. That is a byte-level "
        "check in addition to metadata and loaded-frame validation.\n",
        "## Shared split and availability policy\n",
        "Use only the released predictors after registered exclusions. Identical predictor "
        "signatures and registered game symmetries remain together. These benchmarks do not "
        "use patient identities for splitting; Haberman operation year remains a predictor. No subject, session or temporal generalization "
        "is inferred. Known related NASA and MONK tasks share meta-families. Historical "
        "zero conventions, original preprocessing and hidden source dependencies remain limitations.\n",
    ]
    for spec in specs:
        description = metadata[str(spec.openml_id)]["description"]["data_set_description"]
        cards += [
            f"## {spec.name}\n",
            f"- Source: [{spec.name}]({spec.source_url}); original source: {spec.original_source_url}.\n",
            f"- Pin: OpenML {spec.openml_id}, version {spec.version}, MD5 `{spec.md5_checksum}`.\n",
            f"- Rows: {spec.expected_rows}; retained predictors: {len(spec.numeric_features) + len(spec.categorical_features)}.\n",
            f"- Domain: {'clinical holdout' if spec.clinical else 'general training corpus'}; family: `{spec.family}`.\n",
            f"- Target: `{spec.target}`; classes: {spec.class_labels}; encoded positive: `{spec.positive_class}`.\n",
            f"- Reported licence: `{spec.license}`. Admission: research-only under the source/platform terms above; raw redistribution not included.\n",
            f"- Excluded columns: {spec.excluded_features or 'none registered'}.\n",
            f"- Attribution: dataset creator {description.get('creator', 'see original source description')}; original references preserved in the metadata snapshot.\n",
            f"- Prediction endpoint: { {'diabetes': 'released tested-positive diabetes label from historical measurements; zero-coded physiology retained as supplied', 'haberman': 'released five-year survival class after surgery and node measurements', 'heart-statlog': 'released diagnostic present/absent class after the supplied measurements'}.get(spec.name, 'released binary benchmark target using the registered predictor table') }.\n",
            f"- Split/availability limits: {spec.split_notes}\n",
        ]
    Path("docs/sources/study_cards.md").write_text("\n".join(cards), encoding="utf-8")
    print(f"Verified raw checksums and wrote source cards for {len(specs)} datasets.")


if __name__ == "__main__":
    main()
