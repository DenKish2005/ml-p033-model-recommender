# CSCI447P033: Dataset-Aware Model Recommender

Daniyar Kshibekov and Yerassyl Auyeskhan, CSCI 447, Nazarbayev University.

An operational recommender maps properties of a **labelled development dataset**
to a choice between scikit-learn HistGradientBoostingClassifier and MLPClassifier.
The completed study includes **21 nonclinical datasets, 15 source families, and
three frozen-model clinical holdouts**. Full benchmarks retain 20 configurations
per pipeline, three inner folds and three outer seeds: **8,784 estimator fits**
across the 24 full datasets. Development smoke runs and a supplementary five-fold
classification experiment are recorded separately.

The primary Ridge recommender has mean held-out selection regret **0.01887**,
versus **0.01381** for the training-selected fixed baseline. Its paired difference
is **0.00506**, with conditional family-bootstrap 95% interval **[-0.00808, 0.01757]**.
This study **does not establish an improvement over the fixed baseline**.
See the measured [results](results/study/evaluations/ridge/summary.json).

## Deliverables

- [Executed project notebook](CSCI447P033.ipynb).
- [IEEE-template report](report/CSCI447P033_report.pdf) and [LaTeX source](report/main.tex).
- [Six-minute presentation](presentation/CSCI447P033_slides.pptx),
  [PDF handout](presentation/CSCI447P033_slides.pdf), and [speaking notes](presentation/outline.md).
- [Submission archive](submission/CSCI447P033_submission.zip).
- [Complete local dataset archive](data/submission/CSCI447P033_datasets.zip),
  kept outside Git and the code/evidence ZIP for the separate course data handoff.
- [Completion and limitations](docs/COMPLETION_REPORT.md),
  [course requirements](docs/COURSE_REQUIREMENTS.md), and
  [submission checklist](docs/submission_checklist.md).

## Setup and offline verification

The scientific environment remains Python 3.14.7 with the existing locked NumPy,
pandas and scikit-learn versions. Install [uv](https://docs.astral.sh/uv/), then:

```bash
uv python install 3.14.7
uv sync --locked --all-groups
uv run --locked --all-groups ruff check .
uv run --locked --all-groups ruff format --check .
uv run --locked --all-groups pytest -q
```

The reporting group adds Matplotlib, Jupyter, python-pptx and PDF utilities.
`uv sync --locked` is sufficient for core models and default offline tests.
The executed notebook reads bundled evidence without downloading data or fitting
the base pipelines again. Notebook execution uses the project environment kernel.

## Recommend a model for a new CSV

```bash
uv run --locked p033 recommend path/to/data.csv --target outcome \
  --model results/study/recommender.json --output artifacts/recommendation.json
```

Labels must be binary development labels, with at least four examples per class.
The sampler matches the registered grouped training-descriptor contract. It fits
neither base pipeline. Output includes the predicted gap, choice, input schema,
and any descriptor-range fallback. Inputs outside recorded training ranges use
the general training-selected best fixed pipeline. This fallback is reported
separately from the primary raw-Ridge research evaluation.

The saved model uses inert numeric JSON, not pickle. Its feature schema, sampling
contract, structure and checksum are validated on load. No web service or GPU is
required.

## Recompute analyses from saved full evidence

```bash
uv run --locked --all-groups python scripts/make_figures.py --analyze
uv run --locked --all-groups python scripts/build_submission.py --compile --execute-notebooks
```

The second command requires Tectonic on PATH or at `artifacts/tools/tectonic`.
The supplied IEEE `ieeecolor.cls` and `generic.sty` are included in `report/`;
the instructor's PowerPoint template is preserved in `presentation/template.pptx`.
The build reads measured tables; it never invents missing empirical results.
Notebook execution and archive packaging are documented in
[the release workflow](docs/release_workflow.md).

## Repeat real-data collection

The original five-pilot registry and historical row-stratified `full`/`smoke`
protocol remain available. The completed study uses the separate
[grouped-v1 protocol](docs/grouped-protocol.md), protecting duplicate signatures
and board symmetries. The two protocol identities are never silently mixed.

```bash
uv run --locked python scripts/prepare_study.py --fetch
uv run --locked python scripts/collect_openml_results.py \
  --registry configs/datasets/study.toml --mode grouped-smoke --workers 4 \
  --output-dir results/development/grouped-smoke --resume
uv run --locked python scripts/collect_openml_results.py \
  --registry configs/datasets/study.toml --mode grouped-full --workers 4 \
  --output-dir results/study/raw_model_runs --summary results/study/index.json --resume
uv run --locked --all-groups python scripts/make_figures.py --analyze
uv run --locked python scripts/run_clinical_evaluation.py --resume
uv run --locked --all-groups python scripts/make_figures.py
```

Use a new output directory to perform new fits; existing results are preserved.
`--resume` validates existing evidence instead of fitting again. Batch failures
produce a nonzero exit status and a saved ledger. Network is required for initial
source acquisition, and computation depends on the selected datasets and machine.
The source manifest records the prospective corpus and analysis decisions.

## Interpretation and reference work

Recommendations apply to **these two pipelines**, not whole boosted-tree or
neural-network families. Clinical tasks are retrospective diabetes, Haberman
survival and Statlog heart benchmarks. Their public tables lack genuine patient,
session and encounter-time keys. Signature grouping does not prove hospital,
patient or temporal generalization, and these outputs are not deployment evidence.

The project extends [Tschalzev et al.](https://arxiv.org/abs/2407.02112) and
[dc_tabeval](https://github.com/atschalz/dc_tabeval). The pinned upstream source
audit is included, but **paper metrics were not numerically reproduced**. The
upstream default enables Kaggle submission and requires a separate Linux/Python
3.11.7 environment and authenticated competition data. Our audit does not invoke
that experiment or send submissions.

Raw datasets, upstream checkouts, environment caches and local source snapshots
are ignored by Git. The submission archive contains the referenced code snapshots
and aggregate evidence, but does not redistribute raw source data.
`scripts/package_datasets.py` prepares the separate complete dataset handoff under
ignored `data/submission/`; review its source terms before external submission.

Historical planning and audit documents remain under `docs/`. Their old task
statuses describe their dated baseline; start with the completion report for
the current implemented scope.
