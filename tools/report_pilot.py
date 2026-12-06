"""Render pilot learning curves and fixed validation examples from real artifacts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from scipy.ndimage import gaussian_filter

from ai.medrestore_ml.dataset import DenoisingDataset
from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet
from ai.medrestore_ml.noise import quantize_half_up

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    run = args.run
    config = json.loads((run / "config.json").read_text())
    phase = "long training" if config.get("earlyStopping", False) else "pilot"
    info = json.loads((run / "models.json").read_text())
    for name, item in info.items():
        checkpoint = run / name / "best-UNAPPROVED.pt"
        assert hashlib.sha256(checkpoint.read_bytes()).hexdigest() == item["checkpointSha256"]
    histories = {name: json.loads((run / name / "history.json").read_text()) for name in info}
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    rows = []
    for name, history in histories.items():
        axes[0].plot([r["epoch"] for r in history], [r["trainLoss"] for r in history], label=name)
        axes[1].plot([r["epoch"] for r in history], [r["validationMse"] for r in history], label=name)
        rows.extend({"model": name, **row} for row in history)
    for axis, title in zip(axes, ("Training loss (architecture target)", "Validation restoration MSE (before PNG quantization)")):
        axis.set(title=title, xlabel="Epoch", ylabel="MSE", yscale="log")
        axis.legend()
        axis.grid(alpha=0.25)
    fig.suptitle(f"MedRestore — seed {config['seed']} — train/validation only")
    fig.tight_layout()
    fig.savefig(run / "learning-curves.png", dpi=160)
    plt.close(fig)
    with (run / "learning-curves.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    torch.set_num_threads(1)
    val = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", ROOT / "data/dataset-manifest.json", "val", run_seed=config["seed"])
    models = {}
    for name, factory in (("autoencoder", Autoencoder), ("dncnn", DnCNN), ("unet", UNet)):
        model = factory()
        model.load_state_dict(torch.load(run / name / "best-UNAPPROVED.pt", map_location="cpu", weights_only=True))
        models[name] = model.eval()
    gaussian_sigma = json.loads((run / "gaussian-tuning.json").read_text())["selectedSigma"]
    fig, axes = plt.subplots(4, 6, figsize=(13, 9))
    error_rows = []
    # The first two retained validation sources, both noise levels; no cherry picking.
    for row in range(4):
        item = val[row]
        noisy = item["noisy"][0]
        reference = quantize_half_up(item["clean"][0]) / 255.0
        predictions = {"reference": reference, "noisy": noisy,
                       "gaussian": quantize_half_up(gaussian_filter(noisy, gaussian_sigma, mode="reflect", truncate=4).clip(0, 1)) / 255.0}
        with torch.inference_mode():
            tensor = torch.from_numpy(item["noisy"][None])
            for name, model in models.items():
                result = model(tensor)
                if name == "dncnn":
                    result = tensor - result
                predictions[name] = quantize_half_up(result[0, 0].numpy()) / 255.0
        error_rows.append({name: np.abs(reference - image) for name, image in predictions.items() if name != "reference"})
        for column, (name, image) in enumerate(predictions.items()):
            axes[row, column].imshow(image, cmap="gray", vmin=0, vmax=1)
            axes[row, column].set_title(name if row == 0 else "", fontsize=10)
            axes[row, column].set_xticks([])
            axes[row, column].set_yticks([])
        axes[row, 0].set_ylabel(f"val:{item['sourceIndex']}\nsigma {item['sigma']}")
    fig.suptitle(f"Fixed validation examples — {phase} checkpoints — validation only")
    fig.tight_layout()
    fig.savefig(run / "validation-examples.png", dpi=160)
    plt.close(fig)
    fig, axes = plt.subplots(4, 5, figsize=(12, 9), layout="constrained")
    for row, errors in enumerate(error_rows):
        for column, (name, error) in enumerate(errors.items()):
            heatmap = axes[row, column].imshow(error, cmap="magma", vmin=0, vmax=1)
            axes[row, column].set_title(name if row == 0 else "", fontsize=10)
            axes[row, column].set_xticks([])
            axes[row, column].set_yticks([])
        axes[row, 0].set_ylabel(f"val:{val[row]['sourceIndex']}\nsigma {val[row]['sigma']}")
    fig.colorbar(heatmap, ax=axes, label="Absolute intensity error; fixed scale [0, 1]", shrink=0.7)
    fig.suptitle(f"Fixed validation examples — absolute errors — {phase} checkpoints")
    fig.savefig(run / "validation-error-maps.png", dpi=160)
    plt.close(fig)
    runtime = {name: importlib.metadata.version(name) for name in ("torch", "numpy", "scipy", "Pillow", "scikit-image", "matplotlib")}
    (run / "runtime-versions.json").write_text(json.dumps(runtime, indent=2) + "\n")
    names = sorted({dist.metadata["Name"] for dist in importlib.metadata.distributions() if dist.metadata["Name"]})
    (run / "effective-environment.txt").write_text("\n".join(f"{name}=={importlib.metadata.version(name)}" for name in names) + "\n")
    (run / "runtime-paths.json").write_text(json.dumps({"python": sys.executable, "moduleSearchPath": sys.path}, indent=2) + "\n")

    summary = json.loads((run / "validation-summary.json").read_text())
    lines = ["# Training results (validation only)", "", f"Maximum {config['epochs']} epochs; seed {config['seed']}; no test evaluation.", "",
             "| Model | Noise | Pairs | MSE | PSNR mean finite (dB) | SSIM |", "|---|---:|---:|---:|---:|---:|"]
    for row in summary:
        lines.append(f"| {row['model']} | {row['noiseSigma']} | {row['n']} | {row['mse']['meanFinite']:.8f} | {row['psnrDb']['meanFinite']:.4f} | {row['ssim']['meanFinite']:.5f} |")
    lines += ["", "Best checkpoints were chosen only by pre-quantization validation MSE.", ""]
    for name, item in info.items():
        seconds = sum(row["seconds"] for row in histories[name])
        lines.append(f"- {name}: best epoch {item['bestEpoch']}, {item['parameters']} parameters, {seconds:.1f} training/validation seconds.")
    lines += ["", "All checkpoints remain unapproved for serving. These values describe one seed and a pilot budget, not seed variability or final generalization."]
    (run / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Rendered learning-curves.png, validation-examples.png, validation-error-maps.png; checked checkpoint hashes; wrote RESULTS.md")


if __name__ == "__main__":
    main()
