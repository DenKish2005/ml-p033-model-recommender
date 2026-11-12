# Grouped protocol v1

This is a separate, prospectively registered extension of the historical
row-stratified protocol 0.1. The original `full` and `smoke` identities are
unchanged. New identities are `grouped-full` and `grouped-smoke`.

The immutable source and analysis manifest is
`results/manifests/study_freeze.json`, written before full benchmark outcomes.
It selects 21 general datasets, three clinical holdouts, fixed scaled Ridge
alpha=1 as primary, raw-training-v1 features, margin 0.01, complete source-family
holdouts, and paired family-bootstrap uncertainty with 2000 draws and seed 42.

## Base-level partitions

Identical predictor signatures are assigned to one group without consulting
labels. For tic-tac-toe, the eight rotations/reflections of each board share a
group. If genuine entity identifiers are explicitly supplied, connected entities
and matching signatures are merged. Unknown entity or time keys are never inferred.

For each seed 42, 137 and 2026, StratifiedGroupKFold with four shuffled folds
provides its first holdout fold. This is approximately 75/25, with actual counts
recorded. The remaining rows use three shuffled stratified group folds for inner
tuning. Both pipelines receive identical inner and outer partitions. Every
training/scoring partition must contain both classes. Unsupported temporal
benchmark requests fail explicitly; the separate forward-holdout helper purges
entities crossing its timestamp boundary and is tested on synthetic data only.

Candidate sets, preprocessing, 512 MiB individual dense-matrix guard, scoring,
all-trials-success admission, seeds, tie rule, iteration caps and margin retain
the original protocol settings. Full mode requires 366 estimator fits per
dataset. Smoke uses one outer seed, two inner folds and two candidates per model
and is never research evidence.

Saved evidence includes group-overlap counts, inner/outer partition hashes,
actual fold row counts, source pins, loaded-frame fingerprints, source snapshots,
package versions, Git state, all trial scores and warnings, final refits and
classification diagnostics. Strict runtime validation checks these recorded
contracts and arithmetic; it does not independently reproduce fitted models.
The separate grouped JSON schema describes the recorded structure.

## Source and meta-level controls

Steel fault predictors V28 to V33 are excluded as alternate labels. Climate V1
and V2 are excluded as identifiers. NASA software tasks share one family; all
three MONK tasks share another. Repeated outer partitions supply one aggregate
row per dataset, not independent rows. The registered 21 tasks yield 15 families.

Only ten explicit v1 descriptors can enter a recommender. Numeric outcomes,
source identifiers and clinical/development indicators cannot become predictors.
General training and evaluation reject clinical or development-only rows.
Labelled inference averages descriptors from the same three grouped training
partitions, without fitting either base pipeline.

The primary evaluation uses raw Ridge recommendations. Range-based fallback is
a separately reported operational rule, chosen from general training data only.
Secondary models, feature-group ablations and margin sensitivity do not replace
the primary configuration after outcomes are observed.

Clinical recommendation files are saved before clinical benchmark outcomes.
The general artifact must remain unchanged. Clinical source tables have no
usable patient/session/timestamp identifiers, so only retrospective task-level
transfer and signature protection are claimed. No clinical labels are used for
general selection, retraining or recalibration.
