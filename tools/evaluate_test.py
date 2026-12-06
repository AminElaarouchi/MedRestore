"""Evaluate the frozen campaign once on test, retaining exact PNG bytes in ZIPs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import io
import itertools
import json
import math
import os
import platform
import shutil
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from scipy.ndimage import gaussian_filter

from ai.medrestore_ml.dataset import DenoisingDataset
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet
from ai.medrestore_ml.noise import quantize_half_up
from ai.medrestore_ml.preprocessing import canonical_pixels

ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "runs/campaign-20261203-01"
EXPECTED_FREEZE = "2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69"
FACTORIES = {"autoencoder": Autoencoder, "dncnn": DnCNN, "unet": UNet}
ALGORITHMS = ("noisy", "gaussian", *FACTORIES)


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)


def png_bytes(pixels):
    if pixels.shape != (64, 64) or pixels.dtype != np.uint8:
        raise ValueError("Canonical PNG requires 64x64 uint8 pixels")
    stream = io.BytesIO()
    Image.fromarray(pixels).save(stream, format="PNG")
    return stream.getvalue()


def decode_png(value):
    with Image.open(io.BytesIO(value)) as image:
        if image.mode != "L" or image.size != (64, 64):
            raise ValueError("Invalid canonical PNG")
        return np.array(image)


def load_freeze():
    path = CAMPAIGN / "final-freeze.json"
    if sha_file(path) != EXPECTED_FREEZE:
        raise ValueError("Final freeze has changed")
    frozen = json.loads(path.read_text(encoding="utf-8"))
    if sha_file(ROOT / "data/dataset-manifest.json") != frozen["manifestSha256"]:
        raise ValueError("Dataset manifest has changed")
    declaration = json.loads((CAMPAIGN / "declaration.json").read_text(encoding="utf-8"))
    for relative, expected in declaration["sourceHashes"].items():
        if sha_file(ROOT / relative) != expected:
            raise ValueError(f"Training source changed: {relative}")
    for item in frozen["allNeuralCheckpoints"]:
        path = CAMPAIGN / f"long-seed{item['seed']}" / item["model"] / "best-UNAPPROVED.pt"
        if sha_file(path) != item["checkpointSha256"]:
            raise ValueError(f"Checkpoint changed: {path}")
    return frozen


def restore(model, name, source):
    prediction = model(source)
    return (source - prediction if name == "dncnn" else prediction).clamp(0, 1)


def load_models(frozen, seed, device):
    models, metadata = {}, {}
    for item in frozen["allNeuralCheckpoints"]:
        if item["seed"] != seed:
            continue
        name = item["model"]
        model = FACTORIES[name]().to(device)
        path = CAMPAIGN / f"long-seed{seed}" / name / "best-UNAPPROVED.pt"
        model.load_state_dict(torch.load(path, map_location=device, weights_only=True), strict=True)
        model.eval()
        assert sum(p.numel() for p in model.parameters()) == item["parameters"]
        models[name], metadata[name] = model, item
    assert set(models) == set(FACTORIES)
    return models, metadata


def make_references(dataset, output):
    path = output / "references.zip"
    references, hashes = {}, {}
    if path.exists():
        with zipfile.ZipFile(path) as archive:
            for index in dataset.source_indices:
                value = archive.read(f"reference/{index:04d}.png")
                pixels = decode_png(value)
                np.testing.assert_array_equal(pixels, dataset.images[index])
                references[index], hashes[index] = pixels, sha_bytes(value)
        return references, hashes
    temporary = path.with_suffix(".tmp")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for index in dataset.source_indices:
            value = png_bytes(dataset.images[index])
            pixels = decode_png(value)
            np.testing.assert_array_equal(pixels, dataset.images[index])
            archive.writestr(f"reference/{index:04d}.png", value)
            references[index], hashes[index] = pixels, sha_bytes(value)
    temporary.replace(path)
    return references, hashes


def read_rows(archive_path):
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive CRC check failed")
        rows = list(csv.DictReader(io.StringIO(archive.read("metrics.csv").decode("utf-8"))))
    for row in rows:
        for field in ("seed", "sourceIndex", "noiseSigma"):
            row[field] = int(row[field])
        for field in ("mse", "ssim"):
            row[field] = float(row[field])
        row["psnrDb"] = float(row["psnrDb"]) if row["psnrDb"] else None
        row["psnrInfinite"] = row["psnrInfinite"] == "True"
    return rows


def evaluate_seed(frozen, seed, references, reference_hashes, output):
    path = output / f"seed{seed}.zip"
    if path.exists():
        rows = read_rows(path)
        assert len(rows) == 9360
        return rows
    temporary = path.with_suffix(".tmp")
    if temporary.exists():
        raise ValueError(f"Incomplete archive needs inspection before resuming: {temporary}")
    dataset = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", ROOT / "data/dataset-manifest.json", "test", run_seed=seed)
    assert len(dataset.source_indices) == 624 and dataset.sigmas == (15, 25, 50)
    models, info = load_models(frozen, seed, "cuda")
    rows = []
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive, torch.inference_mode():
        for start in range(0, len(dataset), 64):
            items = [dataset[index] for index in range(start, min(start + 64, len(dataset))) ]
            inputs, input_bytes = [], []
            for item in items:
                value = png_bytes(quantize_half_up(item["noisy"][0]))
                inputs.append(decode_png(value))
                input_bytes.append(value)
            normalized = np.stack(inputs).astype(np.float32) / np.float32(255.0)
            tensor = torch.from_numpy(normalized[:, None]).cuda()
            predictions = {name: restore(model, name, tensor).cpu().numpy()[:, 0] for name, model in models.items()}
            for position, item in enumerate(items):
                index, sigma = item["sourceIndex"], item["sigma"]
                input_path = f"noisy/sigma{sigma}/{index:04d}.png"
                value = input_bytes[position]
                archive.writestr(input_path, value)
                if seed == 17 and index == dataset.source_indices[0] and sigma == 25:
                    (output / "benchmark-input.png").write_bytes(value)
                outputs = {"noisy": value,
                           "gaussian": png_bytes(quantize_half_up(gaussian_filter(normalized[position], sigma=frozen["gaussianSigma"], mode="reflect", truncate=4.0).clip(0, 1)))}
                outputs.update({name: png_bytes(quantize_half_up(images[position])) for name, images in predictions.items()})
                for name, result in outputs.items():
                    output_path = input_path if name == "noisy" else f"{name}/sigma{sigma}/{index:04d}.png"
                    if name != "noisy":
                        archive.writestr(output_path, result)
                    pixels = decode_png(result)
                    metrics = metric_set(references[index], pixels)
                    version = f"{name}-gray64-campaign-20261203-01-seed{seed}-epoch{info[name]['bestEpoch']}" if name in info else ("identity-v1" if name == "noisy" else "gaussian-s1-reflect-truncate4-v1")
                    rows.append({"seed": seed, "sourceIndex": index, "noiseSigma": sigma,
                                 "model": name, "modelVersion": version,
                                 "checkpointSha256": info[name]["checkpointSha256"] if name in info else "",
                                 "preprocessingVersion": "gray64-v1", "metricConfigVersion": "metrics-v1",
                                 "referenceArchive": "references.zip", "referencePath": f"reference/{index:04d}.png",
                                 "referenceSha256": reference_hashes[index], "imageArchive": path.name,
                                 "inputPath": input_path, "inputSha256": sha_bytes(value),
                                 "outputPath": output_path, "outputSha256": sha_bytes(result), **metrics})
            print(f"TEST seed {seed}: {start + len(items)}/{len(dataset)} input pairs exported", flush=True)
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        archive.writestr("metrics.csv", stream.getvalue().encode("utf-8"))
        archive.writestr("identity.json", json.dumps({"freezeSha256": EXPECTED_FREEZE, "seed": seed, "rows": len(rows)}))
    temporary.replace(path)
    print(f"TEST seed {seed} complete: {len(rows)} rows, {path.stat().st_size / 1048576:.1f} MiB ZIP", flush=True)
    del models
    torch.cuda.empty_cache()
    return rows


def verify_exports(rows, output, references, reference_hashes, frozen):
    assert len(rows) == 28080
    checkpoints = {(item["seed"], item["model"]): item["checkpointSha256"] for item in frozen["allNeuralCheckpoints"]}
    for seed in frozen["seeds"]:
        selected = [row for row in rows if row["seed"] == seed]
        groups = {}
        with zipfile.ZipFile(output / f"seed{seed}.zip") as archive:
            assert archive.testzip() is None
            for row in selected:
                key = (row["sourceIndex"], row["noiseSigma"])
                assert row["referenceSha256"] == reference_hashes[row["sourceIndex"]]
                group = groups.setdefault(key, [])
                group.append(row)
                actual = archive.read(row["outputPath"])
                assert sha_bytes(actual) == row["outputSha256"]
                assert sha_bytes(archive.read(row["inputPath"])) == row["inputSha256"]
                measured = metric_set(references[row["sourceIndex"]], decode_png(actual))
                assert measured == {field: row[field] for field in measured}
                if row["model"] in FACTORIES:
                    assert row["checkpointSha256"] == checkpoints[(seed, row["model"])]
            assert len(groups) == 1872
            for group in groups.values():
                assert len(group) == 5 and {item["model"] for item in group} == set(ALGORITHMS)
                assert len({item["inputSha256"] for item in group}) == 1
                assert len({item["referenceSha256"] for item in group}) == 1
    print("PASS: all 28,080 rows rechecked against archived PNG bytes and frozen weights", flush=True)


def summaries(rows, output):
    by_run = []
    for seed, name, sigma in itertools.product((17, 29, 43), ALGORITHMS, (15, 25, 50, "all")):
        group = [r for r in rows if r["seed"] == seed and r["model"] == name and (sigma == "all" or r["noiseSigma"] == sigma)]
        item = {"seed": seed, "model": name, "sigma": sigma, "n": len(group)}
        for metric in ("mse", "psnrDb", "ssim"):
            values = [r[metric] for r in group if r[metric] is not None]
            item[metric] = {"meanFinite": float(np.mean(values)) if values else None,
                            "medianFinite": float(np.median(values)) if values else None,
                            "stdAcrossImagesFinite": float(np.std(values)) if values else None}
        item["psnrInfiniteCount"] = sum(r["psnrInfinite"] for r in group)
        by_run.append(item)
    aggregate = []
    for name, sigma in itertools.product(ALGORITHMS, (15, 25, 50, "all")):
        group = [r for r in by_run if r["model"] == name and r["sigma"] == sigma]
        item = {"model": name, "sigma": sigma, "runs": 3, "imagesPerRun": group[0]["n"]}
        for metric in ("mse", "psnrDb", "ssim"):
            values = [r[metric]["meanFinite"] for r in group if r[metric]["meanFinite"] is not None]
            item[metric] = {"meanAcrossRuns": float(np.mean(values)) if values else None,
                            "sampleStdAcrossRuns": float(np.std(values, ddof=1)) if len(values) > 1 else None}
        item["psnrInfiniteCount"] = sum(r["psnrInfiniteCount"] for r in group)
        aggregate.append(item)
    write_json(output / "test-by-run.json", by_run)
    write_json(output / "test-summary.json", aggregate)
    paired = []
    sources = sorted({r["sourceIndex"] for r in rows})
    lookup = {(r["seed"], r["sourceIndex"], r["noiseSigma"], r["model"]): r for r in rows}
    generator = np.random.default_rng(20261204)
    indices = generator.integers(0, len(sources), size=(1000, len(sources)))
    for other, sigma, metric in itertools.product(("dncnn", "gaussian"), (15, 25, 50), ("mse", "psnrDb", "ssim")):
        if any(lookup[(seed, source, sigma, name)][metric] is None for source in sources for seed in (17, 29, 43) for name in ("unet", other)):
            paired.append({"difference": f"unet-minus-{other}", "sigma": sigma, "metric": metric,
                           "status": "UNAVAILABLE_NONFINITE_PSNR", "meanDifference": None,
                           "note": "An infinite PSNR prevents an ordinary finite paired difference; inspect explicit infinity counts"})
            continue
        differences = np.array([np.mean([lookup[(seed, source, sigma, "unet")][metric] - lookup[(seed, source, sigma, other)][metric] for seed in (17, 29, 43)]) for source in sources])
        distribution = differences[indices].mean(axis=1)
        paired.append({"difference": f"unet-minus-{other}", "sigma": sigma, "metric": metric,
                       "meanDifference": float(np.mean(differences)), "medianSourceDifference": float(np.median(differences)),
                       "sourceClusterBootstrap95Percentiles": [float(x) for x in np.quantile(distribution, [0.025, 0.975])],
                       "sources": len(sources), "resamples": 1000, "bootstrapSeed": 20261204,
                       "note": "Resample sources retaining all three run realizations; patient independence not established; descriptive benchmark interval"})
    write_json(output / "paired-differences.json", paired)


def timed(operation, synchronize):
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


def benchmark(frozen, output):
    path = output / "latency.json"
    if path.exists():
        return
    value = (output / "benchmark-input.png").read_bytes()
    results = []
    with torch.inference_mode():
        for device, seeds in (("cuda", (17, 29, 43)), ("cpu", (29,))):
            sync = torch.cuda.synchronize if device == "cuda" else lambda: None
            for seed in seeds:
                models, metadata = load_models(frozen, seed, device)
                source = torch.from_numpy(decode_png(value).astype(np.float32)[None, None] / 255.0).to(device)
                for name, model in models.items():
                    def pipeline():
                        pixels = canonical_pixels(value)
                        tensor = torch.from_numpy(pixels.astype(np.float32)[None, None] / 255.0).to(device)
                        result = restore(model, name, tensor).cpu().numpy()[0, 0]
                        return png_bytes(quantize_half_up(result))
                    results.append({"model": name, "seed": seed, "device": device,
                                    "parameters": metadata[name]["parameters"], "checkpointSha256": metadata[name]["checkpointSha256"],
                                    "forward": timed(lambda: model(source), sync), "canonicalPngPipeline": timed(pipeline, sync)})
                del models
                torch.cuda.empty_cache()
        pixels = decode_png(value).astype(np.float32) / 255.0
        def gaussian_pipeline():
            pixels = canonical_pixels(value).astype(np.float32) / 255.0
            return png_bytes(quantize_half_up(gaussian_filter(pixels, sigma=1.0, mode="reflect", truncate=4.0)))
        results.append({"model": "gaussian", "device": "cpu", "parameters": 0,
                        "forward": timed(lambda: gaussian_filter(pixels, sigma=1.0, mode="reflect", truncate=4.0), lambda: None),
                        "canonicalPngPipeline": timed(gaussian_pipeline, lambda: None)})
    write_json(path, {"batchSize": 1, "torchThreads": 1, "inputSha256": sha_bytes(value),
                     "scope": "forward only versus decode/canonicalize/transfer/forward/postprocess/PNG encode; excludes disk, HTTP, Java, queues and metrics",
                     "models": results})
    print("Latency measurements complete: GPU neural runs; CPU seed-29 baseline; Gaussian CPU", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(1)
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for this test evaluation; no CPU fallback")
    frozen = load_freeze()
    declaration = {"schemaVersion": "test-evaluation-v1", "freezeSha256": EXPECTED_FREEZE,
                   "evaluationSourceSha256": sha_file(Path(__file__).resolve()),
                   "finalProtocolSha256": sha_file(ROOT / "docs/FINAL_EVALUATION_PROTOCOL.md"),
                   "device": "cuda", "batchSize": 64, "seeds": [17, 29, 43], "sigmas": [15, 25, 50],
                   "expectedMetricRows": 28080, "gaussianSigma": 1.0, "noTrainingOrTuning": True,
                   "benchmarkWarmups": 10, "benchmarkMeasurements": 100, "bootstrapResamples": 1000,
                   "bootstrapSeed": 20261204, "pngStorage": "Lossless PNG members in ZIP_DEFLATED archives"}
    path = output / "declaration.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != declaration:
        raise ValueError("Evaluation declaration changed; preserve the original run")
    write_json(path, declaration)
    if (output / "status.json").exists() and json.loads((output / "status.json").read_text())["complete"]:
        print("Test evaluation already complete; no scores recomputed", flush=True)
        return
    if not any(output.glob("seed*.zip")) and shutil.disk_usage(output).free < 120 * 1048576:
        raise OSError("At least 120 MiB free required for compressed evaluated images")
    write_json(output / "status.json", {"complete": False, "stage": "started", "startedAtUtc": datetime.now(timezone.utc).isoformat()})
    versions = {name: importlib.metadata.version(name) for name in ("torch", "numpy", "scipy", "Pillow", "scikit-image")}
    write_json(output / "runtime.json", {"python": platform.python_version(), "executable": sys.executable,
                                        "platform": platform.platform(), "versions": versions,
                                        "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(0), "threads": 1,
                                        "evaluationSourceSha256": declaration["evaluationSourceSha256"]})
    shutil.copyfile(Path(__file__).resolve(), output / "evaluate_test-source.py")
    dataset = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", ROOT / "data/dataset-manifest.json", "test")
    assert len(dataset.source_indices) == 624
    references, reference_hashes = make_references(dataset, output)
    rows = []
    for seed in (17, 29, 43):
        if not (output / f"seed{seed}.zip").exists() and shutil.disk_usage(output).free < 36 * 1048576:
            raise OSError("At least 36 MiB free required before next seed archive")
        write_json(output / "status.json", {"complete": False, "stage": "test-evaluation", "seed": seed})
        rows.extend(evaluate_seed(frozen, seed, references, reference_hashes, output))
        print(f"Storage remaining: {shutil.disk_usage(output).free / 1048576:.1f} MiB", flush=True)
    verify_exports(rows, output, references, reference_hashes, frozen)
    summaries(rows, output)
    benchmark(frozen, output)
    if sha_file(CAMPAIGN / "final-freeze.json") != EXPECTED_FREEZE:
        raise ValueError("Freeze changed during evaluation")
    write_json(output / "archives.json", {path.name: {"sha256": sha_file(path), "bytes": path.stat().st_size} for path in sorted(output.glob("*.zip"))})
    write_json(output / "status.json", {"complete": True, "testEvaluated": True, "metricRows": len(rows),
                                       "completedAtUtc": datetime.now(timezone.utc).isoformat(), "approvedForServing": False})
    print("FINAL TEST COMPLETE: 28,080 paired rows, exact PNG exports, hashes, statistics and latency", flush=True)


if __name__ == "__main__":
    main()
