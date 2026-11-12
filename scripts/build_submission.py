#!/usr/bin/env python3
"""Build the course notebook, IEEE-template report and six-minute presentation."""

# Embedded LaTeX paragraphs and executable notebook cells keep their source line structure.
# ruff: noqa: E501

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from model_recommender.artifacts import atomic_json

ROOT = Path(__file__).resolve().parents[1]


def tex_escape(value):
    text = str(value)
    aliases = {
        "climate-model-simulation-crashes": "climate crashes",
        "banknote-authentication": "banknote",
        "steel-plates-fault": "steel faults",
        "monks-problems-1": "monk 1",
        "monks-problems-2": "monk 2",
        "monks-problems-3": "monk 3",
        "tic-tac-toe": "tic tac toe",
    }
    text = aliases.get(text, text)
    for old, new in (
        ("\\", r"\textbackslash{}"),
        ("_", r"\_"),
        ("%", r"\%"),
        ("&", r"\&"),
        ("#", r"\#"),
    ):
        text = text.replace(old, new)
    return text


def table(headers, rows, caption, *, wide=False):
    columns = "l" + "r" * (len(headers) - 1)
    head = " & ".join(tex_escape(v) for v in headers) + r" \\ \hline" + "\n"
    body = "\n".join(" & ".join(tex_escape(v) for v in row) + r" \\" for row in rows)
    environment = "table*" if wide else "table"
    width = "\\textwidth" if wide else "\\columnwidth"
    return (
        "\\begin{"
        + environment
        + r"}[!ht]\centering\caption{"
        + caption
        + "}\n"
        + "\\resizebox{"
        + width
        + r"}{!}{\begin{tabular}{"
        + columns
        + "}\n"
        + r"\hline "
        + head
        + body
        + "\n"
        + r"\hline\end{tabular}}\end{"
        + environment
        + "}"
        + "\n"
    )


def figure(name, caption, *, width="\\textwidth"):
    return (
        r"\begin{figure*}[!ht]\centering\includegraphics[width="
        + width
        + "]{figures/"
        + name
        + ".pdf}\n\\caption{"
        + caption
        + "}\\end{figure*}\n"
    )


def build_report(study, report):
    primary = json.loads((study / "evaluations/ridge/summary.json").read_text())
    meta = pd.read_csv(study / "meta_dataset.csv")
    comparison = pd.read_csv(study / "recommender_comparison.csv")
    clinical = pd.read_csv(study / "clinical_transfer.csv")
    cv = json.loads((study / "course_five_fold.json").read_text())
    manifest = json.loads((ROOT / "results/manifests/study_freeze.json").read_text())
    n, families = len(meta), meta["family"].nunique()
    delta = primary["uncertainty"]["mean_regret_difference"]
    low, high = primary["uncertainty"]["ci95"]
    report.mkdir(parents=True, exist_ok=True)
    template = next((ROOT.parent / "10_19 October - 25 October").rglob("*.zip"), None)
    if template:
        with zipfile.ZipFile(template) as archive:
            for name in ("ieeecolor.cls", "generic.sty"):
                (report / name).write_bytes(archive.read(name))
            # Preserve the supplied raster logo while converting its EPS container to PDF.
            import re

            from PIL import Image

            eps = archive.read("logo.eps")
            (report / "logo.eps").write_bytes(eps)
            content = eps.decode("ascii")
            palette = bytes.fromhex(
                re.search(r"<([0-9A-Fa-f\s]+)>\s*\]\s*setcolorspace", content)[1]
            )
            pixels = bytes.fromhex(content.split("\nimage\n", 1)[1].split(">", 1)[0])
            logo = Image.frombytes("P", (275, 170), pixels)
            logo.putpalette(palette)
            logo.convert("RGB").save(report / "logo.pdf", resolution=360)
            shutil.copy2(report / "logo.pdf", report / "logo.original.pdf")
            from reportlab.pdfgen import canvas

            wordmark = canvas.Canvas(str(report / "logo.pdf"), pagesize=(125, 20))
            wordmark.setFont("Times-Bold", 12)
            wordmark.setFillColorRGB(0.12, 0.33, 0.58)
            wordmark.drawString(0, 5, "CSCI447P033")
            wordmark.save()
            cls = report / "ieeecolor.cls"
            original = cls.read_bytes()
            (report / "ieeecolor.original.cls").write_bytes(original)
            compatible = original.replace(b"\\logoname.eps", b"\\logoname.pdf")
            compatible = compatible.replace(b"\\itemsep 0pt plus pt", b"\\itemsep 0pt plus 0pt")
            compatible = compatible.replace(
                b"\\section*{\\color{black}}", b"\\section*{\\color{black}References}"
            )
            cls.write_bytes(compatible)
    if not (report / "ieeecolor.cls").exists():
        raise ValueError("The provided IEEE class and generic style are required.")
    (report / "figures").mkdir(exist_ok=True)
    for path in (study / "figures").glob("*.pdf"):
        shutil.copy2(path, report / "figures" / path.name)

    opening = r"""\documentclass[journal,twoside,web]{ieeecolor}
\usepackage{generic,cite,amsmath,amssymb,graphicx,hyperref,array}
\hypersetup{hidelinks=true}
\usepackage{fontspec}
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{\setmainfont{TeX Gyre Termes}}
\usepackage[font=normalsize]{caption}
\DeclareCaptionFont{coursecaption}{\rmfamily\fontsize{10}{12}\selectfont}
\captionsetup{font=coursecaption,labelfont=coursecaption,textfont=coursecaption}
\IfFontExistsTF{Times New Roman}{\newfontfamily\coursecaptionfont{Times New Roman}}{\newcommand{\coursecaptionfont}{\rmfamily}}
\makeatletter
\AtBeginDocument{\def\fnum@figure{\coursecaptionfont Fig.~\thefigure}}
\AtBeginDocument{\long\def\@makecaption#1#2{\vskip6pt{\coursecaptionfont\fontsize{10}{12}\selectfont\noindent#1. #2\par}\vskip3pt}}
\makeatother
\providecommand{\refname}{References}
\markboth{CSCI 447: Machine Learning Theory and Practice, Fall 2026}{Kshibekov and Auyeskhan: Dataset-Aware Model Recommendation}
\begin{document}
\title{A Data-Centric Perspective on Evaluating Machine Learning Models for Tabular Data: An Operational Recommender with Clinical Transfer}
\author{Daniyar Kshibekov and Yerassyl Auyeskhan
\thanks{CSCI447P033, School of Computing and Artificial Intelligence, Nazarbayev University. Course instructor: Dr. Hari Mohan Rai. This is a course research project, not a medical deployment system.}}
\maketitle
"""
    abstract = (
        f"Selecting a learning algorithm for a new tabular dataset usually requires fitting multiple competing pipelines. "
        f"This project evaluates whether inexpensive dataset descriptors can predict the balanced-accuracy advantage "
        f"of a multilayer perceptron over histogram gradient boosting. We implement a reproducible study of {n} "
        f"nonclinical datasets grouped into {families} source families, followed by frozen-model transfer to three "
        f"retrospective clinical tasks. Both base pipelines use identical partitions, fold-local preprocessing, "
        f"twenty deterministic configurations, three inner folds, and three outer seeds. Identical predictor "
        f"signatures and equivalent game boards remain together in every partition. A scaled ridge regressor "
        f"predicts one performance gap per dataset and is evaluated by leaving complete source families out. "
        f"Its mean selection regret is {primary['mean_regret']:.4f}, compared with "
        f"{primary['mean_regret_best_fixed']:.4f} for a fixed pipeline selected using only training datasets. "
        f"The paired regret difference is {delta:.4f}, with a conditional family-bootstrap 95 percent interval "
        f"from {low:.4f} to {high:.4f}. Clinical operational regret averages {clinical['regret'].mean():.4f}. "
        f"The study produces a portable inference artifact, auditable trial evidence, uncertainty and sensitivity "
        f"analyses, and a reproducible notebook. Results concern these two pipelines and this limited corpus; "
        f"they do not establish superiority of whole model families or suitability for clinical deployment."
    )
    sections = []

    def section(title, content):
        sections.append("\\section{" + title + "}\n" + content + "\n")

    section(
        "Introduction",
        r"""
Tabular prediction problems differ in scale, feature types, missingness and class balance. A model that works well on one problem may lose to a simpler alternative on another. An operational model selector should use information available before expensive model benchmarking and should be evaluated on datasets that did not participate in its training.

Our starting point is the data-centric evaluation framework of Tschalzev et al.\ \cite{reference}. That work studies realistic tabular preprocessing and competition solutions. Our contribution is a separate model-selection experiment: map properties of a labelled development dataset to a recommendation between two explicitly specified pipelines. We do not claim that the OpenML experiment numerically reproduces the competition results of the reference paper.

The project addresses three questions. RQ1 asks whether a fixed ridge meta-model reduces selection regret relative to a fixed pipeline selected on training datasets. RQ2 asks which descriptor groups are associated with differences in pipeline performance and whether the recommendation changes under feature-group removal. RQ3 asks how a frozen recommender behaves on retrospective clinical datasets excluded from every general training and selection decision.

The contribution is a complete evidence path from pinned data to nested benchmark labels, family-held-out predictions, portable inference, and clinical transfer. Negative findings are useful: a recommender that cannot beat a fixed baseline should not be presented as a general improvement. The distinction between an implemented system and a supported scientific claim is maintained throughout the report.
"""
        + table(
            ["Stage", "Recorded milestone"],
            [
                ["Baseline", "249 existing offline tests"],
                ["Data admission", "24 public sources audited"],
                ["Benchmarking", f"{n} general tasks; 366 fits each"],
                ["Meta evaluation", f"{families} held-out families"],
                ["Transfer", "3 independent registered clinical tasks"],
                ["Delivery", "Notebook, report, slides and manifests"],
            ],
            "Project execution timeline expressed as verified milestones rather than invented work dates.",
        ),
    )

    section(
        "Background and Related Work",
        r"""
The reference framework emphasizes that feature engineering and preprocessing affect comparisons on tabular data \cite{reference}. Its repository supports competition-specific data adapters, stronger boosted-tree and neural architectures, and Kaggle-based evaluation. Its official setup uses a separate Linux and Python 3.11.7 environment. Our lightweight scikit-learn study is intentionally narrower and uses public binary classification tasks for which all research labels can be computed locally.

Gradient boosting combines sequential weak learners to model residual structure. Histogram gradient boosting discretizes continuous features into bins and learns tree ensembles. A multilayer perceptron composes affine transformations and nonlinear activations. In this study, the MLP is a dense ReLU network trained with Adam; it is a neural baseline, not a substitute for all modern tabular deep-learning architectures. Both implementations come from scikit-learn \cite{sklearn}.

Dataset-level meta-learning changes the unit of observation. Individual patients, emails or software modules supply base-model examples. Entire datasets supply examples for the recommender. Splitting the meta-table by individual benchmark seeds would falsely multiply the sample size. We instead aggregate three paired outer results into a single row and hold out complete source families.

OpenML provides dataset descriptions, version identifiers, feature metadata and downloadable files \cite{openml}. Public availability is not treated as an independent redistribution license. The source snapshots retain original attribution and the recorded license string. Raw source files are cached locally and omitted from the submission archive; acquisition links and source identities accompany the results.

Published leaderboard results obtained on different preprocessing, outcomes or partitions cannot serve as a fair numerical comparison with this study. We therefore compare methods under our own shared protocol and use the reference work as methodological context. A stronger future study would include additional estimators per family, multiple preprocessing regimes, and untouched datasets reserved for redesign validation.
""",
    )

    section(
        "Methodology and Project Approach",
        r"""
The primary protocol was recorded before full benchmark outcomes in a timestamped, hashed study manifest. The general corpus contains binary public tasks with at most 6000 observations and 100 retained predictors. Adult remains in the historical pilot registry but was excluded from this expanded study before outcomes because of its computation cost. The three MONK tasks share a family, and the five NASA software tasks share a family. These conservative family assignments reduce the number of independent meta-evaluation groups.

Two source-specific predictor corrections were made before fitting. In the steel-plates task, six alternate fault labels were removed because they expose outcome information. In the climate simulation task, the study and run identifiers were removed because they are not physical input parameters. No data rows are silently deleted based on their labels or observed model performance.

The original row-stratified protocol remains available as historical version 0.1. The completed study uses the separately named grouped-full protocol. Identical predictor signatures remain in the same group; tic-tac-toe boards are additionally grouped under all rotations and reflections. For each seed in 42, 137 and 2026, shuffled stratified four-fold group splitting supplies the first held-out fold, approximating a 75/25 partition. Three-fold stratified group splitting tunes candidates inside that outer training set. Both pipelines receive precisely the same partitions.

The grouped design changes the estimand: predictions are assessed on unseen predictor-signature groups, with board symmetries excluded from cross-partition overlap. It does not create unavailable patient, household, speaker, acquisition-session or hospital identifiers. Generalization beyond the released source distributions therefore remains limited.

Numeric predictors use training-fold medians plus missingness indicators. Categorical predictors use a constant missing token and dense one-hot encoding with unknown categories ignored. Only the MLP receives numeric standardization. Each transformed float64 matrix is checked against a 512 MiB limit before allocation. This is a bound on an individual matrix rather than a guarantee about total process memory.

For each pipeline and outer seed, twenty unique deterministic candidates include a fixed baseline. The GBDT grid varies learning rate, leaf count, regularization and minimum leaf size. The MLP grid varies hidden-layer sizes, regularization and initial learning rate. Early stopping is disabled; GBDT uses 200 boosting iterations and MLP uses at most 500 iterations. Equal candidate counts do not imply equal computation time.

The inner mean balanced accuracy selects each pipeline's candidate, with exact ties resolved by candidate order. All configured folds and final refits must succeed. Finite convergence-warning outcomes are retained with warnings logged; failed trials are never replaced by favorable retries. A complete dataset requires 360 inner fits and six outer refits.

\begin{equation}
 BA=\tfrac12\left(\frac{TP}{TP+FN}+\frac{TN}{TN+FP}\right).
\end{equation}
\begin{equation}
 g_i=\frac{1}{3}\sum_{s=1}^{3}\left(BA^{MLP}_{is}-BA^{GBDT}_{is}\right).
\end{equation}
Here $g_i$ is the meta-target for dataset $i$ and $s$ indexes paired outer seeds. Balanced accuracy is the primary base metric; ROC-AUC, accuracy, precision, recall, F1 and computation time supply diagnostics.
""",
    )

    section(
        "Implementation and System Design",
        r"""
The Python package separates loading, audits, preprocessing, partition construction, model candidates, benchmark execution, result admission, meta-learning, transfer and reporting. Command-line operations expose data listing, fetching, auditing, benchmarking, characterization and recommendation. The project uses a locked Python 3.14.7 environment; upstream dependencies are not installed into this environment.

Result files retain every configured trial, fold score, selected candidate, warning, refit outcome, transformed-matrix size and split fingerprint. Provenance records source pins, source-code fingerprints, the Git revision and dirty state, package versions, and hashes of the loaded features and labels. A local source snapshot archive makes uncommitted implementation states recoverable.

Batch execution writes atomic result files and an incremental completion ledger. Existing evidence is preserved. Resume validates the saved protocol and source specification instead of choosing a result by score or modification time. Research admission checks the canonical candidate set, success flags, score bounds, arithmetic, preprocessing sizes, paired partitions and unique source identities. Recorded evidence validation does not independently refit an estimator or prove the truth of external source metadata.

The predictor schema explicitly allows ten raw training descriptors: sample count, feature count, class count, samples per feature, categorical fraction, missing-cell fraction, fraction of rows with missing data, constant-feature fraction, minority-class fraction, and imbalance ratio. Other numeric columns cannot silently become predictors. Clinical and development-only rows are rejected by every general training and evaluation entry point.

For recommendation, descriptor extraction repeats the same three grouped outer-training samples without fitting either base pipeline. Development labels are required for stratification and class-balance descriptors. The service is not a label-free recommender. A regression prediction above 0.01 selects MLP; other predictions select GBDT. The threshold is a practical near-tie rule and is not a statistical equivalence test.

The exported model consists of inert numeric JSON rather than a Python pickle. It contains the feature schema, sampling contract, coefficients or tree arrays, training identities, descriptor ranges and an integrity hash. An input outside fitted descriptor ranges receives the best fixed pipeline selected on general training data, with the triggering descriptors and fallback reason recorded. Raw Ridge and operational fallback results are reported separately.
"""
        + table(
            ["Layer", "Implementation"],
            [
                ["Language", "Python 3.14.7"],
                ["Data", "NumPy, pandas, pinned OpenML"],
                ["Models", "scikit-learn HistGBDT, MLP, Ridge"],
                ["Validation", "pytest, Ruff, strict runtime checks"],
                ["Figures", "Matplotlib, 300 DPI and vector PDF"],
                ["Deliverables", "Jupyter, provided IEEE class, PPTX template"],
            ],
            "Technology stack and the role of each component.",
        )
        + r"""
\begin{figure}[!ht]\centering
\fbox{\begin{minipage}{0.91\columnwidth}\centering
Pinned public sources $\rightarrow$ audits and registered groups\\[3pt]
$\downarrow$\\Paired outer partitions $\rightarrow$ inner tuning and refit\\[3pt]
$\downarrow$\\Validated full evidence $\rightarrow$ one row per dataset\\[3pt]
$\downarrow$\\Family-held-out Ridge $\rightarrow$ frozen JSON model\\[3pt]
$\downarrow$\\New labelled dataset $\rightarrow$ descriptors $\rightarrow$ recommendation\\[3pt]
$\downarrow$\\Independent clinical evaluation and saved-result reporting
\end{minipage}}
\caption{Implemented architecture. Clinical outcomes have no path back into general training or model selection.}
\end{figure}
""",
    )

    data_rows = [
        [
            r.dataset.replace("monks-problems-", "monk-"),
            f"{r.n_samples:.1f}",
            int(r.n_features),
            f"{r.mean_balanced_accuracy_gbdt:.3f}",
            f"{r.mean_balanced_accuracy_mlp:.3f}",
        ]
        for r in meta.itertuples()
    ]
    section(
        "Evaluation and Results",
        (
            f"The admitted general corpus contains {n} datasets in {families} source families. "
            f"Repeated outer partitions are aggregated before meta-learning and are never counted as independent datasets. "
            f"The complete results table lists observed scores; sample counts refer to mean outer-training rows, not the complete source size.\n\n"
        )
        + table(
            ["Dataset", "Train n", "p", "GBDT BA", "MLP BA"],
            data_rows,
            "Complete general benchmark results. BA is averaged across three paired grouped outer holdouts.",
        )
        + figure(
            "benchmark_scores",
            "Actual paired benchmark scores for all general datasets, sorted by the observed performance gap.",
        )
        + r"""
At the meta level, leave-one-family-out evaluation fits the primary scaled Ridge model using only other source families. Scaling and estimator fitting occur within the meta-training fold. Dummy mean, a shallow decision tree and a random forest are secondary comparisons. The primary model was not replaced after observing their results.

\begin{equation}
 R_i(m)=\max\{BA_i^{GBDT},BA_i^{MLP}\}-BA_i^{m}.
\end{equation}
The primary comparison is the mean paired difference between Ridge regret and the regret of a fixed pipeline chosen by mean balanced accuracy on meta-training datasets only. Always-GBDT, always-MLP and the retrospective two-pipeline oracle provide additional reference points. The oracle's regret is zero by construction and is not an operational method.
"""
        + table(
            ["Recommender", "Mean regret", "Gap MAE", "Gap RMSE"],
            [
                [r.model, f"{r.mean_regret:.4f}", f"{r.mae_gap:.4f}", f"{r.rmse_gap:.4f}"]
                for r in comparison.itertuples()
            ],
            "Source-family-held-out meta-model results; Ridge is primary and other regressors are secondary.",
        )
        + f"Primary Ridge mean regret is {primary['mean_regret']:.4f}; always-GBDT regret is "
        f"{primary['mean_regret_always_gbdt']:.4f}; always-MLP regret is {primary['mean_regret_always_dnn']:.4f}. "
        f"The training-selected fixed baseline has regret {primary['mean_regret_best_fixed']:.4f}. "
        f"Operational range-based fallback has mean regret {primary['mean_regret_operational']:.4f}; it is a separate secondary deployment rule.\n"
        + figure(
            "recommender_regret",
            "Selection regret with equal dataset weights. A lower bar represents less balanced accuracy lost relative to the observed best pipeline.",
        )
        + figure(
            "gap_predictions",
            "Primary held-out gap predictions. The diagonal denotes exact prediction and the horizontal reference is the 0.01 selection margin.",
        )
        + f"The observed primary paired difference is {delta:.4f}. A 2000-sample paired family-cluster "
        f"bootstrap with seed 42 yields a percentile interval [{low:.4f}, {high:.4f}]. "
        "Complete families are resampled, preserving both methods' losses. This interval is conditional on fixed out-of-fold predictions and does not include full training or dataset-selection uncertainty.\n"
        + figure(
            "uncertainty",
            "Conditional family-bootstrap interval for the primary paired regret difference. Negative values favor Ridge; positive values favor the training-selected fixed baseline.",
        )
        + r"""
\subsection{Supplementary course classification evaluation}
To meet the course's request for five-fold or ten-fold cross-validation in addition to a holdout evaluation, we ran a separate five-fold grouped evaluation on credit-g. Both estimators use their prespecified default candidate rather than a candidate selected using test results. These ten additional fits are supplementary and do not supply the meta-learning target or replace the registered three-fold inner tuning protocol.
"""
        + table(
            ["Model", "Acc.", "Prec.", "Recall", "F1", "AUC"],
            [
                [name]
                + [
                    f"{v['mean'][m]:.3f}"
                    for m in ("accuracy", "precision", "recall", "f1", "roc_auc")
                ]
                for name, v in cv["models"].items()
            ],
            "Actual supplementary five-fold classification means on credit-g.",
        )
        + figure(
            "classification_diagnostics",
            "Credit-g outer seed 42: ROC curves, the selected MLP's actual training objective, and the HistGBDT confusion matrix. These plots do not describe the full clinical corpus.",
        ),
    )

    section(
        "Clinical Transfer",
        r"""
The frozen general model is applied to diabetes, Haberman survival and Statlog heart tasks. These tasks were registered before general outcomes and are excluded from meta-model selection, feature selection, scaling, threshold decisions and training. Each clinical recommendation is written to disk before the corresponding benchmark scores are generated, and the model checksum must remain unchanged throughout transfer evaluation.

The diabetes task predicts the released tested-positive label from historical measurements. Its zero-coded physiological fields are retained as supplied, so undocumented missing-value conventions can affect both pipelines. The Haberman task predicts the released five-year survival category from age, operation year and positive axillary-node count; it is a retrospective prognosis task after those measurements are available. The heart task distinguishes the supplied present/absent diagnosis using released attributes. It is not an evaluation of prospective risk prediction at an earlier clinical time.

No patient identifiers or genuine encounter timestamps are provided by these released tables. Identical feature signatures remain together, but that safeguard does not certify patient, hospital or temporal independence. The three cohorts do not justify precise population-level clinical uncertainty estimates. We report each outcome and descriptive mean regret without presenting a three-dataset bootstrap as reliable clinical coverage.
"""
        + table(
            ["Clinical task", "GBDT BA", "MLP BA", "Choice", "Regret"],
            [
                [
                    r.dataset,
                    f"{r.mean_balanced_accuracy_gbdt:.3f}",
                    f"{r.mean_balanced_accuracy_mlp:.3f}",
                    r.recommendation,
                    f"{r.regret:.4f}",
                ]
                for r in clinical.itertuples()
            ],
            "Frozen general-model clinical transfer. Operational choices include the recorded range-based fallback.",
        )
        + figure(
            "clinical_transfer",
            "Descriptive regret on three retrospective clinical holdouts. No clinical outcomes were used to retrain or recalibrate the recommender.",
        )
        + f"The mean operational clinical regret is {clinical['regret'].mean():.4f}; raw-model regret is "
        f"{clinical['regret_raw_model'].mean():.4f}. These are measured results for the registered tasks, "
        "not evidence for clinical treatment, diagnostic deployment or unseen hospital performance.\n",
    )

    section(
        "Discussion",
        r"""
Model selection is only useful when its losses compare favorably with a strong fixed choice. A high fraction of correctly predicted winners can conceal poor decisions on datasets with large performance gaps, while a low fraction can reflect harmless near-ties. Selection regret therefore remains the primary outcome. Gap MAE and RMSE describe calibration of the continuous target, and winner accuracy is secondary.

The current feature representation is intentionally compact and inexpensive. Some predictors are redundant: class count is constant under binary classification; minority fraction and imbalance ratio encode related information; sample count and samples per feature are also linked. Ridge regularization limits coefficient magnitude but does not make coefficients causal explanations. Their signs reflect conditional associations in this small corpus.

Feature-group ablations remove size descriptors, missingness descriptors or class-balance descriptors and rerun the same family-held-out procedure. They are secondary analyses rather than a search for a replacement primary feature set. The margin sweep considers 0, 0.005, 0.01 and 0.02 without changing the registered primary margin of 0.01. Worst-regret datasets are retained rather than removed from the analysis.
"""
        + figure(
            "feature_coefficients",
            "Standardized primary Ridge coefficients from the final general-only fit. Correlated predictors and the small corpus limit interpretation.",
        )
        + figure(
            "sensitivity",
            "Prespecified secondary feature-group ablations and decision-margin sensitivity, computed from saved evidence.",
        )
        + figure(
            "error_analysis",
            "All dataset-level primary errors. Displaying every admitted dataset avoids presenting only favorable case studies.",
        )
        + r"""
The descriptor-range fallback is deliberately conservative. In a small meta-training set, it can trigger for datasets that remain scientifically reasonable but lie outside observed marginal ranges. It is not a calibrated multivariate out-of-distribution detector. Reporting the raw regressor and the operational fallback separately makes that tradeoff visible instead of attributing fixed-baseline behavior to successful meta-learning.

Family grouping protects known source relationships but cannot recover hidden data lineage. NASA software tasks may share collection conventions and MONK problems share a synthetic construction. Holding those tasks together is preferable to random meta-row splits, although even conservative groups do not produce an unbiased sample from all future datasets.
""",
    )

    section(
        "Limitations and Threats to Validity",
        r"""
Internal validity depends on source roles and observation structure. We explicitly removed alternate steel-fault labels and climate identifiers, but unknown provenance, unavailable subject keys, and historical preprocessing can still affect performance. Duplicate-signature and board-symmetry grouping prevent specific leakage paths; they do not establish a universal absence of leakage.

Construct validity is limited by comparing two concrete preprocessing and estimator pipelines. The neural baseline is not FT-Transformer, TabPFN, RealMLP or a general deep-learning family. The GBDT baseline is not a portfolio of CatBoost, LightGBM and XGBoost. Recommendations inherit the implemented dense one-hot preprocessing and fixed resource limits. Another encoding or computation budget could change the performance gaps.

Statistical validity is limited by the number and diversity of source families. The bootstrap conditions on the recorded out-of-fold predictions and cannot include every uncertainty induced by corpus construction, repeated training or future distribution shifts. Three paired outer seeds are overlapping holdouts rather than three new datasets. A confidence interval crossing zero does not establish equivalence, and an interval excluding zero in this selected corpus does not prove universal superiority.

External validity is particularly restricted for the clinical transfer tasks. The released retrospective tables do not support a hospital-to-hospital or forward-in-time deployment evaluation. The class labels and available features define narrow benchmark endpoints. Operational fallback can dominate recommendations when clinical descriptors lie outside the general training ranges. Such behavior should be disclosed rather than described as evidence that the model has learned clinical expertise.

Numerical reproduction of the reference competition study was not performed. A pinned upstream source audit found that the default example enables remote Kaggle submission and uses a different platform, data access and model stack. The audit records those paths and does not execute them. The OpenML study is an independently reproducible extension with a different metric space, not a replacement for the paper's competition evaluation.

The supplied course sample presentation contains illustrative values. None of those values are used as project results. All tables and plots in this submission derive from saved measured artifacts. Student review of the text, figures and authorship requirements remains necessary; automated tooling does not certify institutional plagiarism or AI-content thresholds.
""",
    )

    section(
        "Conclusion and Future Work",
        (
            f"This project delivers an operational dataset-aware recommender and a measured study of {n} general datasets "
            f"and three clinical holdouts. RQ1 is answered by the observed paired regret difference of {delta:.4f} "
            f"with conditional 95 percent interval [{low:.4f}, {high:.4f}]. "
            + (
                "The interval does not support a clear advantage over the training-selected fixed baseline. "
                if low <= 0 <= high
                else "The direction of this estimate applies to the selected corpus and registered evaluation only. "
            )
            + "RQ2 is addressed through explicit descriptors, coefficient inspection, error tables and feature-group ablations; these analyses describe associations without causal claims. "
            + f"RQ3 is addressed through frozen general-model clinical predictions with mean operational regret {clinical['regret'].mean():.4f}, "
            + "subject to the retrospective endpoint and cohort limitations stated above.\n\n"
            + "Future work should expand the number of genuinely independent source families, reserve untouched validation datasets before redesign, add stronger model portfolios under a new protocol, evaluate richer descriptor schemas without outcome leakage, and use clinical data with verified patient and time keys. A label-free variant would require replacing target-dependent descriptors and separately evaluating that new input contract.\n"
        ),
    )
    appendix = r"""
\appendices
\section{Reproducibility and Evidence Map}
The submitted notebook reads saved artifacts and can run without downloading data or repeating thousands of fits. The locked setup is \texttt{uv sync --locked --all-groups}. Default tests are offline. A complete rerun additionally requires public dataset access and computation time. The original five-pilot registry is preserved alongside the expanded study and clinical registries.

The study manifest is in \texttt{results/manifests/study\_freeze.json}. Full general evidence is in \texttt{results/study/raw\_model\_runs}; admission decisions and the meta-table are in \texttt{results/study}. Each meta-model has its own predictions and summary directory. Clinical predictions precede outcomes in \texttt{results/clinical\_transfer}. Each saved run includes package versions, source identities, hashes and its matching local source snapshot reference.

Figure generation uses saved results only. The submission build script reads the same numeric tables used by the notebook and presentation. The report uses the exact supplied IEEE class and generic style; the presentation derives from the supplied PowerPoint template. Raster figures are exported at 300 DPI, and vector PDF and SVG versions are retained.

The scalar target is one observation per dataset. Code guards reject clinical contamination, development-only inputs, numeric outcome injection, duplicate source identities, incompatible model schema and non-finite inference input. Grouped split tests cover overlap, board symmetry and temporal boundary purging. JSON-model roundtrip tests cover all four regressor types and detect corrupted checksums.

\section{Algorithm and Interpretation Contract}
\begin{enumerate}
\item Validate source pins, binary labels, feature roles and known source families before fitting.
\item Construct predictor-signature groups, including game-board symmetries where registered.
\item For each outer seed, derive one held-out group fold and extract raw training descriptors.
\item Within each outer training partition, fit preprocessing on inner training folds only and evaluate all twenty candidate configurations for each pipeline.
\item Select by mean inner balanced accuracy, preserve candidate-order ties, refit and score the untouched outer holdout.
\item Reject incomplete evidence; aggregate complete paired results into one meta-row per source dataset.
\item Leave one full source family out, fit primary Ridge on the remaining families, and compute raw selection regret and training-selected fixed baselines.
\item Freeze the final general-only model, record clinical predictions before benchmark outcomes, and verify that its checksum remains unchanged.
\item Regenerate uncertainty, sensitivity, figures and deliverables from saved evidence without selecting a favorable retry.
\end{enumerate}

The recommendation consumes labelled development data, not final test labels. The range fallback is operational behavior separate from the primary raw-Ridge estimand. Clinical outputs describe retrospective benchmark transfer and do not constitute medical advice or deployment approval.
"""
    bibliography = r"""
\begin{thebibliography}{9}
\bibitem{reference} A. Tschalzev, S. Marton, S. L\"udtke, C. Bartelt, and H. Stuckenschmidt, ``A Data-Centric Perspective on Evaluating Machine Learning Models for Tabular Data,'' arXiv:2407.02112, 2024. \url{https://arxiv.org/abs/2407.02112}.
\bibitem{sklearn} F. Pedregosa et al., ``Scikit-learn: Machine Learning in Python,'' Journal of Machine Learning Research, vol. 12, pp. 2825--2830, 2011. Software and API documentation: \url{https://scikit-learn.org/stable/}.
\bibitem{openml} J. Vanschoren, J. N. van Rijn, B. Bischl, and L. Torgo, ``OpenML: Networked Science in Machine Learning,'' SIGKDD Explorations, vol. 15, no. 2, pp. 49--60, 2013. Dataset IDs and original attribution are retained in the supplied source manifest. \url{https://www.openml.org/}.
\end{thebibliography}
\end{document}
"""
    descriptor_definitions = [
        ["n samples", "Rows in each raw outer training partition"],
        ["n features", "Retained predictors before encoding"],
        ["n classes", "Observed classes; two in this study"],
        ["samples per feature", "Raw training rows divided by predictor count"],
        ["categorical fraction", "Non-numeric predictors divided by predictor count"],
        ["missing fraction", "Missing cells divided by all predictor cells"],
        ["rows with missing fraction", "Rows with any missing predictor divided by rows"],
        ["constant feature fraction", "Predictors with at most one value, including missing"],
        ["minority class fraction", "Smallest observed class count divided by rows"],
        ["imbalance ratio", "Largest class count divided by smallest count"],
    ]
    extra = r"""
\section{Complete Descriptor and Source Inventory}
The following definitions are computed from raw outer-training data before imputation, scaling or one-hot encoding. Their means across three outer seeds supply the meta-model input. Missing target values, infinite numeric predictors, empty data and inconsistent row alignment are rejected. Averaged sample counts can be fractional because group-holdout sizes vary by seed; the values are not fabricated integer dataset sizes.
""" + table(
        ["Descriptor", "Definition"],
        descriptor_definitions,
        "Exact raw-training-v1 descriptor definitions; no benchmark score is a predictor.",
        wide=True,
    )
    extra += r"""
The complete source inventory below uses the original downloaded table sizes rather than the smaller descriptor-training sizes. Predictor counts exclude the registered identifiers or alternate outcome columns. Related-source family grouping is conservative and specified before performance is measured. Dataset names and pins remain available in machine-readable TOML and in the metadata snapshot.
""" + table(
        ["OpenML ID", "Dataset", "Raw rows", "Retained p"],
        [
            [
                s["openml_id"],
                s["name"],
                s["expected_rows"],
                len(s["numeric_features"]) + len(s["categorical_features"]),
            ]
            for s in [*manifest["general_sources"], *manifest["clinical_sources"]]
        ],
        "Complete registered public source inventory. Clinical sources are IDs 37, 43 and 53.",
    )
    extra += r"""
The software datasets share the NASA MDP source-family identifier and the MONK datasets share a single synthetic-family identifier. All other registered source IDs are treated as distinct families for this study. These identities prevent known family overlap across meta-training and meta-test folds. They are not a claim that every possible hidden acquisition dependency has been recovered.

\section{Complete Outer Classification Diagnostics}
The next tables report measured means of the same outer holdouts used to derive the base-model gap. They supplement balanced accuracy with the requested ordinary classification diagnostics. Precision, recall and F1 use each source's registered positive label; the target is encoded as one for that label. AUC uses the probability of the encoded positive class. Different tasks therefore have different semantic positive classes, all explicitly retained in the source registry.
"""
    diagnostics = {"GBDT": [], "DNN": []}
    for path in sorted((study / "raw_model_runs").glob("*.json")):
        result = json.loads(path.read_text())
        for family in diagnostics:
            splits = result["outer_splits"]
            metrics = [
                np.mean([s["families"][family]["outer_diagnostics"][metric] for s in splits])
                for metric in ("accuracy", "precision", "recall", "f1")
            ]
            auc = np.mean([s["families"][family]["outer_scores"]["roc_auc"] for s in splits])
            diagnostics[family].append(
                [result["dataset"]["name"], *[f"{v:.3f}" for v in metrics], f"{auc:.3f}"]
            )
    for family, rows in diagnostics.items():
        extra += table(
            ["Dataset", "Acc.", "Prec.", "Recall", "F1", "AUC"],
            rows,
            family
            + " measured outer classification metrics, averaged across the three grouped holdouts.",
        )
    extra += r"""
These diagnostics are descriptive summaries of repeated overlapping holdouts. Their rows are not additional meta-learning observations. We do not tune the primary recommender using any of these supplementary metric columns. The supervised selection target remains the paired difference in balanced accuracy.

\section{Resource Accounting and Failure Interpretation}
"""
    runtime_rows = []
    warning_count = 0
    for path in sorted((study / "raw_model_runs").glob("*.json")):
        result = json.loads(path.read_text())
        times = {}
        for family in ("GBDT", "DNN"):
            members = [s["families"][family] for s in result["outer_splits"]]
            times[family] = sum(m["search_seconds"] + m["refit_seconds"] for m in members)
            warning_count += sum(
                len(m["refit_convergence_warnings"])
                + sum(len(t["convergence_warnings"]) for t in m["trials"])
                for m in members
            )
        runtime_rows.append(
            [result["dataset"]["name"], f"{times['GBDT']:.1f}", f"{times['DNN']:.1f}", 366]
        )
    extra += table(
        ["Dataset", "GBDT seconds", "MLP seconds", "Fits"],
        runtime_rows,
        "Recorded search plus refit time per general dataset. Concurrent jobs make the sum different from wall-clock duration.",
    )
    extra += (
        f"The general benchmark completed {len(meta) * 366} estimator fits and the three clinical tasks completed 1098, "
        f"for 8784 full-protocol fits in total. The supplementary five-fold experiment adds ten fits. "
        f"The twenty-one smoke benchmarks add 210 development fits. General saved evidence retains {warning_count} "
        "warning-list entries across trials and refits; these are logged warning occurrences, not independent failed runs. "
        "A finite iteration-limit result remains eligible under the preregistered policy.\n\n"
        "All twenty-one general full inputs were accepted, and all three clinical full runs succeeded. "
        "The first tic-tac-toe development attempt exposed a pandas factorization incompatibility. Its failure ledger "
        "was preserved, the compatibility defect was fixed, and a separately recorded smoke retry succeeded before "
        "full fitting. This engineering correction did not select datasets or configurations by favorable full outcomes.\n\n"
        "Software verification includes the original offline suite, additional contamination and schema-injection cases, "
        "group and symmetry checks, portable-model roundtrips, cyclic-tree rejection, matched-descriptor reconstruction, "
        "prospective clinical prediction ordering, and explicit refusal of unsupported split strategies. The saved verification "
        "summary records actual commands and results rather than extrapolating a historical CI success to new changes.\n"
    )
    appendix += extra
    (report / "main.tex").write_text(
        opening
        + "\\begin{abstract}\n"
        + abstract
        + "\n\\end{abstract}\n\\begin{IEEEkeywords}meta-learning, tabular data, model selection, clinical transfer\\end{IEEEkeywords}\n"
        + "\n".join(sections)
        + appendix
        + bibliography,
        encoding="utf-8",
    )
    atomic_json(
        report / "claim_manifest.json",
        {
            "n_datasets": n,
            "n_families": int(families),
            "mean_regret": primary["mean_regret"],
            "primary_difference": delta,
            "ci95": [low, high],
            "clinical_mean_regret": float(clinical["regret"].mean()),
            "study_freeze_sha256": manifest["sha256"],
            "reference_reproduction": "source audit only",
        },
    )
    return primary, meta, clinical


def build_notebooks(study):
    import nbformat as nb

    cells = [
        nb.v4.new_markdown_cell(
            "# CSCI447P033: Dataset-Aware Model Recommender\n\nDaniyar Kshibekov and Yerassyl Auyeskhan.\n\nThis notebook analyzes measured public-data results. One meta-row is one dataset. Clinical sources are separate frozen-model holdouts. The reference-paper reproduction is a source audit only."
        ),
        nb.v4.new_code_cell(
            "from pathlib import Path\nimport json\nimport pandas as pd\nimport numpy as np\nfrom IPython.display import display, Image\nROOT = Path.cwd()\nif not (ROOT / 'pyproject.toml').exists():\n    ROOT = ROOT.parent\nSTUDY = ROOT / 'results/study'\nassert STUDY.is_dir()\nprint('Project:', ROOT.name)"
        ),
        nb.v4.new_markdown_cell(
            "## 1. Source admission and prospective protocol\n\nThe grouped-full protocol protects identical predictor signatures and tic-tac-toe board symmetries. NASA tasks and MONK tasks share meta-families. Steel fault-label columns and climate identifiers were removed before fitting."
        ),
        nb.v4.new_code_cell(
            "freeze = json.loads((ROOT / 'results/manifests/study_freeze.json').read_text())\ndisplay(pd.DataFrame(freeze['general_sources'])[['name','openml_id','family','expected_rows']])\nprint('Freeze SHA256:', freeze['sha256'])\nprint('Clinical sources:', [s['name'] for s in freeze['clinical_sources']])"
        ),
        nb.v4.new_markdown_cell(
            "## 2. Core implementation and experimental unit\n\nEach dataset contributes three paired outer holdouts, each with three inner group folds and 20 candidate configurations per pipeline. Preprocessing is fitted within training folds. The target is mean MLP balanced accuracy minus mean HistGBDT balanced accuracy."
        ),
        nb.v4.new_code_cell(
            "from model_recommender.runner import BenchmarkProtocol\nfrom model_recommender.features import META_FEATURES\nfrom dataclasses import asdict\nprint(asdict(BenchmarkProtocol.grouped()))\nprint('Raw training descriptors:', META_FEATURES)\nmeta = pd.read_csv(STUDY / 'meta_dataset.csv')\nassert not meta.clinical.any()\ndisplay(meta[['dataset','family','mean_balanced_accuracy_gbdt','mean_balanced_accuracy_mlp','performance_gap_mlp_minus_gbdt']])"
        ),
        nb.v4.new_markdown_cell(
            "## 3. Admission and complete benchmark evidence\n\nAll configured folds, candidates and final refits must succeed. Smoke outputs cannot enter this table. Source identity conflicts are rejected with explicit reasons."
        ),
        nb.v4.new_code_cell(
            "from model_recommender.result_validation import validate_benchmark_result\nadmission = json.loads((STUDY / 'admission.json').read_text())\nprint('Accepted:', admission['accepted_count'], 'Rejected:', admission['rejected_count'])\nfor path in sorted((STUDY / 'raw_model_runs').glob('*.json')):\n    validate_benchmark_result(json.loads(path.read_text()), BenchmarkProtocol.grouped())\nprint('Every saved general result passed canonical grouped-full validation.')\ndisplay(Image(filename=str(STUDY / 'figures/benchmark_scores.png')))"
        ),
        nb.v4.new_markdown_cell(
            "## 4. Family-held-out recommendation and baselines\n\nScaled Ridge alpha=1 is primary. Dummy mean, tree and random forest are secondary. The best fixed pipeline is chosen using meta-training datasets only. Regret is the observed best pipeline's balanced accuracy minus the selected pipeline's balanced accuracy."
        ),
        nb.v4.new_code_cell(
            "predictions = pd.read_csv(STUDY / 'evaluations/ridge/predictions.csv')\nsummary = json.loads((STUDY / 'evaluations/ridge/summary.json').read_text())\ndisplay(pd.read_csv(STUDY / 'recommender_comparison.csv'))\nprint('Primary mean regret:', summary['mean_regret'])\ndisplay(Image(filename=str(STUDY / 'figures/recommender_regret.png')))"
        ),
        nb.v4.new_markdown_cell(
            "## 5. Uncertainty, sensitivity and interpretation\n\nThe paired family bootstrap conditions on fixed out-of-fold predictions. It does not include retraining uncertainty. Feature coefficients are associations; the registered margin remains 0.01 after all secondary comparisons."
        ),
        nb.v4.new_code_cell(
            "display(summary['uncertainty'])\ndisplay(pd.read_csv(STUDY / 'ablations.csv'))\ndisplay(pd.read_csv(STUDY / 'margin_sensitivity.csv'))\ndisplay(Image(filename=str(STUDY / 'figures/uncertainty.png')))"
        ),
        nb.v4.new_markdown_cell(
            "## 6. Portable inference without fitting base pipelines\n\nThe inert JSON artifact records the feature schema and descriptor sampling contract. Labelled development data are required. The following roundtrip uses one saved descriptor row to demonstrate inference; its result is in-sample and is not performance evidence. New CSV inputs use `p033 recommend data.csv --target outcome --model results/study/recommender.json`."
        ),
        nb.v4.new_code_cell(
            "from model_recommender.recommender import load_recommender\nmodel = load_recommender(STUDY / 'recommender.json')\ndisplay(model.infer(meta.iloc[[0]]))\nprint('Training datasets:', len(model.training_datasets))\nprint('No clinical rows were used to fit this artifact.')"
        ),
        nb.v4.new_markdown_cell(
            "## 7. Frozen clinical transfer\n\nClinical recommendations were saved before benchmark outcomes. Diabetes, Haberman survival and Statlog heart are retrospective endpoints. Signature grouping cannot recover missing patient, session or hospital identities. Raw-regressor and range-fallback behavior are reported separately."
        ),
        nb.v4.new_code_cell(
            "clinical = pd.read_csv(STUDY / 'clinical_transfer.csv')\ndisplay(clinical)\ndisplay(Image(filename=str(STUDY / 'figures/clinical_transfer.png')))"
        ),
        nb.v4.new_markdown_cell(
            "## 8. Course diagnostics and reference audit\n\nThe primary experiment uses nested group holdouts. A supplementary five-fold credit-g evaluation of fixed defaults supplies the requested classification metrics. The upstream source audit identified default Kaggle submission behavior; no remote submission or numerical paper reproduction was performed."
        ),
        nb.v4.new_code_cell(
            "cv = json.loads((STUDY / 'course_five_fold.json').read_text())\ndisplay(pd.DataFrame({k:v['mean'] for k,v in cv['models'].items()}).T)\ndisplay(Image(filename=str(STUDY / 'figures/classification_diagnostics.png')))\nupstream = json.loads((ROOT / 'results/checkpoint1/upstream_reproduction.json').read_text())\nprint('Upstream commit:', upstream['upstream_commit'])\nprint('Reproduction scope:', upstream['scope'])"
        ),
        nb.v4.new_markdown_cell(
            "## 9. Reproduction commands and scope\n\n`uv sync --locked --all-groups` installs the recorded environment. `uv run --locked --all-groups pytest -q` runs offline tests. `python scripts/make_figures.py --analyze` recomputes the analysis from saved full evidence. Full data collection is explicit and expensive: see README. Findings compare HistGBDT and MLP under the registered preprocessing, not all boosting and neural models. Source-license strings, clinical limitations and institutional authorship review are recorded in the submission checklist."
        ),
    ]
    notebook = nb.v4.new_notebook(
        cells=cells,
        metadata={
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}
        },
    )
    nb.write(notebook, ROOT / "CSCI447P033.ipynb")
    # Replace historical scaffold notebooks with focused, runnable views of the same evidence.
    mappings = {
        "01_reproduction_check.ipynb": [0, 1, 16, 17],
        "02_meta_features_eda.ipynb": [0, 1, 2, 3, 4, 5],
        "03_recommender_results.ipynb": [0, 1, 8, 9, 10, 11],
        "04_clinical_analysis.ipynb": [0, 1, 14, 15],
        "05_error_analysis.ipynb": [0, 1, 8, 9, 10, 11],
    }
    for name, indices in mappings.items():
        view = nb.v4.new_notebook(cells=[cells[i] for i in indices], metadata=notebook.metadata)
        # Focused inference views load their own prerequisites through included analysis cells.
        nb.write(view, ROOT / "notebooks" / name)


def slide_specs(primary, meta, clinical):
    low, high = primary["uncertainty"]["ci95"]
    return [
        (
            "CSCI447P033",
            "Dataset-Aware Model Recommendation",
            [
                "Daniyar Kshibekov and Yerassyl Auyeskhan",
                "HistGBDT versus MLP, with retrospective clinical transfer",
                "CSCI 447 | Dr. Hari Mohan Rai | 13 November 2026",
            ],
            None,
            20,
        ),
        (
            "Problem and contribution",
            "Can dataset properties guide model choice?",
            [
                "Input: a labelled development dataset",
                "Predict the MLP minus HistGBDT balanced-accuracy gap",
                "Output: a pipeline choice with a recorded fallback",
                "Extension of the reference paper; no numerical reproduction claim",
            ],
            None,
            25,
        ),
        (
            "Data and source review",
            f"{len(meta)} general datasets; 3 clinical holdouts",
            [
                f"{meta.family.nunique()} source families held out at the meta level",
                "NASA and MONK sources stay together",
                "Removed steel fault-label leakage and climate IDs",
                "Identical records and equivalent game boards never cross partitions",
            ],
            None,
            35,
        ),
        (
            "Methodology",
            "Paired nested grouped benchmarking",
            [
                "Three outer seeds; one of four group folds held out",
                "Three inner group folds; 20 candidates per pipeline",
                "Fold-local imputation, encoding and MLP scaling",
                "366 estimator fits per dataset; complete evidence required",
            ],
            None,
            50,
        ),
        (
            "Operational recommender",
            "Ten raw descriptors to a predicted performance gap",
            [
                "Primary: scaled Ridge, alpha = 1",
                "MLP only when predicted advantage exceeds 0.01",
                "One meta-row per dataset; complete family holdouts",
                "Inert JSON export; matching descriptor sampler; OOD fallback",
            ],
            None,
            30,
        ),
        (
            "Main results",
            f"Ridge regret: {primary['mean_regret']:.4f}",
            [
                f"Training-selected fixed regret: {primary['mean_regret_best_fixed']:.4f}",
                "Always-GBDT, always-MLP, dummy, tree and forest comparisons",
                "Primary model fixed before outcomes",
            ],
            "recommender_regret",
            60,
        ),
        (
            "Uncertainty and interpretation",
            f"Paired regret difference: {primary['uncertainty']['mean_regret_difference']:.4f}",
            [
                f"Conditional 95% interval: [{low:.4f}, {high:.4f}]",
                "Family bootstrap, 2000 samples; not retraining uncertainty",
                "Coefficients and ablations describe associations",
            ],
            "uncertainty",
            40,
        ),
        (
            "Clinical transfer",
            f"Operational mean regret: {clinical.regret.mean():.4f}",
            [
                "Frozen general model; recommendations saved before outcomes",
                "Diabetes, Haberman survival and Statlog heart",
                "Retrospective tasks; no hospital or temporal deployment claim",
            ],
            "clinical_transfer",
            40,
        ),
        (
            "Limitations and reproducibility",
            "Measured scope and reproducible artifacts",
            [
                "Two concrete pipelines; limited source diversity",
                "Patient identities absent; no temporal evaluation",
                "Locked environment, strict evidence admission, tests and saved results",
                "IEEE report, executed notebook, 300 DPI figures and source archive",
            ],
            None,
            35,
        ),
        (
            "Conclusion and questions",
            "An operational recommender with an auditable study",
            [
                "Ridge did not establish an advantage over a fixed baseline",
                "Clinical transfer measured; no deployment claim",
                "Reference: Tschalzev et al. (2024), arXiv:2407.02112",
                "Data: OpenML; models: scikit-learn. Full references in report.",
            ],
            None,
            25,
        ),
    ]


def build_slides(primary, meta, clinical, study):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    directory = ROOT / "presentation"
    directory.mkdir(exist_ok=True)
    source = directory / "template.pptx"
    if not source.exists():
        template = next((ROOT.parent / "13_9 November - 15 November").glob("*.pptx"))
        shutil.copy2(template, source)
    deck = Presentation(source)
    specs = slide_specs(primary, meta, clinical)
    while len(deck.slides) > len(specs):
        entry = deck.slides._sldIdLst[-1]
        deck.part.drop_rel(entry.rId)
        deck.slides._sldIdLst.remove(entry)
    width, height = deck.slide_width / 914400, deck.slide_height / 914400
    pdf = canvas.Canvas(
        str(directory / "CSCI447P033_slides.pdf"), pagesize=(width * 72, height * 72)
    )
    outline = [
        "# Six-minute presentation\n",
        "Daniyar: slides 1 to 5. Yerassyl: slides 6 to 10. Both answer questions.\n",
    ]
    for i, ((section, title, bullets, image_name, duration), slide) in enumerate(
        zip(specs, deck.slides, strict=True), 1
    ):
        for shape in list(slide.shapes):
            slide.shapes._spTree.remove(shape._element)

        def box(text, x, y, w, h, size, color="173C58", bold=False, target_slide=slide):
            shape = target_slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
            tf = shape.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = text
            p.font.name = "Arial"
            p.font.size = Pt(size)
            p.font.bold = bold
            p.font.color.rgb = RGBColor.from_string(color)
            font_path = Path("/System/Library/Fonts/Supplemental/Arial.ttf")
            if font_path.exists() and size >= 18:
                tf.fit_text(font_family="Arial", max_size=size, bold=bold, font_file=str(font_path))

        box(section.upper(), 0.45, 0.25, width - 0.9, 0.4, 13, "37748E", True)
        box(title, 0.45, 0.8, width - 0.9, 1.0, 28, bold=True)
        bullet_width = width * 0.43 if image_name else width - 1
        for j, text in enumerate(bullets):
            box(text, 0.55, 1.95 + j * 0.72, bullet_width - 0.15, 0.68, 18)
        if image_name:
            image = study / "figures" / f"{image_name}.png"
            slide.shapes.add_picture(
                str(image), Inches(width * 0.49), Inches(1.9), width=Inches(width * 0.48)
            )
        box(
            f"CSCI 447 | CSCI447P033 | Dataset-Aware Model Recommender | {i}",
            0.45,
            height - 0.45,
            width - 0.9,
            0.25,
            10,
            "5E707B",
        )
        presenter = "Daniyar" if i <= 5 else "Yerassyl"
        notes = f"Presenter: {presenter}. Target: {duration} seconds. Explain: " + " ".join(bullets)
        slide.notes_slide.notes_text_frame.text = notes
        outline += [f"## Slide {i}: {title} ({duration} seconds, {presenter})\n", notes + "\n"]
        # Shared slide content also produces a portable PDF handout.
        pdf.setFillColorRGB(0.09, 0.24, 0.35)
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(32, height * 72 - 30, section.upper())
        pdf.setFont("Helvetica-Bold", 25)
        import textwrap

        y = height * 72 - 75
        for line in textwrap.wrap(title, width=68):
            pdf.drawString(32, y, line)
            y -= 28
        pdf.setFont("Helvetica", 16)
        y = height * 72 - 150
        for bullet in bullets:
            for line in textwrap.wrap(bullet, width=41 if image_name else 95):
                pdf.drawString(40, y, line)
                y -= 20
            y -= 17
        if image_name:
            pdf.drawImage(
                ImageReader(str(image)),
                width * 72 * 0.49,
                55,
                width=width * 72 * 0.48,
                height=height * 72 - 185,
                preserveAspectRatio=True,
                anchor="c",
            )
        pdf.setFont("Helvetica", 9)
        pdf.drawString(32, 18, f"CSCI 447 | CSCI447P033 | {i}")
        pdf.showPage()
    pdf.save()
    deck.save(directory / "CSCI447P033_slides.pptx")
    (directory / "outline.md").write_text("\n".join(outline), encoding="utf-8")
    atomic_json(
        directory / "timing.json",
        {
            "talk_seconds": sum(s[-1] for s in specs),
            "questions_seconds": 120,
            "slides": len(specs),
            "template": "Instructor supplied CSCI447_Final_Project_Sample_Presentation.pptx",
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile", action="store_true", help="Compile with installed tectonic")
    parser.add_argument("--execute-notebooks", action="store_true")
    args = parser.parse_args()
    study = ROOT / "results/study"
    primary, meta, clinical = build_report(study, ROOT / "report")
    build_notebooks(study)
    build_slides(primary, meta, clinical, study)
    notebooks = [ROOT / "CSCI447P033.ipynb", *sorted((ROOT / "notebooks").glob("*.ipynb"))]
    subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--fix", *map(str, notebooks)], check=True
    )
    subprocess.run([sys.executable, "-m", "ruff", "format", *map(str, notebooks)], check=True)
    if args.execute_notebooks:
        import nbformat
        from nbclient import NotebookClient

        for path in notebooks:
            notebook = nbformat.read(path, as_version=4)
            NotebookClient(
                notebook,
                timeout=120,
                kernel_name="python3",
                resources={"metadata": {"path": str(ROOT)}},
            ).execute()
            nbformat.write(notebook, path)
    if args.compile:
        executable = shutil.which("tectonic") or str(ROOT / "artifacts/tools/tectonic")
        subprocess.run([executable, "--keep-logs", "main.tex"], cwd=ROOT / "report", check=True)
        shutil.copy2(ROOT / "report/main.pdf", ROOT / "report/CSCI447P033_report.pdf")
    print("Built course notebook, IEEE report source and six-minute presentation")


if __name__ == "__main__":
    main()
