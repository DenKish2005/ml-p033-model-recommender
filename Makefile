.PHONY: setup check test demo data audit smoke full meta evaluate analysis figures submission
DATASET ?= credit-g

setup:
	uv sync --locked
check:
	uv lock --check --offline
	uv run --locked --offline ruff check .
	uv run --locked --offline ruff format --check .
test:
	uv run --locked --offline pytest
demo:
	uv run p033 demo --output artifacts/demo.json
data:
	uv run p033 fetch all --output artifacts/datasets.json
audit:
	uv run p033 audit $(DATASET) --output results/summaries/dataset_audits/$(DATASET).json
smoke:
	uv run p033 benchmark $(DATASET) --mode smoke --output results/raw_model_runs/$(DATASET).smoke.json
full:
	uv run p033 benchmark $(DATASET) --mode full --output results/raw_model_runs/$(DATASET).full.json
meta:
	uv run python scripts/build_meta_dataset.py
evaluate:
	uv run python scripts/evaluate_recommender.py --model ridge
analysis:
	uv run --locked --all-groups python scripts/make_figures.py --analyze
figures:
	uv run --locked --all-groups python scripts/make_figures.py
submission:
	uv run --locked --all-groups python scripts/build_submission.py --compile --execute-notebooks
	uv run --locked --all-groups python scripts/package_submission.py
