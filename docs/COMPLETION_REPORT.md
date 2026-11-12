# Implemented study and submission artifacts

The operational two-pipeline project is implemented and has been evaluated on
real public data. The original broader roadmap remains historical context;
optional model portfolios, richer descriptor schemas and full competition-paper
numerical reproduction are not claimed complete.

## Measured evidence

- 24 source tables downloaded and registry-validated. All 24 raw ARFF files
  match their pinned OpenML MD5; independent SHA256 values are recorded.
- 21 general datasets, 15 source families, and three separate clinical holdouts.
- 24 successful full grouped benchmarks, each containing 360 inner fits and six
  final refits: 8,784 full-protocol estimator fits.
- All 21 general full inputs admitted; none rejected. Development smoke outputs
  remain separate. The initial tic-tac-toe smoke failure and corrected retry are
  retained as engineering history.
- A separate five-fold credit-g experiment records the course classification
  metrics without replacing the primary nested protocol.

Primary scaled Ridge mean regret is **0.018866**. The training-selected fixed
baseline has mean regret **0.013810**. Their paired difference is **0.005057**,
with conditional family-bootstrap 95% interval **[-0.008082, 0.017573]**.
The study does **not establish an advantage over the fixed baseline**.
Secondary regressors and operational range-based fallback are reported separately.

Clinical operational regret averages **0.018936** across diabetes, Haberman
survival and Statlog heart. Every clinical prediction was saved before its
benchmark outcome, and the general model checksum stayed unchanged. These are
retrospective tasks without patient identities or exact encounter timestamps.
Haberman operation year is retained as a predictor; no temporal holdout was
performed. Signature protection does not certify patient/hospital/temporal generalization.

## Working implementation

The package now provides fixed predictor allowlisting; general/clinical and
research/development fences; duplicate and board-symmetry group protection;
explicit refusal of unsupported split strategies; paired inner and outer
partition fingerprints; strict recorded-evidence admission; atomic batch
outputs; validated dataset-level resume; source/code/environment provenance;
recoverable experiment source snapshots; matched inference descriptors; inert
JSON export for all four regressors; corruption and tree-structure checks;
recorded descriptor-range fallback; held-out-family baselines; paired family
bootstrap; feature-group ablations; margin sensitivity; error analysis; frozen
clinical transfer; classification diagnostics; and saved-evidence figure generation.

The downloaded raw bytes are checked in addition to metadata and loaded-frame
validation. A genuine supplied entity key is merged with duplicate-signature
connections. A tested temporal boundary-purge helper is available, but the base
runner refuses unregistered temporal experiments rather than silently using a
random split. No longitudinal clinical engine or real temporal cohort result is
claimed for this static source pool.

Historical row-stratified protocol 0.1 remains compatible. The completed study
has the distinct `grouped-full` identity and its own schema and prospective
manifest. Core scientific package versions stayed unchanged; additional locked
dependencies support reporting, notebook execution and document inspection.

## Concrete deliverables

- [Executed project notebook](../CSCI447P033.ipynb), plus five executed focused
  notebooks replacing the old scaffolds.
- [Twelve-page IEEE-template report](../report/CSCI447P033_report.pdf), LaTeX,
  supplied class/style originals, project wordmark and figure sources.
- [Ten-slide PowerPoint](../presentation/CSCI447P033_slides.pptx), matching PDF,
  360 seconds of speaking notes split between both students, and 120 seconds
  reserved for questions.
- Nine measured figure sets, each with 300 DPI PNG plus vector PDF and SVG.
- General meta-table, complete trial evidence, source audits, four recommender
  comparisons, uncertainty, ablations, margin sensitivity and clinical outcomes.
- [Portable general model](../results/study/recommender.json).
- [Submission archive](../submission/CSCI447P033_submission.zip) and its file
  checksum manifest; raw source records and upstream checkout are excluded.
- [Complete local dataset handoff](../data/submission/CSCI447P033_datasets.zip),
  prepared separately under ignored storage with source attribution and checksums.

## Verification and limits

The original baseline had 249 passing offline tests. The completed implementation
passes **283 tests**, including new contamination, portable-inference, grouped
partition, source-byte integrity and clinical-ordering checks. A fresh separate
locked core environment also passes the suite. Ruff lint, formatting, offline
lock validation and whitespace checks pass. All six notebooks execute without
cell errors. Full benchmark artifacts, source snapshots, notebook execution,
presentation timing, report page count, raw checksums and cross-artifact claims
are checked by the submission packager. Validated resume was exercised against
all 21 general results without fitting again.

Current verification was performed on this macOS machine. The existing
Windows/Ubuntu CI configuration is retained; a new remote CI run and independent
human peer review were not performed in this session. The representative
extraction/inference timings are saved, but no corpus-wide latency or total-RSS
guarantee is claimed.

The upstream repository was pinned at
`433b01652bc1f3165048c55912b99fa8c633d583` and its source/configuration audited.
Its example enables Kaggle submissions. No submission was sent and its numerical
paper experiment was not run. The separate Linux/Python 3.11.7 competition-data
reproduction remains distinct from this measured OpenML extension.

The final student actions are review of authorship and institutional integrity
requirements, rehearsal, and Moodle submission. This repository cannot certify
the instructor's similarity/AI-content thresholds or the students' individual
oral assessment. See the [course requirements](COURSE_REQUIREMENTS.md),
[source cards](sources/study_cards.md), [release workflow](release_workflow.md),
and [submission checklist](submission_checklist.md).
