"""Atomic evidence writes and reproducible fingerprints."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd


def canonical_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def atomic_json(path: Path, value: object) -> None:
    path = Path(path)
    payload = json.dumps(value, indent=2, allow_nan=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def frame_hash(frame: pd.DataFrame | pd.Series) -> str:
    return hashlib.sha256(
        pd.util.hash_pandas_object(frame, index=True).values.tobytes()
    ).hexdigest()


def environment_evidence() -> dict:
    root = Path(__file__).resolve().parents[2]

    def git(*args):
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=False
        )
        return result.stdout.strip() if result.returncode == 0 else "unavailable"

    sources = {}
    for folder in ("src", "configs", "schemas"):
        for path in sorted((root / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                sources[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    for path in [
        root / "pyproject.toml",
        root / "uv.lock",
        *sorted((root / "scripts").glob("*.py")),
    ]:
        sources[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    fingerprint = canonical_hash(sources)
    snapshot = root / "artifacts" / "source_snapshots" / f"{fingerprint}.zip"
    if not snapshot.exists():
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(dir=snapshot.parent)
        os.close(descriptor)
        try:
            with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for name in sources:
                    archive.write(root / name, name)
            os.replace(temporary, snapshot)
        finally:
            Path(temporary).unlink(missing_ok=True)
    return {
        "utc": datetime.now(UTC).isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "git_head": git("rev-parse", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain")),
        "source_sha256": fingerprint,
        "source_snapshot": str(snapshot.relative_to(root)),
        "packages": {p: importlib.metadata.version(p) for p in ("numpy", "pandas", "scikit-learn")},
    }
