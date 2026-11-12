"""Regenerate scientific tables and figures exclusively from validated saved evidence."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from model_recommender.artifacts import atomic_json
from model_recommender.evaluation import (
    evaluate_recommender,
    feature_ablations,
    margin_sensitivity,
)
from model_recommender.meta_dataset import build_meta_dataset
from model_recommender.recommender import save_recommender, train_recommender


def analyze_saved_results(
    results_dir: Path, output_dir: Path, *, protocol: str = "grouped-full"
) -> dict:
    frame = build_meta_dataset(
        sorted(results_dir.glob("*.json")),
        protocol_name=protocol,
        report_path=output_dir / "admission.json",
    )
    if frame["clinical"].any():
        raise ValueError("Clinical evidence cannot enter the general analysis.")
    frame.to_csv(output_dir / "meta_dataset.csv", index=False)
    summaries = []
    for name in ("ridge", "dummy_mean", "decision_tree", "random_forest"):
        predictions, summary = evaluate_recommender(frame, model_name=name)
        directory = output_dir / "evaluations" / name
        directory.mkdir(parents=True, exist_ok=True)
        predictions.to_csv(directory / "predictions.csv", index=False)
        atomic_json(directory / "summary.json", summary)
        summaries.append({k: v for k, v in summary.items() if not isinstance(v, dict)})
        if name == "ridge":
            margin_sensitivity(predictions).to_csv(
                output_dir / "margin_sensitivity.csv", index=False
            )
            predictions.sort_values("regret", ascending=False).to_csv(
                output_dir / "error_analysis.csv", index=False
            )
            atomic_json(output_dir / "uncertainty.json", summary["uncertainty"])
    pd.DataFrame(summaries).to_csv(output_dir / "recommender_comparison.csv", index=False)
    feature_ablations(frame).to_csv(output_dir / "ablations.csv", index=False)
    model = train_recommender(
        frame, sampling="grouped-v1" if protocol.startswith("grouped") else "stratified-v1"
    )
    save_recommender(model, Path("artifacts/recommender/model.json"))
    save_recommender(model, output_dir / "recommender.json")
    if model.name == "ridge":
        coefficients = model.estimator.steps[1][1].coef_
        pd.DataFrame({"feature": model.features, "standardized_coefficient": coefficients}).to_csv(
            output_dir / "coefficients.csv", index=False
        )
    atomic_json(
        output_dir / "analysis_manifest.json",
        {
            "n_datasets": len(frame),
            "n_families": frame["family"].nunique(),
            "protocol": protocol,
            "primary_model": "ridge",
            "clinical_training_rows": 0,
            "accepted_results": frame.attrs["admission_report"]["accepted_count"],
            "rejected_results": frame.attrs["admission_report"]["rejected_count"],
        },
    )
    return json.loads((output_dir / "evaluations/ridge/summary.json").read_text())


def make_figures(
    output_dir: Path, *, results_dir: Path | None = None, clinical_dir: Path | None = None
) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titlesize": 12,
            "figure.dpi": 120,
        }
    )
    figures = output_dir / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    paths = []

    def save(fig, name):
        fig.tight_layout()
        for suffix in ("png", "pdf", "svg"):
            path = figures / f"{name}.{suffix}"
            fig.savefig(path, dpi=300, bbox_inches="tight")
            if suffix == "png":
                paths.append(path)
        plt.close(fig)

    meta = pd.read_csv(output_dir / "meta_dataset.csv")
    predictions = pd.read_csv(output_dir / "evaluations/ridge/predictions.csv")
    comparison = pd.read_csv(output_dir / "recommender_comparison.csv")
    ordered = meta.sort_values("performance_gap_mlp_minus_gbdt")
    fig, ax = plt.subplots(figsize=(9, 7))
    ypos = np.arange(len(ordered))
    ax.barh(
        ypos - 0.18, ordered["mean_balanced_accuracy_gbdt"], 0.36, label="HistGBDT", color="#22577a"
    )
    ax.barh(ypos + 0.18, ordered["mean_balanced_accuracy_mlp"], 0.36, label="MLP", color="#d97732")
    ax.set(
        yticks=ypos,
        yticklabels=ordered["dataset"],
        xlabel="Mean outer balanced accuracy",
        xlim=(0, 1),
        title="Paired grouped benchmarks: one observation per dataset",
    )
    ax.legend(loc="lower right")
    save(fig, "benchmark_scores")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.scatter(predictions["actual_gap"], predictions["predicted_gap"], color="#22577a")
    limits = [
        min(predictions["actual_gap"].min(), predictions["predicted_gap"].min()) - 0.02,
        max(predictions["actual_gap"].max(), predictions["predicted_gap"].max()) + 0.02,
    ]
    ax.plot(limits, limits, ":", color="gray")
    ax.axhline(0.01, color="#d97732", linewidth=1, label="MLP selection margin")
    ax.set(
        xlabel="Observed MLP minus HistGBDT balanced accuracy",
        ylabel="Held-out predicted gap",
        title="Primary Ridge: held-out source-family predictions",
    )
    ax.legend()
    save(fig, "gap_predictions")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = [
        *comparison["model"],
        "Always GBDT",
        "Always MLP",
        "Best fixed from training",
        "Oracle",
    ]
    values = [
        *comparison["mean_regret"],
        predictions["regret_always_gbdt"].mean(),
        predictions["regret_always_dnn"].mean(),
        predictions["regret_best_fixed"].mean(),
        0.0,
    ]
    ax.barh(labels, values, color=["#22577a", *["#73a5b5"] * (len(labels) - 1)])
    ax.set(
        xlabel="Mean selection regret (balanced accuracy lost)",
        title="Equal dataset weights; lower is better",
    )
    save(fig, "recommender_regret")

    fig, ax = plt.subplots(figsize=(8, 6))
    errors = predictions.sort_values("regret")
    ax.barh(errors["dataset"], errors["regret"], color="#d97732")
    ax.set(xlabel="Held-out selection regret", title="Error analysis: all registered datasets")
    save(fig, "error_analysis")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    coef = pd.read_csv(output_dir / "coefficients.csv").sort_values("standardized_coefficient")
    ax.barh(coef["feature"], coef["standardized_coefficient"], color="#22577a")
    ax.set(xlabel="Scaled Ridge coefficient", title="Descriptive associations, not causal effects")
    save(fig, "feature_coefficients")

    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    ablations = pd.read_csv(output_dir / "ablations.csv")
    axes[0].barh(ablations["excluded_group"], ablations["mean_regret"], color="#73a5b5")
    axes[0].set(xlabel="Mean regret", title="Secondary feature-group ablations")
    sensitivity = pd.read_csv(output_dir / "margin_sensitivity.csv")
    axes[1].plot(sensitivity["margin"], sensitivity["mean_regret"], "o-", color="#22577a")
    axes[1].axvline(0.01, linestyle=":", color="#d97732")
    axes[1].set(
        xlabel="MLP selection margin",
        ylabel="Mean regret",
        title="Prespecified primary margin = 0.01",
    )
    save(fig, "sensitivity")

    fig, ax = plt.subplots(figsize=(7, 3))
    uncertainty = json.loads((output_dir / "uncertainty.json").read_text())
    mean, (low, high) = uncertainty["mean_regret_difference"], uncertainty["ci95"]
    ax.errorbar(
        [mean],
        [0],
        xerr=[[max(0.0, mean - low)], [max(0.0, high - mean)]],
        fmt="o",
        capsize=6,
        color="#22577a",
    )
    ax.axvline(0, linestyle=":", color="gray")
    ax.set(
        yticks=[],
        xlabel="Ridge regret minus training-selected best fixed regret",
        title=f"Conditional 95% family-bootstrap interval ({uncertainty['n_families']} families)",
    )
    save(fig, "uncertainty")

    if results_dir:
        path = results_dir / "credit-g.grouped-full.json"
        if path.exists():
            from model_recommender.result_validation import validate_benchmark_result
            from model_recommender.runner import BenchmarkProtocol

            result = json.loads(path.read_text())
            validate_benchmark_result(result, BenchmarkProtocol.grouped())
            families = result["outer_splits"][0]["families"]
            fig, axes = plt.subplots(1, 3, figsize=(12, 3.5))
            for family, color in (("GBDT", "#22577a"), ("DNN", "#d97732")):
                diag = families[family].get("outer_diagnostics", {})
                axes[0].plot(
                    diag.get("roc_fpr", []), diag.get("roc_tpr", []), label=family, color=color
                )
            axes[0].plot([0, 1], [0, 1], ":", color="gray")
            axes[0].set(
                xlabel="False positive rate",
                ylabel="True positive rate",
                title="Credit-g ROC, seed 42",
            )
            axes[0].legend()
            loss = families["DNN"].get("outer_diagnostics", {}).get("training_loss", [])
            axes[1].plot(np.arange(1, len(loss) + 1), loss, color="#d97732")
            axes[1].set(
                xlabel="MLP iteration",
                ylabel="Training objective",
                title="Selected MLP training curve",
            )
            cm = np.array(families["GBDT"]["outer_diagnostics"]["confusion_matrix"])
            axes[2].imshow(cm, cmap="Blues")
            for (i, j), value in np.ndenumerate(cm):
                axes[2].text(j, i, str(value), ha="center", va="center")
            axes[2].set(
                xticks=[0, 1],
                yticks=[0, 1],
                xlabel="Predicted",
                ylabel="Actual",
                title="HistGBDT confusion matrix",
            )
            save(fig, "classification_diagnostics")

    if clinical_dir:
        outcomes = [
            json.loads(p.read_text()) for p in sorted((clinical_dir / "outcomes").glob("*.json"))
        ]
        if outcomes:
            table = pd.DataFrame(outcomes)
            table[
                [
                    "dataset",
                    "recommendation",
                    "predicted_gap",
                    "performance_gap_mlp_minus_gbdt",
                    "mean_balanced_accuracy_gbdt",
                    "mean_balanced_accuracy_mlp",
                    "regret",
                    "regret_raw_model",
                    "regret_always_gbdt",
                    "regret_always_dnn",
                    "fallback_reason",
                ]
            ].to_csv(output_dir / "clinical_transfer.csv", index=False)
            fig, ax = plt.subplots(figsize=(8, 4))
            x = np.arange(len(table))
            for offset, column, label, color in (
                (-0.25, "regret", "Operational recommender", "#22577a"),
                (0, "regret_always_gbdt", "Always GBDT", "#73a5b5"),
                (0.25, "regret_always_dnn", "Always MLP", "#d97732"),
            ):
                ax.bar(x + offset, table[column], 0.25, label=label, color=color)
            ax.set(
                xticks=x,
                xticklabels=table["dataset"],
                ylabel="Selection regret",
                title="Frozen general model: retrospective clinical transfer",
            )
            ax.legend()
            save(fig, "clinical_transfer")
    atomic_json(
        output_dir / "figure_manifest.json",
        {
            "figures": [str(p) for p in paths],
            "source": "saved validated benchmark evidence and held-out predictions",
            "raster_dpi": 300,
        },
    )
    return paths
