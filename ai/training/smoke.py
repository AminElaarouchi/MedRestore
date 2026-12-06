"""Short train/validation check. Does not select models or access test pixels."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import platform
import random
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Subset

from ai.medrestore_ml.dataset import DenoisingDataset
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.models import DnCNN, UNet
from ai.medrestore_ml.noise import quantize_half_up

ROOT = Path(__file__).resolve().parents[2]


def png_roundtrip(values):
    pixels = quantize_half_up(values)
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format="PNG")
    with Image.open(io.BytesIO(buffer.getvalue())) as image:
        return np.array(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", ROOT / "data/dataset-manifest.json", "train")
    val = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", ROOT / "data/dataset-manifest.json", "val")
    # Fixed small subset chosen before observing any loss or metric.
    train_indices = list(range(64))
    val_indices = list(range(32))  # 16 source images x 2 noise levels
    report = {
        "purpose": "Pipeline smoke test only; not a model comparison or held-out result",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "torch": torch.__version__,
        "numpy": np.__version__, "device": "cpu", "threads": 1,
        "seed": 17, "epochs": 1, "batchSize": 16,
        "trainSources": [train.source_indices[i] for i in train_indices],
        "validationSources": val.source_indices[:16],
        "datasetSha256": train.dataset_version,
        "manifestSha256": hashlib.sha256((ROOT / "data/dataset-manifest.json").read_bytes()).hexdigest(),
        "testAccessedForTrainingOrMetrics": False,
        "models": {},
    }
    for model_name, factory in (("dncnn", DnCNN), ("unet", UNet)):
        random.seed(17)
        np.random.seed(17)
        torch.manual_seed(17)
        model = factory()
        optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
        loader = DataLoader(Subset(train, train_indices), batch_size=16, shuffle=True,
                            generator=torch.Generator().manual_seed(17), num_workers=0)
        start = time.perf_counter()
        model.train()
        losses = []
        for batch in loader:
            noisy, clean = batch["noisy"], batch["clean"]
            optimizer.zero_grad()
            prediction = model(noisy)
            target = noisy - clean if model_name == "dncnn" else clean
            loss = torch.nn.functional.mse_loss(prediction, target)
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            losses.append(float(loss.detach()))
        model.eval()
        validation_metrics = []
        noisy_metrics = []
        validation_mse = []
        with torch.inference_mode():
            for batch in DataLoader(Subset(val, val_indices), batch_size=16):
                noisy, clean = batch["noisy"], batch["clean"]
                prediction = model(noisy)
                restored = (noisy - prediction if model_name == "dncnn" else prediction).clamp(0, 1)
                validation_mse.append(float(torch.nn.functional.mse_loss(restored, clean)))
                for reference, source, result in zip(clean[:, 0], noisy[:, 0], restored[:, 0]):
                    ref = png_roundtrip(reference.numpy())
                    validation_metrics.append(metric_set(ref, png_roundtrip(result.numpy())))
                    noisy_metrics.append(metric_set(ref, png_roundtrip(source.numpy())))
        artifact = args.output / f"{model_name}-smoke-UNAPPROVED.pt"
        torch.save(model.state_dict(), artifact)
        report["models"][model_name] = {
            "parameterCount": sum(p.numel() for p in model.parameters()),
            "batchTrainingLoss": losses, "validationUnquantizedMse": float(np.mean(validation_mse)),
            "validationExportedMetrics": validation_metrics, "noisyExportedMetrics": noisy_metrics,
            "elapsedSeconds": time.perf_counter() - start,
            "checkpointSha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
            "approvedForServing": False,
        }
    (args.output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    environment = subprocess.run([__import__("sys").executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True)
    (args.output / "environment-freeze.txt").write_text(environment.stdout)
    print(json.dumps({name: {"parameters": item["parameterCount"], "validationMse": item["validationUnquantizedMse"]}
                      for name, item in report["models"].items()}, indent=2))
    print(f"Report saved to {args.output / 'report.json'}; smoke artifacts are unapproved")


if __name__ == "__main__":
    main()
