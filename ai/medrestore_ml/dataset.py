"""Load verified source images and retain source indices after exclusions."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
from torch.utils.data import Dataset

from .noise import noisy_pair, seed_for_image


class DenoisingDataset(Dataset):
    def __init__(self, archive_path: Path, manifest_path: Path, split: str, run_seed: int = 17):
        if split not in {"train", "val", "test"}:
            raise ValueError("Unknown split")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        with archive_path.open("rb") as stream:
            archive_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        if archive_hash != manifest["archiveSha256"]:
            raise ValueError("Archive SHA256 does not match audited manifest")
        with np.load(archive_path, allow_pickle=False) as archive:
            images = archive[f"{split}_images"]
        if images.dtype != np.uint8 or images.shape != (manifest["officialSplitCounts"][split], 64, 64):
            raise ValueError("Unexpected image shape or dtype")
        hashes = [hashlib.sha256(image.tobytes()).hexdigest() for image in images]
        if hashes != manifest["imageSha256BySplit"][split]:
            raise ValueError("Source image hashes differ from manifest")
        excluded = set(manifest["excludedIndices"][split])
        prior_hashes = set()
        for earlier_split in ("train", "val", "test"):
            if earlier_split == split:
                break
            prior_hashes.update(manifest["imageSha256BySplit"][earlier_split])
        expected_excluded = {index for index, value in enumerate(hashes) if value in prior_hashes}
        if excluded != expected_excluded:
            raise ValueError("Exclusions differ from the cross-split duplicate policy")
        if any(not isinstance(index, int) or index < 0 or index >= len(images) for index in excluded):
            raise ValueError("Invalid exclusion indices")
        self.source_indices = [index for index in range(len(images)) if index not in excluded]
        if len(self.source_indices) != manifest["effectiveSplitCounts"][split]:
            raise ValueError("Effective count differs from manifest")
        self.images = images
        self.split = split
        self.run_seed = run_seed
        self.epoch = 0
        self.sigmas = (15, 25, 50) if split == "test" else (15, 25)
        # The archive fingerprint is the immutable dataset version for seeds.
        self.dataset_version = archive_hash

    def __len__(self):
        return len(self.source_indices) * (1 if self.split == "train" else len(self.sigmas))

    def __getitem__(self, index):
        if index < 0 or index >= len(self):
            raise IndexError(index)
        if self.split == "train":
            source_index = self.source_indices[index]
            sigma = (15, 25)[(source_index + self.epoch) % 2]
        else:
            source_index = self.source_indices[index // len(self.sigmas)]
            sigma = self.sigmas[index % len(self.sigmas)]
        seed = seed_for_image(self.dataset_version, self.split, source_index, self.epoch, sigma, self.run_seed)
        noisy, clean = noisy_pair(self.images[source_index], sigma, seed)
        return {
            "noisy": noisy[None].astype(np.float32) / np.float32(255.0),
            "clean": clean[None],
            "sourceIndex": source_index,
            "sigma": sigma,
        }
