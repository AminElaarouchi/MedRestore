"""Deterministic synthetic noise and uint8 quantization for 64/256 pixels."""

from __future__ import annotations

import hashlib

import numpy as np


def seed_for_image(dataset_version: str, split: str, source_index: int, epoch: int, sigma: int, run_seed: int) -> int:
    if split not in {"train", "val", "test"}:
        raise ValueError(f"Unknown split: {split}")
    if min(source_index, epoch, sigma, run_seed) < 0:
        raise ValueError("Indices, epoch, sigma, and run seed must be nonnegative")
    fixed_epoch = epoch if split == "train" else 0
    key = f"{dataset_version}|{split}|{source_index}|{fixed_epoch}|{sigma}|{run_seed}"
    return int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big")


def quantize_half_up(image: np.ndarray) -> np.ndarray:
    values = np.asarray(image)
    if not np.issubdtype(values.dtype, np.floating) or not np.all(np.isfinite(values)):
        raise ValueError("Expected finite floating-point image")
    return np.floor(np.clip(values, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def noisy_pair(clean_uint8: np.ndarray, sigma: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    clean = np.asarray(clean_uint8)
    if clean.dtype != np.uint8 or clean.shape not in {(64, 64), (256, 256)}:
        raise ValueError("Expected a grayscale uint8 image of shape 64x64 or 256x256")
    if sigma < 0:
        raise ValueError("sigma must be nonnegative")
    reference = clean.astype(np.float32) / np.float32(255.0)
    generator = np.random.Generator(np.random.PCG64(seed))
    epsilon = generator.normal(0.0, sigma / 255.0, size=clean.shape)
    noisy_float = np.clip(reference.astype(np.float64) + epsilon, 0.0, 1.0)
    noisy_uint8 = quantize_half_up(noisy_float)
    return noisy_uint8, reference
