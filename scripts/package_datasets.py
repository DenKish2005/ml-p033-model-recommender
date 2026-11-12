#!/usr/bin/env python3
"""Prepare the complete local course-data handoff, separately from source-code publication."""

from __future__ import annotations

import gzip
import hashlib
import json
import zipfile
from pathlib import Path

from model_recommender.datasets import read_registry


def main():
    specs = [
        *read_registry(Path("configs/datasets/study.toml")).values(),
        *read_registry(Path("configs/datasets/clinical.toml")).values(),
    ]
    destination = Path("data/submission/CSCI447P033_datasets.zip")
    destination.parent.mkdir(parents=True, exist_ok=True)
    manifest = []
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for spec in specs:
            candidates = sorted(Path("data/openml").rglob(f"{spec.name}.arff.gz"))
            content = None
            for path in candidates:
                raw = gzip.decompress(path.read_bytes())
                if hashlib.md5(raw, usedforsecurity=False).hexdigest() == spec.md5_checksum:
                    content = raw
                    break
            if content is None:
                raise ValueError(
                    f"Missing verified source bytes for {spec.name}; fetch data first."
                )
            folder = "clinical" if spec.clinical else "general"
            name = f"{folder}/{spec.openml_id}_{spec.name}.arff"
            archive.writestr(name, content)
            manifest.append(
                {
                    "file": name,
                    "dataset": spec.name,
                    "openml_id": spec.openml_id,
                    "version": spec.version,
                    "source_url": spec.source_url,
                    "original_source_url": spec.original_source_url,
                    "reported_license": spec.license,
                    "md5": spec.md5_checksum,
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            )
        archive.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
        archive.write("docs/sources/study_cards.md", "source_cards.md")
        archive.write("docs/sources/study_metadata.json", "original_attribution_metadata.json")
        archive.writestr(
            "README.txt",
            (
                "CSCI447P033 complete local course-data handoff\n\n"
                "21 general and three clinical public-source ARFF tables, "
                "preserved byte for byte.\n"
                "Source pins, byte hashes, original attribution and access links are included.\n"
                "This archive is stored under ignored data/ and is separate "
                "from the code/evidence ZIP.\n"
                "It has not been uploaded or published. Review original source terms "
                "and the course\n"
                "requirements before submitting or redistributing it. "
                "A Public metadata string does\n"
                "not independently establish CC0 or unrestricted "
                "commercial/redistribution rights.\n"
            ),
        )
    if destination.stat().st_size >= 100_000_000:
        raise ValueError("Dataset archive is >=100 MB; use the recorded working source links.")
    print(
        f"Prepared {len(specs)} complete tables at {destination} "
        f"({destination.stat().st_size / 1024**2:.2f} MiB). No upload performed."
    )


if __name__ == "__main__":
    main()
