"""Verify the completed campaign and summarize validation variation across seeds."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    run = args.run
    declaration = load(run / "declaration.json")
    selection = load(run / "selection.json")
    assert load(run / "status.json")["complete"]
    assert not declaration["testEvaluated"]
    for relative, expected_hash in declaration["sourceHashes"].items():
        assert hashlib.sha256((run / "source-snapshot" / relative).read_bytes()).hexdigest() == expected_hash
    trials = []
    for name, candidates in selection["candidates"].items():
        for item in candidates:
            trials.append({"model": name, "learningRate": item["learningRate"], "validationMse": item["validationMse"],
                           "selected": item["learningRate"] == selection["selectedLearningRates"][name]})
    model_names = declaration["architectures"]
    per_seed = []
    histories = {}
    checkpoints = []
    for seed in declaration["finalSeeds"]:
        folder = run / f"long-seed{seed}"
        config = load(folder / "config.json")
        assert not config["testEvaluated"]
        assert hashlib.sha256((run / "selection.json").read_bytes()).hexdigest() == config["selectionSha256"]
        info = load(folder / "models.json")
        assert set(info) == set(model_names)
        for name, item in info.items():
            history = load(folder / name / "history.json")
            assert 1 <= len(history) <= 100 and len(history) == item["completedEpochs"]
            assert min(history, key=lambda row: row["validationMse"])["epoch"] == item["bestEpoch"]
            assert hashlib.sha256((folder / name / "best-UNAPPROVED.pt").read_bytes()).hexdigest() == item["checkpointSha256"]
            histories[(name, seed)] = history
            checkpoints.append({"model": name, "seed": seed, **item})
        with (folder / "validation-per-image.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 5160
        keys = [{(row["sourceIndex"], row["noiseSigma"]) for row in rows if row["model"] == name}
                for name in ["noisy", "gaussian", *model_names]]
        assert all(key == keys[0] and len(key) == 1032 for key in keys)
        for summary in load(folder / "validation-summary.json"):
            if summary["noiseSigma"] != "all":
                continue
            per_seed.append({"seed": seed, "model": summary["model"], "pairs": summary["n"],
                             "mse": summary["mse"]["meanFinite"], "psnrDb": summary["psnrDb"]["meanFinite"],
                             "ssim": summary["ssim"]["meanFinite"], "psnrInfiniteCount": summary["psnrInfiniteCount"]})
    with (run / "validation-by-seed.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(per_seed[0]))
        writer.writeheader()
        writer.writerows(per_seed)
    aggregate = []
    for name in ("noisy", "gaussian", *model_names):
        group = [row for row in per_seed if row["model"] == name]
        item = {"model": name, "runs": len(group), "pairsPerRun": 1032}
        for metric in ("mse", "psnrDb", "ssim"):
            values = [row[metric] for row in group]
            item[metric] = {"meanAcrossRuns": float(np.mean(values)), "sampleStdAcrossRuns": float(np.std(values, ddof=1))}
        aggregate.append(item)
    (run / "validation-aggregate.json").write_text(json.dumps(aggregate, indent=2, allow_nan=False) + "\n")
    (run / "verified-checkpoints.json").write_text(json.dumps(checkpoints, indent=2, allow_nan=False) + "\n")
    application_names = ("dncnn", "unet")
    mean_validation = {name: float(np.mean([item["bestValidationMse"] for item in checkpoints if item["model"] == name]))
                       for name in application_names}
    representative = {}
    for name in application_names:
        group = [item for item in checkpoints if item["model"] == name]
        median_mse = float(np.median([item["bestValidationMse"] for item in group]))
        chosen = min((item for item in group if item["bestValidationMse"] == median_mse), key=lambda item: item["seed"])
        representative[name] = {"seed": chosen["seed"], "checkpointSha256": chosen["checkpointSha256"],
                                "bestEpoch": chosen["bestEpoch"], "validationMse": chosen["bestValidationMse"],
                                "path": str(run / f"long-seed{chosen['seed']}" / name / "best-UNAPPROVED.pt")}
    parameter_counts = {item["model"]: item["parameters"] for item in checkpoints}
    recommended = min(application_names, key=lambda name: (mean_validation[name], parameter_counts[name], name))
    frozen = {"schemaVersion": "evaluation-freeze-v1", "testEvaluated": False,
              "selectionCriterion": "Minimum mean pre-quantization validation MSE across three seeds; exact tie uses parameter count",
              "representativeCriterion": "Median validation MSE seed for each mandatory architecture; exact tie uses lowest seed",
              "recommendedArchitecture": recommended, "meanBestValidationMse": mean_validation,
              "representativeCheckpoints": representative, "allNeuralCheckpoints": checkpoints,
              "gaussianSigma": selection["gaussianSigma"], "selectedLearningRates": selection["selectedLearningRates"],
              "testNoiseSigmas": [15, 25, 50], "seeds": declaration["finalSeeds"],
              "manifestSha256": declaration["manifestSha256"],
              "selectionSha256": hashlib.sha256((run / "selection.json").read_bytes()).hexdigest(),
              "approvedForServing": False}
    freeze_path = run / "final-freeze.json"
    if freeze_path.exists():
        assert load(freeze_path) == frozen, "Existing final evaluation freeze differs"
    else:
        freeze_path.write_text(json.dumps(frozen, indent=2, allow_nan=False) + "\n")
    fig, axes = plt.subplots(2, 3, figsize=(14, 8), sharex=True)
    for column, name in enumerate(model_names):
        for seed in declaration["finalSeeds"]:
            history = histories[(name, seed)]
            for row, field in enumerate(("trainLoss", "validationMse")):
                axes[row, column].plot([item["epoch"] for item in history], [item[field] for item in history], label=f"seed {seed}")
                axes[row, column].set_yscale("log")
                axes[row, column].grid(alpha=0.25)
        axes[0, column].set_title(name)
        axes[0, column].set_ylabel("Training MSE (architecture target)")
        axes[1, column].set_ylabel("Validation restoration MSE")
        axes[1, column].set_xlabel("Epoch")
        axes[1, column].legend()
    fig.suptitle("Long training — three seeds — validation only")
    fig.tight_layout()
    fig.savefig(run / "long-learning-curves.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    labels = [item["model"] for item in aggregate]
    for axis, metric in zip(axes, ("mse", "psnrDb", "ssim")):
        values = [item[metric]["meanAcrossRuns"] for item in aggregate]
        errors = [item[metric]["sampleStdAcrossRuns"] for item in aggregate]
        axis.errorbar(range(len(labels)), values, yerr=errors, fmt="o", capsize=5)
        axis.set_xticks(range(len(labels)), labels, rotation=30, ha="right")
        axis.set_title(metric)
        axis.grid(alpha=0.25)
    fig.suptitle("Validation means — error bars: sample SD across 3 runs (not confidence intervals)")
    fig.tight_layout()
    fig.savefig(run / "validation-run-variation.png", dpi=150)
    plt.close(fig)
    lines = ["# Campaign results — validation only", "", "Learning-rate trials: seed 17, 20 epochs each.", "",
             "| Model | Learning rate | Best validation MSE | Selected |", "|---|---:|---:|---|"]
    for row in trials:
        lines.append(f"| {row['model']} | {row['learningRate']} | {row['validationMse']:.9f} | {row['selected']} |")
    lines += ["", "Long runs: maximum 100 epochs, early stopping; seeds 17/29/43.", "",
              "| Model | Mean MSE ± run SD | Mean PSNR ± run SD | Mean SSIM ± run SD |", "|---|---:|---:|---:|"]
    for item in aggregate:
        values = [f"{item[m]['meanAcrossRuns']:.6f} ± {item[m]['sampleStdAcrossRuns']:.6f}" for m in ("mse", "psnrDb", "ssim")]
        lines.append(f"| {item['model']} | " + " | ".join(values) + " |")
    lines += ["", "| Model | Seed | Completed epochs | Best epoch | Best validation MSE |", "|---|---:|---:|---:|---:|"]
    for item in checkpoints:
        lines.append(f"| {item['model']} | {item['seed']} | {item['completedEpochs']} | {item['bestEpoch']} | {item['bestValidationMse']:.9f} |")
    lines += ["", "All checkpoints remain unapproved. Test set and sigma 50 remain unevaluated. Run variability includes different initialization, shuffle and noise realizations; it is not pure initialization variability."]
    (run / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("PASS: campaign checkpoints, pairing, frozen selection and source snapshots verified; summary, plots and final-freeze.json written")


if __name__ == "__main__":
    main()
