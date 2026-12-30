"""An interrupted two-epoch run must equal the uninterrupted CPU run."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import torch
from torch.utils.data import DataLoader

from ai.training.pilot import train_model, validate


class TinyData:
    epoch = 0

    def __len__(self):
        return 2

    def __getitem__(self, index):
        rng = np.random.default_rng(index + 71)
        clean = rng.random((1, 64, 64), dtype=np.float32)
        return {"noisy": clean * 0.9, "clean": clean}


class ResumeTests(unittest.TestCase):
    def test_milestone_resume_reaches_same_state_as_uninterrupted_run(self):
        torch.set_num_threads(1)
        config = {"seed": 17, "batchSize": 2, "device": "cpu", "epochs": 3}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            uninterrupted, staged = root / "full", root / "staged"
            uninterrupted.mkdir()
            staged.mkdir()
            with patch("ai.training.pilot.FACTORIES", {"dncnn": lambda: torch.nn.Conv2d(1, 1, 1)}):
                train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, uninterrupted)
                _, at_two = train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, staged, stop_after=2)
                self.assertEqual(at_two["completedEpochs"], 2)
                _, at_three = train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, staged, stop_after=3)
                self.assertEqual(at_three["completedEpochs"], 3)
            left = torch.load(uninterrupted / "dncnn/last.pt", weights_only=False)
            right = torch.load(staged / "dncnn/last.pt", weights_only=False)
            for key in left["model"]:
                torch.testing.assert_close(left["model"][key], right["model"][key], rtol=0, atol=0)
            self.assertEqual([row["validationMse"] for row in left["history"]],
                             [row["validationMse"] for row in right["history"]])

    def test_cumulative_minimum_improvement_and_persisted_early_stop(self):
        torch.set_num_threads(1)
        config = {"seed": 17, "batchSize": 2, "device": "cpu", "epochs": 100,
                  "earlyStopping": True, "learningRate": 3e-4}
        values = [0.1, 0.09999925, 0.0999985] + [0.0999985] * 15
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            with patch("ai.training.pilot.FACTORIES", {"dncnn": lambda: torch.nn.Conv2d(1, 1, 1)}):
                with patch("ai.training.pilot.validate", side_effect=values):
                    _, info = train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, folder)
                self.assertEqual(info["completedEpochs"], 18)
                self.assertEqual(info["bestEpoch"], 3)
                state = torch.load(folder / "dncnn/last.pt", weights_only=False)
                self.assertEqual(state["history"][0]["lr"], 3e-4)
                self.assertEqual(state["stale"], 15)
                with patch("ai.training.pilot.validate", side_effect=AssertionError("Stopped run must not train again")):
                    _, resumed = train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, folder)
                self.assertEqual(info, resumed)

    def test_epoch_boundary_recovery_matches_uninterrupted_run(self):
        torch.set_num_threads(1)
        config = {"seed": 17, "batchSize": 2, "device": "cpu", "epochs": 2}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            uninterrupted, interrupted = root / "full", root / "restart"
            uninterrupted.mkdir()
            interrupted.mkdir()
            train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, uninterrupted)
            calls = 0

            def fail_on_second_validation(*args):
                nonlocal calls
                calls += 1
                if calls == 2:
                    raise RuntimeError("Simulated interruption")
                return validate(*args)

            with patch("ai.training.pilot.validate", side_effect=fail_on_second_validation):
                with self.assertRaisesRegex(RuntimeError, "Simulated"):
                    train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, interrupted)
            train_model("dncnn", TinyData(), DataLoader(TinyData(), batch_size=2), config, interrupted)
            left = torch.load(uninterrupted / "dncnn/last.pt", weights_only=False)
            right = torch.load(interrupted / "dncnn/last.pt", weights_only=False)
            self.assertEqual(left["epoch"], right["epoch"])
            for key in left["model"]:
                torch.testing.assert_close(left["model"][key], right["model"][key], rtol=0, atol=0)
            self.assertEqual([row["validationMse"] for row in left["history"]], [row["validationMse"] for row in right["history"]])
