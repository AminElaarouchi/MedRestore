"""Audit the official 224 archive and write the 256-pixel experiment manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ai.medrestore_ml.dataset_v2 import audit_archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=Path("data/pneumoniamnist_224.npz"))
    parser.add_argument("--output", type=Path, default=Path("data/dataset-manifest-256-v2.json"))
    args = parser.parse_args()
    if not args.archive.is_file():
        parser.error(f"Missing official archive: {args.archive}")
    if args.output.exists():
        parser.error(f"Manifest already exists: {args.output}")
    manifest = audit_archive(args.archive)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: archive SHA256 {manifest['archiveSha256']}")
    print(f"Effective splits: {manifest['effectiveSplitCounts']}")
    print(f"Cross-split exact duplicate groups: {manifest['crossSplitDuplicateGroups']}")
    print(f"Manifest: {args.output}")


if __name__ == "__main__":
    main()
