"""Run one bounded GPU segment of the frozen 256-pixel campaign."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import sys
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from ai.medrestore_ml.dataset_v2 import DenoisingDataset256, SOURCE_MD5, TRAIN_SIGMAS, file_digest
from ai.training import campaign_v2, pilot


def epoch_of(folder: Path, name: str) -> int:
    path = folder / name / "last.pt"
    if not path.exists():
        return 0
    state = torch.load(path, map_location="cpu", weights_only=False)
    if state["epoch"] != len(state["history"]):
        raise ValueError(f"Checkpoint history mismatch: {path}")
    return state["epoch"]


def verify(args: argparse.Namespace) -> dict:
    campaign_v2.require_gpu()
    if not 1 <= args.max_epochs <= 120:
        raise ValueError("max-epochs must be between 1 and 120")
    for path in (args.archive, args.manifest, args.output / "declaration.json"):
        if not path.is_file():
            raise FileNotFoundError(path)
    if file_digest(args.archive, "md5") != SOURCE_MD5:
        raise ValueError("Official archive MD5 mismatch")
    declared = campaign_v2.declaration(args.archive, args.manifest, args.batch_size)
    if json.loads((args.output / "declaration.json").read_text()) != declared:
        raise ValueError("Frozen declaration, sources or dataset mismatch")
    for relative, expected in declared["sourceHashes"].items():
        if pilot.sha(args.output / "source-snapshot" / relative) != expected:
            raise ValueError(f"Frozen source snapshot mismatch: {relative}")
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(1)
    pilot.write_json(args.output / "runtime.json", {"python": platform.python_version(),
        "executable": sys.executable, "torch": torch.__version__, "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(0), "numpy": importlib.metadata.version("numpy"),
        "pillow": importlib.metadata.version("Pillow"), "scipy": importlib.metadata.version("scipy"),
        "scikitImage": importlib.metadata.version("scikit-image")})
    return declared


def config_for(declared: dict, seed: int, batch_size: int) -> dict:
    return {"seed": seed, "epochs": 200, "batchSize": batch_size, "device": "cuda",
            "learningRate": 1e-3, "earlyStopping": False, "manifestSha256": declared["manifestSha256"],
            "sourceHashes": declared["sourceHashes"], "trainingSigmas": list(TRAIN_SIGMAS),
            "validationSigmas": list(TRAIN_SIGMAS), "preprocessingVersion": declared["pixelVersion"],
            "metricConfigVersion": "metrics-v1", "testEvaluated": False}


def validate_milestone(args: argparse.Namespace, declared: dict, stage: int, seed: int) -> None:
    folder = args.output / f"seed{seed}"
    train = DenoisingDataset256(args.archive, args.manifest, "train", run_seed=seed)
    val = DenoisingDataset256(args.archive, args.manifest, "val", run_seed=seed)
    loader = DataLoader(val, batch_size=args.batch_size, shuffle=False, num_workers=0)
    config = config_for(declared, seed, args.batch_size)
    models, info = {}, {}
    for name in pilot.FACTORIES:
        if epoch_of(folder, name) != stage:
            raise ValueError(f"Milestone {stage} is incomplete for {name}")
        models[name], info[name] = pilot.train_model(name, train, loader, config, folder, stop_after=stage)
        if stage == 150:
            campaign_v2.checked_copy(folder / name / "last.pt", folder / name / "last-150.pt")
            campaign_v2.checked_copy(folder / name / "best-UNAPPROVED.pt", folder / name / "best-150-UNAPPROVED.pt")
            info[name]["milestoneCheckpointSha256"] = pilot.sha(folder / name / "best-150-UNAPPROVED.pt")
    metric_folder = folder / f"validation-{stage}"
    metric_folder.mkdir(exist_ok=True)
    gaussian_path = args.output / "gaussian-selection.json"
    if gaussian_path.exists():
        config["gaussianSigma"] = json.loads(gaussian_path.read_text())["selectedSigma"]
    pilot.evaluate(models, val, config, metric_folder)
    if stage == 150 and seed == 17:
        pilot.write_json(gaussian_path, {"selectedSigma": json.loads((metric_folder / "gaussian-tuning.json").read_text())["selectedSigma"],
                                         "selectedOn": "validation seed17 at milestone 150", "testEvaluated": False})
    pilot.write_json(folder / f"models-{stage}.json", info)
    print(f"VALIDATION COMPLETE: stage {stage}, seed {seed}; no test evaluation", flush=True)


def run(args: argparse.Namespace) -> None:
    declared = verify(args)
    for stage in campaign_v2.STAGES:
        for seed in campaign_v2.SEEDS:
            folder = args.output / f"seed{seed}"
            if (folder / f"models-{stage}.json").is_file():
                continue
            folder.mkdir(parents=True, exist_ok=True)
            train = DenoisingDataset256(args.archive, args.manifest, "train", run_seed=seed)
            val = DenoisingDataset256(args.archive, args.manifest, "val", run_seed=seed)
            loader = DataLoader(val, batch_size=args.batch_size, shuffle=False, num_workers=0)
            config = config_for(declared, seed, args.batch_size)
            for name in pilot.FACTORIES:
                current = epoch_of(folder, name)
                if current > stage:
                    raise ValueError(f"Model {name} is beyond unfinished milestone {stage}")
                if current == stage:
                    continue
                target = min(stage, current + args.max_epochs)
                pilot.write_json(args.output / "status.json", {"stage": stage, "seed": seed,
                    "model": name, "complete": False, "testEvaluated": False})
                pilot.train_model(name, train, loader, config, folder, stop_after=target)
                if target == 150:
                    campaign_v2.checked_copy(folder / name / "last.pt", folder / name / "last-150.pt")
                    campaign_v2.checked_copy(folder / name / "best-UNAPPROVED.pt", folder / name / "best-150-UNAPPROVED.pt")
                print(f"SEGMENT COMPLETE: stage {stage}, seed {seed}, {name}, epoch {target}; no test evaluation", flush=True)
                if all(epoch_of(folder, model) == stage for model in pilot.FACTORIES):
                    validate_milestone(args, declared, stage, seed)
                return
            validate_milestone(args, declared, stage, seed)
            return
    pilot.write_json(args.output / "status.json", {"stage": 200, "complete": True, "testEvaluated": False})
    print("V2 TRAINING COMPLETE: all 150 and 200 milestones; no test evaluation", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/pneumoniamnist_224.npz"))
    parser.add_argument("--manifest", type=Path, default=Path("data/dataset-manifest-256-v2.json"))
    parser.add_argument("--output", type=Path, default=Path("runs/campaign-256-v2"))
    parser.add_argument("--batch-size", type=int, default=24)
    parser.add_argument("--max-epochs", type=int, default=60)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
