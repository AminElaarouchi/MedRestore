"""Audit the official PneumoniaMNIST 64 archive; no model training occurs."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data" / "pneumoniamnist_64.npz"
MANIFEST = ROOT / "data" / "dataset-manifest.json"
SOURCE_URL = "https://zenodo.org/records/10519652/files/pneumoniamnist_64.npz?download=1"
EXPECTED_MD5 = "8f4eceb4ccffa70c672198ea285246c6"
EXPECTED_COUNTS = {"train": 4708, "val": 524, "test": 624}


def digest_file(path: Path, algorithm: str) -> str:
    digest = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit() -> dict:
    if not ARCHIVE.is_file():
        raise FileNotFoundError(ARCHIVE)
    md5 = digest_file(ARCHIVE, "md5")
    if md5 != EXPECTED_MD5:
        raise ValueError(f"Official MD5 mismatch: {md5}")

    image_hashes: dict[str, list[str]] = {}
    occurrences: dict[str, list[dict]] = defaultdict(list)
    with np.load(ARCHIVE, allow_pickle=False) as archive:
        assert set(archive.files) == {f"{split}_{kind}" for split in EXPECTED_COUNTS for kind in ("images", "labels")}
        for split, expected_count in EXPECTED_COUNTS.items():
            images = archive[f"{split}_images"]
            labels = archive[f"{split}_labels"]
            if images.shape != (expected_count, 64, 64) or images.dtype != np.uint8:
                raise ValueError(f"Unexpected {split} image shape/dtype: {images.shape}/{images.dtype}")
            if labels.shape != (expected_count, 1):
                raise ValueError(f"Unexpected {split} label shape: {labels.shape}")
            hashes = [hashlib.sha256(image.tobytes()).hexdigest() for image in images]
            image_hashes[split] = hashes
            for index, image_hash in enumerate(hashes):
                occurrences[image_hash].append({"split": split, "index": index})

    duplicate_groups = [items for items in occurrences.values() if len(items) > 1]
    cross_split_groups = [items for items in duplicate_groups if len({item["split"] for item in items}) > 1]

    # Preserve every training image. Exclude validation/test images whose exact
    # pixels appeared in an earlier split; do not relabel or move source images.
    prior_hashes: set[str] = set()
    exclusions: dict[str, list[int]] = {}
    effective_counts: dict[str, int] = {}
    for split, hashes in image_hashes.items():
        exclusions[split] = [index for index, image_hash in enumerate(hashes) if image_hash in prior_hashes]
        effective_counts[split] = len(hashes) - len(exclusions[split])
        prior_hashes.update(hashes)

    manifest = {
        "schemaVersion": "dataset-manifest-v1",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "dataset": "PneumoniaMNIST",
        "resolution": 64,
        "sourceUrl": SOURCE_URL,
        "license": "CC BY 4.0",
        "publishedMd5": EXPECTED_MD5,
        "archiveMd5": md5,
        "archiveSha256": digest_file(ARCHIVE, "sha256"),
        "archiveBytes": ARCHIVE.stat().st_size,
        "officialSplitCounts": EXPECTED_COUNTS,
        "effectiveSplitCounts": effective_counts,
        "exactDuplicateGroups": len(duplicate_groups),
        "crossSplitDuplicateGroups": len(cross_split_groups),
        "crossSplitDuplicateOccurrences": cross_split_groups,
        "exclusionPolicy": "Keep train; exclude val/test image when exact pixel hash appears in an earlier split",
        "excludedIndices": exclusions,
        "imageSha256BySplit": image_hashes,
        "patientIndependent": False,
        "note": "Classification labels are not used for denoising targets; no patient IDs were inspected.",
    }
    return manifest


def main() -> None:
    manifest = audit()
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"PASS: MD5 {manifest['archiveMd5']}, SHA256 {manifest['archiveSha256']}")
    print(f"Official counts: {manifest['officialSplitCounts']}; effective counts: {manifest['effectiveSplitCounts']}")
    print(f"Exact duplicate groups: {manifest['exactDuplicateGroups']}; cross-split groups: {manifest['crossSplitDuplicateGroups']}")
    print(f"Excluded indices: {manifest['excludedIndices']}")
    print(f"Manifest: {MANIFEST}")


if __name__ == "__main__":
    main()
