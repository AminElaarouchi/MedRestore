"""Collect the validation evidence for the 256 x 256 manuscript.

Run with the project environment, from the project root:
  .venv/Scripts/python.exe -X utf8 -m tools.prepare_report_v2_evidence

Reads the frozen campaign, checks it, aggregates the saved validation rows,
restores two validation images for the figures and times inference. It loads
the validation partition only: no test image, no sigma 75, no training.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import platform
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

from ai.medrestore_ml.dataset_v2 import DenoisingDataset256
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet
from ai.medrestore_ml.noise import noisy_pair, quantize_half_up, seed_for_image
from ai.training.pilot import restore_image

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "runs/campaign-256-v2-kaggle-v27/campaign-256-v2"
ARCHIVE = ROOT / "data/pneumoniamnist_224.npz"
MANIFEST = ROOT / "data/dataset-manifest-256-v2.json"
OUT = ROOT / "docs/evidence/v2-report"
FREEZE_SHA = "3a47be49b33b65bea8f66777fec6f150d063d4363b8c182ccb267f9ec84fa945"
FACTORIES = {"autoencoder": Autoencoder, "dncnn": DnCNN, "unet": UNet}
METHODS = ("noisy", "gaussian", "autoencoder", "dncnn", "unet")
SEEDS = (17, 29, 43)
SIGMAS = (10, 15, 25, 35, 50)
METRICS = ("mse", "psnrDb", "ssim")
FIGURE_SIGMA = 50


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_freeze() -> dict:
    path = CAMPAIGN / "final-freeze.json"
    if sha(path) != FREEZE_SHA:
        raise ValueError("The validation freeze changed")
    freeze = read_json(path)
    if freeze["testEvaluated"] or read_json(CAMPAIGN / "status.json") != {"stage": 200, "complete": True, "testEvaluated": False}:
        raise ValueError("Unexpected campaign status")
    if sha(MANIFEST) != freeze["manifestSha256"] or sha(ARCHIVE) != freeze["sourceArchiveSha256"]:
        raise ValueError("Dataset differs from the freeze")
    for relative, expected in freeze["sourceHashes"].items():
        if sha(ROOT / relative) != expected:
            raise ValueError(f"Training source changed: {relative}")
    for item in freeze["allNeuralCheckpoints"]:
        if sha(CAMPAIGN / item["checkpointPath"]) != item["checkpointSha256"]:
            raise ValueError(f"Checkpoint changed: {item['checkpointPath']}")
    return freeze


def read_rows(stage: int, seed: int) -> dict:
    path = CAMPAIGN / f"seed{seed}/validation-{stage}/validation-per-image.csv"
    with path.open(encoding="utf-8", newline="") as stream:
        rows = {(int(r["sourceIndex"]), int(r["noiseSigma"]), r["model"]): {m: float(r[m]) for m in METRICS}
                for r in csv.DictReader(stream)}
    if len(rows) != 516 * len(SIGMAS) * len(METHODS):
        raise ValueError(f"Unexpected row count: {path}")
    return rows


def aggregate(tables: dict) -> list[dict]:
    result = []
    for stage in (150, 200):
        for model in METHODS:
            for sigma in (*SIGMAS, "all"):
                entry = {"stage": stage, "model": model, "sigma": sigma}
                for metric in METRICS:
                    per_seed = [float(np.mean([v[metric] for (_, s, m), v in tables[stage, seed].items()
                                               if m == model and (sigma == "all" or s == sigma)])) for seed in SEEDS]
                    entry[metric] = {"mean": float(np.mean(per_seed)), "std": float(np.std(per_seed, ddof=1)),
                                     "seeds": dict(zip(map(str, SEEDS), per_seed))}
                result.append(entry)
    return result


def paired(tables: dict, sources: list[int]) -> list[dict]:
    """Source-cluster bootstrap: each source keeps its three run realizations together."""
    picks = np.random.default_rng(20261230).integers(0, len(sources), size=(1000, len(sources)))
    result = []
    for other in ("dncnn", "autoencoder", "gaussian"):
        for sigma in SIGMAS:
            differences = np.array([np.mean([tables[200, seed][source, sigma, "unet"]["psnrDb"]
                                             - tables[200, seed][source, sigma, other]["psnrDb"] for seed in SEEDS])
                                    for source in sources])
            low, high = np.percentile(differences[picks].mean(axis=1), (2.5, 97.5))
            result.append({"difference": f"unet-minus-{other}", "sigma": sigma, "metric": "psnrDb",
                           "meanDifference": float(differences.mean()), "percentiles95": [float(low), float(high)]})
    return result


def runs() -> list[dict]:
    result = []
    for seed in SEEDS:
        info = {stage: read_json(CAMPAIGN / f"seed{seed}/models-{stage}.json") for stage in (150, 200)}
        for model in FACTORIES:
            history = read_json(CAMPAIGN / f"seed{seed}/{model}/history.json")
            if len(history) != 200:
                raise ValueError("Incomplete history")
            result.append({"model": model, "seed": seed, "completedEpochs": info[200][model]["completedEpochs"],
                           "bestEpoch": info[200][model]["bestEpoch"],
                           "bestValidationMse": info[200][model]["bestValidationMse"],
                           "seconds": sum(h["seconds"] for h in history),
                           "secondsLast50": sum(h["seconds"] for h in history[150:]),
                           "trainLoss": [h["trainLoss"] for h in history],
                           "validationMse": [h["validationMse"] for h in history]})
    return result


def load_model(freeze: dict, model: str, seed: int, device: str):
    item = next(x for x in freeze["allNeuralCheckpoints"]
                if x["stage"] == 200 and x["seed"] == seed and x["model"] == model)
    network = FACTORIES[model]().to(device)
    network.load_state_dict(torch.load(CAMPAIGN / item["checkpointPath"], map_location=device, weights_only=True),
                            strict=True)
    network.eval()
    return network, item


def gaussian_pixels(noisy: np.ndarray, spatial_sigma: float) -> np.ndarray:
    filtered = gaussian_filter(noisy.astype(np.float32) / np.float32(255.0), sigma=spatial_sigma,
                               mode="reflect", truncate=4.0)
    return quantize_half_up(filtered.clip(0, 1))


def magma(values: np.ndarray) -> np.ndarray:
    """Piecewise-linear approximation of the magma scale, for values in [0, 1]."""
    stops = np.array([0.0, 0.25, 0.5, 0.75, 1.0])
    anchors = np.array([[0, 0, 4], [81, 18, 124], [183, 55, 121], [252, 137, 97], [252, 253, 191]])
    return np.stack([np.interp(values, stops, anchors[:, c]) for c in range(3)], axis=-1).astype(np.uint8)


def figures(freeze: dict, tables: dict, seed: int, spatial_sigma: float) -> dict:
    dataset = DenoisingDataset256(ARCHIVE, MANIFEST, "val", run_seed=seed)
    sources = dataset.source_indices[:2]
    networks = {name: load_model(freeze, name, seed, "cuda")[0] for name in FACTORIES}
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
    tile, gap, left, top = 256, 8, 40, 34

    def canvas(columns: int, extra: int = 0):
        image = Image.new("RGB", (left + columns * (tile + gap) + extra, top + len(sources) * (tile + gap)), "white")
        return image, ImageDraw.Draw(image)

    def labels(image, draw, names):
        for column, name in enumerate(names):
            draw.text((left + column * (tile + gap) + tile // 2, top // 2), name, fill="black", font=font, anchor="mm")
        for row, source in enumerate(sources):
            stamp = Image.new("RGB", (tile, left - 8), "white")
            ImageDraw.Draw(stamp).text((tile // 2, (left - 8) // 2), f"val:{source}", fill="black", font=font, anchor="mm")
            image.paste(stamp.rotate(90, expand=True), (2, top + row * (tile + gap)))

    examples, example_draw = canvas(6)
    errors, error_draw = canvas(5, extra=110)
    checks = []
    with torch.inference_mode():
        for row, source in enumerate(sources):
            reference = dataset.images[source]
            noise_seed = seed_for_image(dataset.dataset_version, "val", source, 0, FIGURE_SIGMA, seed)
            noisy, _ = noisy_pair(reference, FIGURE_SIGMA, noise_seed)
            tensor = torch.from_numpy(noisy.astype(np.float32)[None, None] / np.float32(255.0)).cuda()
            outputs = {"noisy": noisy, "gaussian": gaussian_pixels(noisy, spatial_sigma)}
            for name, network in networks.items():
                outputs[name] = quantize_half_up(restore_image(network, name, tensor).cpu().numpy()[0, 0])
            for column, pixels in enumerate((reference, *[outputs[m] for m in METHODS])):
                examples.paste(Image.fromarray(pixels).convert("RGB"), (left + column * (tile + gap), top + row * (tile + gap)))
            for column, method in enumerate(METHODS):
                error = np.abs(reference.astype(np.float32) - outputs[method].astype(np.float32)) / 255.0
                errors.paste(Image.fromarray(magma(error)), (left + column * (tile + gap), top + row * (tile + gap)))
                measured = metric_set(reference, outputs[method])["mse"]
                saved = tables[200, seed][source, FIGURE_SIGMA, method]["mse"]
                checks.append({"sourceIndex": source, "model": method, "recomputedMse": measured, "savedMse": saved,
                               "relativeDifference": abs(measured - saved) / saved})
    labels(examples, example_draw, ("référence", "bruitée", "gaussien", "autoencodeur", "DnCNN", "U-Net"))
    labels(errors, error_draw, ("bruitée", "gaussien", "autoencodeur", "DnCNN", "U-Net"))
    bar_x, bar_height = left + 5 * (tile + gap) + 12, len(sources) * (tile + gap) - gap
    scale = magma(np.linspace(1, 0, bar_height)[:, None] * np.ones((1, 22)))
    errors.paste(Image.fromarray(scale), (bar_x, top))
    for value in (0.0, 0.5, 1.0):
        y = top + int((1 - value) * (bar_height - 1))
        error_draw.text((bar_x + 30, y), f"{value:.1f}".replace(".", ","), fill="black", font=font,
                        anchor="lm" if value == 0.5 else ("ld" if value == 0 else "la"))
    examples.save(OUT / "examples-sigma50.png")
    errors.save(OUT / "errors-sigma50.png")
    worst = max(c["relativeDifference"] for c in checks)
    if worst > 0.01:
        raise ValueError(f"Restored figures do not reproduce the saved rows ({worst:.3%})")
    return {"seed": seed, "sigma": FIGURE_SIGMA, "sourceIndices": sources, "largestRelativeMseDifference": worst,
            "checks": checks, "examplesSha256": sha(OUT / "examples-sigma50.png"),
            "errorsSha256": sha(OUT / "errors-sigma50.png")}


def timed(operation, synchronize) -> dict:
    for _ in range(10):
        operation()
        synchronize()
    values = []
    for _ in range(100):
        synchronize()
        start = time.perf_counter()
        operation()
        synchronize()
        values.append((time.perf_counter() - start) * 1000)
    return {"warmups": 10, "measurements": 100, "medianMs": float(np.median(values)),
            "p95Ms": float(np.percentile(values, 95)), "samplesMs": values}


def png_bytes(pixels: np.ndarray) -> bytes:
    stream = io.BytesIO()
    Image.fromarray(pixels).save(stream, format="PNG")
    return stream.getvalue()


def png_pixels(value: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(value)) as image:
        return np.array(image)


def latency(freeze: dict, seed: int, spatial_sigma: float) -> dict:
    dataset = DenoisingDataset256(ARCHIVE, MANIFEST, "val", run_seed=seed)
    source = dataset.source_indices[0]
    noise_seed = seed_for_image(dataset.dataset_version, "val", source, 0, FIGURE_SIGMA, seed)
    value = png_bytes(noisy_pair(dataset.images[source], FIGURE_SIGMA, noise_seed)[0])
    torch.set_num_threads(1)
    torch.backends.cudnn.benchmark = False
    results = []
    with torch.inference_mode():
        for device, seeds in (("cuda", SEEDS), ("cpu", (seed,))):
            sync = torch.cuda.synchronize if device == "cuda" else (lambda: None)
            for run_seed in seeds:
                for name in FACTORIES:
                    network, item = load_model(freeze, name, run_seed, device)
                    tensor = torch.from_numpy(png_pixels(value).astype(np.float32)[None, None] / np.float32(255.0)).to(device)

                    def pipeline():
                        batch = torch.from_numpy(png_pixels(value).astype(np.float32)[None, None] / np.float32(255.0))
                        output = restore_image(network, name, batch.to(device)).cpu().numpy()[0, 0]
                        return png_bytes(quantize_half_up(output))

                    results.append({"model": name, "seed": run_seed, "device": device,
                                    "checkpointSha256": item["checkpointSha256"],
                                    "forward": timed(lambda: network(tensor), sync), "canonicalPngPipeline": timed(pipeline, sync)})
                    print(f"timed {name} seed {run_seed} on {device}", flush=True)
        pixels = png_pixels(value).astype(np.float32) / np.float32(255.0)
        results.append({"model": "gaussian", "device": "cpu",
                        "forward": timed(lambda: gaussian_filter(pixels, sigma=spatial_sigma, mode="reflect", truncate=4.0), lambda: None),
                        "canonicalPngPipeline": timed(lambda: png_bytes(gaussian_pixels(png_pixels(value), spatial_sigma)), lambda: None)})
    return {"measuredOn": time.strftime("%Y-%m-%d"), "batchSize": 1, "torchThreads": 1,
            "gpu": torch.cuda.get_device_name(0), "processor": platform.processor(), "torch": torch.__version__,
            "inputSha256": hashlib.sha256(value).hexdigest(), "models": results}


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for the figures and GPU timings")
    freeze = load_freeze()
    OUT.mkdir(parents=True, exist_ok=True)
    tables = {(stage, seed): read_rows(stage, seed) for stage in (150, 200) for seed in SEEDS}
    sources = sorted({key[0] for key in tables[200, 17]})
    if any(sorted({key[0] for key in table}) != sources for table in tables.values()):
        raise ValueError("Validation sources differ between runs")
    summary = aggregate(tables)
    unet = next(x for x in summary if x["stage"] == 200 and x["model"] == "unet" and x["sigma"] == "all")["mse"]["seeds"]
    median_seed = int(sorted(unet, key=unet.get)[1])
    spatial_sigma = read_json(CAMPAIGN / "gaussian-selection.json")["selectedSigma"]
    figure_record = figures(freeze, tables, median_seed, spatial_sigma)
    timings = latency(freeze, median_seed, spatial_sigma)
    manifest = read_json(MANIFEST)
    write_json(OUT / "latency.json", timings)
    write_json(OUT / "results.json", {
        "freezeSha256": FREEZE_SHA, "archiveSha256": freeze["sourceArchiveSha256"],
        "manifestSha256": freeze["manifestSha256"], "testEvaluated": False, "gaussianSigma": spatial_sigma,
        "medianSeed": median_seed, "validationSources": len(sources),
        "dataset": {key: manifest[key] for key in ("officialSplitCounts", "effectiveSplitCounts",
                                                   "exactDuplicateGroups", "crossSplitDuplicateGroups")},
        "summary": summary, "paired": paired(tables, sources), "runs": runs(), "figures": figure_record})
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
