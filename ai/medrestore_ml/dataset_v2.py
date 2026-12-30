"""Audited MedMNIST+ 224 source resized to the declared 256-pixel experiment."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image
from torch.utils.data import Dataset

from .noise import noisy_pair, seed_for_image


SOURCE_URL = "https://zenodo.org/records/10519652/files/pneumoniamnist_224.npz?download=1"
SOURCE_MD5 = "d6a3c71de1b945ea11211b03746c1fe1"
COUNTS = {"train": 4708, "val": 524, "test": 624}
TRAIN_SIGMAS = (10, 15, 25, 35, 50)
TEST_SIGMAS = (75,)
PIXEL_VERSION = "gray256-from224-v2-bilinear-pillow"


def file_digest(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def resize_224_to_256(images: np.ndarray) -> np.ndarray:
    if images.dtype != np.uint8 or images.ndim != 3 or images.shape[1:] != (224, 224):
        raise ValueError("Expected grayscale uint8 source images of shape [N,224,224]")
    return np.stack([
        np.asarray(Image.fromarray(image).resize((256, 256), Image.Resampling.BILINEAR), dtype=np.uint8)
        for image in images
    ])


def audit_archive(archive_path: Path) -> dict:
    if file_digest(archive_path, "md5") != SOURCE_MD5:
        raise ValueError("Official 224 archive MD5 mismatch")
    archive_sha = file_digest(archive_path, "sha256")
    image_hashes = {}
    occurrences = defaultdict(list)
    with np.load(archive_path, allow_pickle=False) as archive:
        expected_keys = {f"{split}_{kind}" for split in COUNTS for kind in ("images", "labels")}
        if set(archive.files) != expected_keys:
            raise ValueError("Unexpected archive members")
        for split, count in COUNTS.items():
            source = archive[f"{split}_images"]
            if source.shape != (count, 224, 224) or source.dtype != np.uint8:
                raise ValueError(f"Unexpected {split} image shape or dtype")
            if archive[f"{split}_labels"].shape[0] != count:
                raise ValueError(f"Unexpected {split} label count")
            pixels = resize_224_to_256(source)
            hashes = [hashlib.sha256(image.tobytes()).hexdigest() for image in pixels]
            image_hashes[split] = hashes
            for index, value in enumerate(hashes):
                occurrences[value].append({"split": split, "sourceIndex": index})
    seen = set()
    exclusions = {}
    for split in COUNTS:
        exclusions[split] = [index for index, value in enumerate(image_hashes[split]) if value in seen]
        seen.update(image_hashes[split])
    duplicate_groups = [items for items in occurrences.values() if len(items) > 1]
    cross_split = [items for items in duplicate_groups if len({item["split"] for item in items}) > 1]
    return {
        "schemaVersion": "dataset-manifest-256-v2",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "dataset": "PneumoniaMNIST",
        "sourceResolution": 224,
        "modelResolution": 256,
        "pixelVersion": PIXEL_VERSION,
        "pillowVersion": Image.__version__,
        "sourceUrl": SOURCE_URL,
        "publishedMd5": SOURCE_MD5,
        "archiveMd5": SOURCE_MD5,
        "archiveSha256": archive_sha,
        "archiveBytes": archive_path.stat().st_size,
        "officialSplitCounts": COUNTS,
        "effectiveSplitCounts": {split: COUNTS[split] - len(exclusions[split]) for split in COUNTS},
        "exactDuplicateGroups": len(duplicate_groups),
        "crossSplitDuplicateGroups": len(cross_split),
        "crossSplitDuplicateOccurrences": cross_split,
        "exclusionPolicy": "Keep train; exclude val/test image when its resized pixel hash appears in an earlier split",
        "excludedIndices": exclusions,
        "imageSha256BySplit": image_hashes,
        "patientIndependent": False,
        "note": "Classification labels are unused; resized 224-pixel images do not contain native 256-pixel detail.",
    }


class DenoisingDataset256(Dataset):
    def __init__(self, archive_path: Path, manifest_path: Path, split: str, run_seed: int = 17):
        if split not in COUNTS:
            raise ValueError("Unknown split")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["schemaVersion"] != "dataset-manifest-256-v2" or manifest["pixelVersion"] != PIXEL_VERSION:
            raise ValueError("Wrong 256-pixel manifest")
        if manifest["pillowVersion"] != Image.__version__:
            raise ValueError("Pillow version differs from the audited resize")
        if file_digest(archive_path, "sha256") != manifest["archiveSha256"]:
            raise ValueError("224 archive SHA256 mismatch")
        with np.load(archive_path, allow_pickle=False) as archive:
            source = archive[f"{split}_images"]
        if source.shape != (COUNTS[split], 224, 224) or source.dtype != np.uint8:
            raise ValueError("Unexpected source shape or dtype")
        self.images = resize_224_to_256(source)
        hashes = [hashlib.sha256(image.tobytes()).hexdigest() for image in self.images]
        if hashes != manifest["imageSha256BySplit"][split]:
            raise ValueError("Resized pixels differ from audited manifest")
        excluded = set(manifest["excludedIndices"][split])
        prior = set()
        for earlier in COUNTS:
            if earlier == split:
                break
            prior.update(manifest["imageSha256BySplit"][earlier])
        if excluded != {index for index, value in enumerate(hashes) if value in prior}:
            raise ValueError("Cross-split duplicate exclusions differ from policy")
        self.source_indices = [index for index in range(len(self.images)) if index not in excluded]
        if len(self.source_indices) != manifest["effectiveSplitCounts"][split]:
            raise ValueError("Effective split count mismatch")
        self.dataset_version = f"{PIXEL_VERSION}:{manifest['archiveSha256']}"
        self.split = split
        self.run_seed = run_seed
        self.epoch = 0
        self.sigmas = TEST_SIGMAS if split == "test" else TRAIN_SIGMAS

    def __len__(self):
        return len(self.source_indices) * (1 if self.split == "train" else len(self.sigmas))

    def __getitem__(self, index):
        if index < 0 or index >= len(self):
            raise IndexError(index)
        if self.split == "train":
            source_index = self.source_indices[index]
            sigma = self.sigmas[(source_index + self.epoch) % len(self.sigmas)]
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
