"""Render the five declared training noise levels on one validation source."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ai.medrestore_ml.dataset_v2 import DenoisingDataset256, TRAIN_SIGMAS
from ai.medrestore_ml.noise import quantize_half_up


def main():
    archive = Path("data/pneumoniamnist_224.npz")
    manifest = Path("data/dataset-manifest-256-v2.json")
    output = Path("docs/evidence/v2-validation-noise-levels.png")
    dataset = DenoisingDataset256(archive, manifest, "val", run_seed=17)
    source_index = dataset.source_indices[0]
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 17)
    except OSError:
        font = ImageFont.load_default()
    image = Image.new("RGB", (512, len(TRAIN_SIGMAS) * 282), "white")
    draw = ImageDraw.Draw(image)
    for row, sigma in enumerate(TRAIN_SIGMAS):
        item = dataset[row]
        if item["sourceIndex"] != source_index or item["sigma"] != sigma:
            raise ValueError("Validation source or noise ordering changed")
        clean = dataset.images[source_index]
        noisy = quantize_half_up(item["noisy"][0])
        y = row * 282
        draw.text((8, y + 3), "Originale 256x256", fill="black", font=font)
        draw.text((264, y + 3), f"Bruit sigma={sigma}", fill="black", font=font)
        image.paste(Image.fromarray(clean).convert("RGB"), (0, y + 26))
        image.paste(Image.fromarray(noisy).convert("RGB"), (256, y + 26))
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".json").write_text(json.dumps({
        "status": "Executed validation noise preview; no model restoration or test data",
        "sourceIndex": source_index, "runSeed": 17, "split": "val", "sigmas": list(TRAIN_SIGMAS),
        "resolution": [256, 256], "archiveSha256": json.loads(manifest.read_text())["archiveSha256"],
        "imageSha256": digest,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Validation noise preview: {output}; SHA256 {digest}")


if __name__ == "__main__":
    main()
