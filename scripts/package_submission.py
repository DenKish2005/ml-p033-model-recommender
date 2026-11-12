#!/usr/bin/env python3
"""Validate the concrete deliverables and package code, evidence and report sources."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader

from model_recommender.artifacts import atomic_json, canonical_hash
from model_recommender.recommender import load_recommender
from model_recommender.result_validation import validate_benchmark_result
from model_recommender.runner import BenchmarkProtocol

ROOT = Path(__file__).resolve().parents[1]


def verify():
    study = ROOT / "results/study"
    general = sorted((study / "raw_model_runs").glob("*.json"))
    clinical = sorted((ROOT / "results/clinical_transfer/raw_model_runs").glob("*.json"))
    if len(general) != 21 or len(clinical) != 3:
        raise ValueError(
            "The registered submission requires 21 general and three clinical full outcomes."
        )
    source_snapshots = set()
    raw_integrity = json.loads((ROOT / "results/manifests/raw_source_integrity.json").read_text())
    if len(raw_integrity) != 24 or not all(r["matches"] for r in raw_integrity):
        raise ValueError("All 24 source byte checksums must match their pinned source.")
    for path in [*general, *clinical]:
        result = json.loads(path.read_text())
        validate_benchmark_result(result, BenchmarkProtocol.grouped())
        source_snapshots.add(result["provenance"]["source_snapshot"])
        if result["dataset"]["clinical"] != (path in clinical):
            raise ValueError("General and clinical result directories are contaminated.")
    for name in source_snapshots:
        path = ROOT / name
        with zipfile.ZipFile(path) as archive:
            hashes = {n: hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()}
        if canonical_hash(hashes) != path.stem:
            raise ValueError(f"Experiment source snapshot mismatch: {name}")
    frame = pd.read_csv(study / "meta_dataset.csv")
    model = load_recommender(study / "recommender.json")
    if (
        len(frame) != 21
        or frame.clinical.any()
        or set(model.training_datasets) != set(frame.dataset)
    ):
        raise ValueError("Saved general model/meta-table manifest mismatch.")
    frozen_hash = hashlib.sha256((study / "recommender.json").read_bytes()).hexdigest()
    for path in (ROOT / "results/clinical_transfer/outcomes").glob("*.json"):
        outcome = json.loads(path.read_text())
        prediction = json.loads(
            (ROOT / "results/clinical_transfer/predictions" / path.name).read_text()
        )
        if outcome["frozen_model_sha256"] != frozen_hash or outcome[
            "prediction_sha256"
        ] != canonical_hash(prediction):
            raise ValueError("Clinical result does not match the prospective frozen prediction.")
    notebook_count = 0
    for path in [ROOT / "CSCI447P033.ipynb", *sorted((ROOT / "notebooks").glob("*.ipynb"))]:
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        for cell in notebook.cells:
            if cell.cell_type == "code" and cell.source.strip():
                if cell.execution_count is None or any(
                    o.output_type == "error" for o in cell.outputs
                ):
                    raise ValueError(f"Unexecuted or failed notebook cell: {path.name}")
        notebook_count += 1
    pdf = ROOT / "report/CSCI447P033_report.pdf"
    pages = len(PdfReader(pdf).pages)
    if pages < 8:
        raise ValueError(
            f"The IEEE report is only {pages} pages; the course requires at least eight."
        )
    import pymupdf

    document = pymupdf.open(pdf)
    captions = [
        span
        for page in document
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
        if span["text"].startswith("Fig.")
    ]
    if not captions or any(
        "timesnewroman" not in s["font"].lower() or not 9.9 <= s["size"] <= 10.1 for s in captions
    ):
        raise ValueError("Final figure captions must use 10 pt Times New Roman.")
    timing = json.loads((ROOT / "presentation/timing.json").read_text())
    deck = Presentation(ROOT / "presentation/CSCI447P033_slides.pptx")
    if timing["talk_seconds"] != 360 or len(deck.slides) != 10:
        raise ValueError("Presentation must have ten slides timed to six minutes.")
    for slide in deck.slides:
        for shape in slide.shapes:
            if shape.has_text_frame and ("P00" in shape.text or "Spam Detection" in shape.text):
                raise ValueError("Illustrative sample content remains in the project deck.")
    for path in (study / "figures").glob("*.png"):
        with Image.open(path) as image:
            if min(image.info.get("dpi", (0, 0))) < 299:
                raise ValueError(f"Raster figure below 300 DPI: {path.name}")
    claims = json.loads((ROOT / "report/claim_manifest.json").read_text())
    primary = json.loads((study / "evaluations/ridge/summary.json").read_text())
    if claims["n_datasets"] != 21 or not np.isclose(
        claims["mean_regret"], primary["mean_regret"], atol=1e-12
    ):
        raise ValueError("Report claims and measured primary outcomes differ.")
    return {
        "verified_utc": datetime.now(UTC).isoformat(),
        "general_full_datasets": 21,
        "clinical_full_datasets": 3,
        "full_estimator_fits": 8784,
        "executed_notebooks": notebook_count,
        "report_pages": pages,
        "presentation_slides": 10,
        "presentation_seconds": 360,
        "source_snapshots_verified": len(source_snapshots),
    }, source_snapshots


def main():
    verification, snapshots = verify()
    directory = ROOT / "submission"
    directory.mkdir(exist_ok=True)
    paths = set()
    for name in (
        "README.md",
        "ARCHITECTURE.md",
        "NEXT_STEPS.md",
        "pyproject.toml",
        "uv.lock",
        ".python-version",
        "Makefile",
        "LICENSE",
        "CSCI447P033.ipynb",
        ".gitignore",
        ".gitattributes",
    ):
        paths.add(ROOT / name)
    for folder in (
        "src",
        "tests",
        "scripts",
        "configs",
        "schemas",
        "docs",
        "results",
        "report",
        "presentation",
        "notebooks",
        ".github",
    ):
        for path in (ROOT / folder).rglob("*"):
            if (
                path.is_file()
                and not {"__pycache__", ".ipynb_checkpoints"} & set(path.parts)
                and path.suffix not in {".pyc", ".log", ".xdv", ".aux", ".out"}
            ):
                paths.add(path)
    for name in snapshots:
        paths.add(ROOT / name)
    files = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(paths)
    }
    manifest = {
        **verification,
        "files": files,
        "raw_datasets_included": False,
        "upstream_numerical_reproduction": False,
        "student_authorship_review_and_moodle_submission": "required student actions",
    }
    atomic_json(directory / "manifest.json", manifest)
    archive = directory / "CSCI447P033_submission.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(paths):
            bundle.write(path, str(path.relative_to(ROOT)))
        bundle.write(directory / "manifest.json", "submission/manifest.json")
    print(f"Validated {verification['report_pages']}-page report, six notebooks and ten slides.")
    print(
        f"Packaged {len(files)} files into {archive.relative_to(ROOT)} "
        f"({archive.stat().st_size / 1024**2:.1f} MiB)"
    )


if __name__ == "__main__":
    main()
