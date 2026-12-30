"""One real GPU epoch per v2 model to verify the 256-pixel training path."""

from __future__ import annotations

import json
import os
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from ai.medrestore_ml.dataset_v2 import DenoisingDataset256, TRAIN_SIGMAS
from ai.training import pilot


def main():
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for the v2 smoke run")
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(1)
    archive = Path("data/pneumoniamnist_224.npz")
    manifest = Path("data/dataset-manifest-256-v2.json")
    output = Path("runs/smoke-256-v2")
    output.mkdir(parents=True, exist_ok=True)
    config = {"seed": 17, "epochs": 1, "batchSize": 24, "device": "cuda", "learningRate": 1e-3,
              "earlyStopping": False, "manifestSha256": pilot.sha(manifest),
              "trainingSigmas": list(TRAIN_SIGMAS), "validationSigmas": list(TRAIN_SIGMAS),
              "preprocessingVersion": "gray256-from224-v2-bilinear-pillow", "testEvaluated": False,
              "purpose": "One-epoch pipeline verification only; not a candidate model"}
    config_path = output / "config.json"
    if config_path.exists() and json.loads(config_path.read_text(encoding="utf-8")) != config:
        raise ValueError("Existing smoke configuration differs")
    pilot.write_json(config_path, config)
    train = DenoisingDataset256(archive, manifest, "train", run_seed=17)
    val = DenoisingDataset256(archive, manifest, "val", run_seed=17)
    loader = DataLoader(val, batch_size=24, shuffle=False, num_workers=0)
    results = {}
    for name in pilot.FACTORIES:
        _, info = pilot.train_model(name, train, loader, config, output)
        results[name] = info
        torch.cuda.empty_cache()
    pilot.write_json(output / "models.json", results)
    print("V2 GPU SMOKE COMPLETE: one epoch per model; no test evaluation", flush=True)


if __name__ == "__main__":
    main()
