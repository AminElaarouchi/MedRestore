"""metrics-v1 on exported canonical grayscale uint8 images."""

from __future__ import annotations

import math

import numpy as np


def metric_set(reference_uint8: np.ndarray, prediction_uint8: np.ndarray, *, include_ssim: bool = True) -> dict:
    reference = np.asarray(reference_uint8)
    prediction = np.asarray(prediction_uint8)
    if reference.shape not in {(64, 64), (256, 256)} or prediction.shape != reference.shape:
        raise ValueError("Expected aligned 64x64 or 256x256 images")
    if reference.dtype != np.uint8 or prediction.dtype != np.uint8:
        raise ValueError("Metrics require exported uint8 pixels")
    reference_float = reference.astype(np.float64) / 255.0
    prediction_float = prediction.astype(np.float64) / 255.0
    mse = float(np.mean(np.square(reference_float - prediction_float)))
    result = {
        "mse": mse,
        "psnrDb": None if mse == 0.0 else 10.0 * math.log10(1.0 / mse),
        "psnrInfinite": mse == 0.0,
    }
    if include_ssim:
        from skimage.metrics import structural_similarity

        result["ssim"] = float(structural_similarity(
            reference_float,
            prediction_float,
            data_range=1.0,
            win_size=7,
            gaussian_weights=False,
            use_sample_covariance=False,
            K1=0.01,
            K2=0.03,
            channel_axis=None,
        ))
    return result


def error_map(reference_uint8: np.ndarray, prediction_uint8: np.ndarray) -> np.ndarray:
    reference = np.asarray(reference_uint8)
    prediction = np.asarray(prediction_uint8)
    if reference.shape not in {(64, 64), (256, 256)} or prediction.shape != reference.shape:
        raise ValueError("Expected aligned 64x64 or 256x256 images")
    if reference.dtype != np.uint8 or prediction.dtype != np.uint8:
        raise ValueError("Error map requires exported uint8 pixels")
    return np.abs(reference.astype(np.int16) - prediction.astype(np.int16)).astype(np.uint8)
