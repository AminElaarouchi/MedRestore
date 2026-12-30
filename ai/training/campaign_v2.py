"""GPU-only 256-pixel campaign: complete epoch 150, then resume to epoch 200."""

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

from ai.medrestore_ml.dataset_v2 import DenoisingDataset256, SOURCE_MD5, TEST_SIGMAS, TRAIN_SIGMAS, file_digest
from ai.training import pilot


SOURCE_FILES = (
    "ai/medrestore_ml/dataset_v2.py",
    "ai/medrestore_ml/noise.py",
    "ai/medrestore_ml/metrics.py",
    "ai/medrestore_ml/models.py",
    "ai/training/pilot.py",
    "ai/training/campaign_v2.py",
)
SEEDS = (17, 29, 43)
STAGES = (150, 200)


def require_gpu():
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA PyTorch is required; CPU training is forbidden for this campaign")
    return torch.cuda.get_device_properties(0)


def probe_gpu(batch_size: int) -> dict:
    """Synthetic memory probe only; its loss is not an experimental result."""
    device = require_gpu()
    results = {}
    for name, factory in pilot.FACTORIES.items():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        model = factory().cuda()
        source = torch.rand(batch_size, 1, 256, 256, device="cuda")
        target = torch.rand_like(source)
        prediction = model(source)
        loss = torch.nn.functional.mse_loss(prediction, source - target if name == "dncnn" else target)
        loss.backward()
        results[name] = {"batchSize": batch_size, "peakAllocatedBytes": torch.cuda.max_memory_allocated(),
                         "peakReservedBytes": torch.cuda.max_memory_reserved(), "forwardShape": list(prediction.shape)}
        del model, source, target, prediction, loss
        torch.cuda.empty_cache()
    return {"gpu": device.name, "totalMemoryBytes": device.total_memory, "models": results,
            "note": "Synthetic forward/backward memory probe; not a model quality result"}


def checked_copy(source: Path, destination: Path):
    if destination.exists():
        if pilot.sha(source) != pilot.sha(destination):
            raise ValueError(f"Existing milestone snapshot differs: {destination}")
        return
    shutil.copyfile(source, destination)


def declaration(archive: Path, manifest: Path, batch_size: int) -> dict:
    return {"schemaVersion": "campaign-256-v2", "pixelVersion": "gray256-from224-v2-bilinear-pillow",
            "trainingSigmas": list(TRAIN_SIGMAS), "validationSigmas": list(TRAIN_SIGMAS),
            "unseenTestSigmas": list(TEST_SIGMAS), "seeds": list(SEEDS), "stages": list(STAGES),
            "maximumEpochs": 200, "earlyStopping": False, "batchSize": batch_size,
            "architectures": list(pilot.FACTORIES), "learningRate": 1e-3,
            "selectionCriterion": "Per-run checkpoint: lowest pre-quantization validation MSE through milestone; model/stage: lowest mean exported-PNG validation MSE across seeds",
            "device": "cuda", "sourceArchiveSha256": pilot.sha(archive), "manifestSha256": pilot.sha(manifest),
            "sourceHashes": {relative: pilot.sha(pilot.ROOT / relative) for relative in SOURCE_FILES},
            "testEvaluated": False, "testInterpretation": "Exploratory; official partition was inspected in v1"}


def run(args):
    require_gpu()
    if args.batch_size < 1:
        raise ValueError("batch size must be positive")
    for path in (args.archive, args.manifest):
        if not path.is_file():
            raise FileNotFoundError(path)
    if file_digest(args.archive, "md5") != SOURCE_MD5:
        raise ValueError("Official 224 archive MD5 mismatch")
    args.output.mkdir(parents=True, exist_ok=True)
    declared = declaration(args.archive, args.manifest, args.batch_size)
    declaration_path = args.output / "declaration.json"
    if declaration_path.exists() and json.loads(declaration_path.read_text(encoding="utf-8")) != declared:
        raise ValueError("Campaign declaration or sources changed; use a new output directory")
    pilot.write_json(declaration_path, declared)
    for relative in SOURCE_FILES:
        destination = args.output / "source-snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        checked_copy(pilot.ROOT / relative, destination)
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.set_num_threads(1)
    if not (args.output / "gpu-probe.json").exists():
        pilot.write_json(args.output / "gpu-probe.json", probe_gpu(args.batch_size))
    pilot.write_json(args.output / "runtime.json", {"python": platform.python_version(), "executable": sys.executable,
        "torch": torch.__version__, "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(0),
        "numpy": importlib.metadata.version("numpy"), "pillow": importlib.metadata.version("Pillow"),
        "scipy": importlib.metadata.version("scipy"), "scikitImage": importlib.metadata.version("scikit-image")})
    for stage in STAGES:
        for seed in SEEDS:
            folder = args.output / f"seed{seed}"
            folder.mkdir(exist_ok=True)
            stage_info_path = folder / f"models-{stage}.json"
            if stage_info_path.exists():
                print(f"Milestone {stage}, seed {seed} already complete", flush=True)
                continue
            train = DenoisingDataset256(args.archive, args.manifest, "train", run_seed=seed)
            val = DenoisingDataset256(args.archive, args.manifest, "val", run_seed=seed)
            loader = DataLoader(val, batch_size=args.batch_size, shuffle=False, num_workers=0)
            config = {"seed": seed, "epochs": 200, "batchSize": args.batch_size, "device": "cuda",
                      "learningRate": 1e-3, "earlyStopping": False, "manifestSha256": declared["manifestSha256"],
                      "sourceHashes": declared["sourceHashes"], "trainingSigmas": list(TRAIN_SIGMAS),
                      "validationSigmas": list(TRAIN_SIGMAS), "preprocessingVersion": declared["pixelVersion"],
                      "metricConfigVersion": "metrics-v1", "testEvaluated": False}
            models, info = {}, {}
            for name in pilot.FACTORIES:
                pilot.write_json(args.output / "status.json", {"stage": stage, "seed": seed, "model": name,
                                                               "complete": False, "testEvaluated": False})
                models[name], info[name] = pilot.train_model(name, train, loader, config, folder, stop_after=stage)
                if info[name]["completedEpochs"] != stage:
                    raise ValueError(f"{name} did not complete milestone {stage}")
                if stage == 150:
                    checked_copy(folder / name / "last.pt", folder / name / "last-150.pt")
                    checked_copy(folder / name / "best-UNAPPROVED.pt", folder / name / "best-150-UNAPPROVED.pt")
                    info[name]["milestoneCheckpointSha256"] = pilot.sha(folder / name / "best-150-UNAPPROVED.pt")
            metric_folder = folder / f"validation-{stage}"
            metric_folder.mkdir(exist_ok=True)
            gaussian_path = args.output / "gaussian-selection.json"
            if gaussian_path.exists():
                config["gaussianSigma"] = json.loads(gaussian_path.read_text())["selectedSigma"]
            pilot.evaluate(models, val, config, metric_folder)
            if stage == 150 and seed == SEEDS[0]:
                pilot.write_json(gaussian_path, {"selectedSigma": json.loads((metric_folder / "gaussian-tuning.json").read_text())["selectedSigma"],
                                                 "selectedOn": "validation seed17 at milestone 150", "testEvaluated": False})
            pilot.write_json(stage_info_path, info)
            del models, train, val, loader
            torch.cuda.empty_cache()
    pilot.write_json(args.output / "status.json", {"stage": 200, "complete": True, "testEvaluated": False})
    print("V2 TRAINING COMPLETE: all 150 and 200 milestones; no test evaluation", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/pneumoniamnist_224.npz"))
    parser.add_argument("--manifest", type=Path, default=Path("data/dataset-manifest-256-v2.json"))
    parser.add_argument("--output", type=Path, default=Path("runs/campaign-256-v2"))
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--probe-only", action="store_true")
    args = parser.parse_args()
    if args.probe_only:
        print(json.dumps(probe_gpu(args.batch_size), indent=2))
        return
    run(args)


if __name__ == "__main__":
    main()
