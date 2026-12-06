"""Compare the two declared learning rates, freeze choices, then repeat long training."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import sys
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from ai.medrestore_ml.dataset import DenoisingDataset
from ai.training import pilot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    baseline = pilot.ROOT / "runs/pilot-20261203-01"
    second = output / "lr-3e-4-seed17"
    source_hashes = {str(path.relative_to(pilot.ROOT)): pilot.sha(path) for path in sorted((pilot.ROOT / "ai").rglob("*.py"))}
    declaration = {"learningRates": [1e-3, 3e-4], "tuningSeed": 17, "tuningEpochs": 20,
                   "finalSeeds": [17, 29, 43], "maximumEpochs": 100, "earlyStoppingPatience": 15,
                   "earlyStoppingMinDelta": 1e-6, "architectures": list(pilot.FACTORIES),
                   "device": "cuda", "batchSize": 64, "testEvaluated": False,
                   "sourceHashes": source_hashes,
                   "manifestSha256": pilot.sha(pilot.ROOT / "data/dataset-manifest.json")}
    declaration_path = output / "declaration.json"
    if declaration_path.exists() and json.loads(declaration_path.read_text()) != declaration:
        raise ValueError("Campaign declaration or sources changed; preserve this run and use a new directory")
    pilot.write_json(declaration_path, declaration)
    for relative in source_hashes:
        destination = output / "source-snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(pilot.ROOT / relative, destination)
    names = sorted({dist.metadata["Name"] for dist in importlib.metadata.distributions() if dist.metadata["Name"]})
    (output / "effective-environment.txt").write_text("\n".join(f"{name}=={importlib.metadata.version(name)}" for name in names) + "\n")
    pilot.write_json(output / "runtime.json", {"python": platform.python_version(), "executable": sys.executable,
                    "paths": sys.path, "torch": torch.__version__, "cuda": torch.version.cuda,
                    "gpu": torch.cuda.get_device_name(0)})
    pilot.write_json(output / "status.json", {"stage": "learning-rate-trial", "complete": False})
    if not (second / "models.json").exists():
        sys.argv = ["pilot", "--output", str(second), "--device", "cuda", "--epochs", "20", "--learning-rate", "0.0003"]
        pilot.main()
    candidates = {}
    for rate, folder in ((1e-3, baseline), (3e-4, second)):
        config = json.loads((folder / "config.json").read_text())
        assert config["seed"] == 17 and config["epochs"] == 20 and config["batchSize"] == 64
        assert config["manifestSha256"] == declaration["manifestSha256"] and config["testEvaluated"] is False
        for relative, expected_hash in config["sourceHashes"].items():
            if "medrestore_ml" in relative:
                assert pilot.sha(pilot.ROOT / relative) == expected_hash, f"Numerical primitive changed: {relative}"
        info = json.loads((folder / "models.json").read_text())
        for name, values in info.items():
            history = json.loads((folder / name / "history.json").read_text())
            assert len(history) == 20
            assert history[0]["lr"] == rate
            assert pilot.sha(folder / name / "best-UNAPPROVED.pt") == values["checkpointSha256"]
            candidates.setdefault(name, []).append({"learningRate": rate, "validationMse": values["bestValidationMse"],
                                                  "trial": str(folder), "modelsFileSha256": pilot.sha(folder / "models.json")})
    selection = {"criterion": "Lowest pre-quantization restoration validation MSE; exact tie keeps original 1e-3 trial",
                 "candidates": candidates,
                 "selectedLearningRates": {name: min(trials, key=lambda item: item["validationMse"])["learningRate"] for name, trials in candidates.items()},
                 "gaussianSigma": 1.0, "frozenBeforeLongTraining": True, "testEvaluated": False}
    selection_path = output / "selection.json"
    if selection_path.exists() and json.loads(selection_path.read_text()) != selection:
        raise ValueError("Frozen learning rate selection changed")
    pilot.write_json(selection_path, selection)
    print("FROZEN LEARNING RATES " + json.dumps(selection["selectedLearningRates"]), flush=True)
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(1)
    manifest = pilot.ROOT / "data/dataset-manifest.json"
    for seed in declaration["finalSeeds"]:
        folder = output / f"long-seed{seed}"
        folder.mkdir(exist_ok=True)
        config = {"seed": seed, "epochs": 100, "batchSize": 64, "device": "cuda", "earlyStopping": True,
                  "selectedLearningRates": selection["selectedLearningRates"], "gaussianSigma": 1.0,
                  "selectionSha256": pilot.sha(selection_path), "manifestSha256": pilot.sha(manifest),
                  "sourceHashes": source_hashes, "torch": torch.__version__, "testEvaluated": False}
        config_path = folder / "config.json"
        if config_path.exists() and json.loads(config_path.read_text()) != config:
            raise ValueError("Long-run configuration changed")
        pilot.write_json(config_path, config)
        if (folder / "models.json").exists():
            print(f"Completed seed {seed} already present", flush=True)
            continue
        train = DenoisingDataset(pilot.ROOT / "data/pneumoniamnist_64.npz", manifest, "train", run_seed=seed)
        val = DenoisingDataset(pilot.ROOT / "data/pneumoniamnist_64.npz", manifest, "val", run_seed=seed)
        loader = DataLoader(val, batch_size=64, num_workers=0)
        models, info = {}, {}
        for name in pilot.FACTORIES:
            pilot.write_json(output / "status.json", {"stage": "long-training", "seed": seed, "model": name, "complete": False})
            per_model_config = {**config, "learningRate": selection["selectedLearningRates"][name]}
            models[name], info[name] = pilot.train_model(name, train, loader, per_model_config, folder)
        pilot.evaluate(models, val, config, folder)
        pilot.write_json(folder / "models.json", info)
        del models
        torch.cuda.empty_cache()
    pilot.write_json(output / "status.json", {"stage": "complete", "complete": True, "testEvaluated": False})
    print("CAMPAIGN COMPLETE: learning-rate selection and 3-seed long training; no test evaluation", flush=True)


if __name__ == "__main__":
    main()
