import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

from ai.medrestore_ml.dataset import DenoisingDataset
from ai.medrestore_ml.metrics import metric_set
from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet

ROOT = Path(__file__).resolve().parents[2]


class DataAndModelTests(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow required")
    def test_preprocessing_preserves_canonical_pixels_and_rejects_alpha(self):
        from PIL import Image
        from ai.medrestore_ml.preprocessing import canonical_pixels

        pixels = np.arange(4096, dtype=np.uint8).reshape(64, 64)
        stream = io.BytesIO()
        Image.fromarray(pixels).save(stream, format="PNG")
        np.testing.assert_array_equal(canonical_pixels(stream.getvalue()), pixels)
        stream = io.BytesIO()
        Image.new("RGBA", (64, 64)).save(stream, format="PNG")
        with self.assertRaisesRegex(ValueError, "sanitized"):
            canonical_pixels(stream.getvalue())

    @unittest.skipUnless(importlib.util.find_spec("skimage"), "scikit-image required")
    def test_ssim_analytical_constants(self):
        a = np.zeros((64, 64), dtype=np.uint8)
        b = np.full((64, 64), 255, dtype=np.uint8)
        self.assertEqual(metric_set(a, a)["ssim"], 1.0)
        self.assertAlmostEqual(metric_set(a, b)["ssim"], 0.0001 / 1.0001, places=12)

    def test_architecture_shapes_parameters_and_backward(self):
        torch.set_num_threads(1)
        for model in (Autoencoder(), DnCNN(), UNet()):
            source = torch.rand(2, 1, 64, 64)
            output = model(source)
            self.assertEqual(output.shape, source.shape)
            self.assertTrue(torch.isfinite(output).all())
            output.square().mean().backward()
            self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()))
        self.assertEqual(sum(p.numel() for p in DnCNN().parameters()), 65569)

    @unittest.skipUnless((ROOT / "data/dataset-manifest.json").exists(), "local audited data required")
    def test_real_validation_exclusions_and_fixed_noise(self):
        manifest_path = ROOT / "data/dataset-manifest.json"
        manifest = json.loads(manifest_path.read_text())
        dataset = DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", manifest_path, "val")
        self.assertEqual(len(dataset), 1032)
        self.assertTrue(set(dataset.source_indices).isdisjoint(manifest["excludedIndices"]["val"]))
        before = dataset[0]
        dataset.epoch = 19
        np.testing.assert_array_equal(before["noisy"], dataset[0]["noisy"])
        self.assertEqual(before["sigma"], 15)
        self.assertEqual(dataset[1]["sigma"], 25)

    @unittest.skipUnless((ROOT / "data/dataset-manifest.json").exists(), "local audited data required")
    def test_modified_archive_hash_rejected(self):
        manifest = json.loads((ROOT / "data/dataset-manifest.json").read_text())
        manifest["archiveSha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, "SHA256"):
                DenoisingDataset(ROOT / "data/pneumoniamnist_64.npz", path, "train")
