"""Freeze 256-pixel validation decisions before any sigma-75 test evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from ai.training.campaign_v2 import SEEDS, SOURCE_FILES, STAGES
from ai.training.pilot import sha, write_json

EVALUATION_FILES = ("tools/freeze_v2.py", "tools/evaluate_test_v2.py")


def build_freeze(campaign: Path, archive: Path, manifest_path: Path) -> dict:
    declaration_path = campaign / "declaration.json"
    declared = json.loads(declaration_path.read_text(encoding="utf-8"))
    if declared["schemaVersion"] != "campaign-256-v2" or declared["testEvaluated"]:
        raise ValueError("Wrong campaign declaration")
    if sha(archive) != declared["sourceArchiveSha256"] or sha(manifest_path) != declared["manifestSha256"]:
        raise ValueError("Archive or manifest changed")
    for relative in SOURCE_FILES:
        expected = declared["sourceHashes"][relative]
        if sha(Path(relative)) != expected or sha(campaign / "source-snapshot" / relative) != expected:
            raise ValueError(f"Training source changed: {relative}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["modelResolution"] != 256:
        raise ValueError("Wrong dataset resolution")
    checkpoints, candidates = [], []
    for stage in STAGES:
        for seed in SEEDS:
            folder = campaign / f"seed{seed}"
            info = json.loads((folder / f"models-{stage}.json").read_text(encoding="utf-8"))
            summary = json.loads((folder / f"validation-{stage}" / "validation-summary.json").read_text(encoding="utf-8"))
            for name in declared["architectures"]:
                if info[name]["completedEpochs"] != stage:
                    raise ValueError(f"Incomplete {name} milestone {stage}, seed {seed}")
                path = folder / name / ("best-150-UNAPPROVED.pt" if stage == 150 else "best-UNAPPROVED.pt")
                digest = sha(path)
                if digest != info[name]["checkpointSha256"]:
                    raise ValueError(f"Checkpoint hash mismatch: {path}")
                score = next(row for row in summary if row["model"] == name and row["noiseSigma"] == "all")
                if {row["noiseSigma"] for row in summary if row["model"] == name} != set(declared["validationSigmas"]) | {"all"}:
                    raise ValueError("Validation noise levels are incomplete")
                if not np.isfinite(score["mse"]["meanFinite"]):
                    raise ValueError("Nonfinite validation MSE")
                checkpoints.append({"stage": stage, "seed": seed, "model": name, "bestEpoch": info[name]["bestEpoch"],
                                    "completedEpochs": info[name]["completedEpochs"], "parameters": info[name]["parameters"],
                                    "checkpointPath": str(path.relative_to(campaign)).replace("\\", "/"),
                                    "checkpointSha256": digest, "validationMse": score["mse"]["meanFinite"]})
    for stage in STAGES:
        for name in declared["architectures"]:
            scores = [item["validationMse"] for item in checkpoints if item["stage"] == stage and item["model"] == name]
            if len(scores) != len(SEEDS):
                raise ValueError("Incomplete seed set")
            candidates.append({"stage": stage, "model": name, "meanValidationMseAcrossSeeds": float(np.mean(scores)),
                               "sampleStdValidationMseAcrossSeeds": float(np.std(scores, ddof=1))})
    selected = min(candidates, key=lambda row: (row["meanValidationMseAcrossSeeds"], row["stage"], row["model"]))
    gaussian = json.loads((campaign / "gaussian-selection.json").read_text(encoding="utf-8"))
    if gaussian["testEvaluated"] or not np.isfinite(gaussian["selectedSigma"]) or gaussian["selectedSigma"] <= 0:
        raise ValueError("Gaussian selection refers to test")
    excluded_test = set(manifest["excludedIndices"]["test"])
    first_source = next(index for index in range(manifest["officialSplitCounts"]["test"]) if index not in excluded_test)
    return {"schemaVersion": "final-freeze-256-v2", "declarationSha256": sha(declaration_path),
            "manifestSha256": declared["manifestSha256"], "sourceArchiveSha256": declared["sourceArchiveSha256"],
            "sourceHashes": declared["sourceHashes"], "seeds": list(SEEDS), "stages": list(STAGES),
            "evaluationSourceHashes": {relative: sha(Path(relative)) for relative in EVALUATION_FILES},
            "trainingSigmas": declared["trainingSigmas"], "unseenTestSigmas": declared["unseenTestSigmas"],
            "allNeuralCheckpoints": checkpoints, "validationCandidates": candidates,
            "selectedModel": selected["model"], "selectedStage": selected["stage"],
            "selectionCriterion": declared["selectionCriterion"], "gaussianSigma": gaussian["selectedSigma"],
            "figureSourceIndex": first_source, "figureSeed": 29, "testEvaluated": False,
            "testInterpretation": "Exploratory; official partition was inspected in v1", "approvedForServing": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, default=Path("runs/campaign-256-v2"))
    parser.add_argument("--archive", type=Path, default=Path("data/pneumoniamnist_224.npz"))
    parser.add_argument("--manifest", type=Path, default=Path("data/dataset-manifest-256-v2.json"))
    args = parser.parse_args()
    status = json.loads((args.campaign / "status.json").read_text(encoding="utf-8"))
    if status != {"stage": 200, "complete": True, "testEvaluated": False}:
        raise ValueError("All 200-epoch runs must finish before freeze")
    freeze = build_freeze(args.campaign, args.archive, args.manifest)
    path = args.campaign / "final-freeze.json"
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != freeze:
        raise ValueError("Existing freeze differs; never overwrite it")
    write_json(path, freeze)
    print(f"FROZEN: {freeze['selectedModel']} at stage {freeze['selectedStage']}; SHA256 {sha(path)}")
    print("Sigma 75 test has not been evaluated")


if __name__ == "__main__":
    main()
