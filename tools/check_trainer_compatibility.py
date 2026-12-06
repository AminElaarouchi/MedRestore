"""Check that the extended trainer preserves the original fixed-budget computation."""

import importlib.util
import tempfile
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from ai.tests.test_resume import TinyData
from ai.training.pilot import train_model


def main():
    root = Path(__file__).resolve().parents[1]
    path = root / "runs/pilot-20261203-01/source-snapshot/ai/training/pilot.py"
    spec = importlib.util.spec_from_file_location("original_pilot", path)
    original = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(original)
    torch.set_num_threads(1)
    config = {"seed": 17, "batchSize": 2, "device": "cpu", "epochs": 2}
    with tempfile.TemporaryDirectory() as temporary:
        baseline = Path(temporary) / "baseline"
        extended = Path(temporary) / "extended"
        baseline.mkdir()
        extended.mkdir()
        original.train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, baseline)
        train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, extended)
        first = torch.load(baseline / "dncnn/last.pt", weights_only=False)
        second = torch.load(extended / "dncnn/last.pt", weights_only=False)
        for name, value in first["model"].items():
            torch.testing.assert_close(value, second["model"][name], rtol=0, atol=0)
        assert [item["validationMse"] for item in first["history"]] == [item["validationMse"] for item in second["history"]]
    print("PASS: original and extended fixed-budget CPU trainer give exactly equal weights and validation MSE")


if __name__ == "__main__":
    main()
