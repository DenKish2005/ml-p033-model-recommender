# Rebuild and package the measured study

Run commands from the repository root. No Git branch change, commit, push,
Moodle upload, slot edit or remote submission is part of these commands.

```bash
uv sync --locked --all-groups
uv run --locked --all-groups ruff check .
uv run --locked --all-groups ruff format --check .
uv run --locked --all-groups pytest -q
uv run --locked --all-groups python scripts/make_figures.py --analyze
uv run --locked --all-groups python scripts/make_figures.py
uv run --locked --all-groups python scripts/build_submission.py --compile --execute-notebooks
uv run --locked --all-groups python scripts/package_submission.py
uv run --locked python scripts/package_datasets.py
```

The reporting group contains the notebook, plotting, PowerPoint and PDF tools.
LaTeX compilation requires Tectonic, available from its official project at
https://github.com/tectonic-typesetting/tectonic. Version 0.17.0 was used here.
The compiler binary is a local tool under ignored `artifacts/tools/` and is not
distributed as a project dependency. Its initial TeX resource download requires
network access; subsequent builds use its local cache.

The report contains the supplied IEEE class and generic style. The original EPS
logo is preserved and converted without changing pixels to `logo.original.pdf`.
The final header uses a project wordmark. The class differs from the supplied original only in its three logo
filename extensions, a missing number in its bibliography spacing, and its
missing References heading; `ieeecolor.original.cls` is retained for comparison. The
report uses installed Times New Roman and 10 pt captions. On systems without
Times New Roman, the source falls back to TeX Gyre Termes; install the required
font before final course export when literal Times New Roman is required.

The PowerPoint build uses the instructor's template theme with project-specific
content, ten slides, six minutes of timed notes, and two minutes reserved for
questions. A matching PDF handout is generated from the same slide content.

The packaging script checks report length, executed notebook outputs, slide
counts and timing, canonical full evidence, clinical prediction/model hashes,
claim consistency and figure resolution before writing the ZIP. It includes
code, lockfile, source pins, aggregate evidence, report sources and referenced
source snapshots. It excludes raw datasets, environments, tokens, upstream
checkouts and unrelated course/student files.

Rerunning saved-result analysis refits only the small meta-models. It does not
repeat the 8,784 base-model fits. New full experiments must use an explicitly
reviewed source/protocol identity and a new output directory; existing evidence
is preserved. The clinical command records recommendations before fitting its
paired pipelines and refuses inconsistent resumes.

For independent numerical reproduction, use the source snapshot named in each
run's provenance. The current checkout contains later reporting and hardening
changes, so a dirty Git revision alone is not the complete experiment identity.

Institutional authorship review, rehearsal and Moodle submission are student
actions. The archive is a concrete deliverable for that review, not a claim that
institutional similarity/AI-content checks or individual oral assessment passed.
