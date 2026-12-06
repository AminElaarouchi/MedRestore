"""Render the frozen test report from saved metrics and exact archived PNGs."""

import argparse
import csv
import io
import json
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def pixels(archive, path):
    with Image.open(io.BytesIO(archive.read(path))) as image:
        assert image.mode == "L" and image.size == (64, 64)
        return np.array(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    run = args.run
    assert load(run / "status.json")["complete"]
    summary = load(run / "test-summary.json")
    latency = load(run / "latency.json")
    algorithms = ("noisy", "gaussian", "autoencoder", "dncnn", "unet")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.8))
    for name in algorithms:
        group = [next(r for r in summary if r["model"] == name and r["sigma"] == sigma) for sigma in (15, 25, 50)]
        for axis, metric in zip(axes, ("mse", "psnrDb", "ssim")):
            axis.errorbar((15, 25, 50), [r[metric]["meanAcrossRuns"] for r in group],
                          yerr=[r[metric]["sampleStdAcrossRuns"] for r in group], marker="o", capsize=3, label=name)
            axis.set(xlabel="Noise sigma (uint8 units)", title=metric, xticks=(15, 25, 50))
            axis.grid(alpha=0.25)
    axes[0].set_yscale("log")
    axes[2].set_ylim(0, 1)
    axes[1].legend(fontsize=8)
    fig.suptitle("Frozen test — 624 sources — means across 3 runs; bars: run SD")
    fig.tight_layout()
    fig.savefig(run / "test-by-noise.png", dpi=150)
    plt.close(fig)

    selection_records = []
    with zipfile.ZipFile(run / "references.zip") as reference_archive, zipfile.ZipFile(run / "seed29.zip") as archive:
        rows = list(csv.DictReader(io.StringIO(archive.read("metrics.csv").decode("utf-8"))))
        lookup = {(int(row["sourceIndex"]), int(row["noiseSigma"]), row["model"]): row for row in rows}
        sources = sorted({int(row["sourceIndex"]) for row in rows})
        with zipfile.ZipFile(run / "figure-error-maps.zip", "w", compression=zipfile.ZIP_DEFLATED) as error_archive:
            for sigma in (15, 25, 50):
                fixed = sources[:2]
                hard = sorted(sources, key=lambda index: (-float(lookup[(index, sigma, "unet")]["mse"]), index))[:3]
                selection_records.append({"sigma": sigma, "seed": 29, "fixedSourceIndices": fixed,
                                          "hardCaseRule": "Highest frozen U-Net seed29 test MSE; ties use source index",
                                          "hardSourceIndices": hard})
                for kind, indices in (("fixed", fixed), ("hard", hard)):
                    fig, axes = plt.subplots(len(indices), 6, figsize=(13, 2.5 * len(indices)), squeeze=False)
                    errors = []
                    for row_number, index in enumerate(indices):
                        reference_row = lookup[(index, sigma, "unet")]
                        reference = pixels(reference_archive, reference_row["referencePath"])
                        images = {"reference": reference, **{name: pixels(archive, lookup[(index, sigma, name)]["outputPath"]) for name in algorithms}}
                        errors.append({name: np.abs(reference.astype(np.int16) - image.astype(np.int16)).astype(np.uint8)
                                       for name, image in images.items() if name != "reference"})
                        for column, (name, image) in enumerate(images.items()):
                            axes[row_number, column].imshow(image, cmap="gray", vmin=0, vmax=255)
                            axes[row_number, column].set_title(name if row_number == 0 else "", fontsize=9)
                            axes[row_number, column].set_xticks([])
                            axes[row_number, column].set_yticks([])
                        axes[row_number, 0].set_ylabel(f"test:{index}")
                    fig.suptitle(f"Frozen test {kind} examples — seed 29 — sigma {sigma}")
                    fig.tight_layout()
                    fig.savefig(run / f"{kind}-sigma{sigma}.png", dpi=140)
                    plt.close(fig)
                    if kind == "fixed":
                        fig, axes = plt.subplots(len(indices), 5, figsize=(12, 2.6 * len(indices)), layout="constrained", squeeze=False)
                        for row_number, (index, maps) in enumerate(zip(indices, errors)):
                            for column, (name, image) in enumerate(maps.items()):
                                heatmap = axes[row_number, column].imshow(image.astype(np.float64) / 255.0, cmap="magma", vmin=0, vmax=1)
                                axes[row_number, column].set_title(name if row_number == 0 else "", fontsize=9)
                                axes[row_number, column].set_xticks([])
                                axes[row_number, column].set_yticks([])
                                buffer = io.BytesIO()
                                Image.fromarray(image).save(buffer, format="PNG")
                                error_archive.writestr(f"seed29/sigma{sigma}/{index:04d}-{name}.png", buffer.getvalue())
                            axes[row_number, 0].set_ylabel(f"test:{index}")
                        fig.colorbar(heatmap, ax=axes, label="Absolute error; common scale [0,1]", shrink=0.8)
                        fig.suptitle(f"Frozen test fixed absolute errors — seed 29 — sigma {sigma}")
                        fig.savefig(run / f"errors-sigma{sigma}.png", dpi=140)
                        plt.close(fig)
    (run / "figure-selection.json").write_text(json.dumps(selection_records, indent=2) + "\n", encoding="utf-8")

    lines = ["# Frozen test results", "", "624 test sources; seeds 17/29/43; frozen models; no test tuning.", "",
             "| Model | Noise | Mean MSE | Mean PSNR (dB) | Mean SSIM |", "|---|---:|---:|---:|---:|"]
    for row in summary:
        if row["sigma"] == "all":
            continue
        lines.append(f"| {row['model']} | {row['sigma']} | {row['mse']['meanAcrossRuns']:.8f} | {row['psnrDb']['meanAcrossRuns']:.4f} | {row['ssim']['meanAcrossRuns']:.5f} |")
    lines += ["", "Batch-1 latency: seed29 neural models and Gaussian. CPU: 1 torch thread; GPU: RTX 2060.", "",
              "| Model | Device | Parameters | Forward median/P95 ms | PNG pipeline median/P95 ms |", "|---|---|---:|---:|---:|"]
    for row in latency["models"]:
        if row.get("seed") != 29 and row["model"] != "gaussian":
            continue
        lines.append(f"| {row['model']} | {row['device']} | {row['parameters']} | {row['forward']['medianMs']:.3f}/{row['forward']['p95Ms']:.3f} | {row['canonicalPngPipeline']['medianMs']:.3f}/{row['canonicalPngPipeline']['p95Ms']:.3f} |")
    lines += ["", "PNG pipeline includes decode, preprocessing, transfers, forward, postprocessing and PNG encoding. It excludes HTTP, disk, Java services, queues and metrics.",
              "", "Hard cases were selected by highest test MSE of the previously frozen U-Net seed29; they are separate from fixed examples.",
              "", "No weights or settings were changed after observing test scores. The benchmark uses synthetic noise and does not establish clinical validity."]
    (run / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("Rendered per-noise test chart, fixed examples, hard cases and common-scale errors; wrote RESULTS.md")


if __name__ == "__main__":
    main()
