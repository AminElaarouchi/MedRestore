"""Fixed-budget train/validation pilot. Never reads test images for training or evaluation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import random
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from scipy.ndimage import gaussian_filter
from torch.utils.data import DataLoader

from ai.medrestore_ml.dataset import DenoisingDataset
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet
from ai.medrestore_ml.noise import quantize_half_up

ROOT = Path(__file__).resolve().parents[2]
FACTORIES = {"autoencoder": Autoencoder, "dncnn": DnCNN, "unet": UNet}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def save_checkpoint(path, value):
    temporary = path.with_suffix(".tmp")
    torch.save(value, temporary)
    temporary.replace(path)


def restore_image(model, name, noisy):
    prediction = model(noisy)
    return (noisy - prediction if name == "dncnn" else prediction).clamp(0, 1)


def validate(model, name, loader, device):
    model.eval()
    total = count = 0
    with torch.inference_mode():
        for batch in loader:
            noisy, clean = batch["noisy"].to(device), batch["clean"].to(device)
            output = restore_image(model, name, noisy)
            total += float((output - clean).square().sum())
            count += clean.numel()
    result = total / count
    if not np.isfinite(result):
        raise ValueError("Nonfinite validation loss")
    return result


def train_model(name, train, val_loader, config, output, *, stop_after=None):
    random.seed(config["seed"])
    np.random.seed(config["seed"])
    torch.manual_seed(config["seed"])
    torch.cuda.manual_seed_all(config["seed"])
    device = config["device"]
    model = FACTORIES[name]().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=config.get("learningRate", 1e-3))
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=0.5, patience=5, min_lr=1e-6)
    generator = torch.Generator().manual_seed(config["seed"])
    loader = DataLoader(train, batch_size=config["batchSize"], shuffle=True, generator=generator, num_workers=0)
    folder = output / name
    folder.mkdir(exist_ok=True)
    last = folder / "last.pt"
    history, best, best_epoch, start_epoch, stale = [], float("inf"), 0, 0, 0
    stopping_best = float("inf")
    if last.exists():
        # Only this program's trusted local resume file is loaded with pickle.
        state = torch.load(last, map_location=device, weights_only=False)
        if state["config"] != config:
            raise ValueError("Resume config mismatch")
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        history, best, best_epoch = state["history"], state["best"], state["bestEpoch"]
        start_epoch, stale = state["epoch"], state["stale"]
        stopping_best = state.get("stoppingBest", best)
        random.setstate(state["pythonRng"])
        np.random.set_state(state["numpyRng"])
        torch.set_rng_state(state["torchRng"].cpu())
        if device == "cuda":
            torch.cuda.set_rng_state_all([item.cpu() for item in state["cudaRng"]])
        generator.set_state(state["shuffleRng"].cpu())
        print(f"RESUME {name}: epoch {start_epoch}", flush=True)
    if config.get("earlyStopping", False) and stale >= 15:
        start_epoch = config["epochs"]
    if stop_after is not None and not 1 <= stop_after <= config["epochs"]:
        raise ValueError("stop_after must be within the declared epoch budget")
    target_epoch = config["epochs"] if stop_after is None else stop_after
    for epoch in range(start_epoch, target_epoch):
        begin = time.perf_counter()
        train.epoch = epoch
        model.train()
        total = count = 0
        learning_rate = optimizer.param_groups[0]["lr"]
        for batch in loader:
            noisy, clean = batch["noisy"].to(device), batch["clean"].to(device)
            optimizer.zero_grad(set_to_none=True)
            prediction = model(noisy)
            target = noisy - clean if name == "dncnn" else clean
            loss = torch.nn.functional.mse_loss(prediction, target)
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0, error_if_nonfinite=True)
            optimizer.step()
            total += float(loss.detach()) * clean.numel()
            count += clean.numel()
        validation = validate(model, name, val_loader, device)
        scheduler.step(validation)
        improved_for_stopping = validation < stopping_best - 1e-6
        stale = 0 if improved_for_stopping else stale + 1
        if improved_for_stopping:
            stopping_best = validation
        if validation < best:
            best, best_epoch = validation, epoch + 1
            save_checkpoint(folder / "best-UNAPPROVED.pt", model.state_dict())
        history.append({"epoch": epoch + 1, "trainLoss": total / count, "validationMse": validation,
                        "lr": learning_rate, "seconds": time.perf_counter() - begin})
        save_checkpoint(last, {
            "model": model.state_dict(), "optimizer": optimizer.state_dict(), "scheduler": scheduler.state_dict(),
            "config": config, "epoch": epoch + 1, "history": history, "best": best, "bestEpoch": best_epoch,
            "stale": stale, "stoppingBest": stopping_best, "pythonRng": random.getstate(), "numpyRng": np.random.get_state(),
            "torchRng": torch.get_rng_state(), "cudaRng": torch.cuda.get_rng_state_all() if device == "cuda" else [],
            "shuffleRng": generator.get_state(),
        })
        write_json(folder / "history.json", history)
        print(f"{name} {epoch+1}/{config['epochs']}: train={total/count:.7f} val={validation:.7f} seconds={history[-1]['seconds']:.1f}", flush=True)
        if config.get("earlyStopping", False) and stale >= 15:
            print(f"EARLY STOP {name}: epoch {epoch+1}", flush=True)
            break
    model.load_state_dict(torch.load(folder / "best-UNAPPROVED.pt", map_location=device, weights_only=True))
    return model, {"bestEpoch": best_epoch, "bestValidationMse": best,
                   "completedEpochs": len(history),
                   "parameters": sum(p.numel() for p in model.parameters()),
                   "checkpointSha256": sha(folder / "best-UNAPPROVED.pt"), "approvedForServing": False}


def png_pixels(values):
    pixels = quantize_half_up(values)
    stream = io.BytesIO()
    Image.fromarray(pixels).save(stream, format="PNG")
    with Image.open(io.BytesIO(stream.getvalue())) as image:
        return np.array(image)


def evaluate(models, val, config, output):
    tuning = {}
    for sigma in (0.5, 1.0, 1.5):
        errors = []
        for item in val:
            image = gaussian_filter(item["noisy"][0], sigma=sigma, mode="reflect", truncate=4.0).clip(0, 1)
            errors.append(float(np.mean((image - item["clean"][0]).astype(np.float64) ** 2)))
        tuning[str(sigma)] = float(np.mean(errors))
    selected = str(config["gaussianSigma"]) if "gaussianSigma" in config else min(tuning, key=lambda key: (tuning[key], float(key)))
    write_json(output / "gaussian-tuning.json", {"validationMse": tuning, "selectedSigma": float(selected)})
    rows = []
    for batch in DataLoader(val, batch_size=config["batchSize"], shuffle=False):
        noisy, clean = batch["noisy"], batch["clean"]
        outputs = {"noisy": noisy.numpy()[:, 0]}
        outputs["gaussian"] = np.stack([gaussian_filter(image, sigma=float(selected), mode="reflect", truncate=4.0).clip(0, 1) for image in outputs["noisy"]])
        with torch.inference_mode():
            for name, model in models.items():
                model.eval()
                outputs[name] = restore_image(model, name, noisy.to(config["device"])).cpu().numpy()[:, 0]
        for i in range(len(noisy)):
            reference = png_pixels(clean[i, 0].numpy())
            for name, pixels in outputs.items():
                metrics = metric_set(reference, png_pixels(pixels[i]))
                rows.append({"sourceIndex": int(batch["sourceIndex"][i]), "noiseSigma": int(batch["sigma"][i]), "model": name, **metrics})
    with (output / "validation-per-image.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summaries = []
    for name in ("noisy", "gaussian", *FACTORIES):
        for sigma in (*val.sigmas, "all"):
            group = [row for row in rows if row["model"] == name and (sigma == "all" or row["noiseSigma"] == sigma)]
            summary = {"model": name, "noiseSigma": sigma, "n": len(group)}
            for metric in ("mse", "psnrDb", "ssim"):
                values = [row[metric] for row in group if row[metric] is not None]
                summary[metric] = {"meanFinite": float(np.mean(values)) if values else None,
                                   "stdFinite": float(np.std(values)) if values else None,
                                   "medianFinite": float(np.median(values)) if values else None}
            summary["psnrInfiniteCount"] = sum(row["psnrInfinite"] for row in group)
            summaries.append(summary)
    write_json(output / "validation-summary.json", summaries)
    print("Validation metrics exported; no test evaluation", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    args = parser.parse_args()
    if args.epochs < 1 or args.learning_rate <= 0 or not np.isfinite(args.learning_rate):
        parser.error("epochs and learning-rate must be finite and positive")
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(1)
    manifest = ROOT / "data/dataset-manifest.json"
    config = {"seed": 17, "epochs": args.epochs, "batchSize": 64, "device": args.device,
              "learningRate": args.learning_rate, "earlyStopping": False,
              "manifestSha256": sha(manifest), "python": platform.python_version(), "torch": torch.__version__,
              "threads": 1, "validationSigmas": [15, 25], "trainingSigmas": [15, 25],
              "budget": "Fixed epochs for all three networks; early stopping disabled for this pilot",
              "testEvaluated": False, "preprocessingVersion": "gray64-v1", "metricConfigVersion": "metrics-v1"}
    config["sourceHashes"] = {str(path.relative_to(ROOT)): sha(path) for path in sorted((ROOT / "ai").rglob("*.py"))}
    args.output.mkdir(parents=True, exist_ok=True)
    config_path = args.output / "config.json"
    if config_path.exists() and json.loads(config_path.read_text()) != config:
        raise ValueError("Output directory already has a different config/source version")
    write_json(config_path, config)
    freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True)
    (args.output / "environment-freeze.txt").write_text(freeze.stdout)
    write_json(args.output / "hardware.json", {"platform": platform.platform(), "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0) if args.device == "cuda" else None,
        "gpuMemoryBytes": torch.cuda.get_device_properties(0).total_memory if args.device == "cuda" else None})
    train = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", manifest, "train")
    val = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", manifest, "val")
    loader = DataLoader(val, batch_size=64, num_workers=0)
    models, model_info = {}, {}
    for name in FACTORIES:
        models[name], model_info[name] = train_model(name, train, loader, config, args.output)
    evaluate(models, val, config, args.output)
    write_json(args.output / "models.json", model_info)
    print("Pilot complete", flush=True)


if __name__ == "__main__":
    main()
