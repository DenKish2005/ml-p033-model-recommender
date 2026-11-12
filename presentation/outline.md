# Six-minute presentation

Daniyar: slides 1 to 5. Yerassyl: slides 6 to 10. Both answer questions.

## Slide 1: Dataset-Aware Model Recommendation (20 seconds, Daniyar)

Presenter: Daniyar. Target: 20 seconds. Explain: Daniyar Kshibekov and Yerassyl Auyeskhan HistGBDT versus MLP, with retrospective clinical transfer CSCI 447 | Dr. Hari Mohan Rai | 13 November 2026

## Slide 2: Can dataset properties guide model choice? (25 seconds, Daniyar)

Presenter: Daniyar. Target: 25 seconds. Explain: Input: a labelled development dataset Predict the MLP minus HistGBDT balanced-accuracy gap Output: a pipeline choice with a recorded fallback Extension of the reference paper; no numerical reproduction claim

## Slide 3: 21 general datasets; 3 clinical holdouts (35 seconds, Daniyar)

Presenter: Daniyar. Target: 35 seconds. Explain: 15 source families held out at the meta level NASA and MONK sources stay together Removed steel fault-label leakage and climate IDs Identical records and equivalent game boards never cross partitions

## Slide 4: Paired nested grouped benchmarking (50 seconds, Daniyar)

Presenter: Daniyar. Target: 50 seconds. Explain: Three outer seeds; one of four group folds held out Three inner group folds; 20 candidates per pipeline Fold-local imputation, encoding and MLP scaling 366 estimator fits per dataset; complete evidence required

## Slide 5: Ten raw descriptors to a predicted performance gap (30 seconds, Daniyar)

Presenter: Daniyar. Target: 30 seconds. Explain: Primary: scaled Ridge, alpha = 1 MLP only when predicted advantage exceeds 0.01 One meta-row per dataset; complete family holdouts Inert JSON export; matching descriptor sampler; OOD fallback

## Slide 6: Ridge regret: 0.0189 (60 seconds, Yerassyl)

Presenter: Yerassyl. Target: 60 seconds. Explain: Training-selected fixed regret: 0.0138 Always-GBDT, always-MLP, dummy, tree and forest comparisons Primary model fixed before outcomes

## Slide 7: Paired regret difference: 0.0051 (40 seconds, Yerassyl)

Presenter: Yerassyl. Target: 40 seconds. Explain: Conditional 95% interval: [-0.0081, 0.0176] Family bootstrap, 2000 samples; not retraining uncertainty Coefficients and ablations describe associations

## Slide 8: Operational mean regret: 0.0189 (40 seconds, Yerassyl)

Presenter: Yerassyl. Target: 40 seconds. Explain: Frozen general model; recommendations saved before outcomes Diabetes, Haberman survival and Statlog heart Retrospective tasks; no hospital or temporal deployment claim

## Slide 9: Measured scope and reproducible artifacts (35 seconds, Yerassyl)

Presenter: Yerassyl. Target: 35 seconds. Explain: Two concrete pipelines; limited source diversity Patient identities absent; no temporal evaluation Locked environment, strict evidence admission, tests and saved results IEEE report, executed notebook, 300 DPI figures and source archive

## Slide 10: An operational recommender with an auditable study (25 seconds, Yerassyl)

Presenter: Yerassyl. Target: 25 seconds. Explain: Ridge did not establish an advantage over a fixed baseline Clinical transfer measured; no deployment claim Reference: Tschalzev et al. (2024), arXiv:2407.02112 Data: OpenML; models: scikit-learn. Full references in report.
