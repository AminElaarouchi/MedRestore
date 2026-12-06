"""Controlled synthetic checks; these are not model evaluation results."""

from __future__ import annotations

import math
import unittest

import numpy as np

from ai.medrestore_ml.metrics import error_map, metric_set
from ai.medrestore_ml.noise import noisy_pair, quantize_half_up, seed_for_image


class PrimitiveTests(unittest.TestCase):
    def test_noise_is_repeatable_and_validation_epoch_is_fixed(self) -> None:
        clean = np.full((64, 64), 128, dtype=np.uint8)
        seed = seed_for_image("pneumoniamnist-64", "val", 5, 12, 25, 17)
        self.assertEqual(seed, seed_for_image("pneumoniamnist-64", "val", 5, 99, 25, 17))
        self.assertNotEqual(seed, seed_for_image("pneumoniamnist-64", "val", 6, 12, 25, 17))
        a, reference = noisy_pair(clean, 25, seed)
        b, _ = noisy_pair(clean, 25, seed)
        np.testing.assert_array_equal(a, b)
        self.assertEqual(reference.dtype, np.float32)
        self.assertTrue(np.any(a != clean))

    def test_quantization_and_clipping(self) -> None:
        values = np.array([[-1.0, 0.0, 0.5 / 255.0, 1.0, 2.0]])
        np.testing.assert_array_equal(quantize_half_up(values), np.array([[0, 0, 1, 255, 255]], dtype=np.uint8))

    def test_metric_identity_and_known_error(self) -> None:
        black = np.zeros((64, 64), dtype=np.uint8)
        white = np.full((64, 64), 255, dtype=np.uint8)
        self.assertEqual(metric_set(black, black, include_ssim=False), {"mse": 0.0, "psnrDb": None, "psnrInfinite": True})
        result = metric_set(black, white, include_ssim=False)
        self.assertEqual(result["mse"], 1.0)
        self.assertEqual(result["psnrDb"], 0.0)
        self.assertFalse(result["psnrInfinite"])
        self.assertTrue(math.isfinite(result["psnrDb"]))
        np.testing.assert_array_equal(error_map(black, white), white)


if __name__ == "__main__":
    unittest.main()
