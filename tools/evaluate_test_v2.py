"""Evaluate frozen 256-pixel checkpoints at unseen sigma 75; retain PNG evidence."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

from ai.medrestore_ml.dataset_v2 import DenoisingDataset256, PIXEL_VERSION, TEST_SIGMAS
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet
from ai.medrestore_ml.noise import noisy_pair, quantize_half_up, seed_for_image
from ai.training.pilot import restore_image, write_json


FACTORIES = {"autoencoder": Autoencoder, "dncnn": DnCNN, "unet": UNet}
ALGORITHMS = ("noisy", "gaussian", *[f"{name}-{stage}" for stage in (150, 200) for name in FACTORIES])


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def png_bytes(pixels: np.ndarray) -> bytes:
    if pixels.shape != (256, 256) or pixels.dtype != np.uint8:
        raise ValueError("Expected canonical 256x256 uint8 pixels")
    stream = io.BytesIO()
    Image.fromarray(pixels).save(stream, format="PNG")
    return stream.getvalue()


def png_pixels(value: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(value)) as image:
        if image.format != "PNG" or image.mode != "L" or image.size != (256, 256):
            raise ValueError("Noncanonical test PNG")
        return np.asarray(image).copy()


def load_freeze(campaign: Path, archive: Path, manifest: Path) -> tuple[dict, str]:
    path = campaign / "final-freeze.json"
    freeze = json.loads(path.read_text(encoding="utf-8"))
    digest = sha(path)
    if freeze["schemaVersion"] != "final-freeze-256-v2" or freeze["testEvaluated"]:
        raise ValueError("Missing pre-test 256-pixel freeze")
    if freeze["unseenTestSigmas"] != [75] or TEST_SIGMAS != (75,):
        raise ValueError("Test sigma differs from freeze")
    if sha(archive) != freeze["sourceArchiveSha256"] or sha(manifest) != freeze["manifestSha256"]:
        raise ValueError("Dataset changed after freeze")
    if sha(campaign / "declaration.json") != freeze["declarationSha256"]:
        raise ValueError("Campaign declaration changed after freeze")
    for relative, expected in freeze["sourceHashes"].items():
        if sha(Path(relative)) != expected or sha(campaign / "source-snapshot" / relative) != expected:
            raise ValueError(f"Training source changed after freeze: {relative}")
    for relative, expected in freeze["evaluationSourceHashes"].items():
        if sha(Path(relative)) != expected:
            raise ValueError(f"Evaluation source changed after freeze: {relative}")
    for info in freeze["allNeuralCheckpoints"]:
        if sha(campaign / info["checkpointPath"]) != info["checkpointSha256"]:
            raise ValueError("Neural checkpoint changed after freeze")
    return freeze, digest


def load_models(campaign: Path, freeze: dict, seed: int) -> dict:
    models = {}
    for item in freeze["allNeuralCheckpoints"]:
        if item["seed"] != seed:
            continue
        name = item["model"]
        key = f"{name}-{item['stage']}"
        model = FACTORIES[name]().cuda()
        model.load_state_dict(torch.load(campaign / item["checkpointPath"], map_location="cuda", weights_only=True), strict=True)
        model.eval()
        if sum(p.numel() for p in model.parameters()) != item["parameters"]:
            raise ValueError("Parameter count changed")
        models[key] = model
    if set(models) != set(ALGORITHMS[2:]):
        raise ValueError("Incomplete frozen model set")
    return models


def evaluate_seed(campaign: Path, archive_path: Path, manifest_path: Path, freeze: dict, freeze_sha: str,
                  seed: int, output: Path, batch_size: int) -> list[dict]:
    path = output / f"seed{seed}.zip"
    if path.exists():
        digest_path = output / f"seed{seed}.sha256"
        if digest_path.read_text(encoding="utf-8").strip() != sha(path):
            raise ValueError("Existing test archive changed")
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError("Existing test archive CRC failed")
            rows = list(csv.DictReader(io.StringIO(archive.read("metrics.csv").decode("utf-8"))))
        if len(rows) != freeze["testSourceCount"] * len(ALGORITHMS):
            raise ValueError("Existing test row count mismatch")
        return rows
    temporary = path.with_suffix(".tmp")
    if temporary.exists():
        raise ValueError(f"Incomplete test archive needs inspection: {temporary}")
    dataset = DenoisingDataset256(archive_path, manifest_path, "test", run_seed=seed)
    if len(dataset.source_indices) != freeze["testSourceCount"]:
        raise ValueError("Test source count changed")
    models = load_models(campaign, freeze, seed)
    rows = []
    checkpoint_info = {(item["seed"], f"{item['model']}-{item['stage']}"): item for item in freeze["allNeuralCheckpoints"]}
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_STORED) as archive, torch.inference_mode():
        for start in range(0, len(dataset), batch_size):
            items = [dataset[index] for index in range(start, min(start + batch_size, len(dataset)))]
            noisy_uint8 = np.stack([quantize_half_up(item["noisy"][0]) for item in items])
            tensor = torch.from_numpy(noisy_uint8.astype(np.float32)[:, None] / np.float32(255.0)).cuda()
            predictions = {}
            for key, model in models.items():
                name = key.rsplit("-", 1)[0]
                predictions[key] = restore_image(model, name, tensor).cpu().numpy()[:, 0]
            for offset, item in enumerate(items):
                source_index = int(item["sourceIndex"])
                reference = dataset.images[source_index]
                prefix = f"source{source_index:04d}/sigma75"
                reference_bytes = png_bytes(reference)
                input_bytes = png_bytes(noisy_uint8[offset])
                reference_path, input_path = f"{prefix}/reference.png", f"{prefix}/noisy.png"
                archive.writestr(reference_path, reference_bytes)
                archive.writestr(input_path, input_bytes)
                outputs = {"noisy": noisy_uint8[offset],
                           "gaussian": quantize_half_up(gaussian_filter(noisy_uint8[offset].astype(np.float32) / 255,
                                                                          sigma=freeze["gaussianSigma"], mode="reflect",
                                                                          truncate=4.0).clip(0, 1))}
                outputs.update({key: quantize_half_up(images[offset]) for key, images in predictions.items()})
                for key, pixels in outputs.items():
                    output_path = input_path if key == "noisy" else f"{prefix}/{key}.png"
                    value = input_bytes if key == "noisy" else png_bytes(pixels)
                    if key != "noisy":
                        archive.writestr(output_path, value)
                    info = checkpoint_info.get((seed, key))
                    rows.append({"seed": seed, "sourceIndex": source_index, "noiseSigma": 75,
                                 "model": key, "stage": info["stage"] if info else 0,
                                 "checkpointSha256": info["checkpointSha256"] if info else "",
                                 "preprocessingVersion": PIXEL_VERSION, "metricConfigVersion": "metrics-v1",
                                 "referencePath": reference_path, "referenceSha256": hashlib.sha256(reference_bytes).hexdigest(),
                                 "inputPath": input_path, "inputSha256": hashlib.sha256(input_bytes).hexdigest(),
                                 "outputPath": output_path, "outputSha256": hashlib.sha256(value).hexdigest(),
                                 **metric_set(reference, png_pixels(value))})
            print(f"TEST sigma75 seed {seed}: {start + len(items)}/{len(dataset)} sources", flush=True)
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        archive.writestr("metrics.csv", stream.getvalue().encode("utf-8"))
        archive.writestr("identity.json", json.dumps({"freezeSha256": freeze_sha, "seed": seed, "rows": len(rows)}))
    temporary.replace(path)
    (output / f"seed{seed}.sha256").write_text(sha(path) + "\n", encoding="utf-8")
    del models
    torch.cuda.empty_cache()
    return rows


def verify_and_summarize(output: Path, freeze: dict, freeze_sha: str) -> None:
    all_rows = []
    frozen_checkpoints = {(item["seed"], f"{item['model']}-{item['stage']}"): item["checkpointSha256"]
                          for item in freeze["allNeuralCheckpoints"]}
    for seed in freeze["seeds"]:
        path = output / f"seed{seed}.zip"
        if sha(path) != (output / f"seed{seed}.sha256").read_text(encoding="utf-8").strip():
            raise ValueError("Test archive hash changed")
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError("Test archive CRC failed")
            identity = json.loads(archive.read("identity.json"))
            if identity["freezeSha256"] != freeze_sha or identity["seed"] != seed:
                raise ValueError("Test archive identity mismatch")
            rows = list(csv.DictReader(io.StringIO(archive.read("metrics.csv").decode("utf-8"))))
            if len(rows) != freeze["testSourceCount"] * len(ALGORITHMS):
                raise ValueError("Test row count mismatch")
            groups = {}
            for row in rows:
                source = int(row["sourceIndex"])
                groups.setdefault(source, []).append(row)
                expected_checkpoint = frozen_checkpoints.get((seed, row["model"]), "")
                if row["checkpointSha256"] != expected_checkpoint:
                    raise ValueError("Test row checkpoint differs from freeze")
                actual = archive.read(row["outputPath"])
                if hashlib.sha256(actual).hexdigest() != row["outputSha256"]:
                    raise ValueError("Exported PNG hash mismatch")
                if hashlib.sha256(archive.read(row["inputPath"])).hexdigest() != row["inputSha256"]:
                    raise ValueError("Input PNG hash mismatch")
                reference = archive.read(row["referencePath"])
                if hashlib.sha256(reference).hexdigest() != row["referenceSha256"]:
                    raise ValueError("Reference PNG hash mismatch")
                measured = metric_set(png_pixels(reference), png_pixels(actual))
                for field in ("mse", "ssim"):
                    if float(row[field]) != measured[field]:
                        raise ValueError("Metric differs from exported PNG")
                if row["psnrInfinite"] != str(measured["psnrInfinite"]):
                    raise ValueError("PSNR infinity flag mismatch")
                if measured["psnrDb"] is None:
                    if row["psnrDb"]:
                        raise ValueError("Infinite PSNR differs from exported PNG")
                elif float(row["psnrDb"]) != measured["psnrDb"]:
                    raise ValueError("PSNR differs from exported PNG")
            if len(groups) != freeze["testSourceCount"]:
                raise ValueError("Missing test sources")
            for group in groups.values():
                if {row["model"] for row in group} != set(ALGORITHMS):
                    raise ValueError("Comparators differ across a test source")
                if len({row["inputSha256"] for row in group}) != 1:
                    raise ValueError("Comparators did not use the same noisy input")
            all_rows.extend(rows)
    summaries = []
    for key in ALGORITHMS:
        seed_means = {}
        for seed in freeze["seeds"]:
            group = [row for row in all_rows if row["model"] == key and int(row["seed"]) == seed]
            seed_means[seed] = {metric: float(np.mean([float(row[metric]) for row in group if row[metric] != ""]))
                                if any(row[metric] != "" for row in group) else None
                                for metric in ("mse", "psnrDb", "ssim")}
            seed_means[seed]["psnrInfiniteCount"] = sum(row["psnrInfinite"] == "True" for row in group)
        summaries.append({"model": key, "sigma": 75, "sourcesPerSeed": freeze["testSourceCount"],
                          "seeds": seed_means, "meanAcrossSeeds": {metric: float(np.mean([value[metric] for value in seed_means.values()
                                                                                         if value[metric] is not None]))
                                                             if any(value[metric] is not None for value in seed_means.values()) else None
                                                             for metric in ("mse", "psnrDb", "ssim")},
                          "sampleStdAcrossSeeds": {metric: float(np.std([value[metric] for value in seed_means.values()
                                                                            if value[metric] is not None], ddof=1))
                                                   if sum(value[metric] is not None for value in seed_means.values()) > 1 else None
                                                   for metric in ("mse", "psnrDb", "ssim")},
                          "psnrInfiniteCount": sum(value["psnrInfiniteCount"] for value in seed_means.values())})
    write_json(output / "test-summary.json", {"freezeSha256": freeze_sha, "exploratory": True,
                                               "rows": len(all_rows), "results": summaries})


def render_levels(campaign: Path, archive: Path, manifest: Path, freeze: dict, output: Path) -> None:
    seed = freeze["figureSeed"]
    source_index = freeze["figureSourceIndex"]
    selected = f"{freeze['selectedModel']}-{freeze['selectedStage']}"
    dataset = DenoisingDataset256(archive, manifest, "test", run_seed=seed)
    if source_index not in dataset.source_indices:
        raise ValueError("Frozen figure source is excluded")
    model = load_models(campaign, freeze, seed)[selected]
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 17)
    except OSError:
        font = ImageFont.load_default()
    width, height = 256, 282
    figure = Image.new("RGB", (width * 3, height * 6), "white")
    draw = ImageDraw.Draw(figure)
    reference = dataset.images[source_index]
    with torch.inference_mode():
        for row, sigma in enumerate((10, 15, 25, 35, 50, 75)):
            noise_seed = seed_for_image(dataset.dataset_version, "test", source_index, 0, sigma, seed)
            noisy, _ = noisy_pair(reference, sigma, noise_seed)
            tensor = torch.from_numpy(noisy.astype(np.float32)[None, None] / np.float32(255.0)).cuda()
            restored = quantize_half_up(restore_image(model, freeze["selectedModel"], tensor).cpu().numpy()[0, 0])
            for column, (label, pixels) in enumerate((("Originale 256x256", reference), (f"Bruit sigma={sigma}", noisy),
                                                      (f"Restaurée {selected}", restored))):
                x, y = column * width, row * height
                draw.text((x + 8, y + 3), label, fill="black", font=font)
                figure.paste(Image.fromarray(pixels).convert("RGB"), (x, y + 26))
    path = output / "fixed-noise-levels.png"
    figure.save(path)
    write_json(output / "fixed-noise-levels.json", {"sourceIndex": source_index, "seed": seed,
        "model": freeze["selectedModel"], "stage": freeze["selectedStage"], "sigmas": [10, 15, 25, 35, 50, 75],
        "resolution": [256, 256], "imageSha256": sha(path), "sourceChosenBeforeTest": True})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, default=Path("runs/campaign-256-v2"))
    parser.add_argument("--archive", type=Path, default=Path("data/pneumoniamnist_224.npz"))
    parser.add_argument("--manifest", type=Path, default=Path("data/dataset-manifest-256-v2.json"))
    parser.add_argument("--output", type=Path, default=Path("runs/test-256-v2"))
    parser.add_argument("--batch-size", type=int, default=4)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA PyTorch required for v2 test inference")
    if args.batch_size < 1:
        parser.error("batch size must be positive")
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    freeze, freeze_sha = load_freeze(args.campaign, args.archive, args.manifest)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    freeze["testSourceCount"] = manifest["effectiveSplitCounts"]["test"]
    args.output.mkdir(parents=True, exist_ok=True)
    identity_path = args.output / "identity.json"
    identity = {"freezeSha256": freeze_sha, "testSigmas": [75], "exploratory": True,
                "sourceCount": freeze["testSourceCount"]}
    if identity_path.exists() and json.loads(identity_path.read_text(encoding="utf-8")) != identity:
        raise ValueError("Existing test directory has a different frozen experiment")
    write_json(identity_path, identity)
    for seed in freeze["seeds"]:
        evaluate_seed(args.campaign, args.archive, args.manifest, freeze, freeze_sha, seed, args.output, args.batch_size)
    verify_and_summarize(args.output, freeze, freeze_sha)
    render_levels(args.campaign, args.archive, args.manifest, freeze, args.output)
    print("V2 TEST COMPLETE: sigma 75 evaluated as exploratory follow-up", flush=True)


if __name__ == "__main__":
    main()
