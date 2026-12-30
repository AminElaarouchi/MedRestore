"""Synthetic contract checks for the declared 256-pixel experiment."""

from __future__ import annotations

import unittest
import hashlib
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

from ai.medrestore_ml import dataset_v2
from ai.medrestore_ml.dataset_v2 import DenoisingDataset256, TEST_SIGMAS, TRAIN_SIGMAS, resize_224_to_256
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.noise import noisy_pair


class V2ContractTests(unittest.TestCase):
    def test_resize_and_256_noise_metrics(self):
        source = np.full((1, 224, 224), 128, dtype=np.uint8)
        pixels = resize_224_to_256(source)
        self.assertEqual(pixels.shape, (1, 256, 256))
        np.testing.assert_array_equal(pixels, 128)
        noisy, reference = noisy_pair(pixels[0], 75, 123)
        self.assertEqual(noisy.shape, (256, 256))
        self.assertTrue(np.any(noisy != pixels[0]))
        result = metric_set(pixels[0], noisy)
        self.assertGreater(result["mse"], 0)
        self.assertTrue(0 <= result["ssim"] <= 1)
        self.assertEqual(reference.shape, (256, 256))

    def test_training_rotation_and_unseen_test_level(self):
        self.assertEqual(TRAIN_SIGMAS, (10, 15, 25, 35, 50))
        self.assertEqual(TEST_SIGMAS, (75,))
        dataset = DenoisingDataset256.__new__(DenoisingDataset256)
        dataset.images = np.full((2, 256, 256), 128, dtype=np.uint8)
        dataset.source_indices = [0, 1]
        dataset.dataset_version = "synthetic-contract"
        dataset.split = "train"
        dataset.run_seed = 17
        dataset.sigmas = TRAIN_SIGMAS
        seen = set()
        for epoch in range(5):
            dataset.epoch = epoch
            seen.add(dataset[0]["sigma"])
        self.assertEqual(seen, set(TRAIN_SIGMAS))
        dataset.split = "test"
        dataset.sigmas = TEST_SIGMAS
        self.assertEqual(dataset[0]["sigma"], 75)
        self.assertEqual(len(dataset), 2)

    def test_audit_and_duplicate_exclusion_on_resized_pixels(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "fixture.npz"
            base = np.arange(224 * 224, dtype=np.uint32).reshape(224, 224).astype(np.uint8)
            np.savez_compressed(path, train_images=base[None], train_labels=np.zeros((1, 1), dtype=np.uint8),
                                val_images=(255 - base)[None], val_labels=np.zeros((1, 1), dtype=np.uint8),
                                test_images=base[None], test_labels=np.zeros((1, 1), dtype=np.uint8))
            md5 = hashlib.md5(path.read_bytes()).hexdigest()
            with patch.object(dataset_v2, "SOURCE_MD5", md5), patch.object(dataset_v2, "COUNTS", {"train": 1, "val": 1, "test": 1}):
                manifest = dataset_v2.audit_archive(path)
                self.assertEqual(manifest["excludedIndices"], {"train": [], "val": [], "test": [0]})
                self.assertEqual(manifest["effectiveSplitCounts"], {"train": 1, "val": 1, "test": 0})
                manifest_path = root / "manifest.json"
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                train = DenoisingDataset256(path, manifest_path, "train")
                self.assertEqual(train[0]["clean"].shape, (1, 256, 256))
                self.assertEqual(len(DenoisingDataset256(path, manifest_path, "test")), 0)


if __name__ == "__main__":
    unittest.main()
