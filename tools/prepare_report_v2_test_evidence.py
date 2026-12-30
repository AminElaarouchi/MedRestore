"""Collect the sigma 75 test evidence for the 256 x 256 manuscript.

Run with the project environment, from the project root, after
tools.evaluate_test_v2:
  .venv/Scripts/python.exe -X utf8 -m tools.prepare_report_v2_test_evidence

Reads the saved test archives only: no inference and no new test evaluation.
"""

from __future__ import annotations

import csv
import io
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from tools.prepare_report_v2_evidence import FREEZE_SHA, OUT, ROOT, SEEDS, magma, read_json, sha, write_json

TEST = ROOT / "runs/test-256-v2"
MODELS = ("autoencoder", "dncnn", "unet")
ALGORITHMS = ("noisy", "gaussian", *[f"{m}-{stage}" for stage in (150, 200) for m in MODELS])
SHOWN = ("noisy", "gaussian", "autoencoder-200", "dncnn-200", "unet-200")
NAMES = ("bruitée", "gaussien", "autoencodeur", "DnCNN", "U-Net")


def read_rows(path) -> list[dict]:
    with zipfile.ZipFile(path) as archive:
        return list(csv.DictReader(io.StringIO(archive.read("metrics.csv").decode("utf-8"))))


def pixels(archive: zipfile.ZipFile, name: str) -> np.ndarray:
    with Image.open(io.BytesIO(archive.read(name))) as image:
        return np.array(image)


def figures(seed: int, sources: list[int]) -> None:
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 20)
    tile, gap, left, top = 256, 8, 40, 34

    def canvas(columns: int, extra: int = 0):
        image = Image.new("RGB", (left + columns * (tile + gap) + extra, top + len(sources) * (tile + gap)), "white")
        return image, ImageDraw.Draw(image)

    def labels(image, draw, names):
        for column, name in enumerate(names):
            draw.text((left + column * (tile + gap) + tile // 2, top // 2), name, fill="black", font=font, anchor="mm")
        for row, source in enumerate(sources):
            stamp = Image.new("RGB", (tile, left - 8), "white")
            ImageDraw.Draw(stamp).text((tile // 2, (left - 8) // 2), f"test:{source}", fill="black", font=font, anchor="mm")
            image.paste(stamp.rotate(90, expand=True), (2, top + row * (tile + gap)))

    examples, example_draw = canvas(6)
    errors, error_draw = canvas(5, extra=110)
    with zipfile.ZipFile(TEST / f"seed{seed}.zip") as archive:
        for row, source in enumerate(sources):
            prefix = f"source{source:04d}/sigma75"
            reference = pixels(archive, f"{prefix}/reference.png")
            outputs = [pixels(archive, f"{prefix}/{key}.png") for key in SHOWN]
            y = top + row * (tile + gap)
            for column, value in enumerate((reference, *outputs)):
                examples.paste(Image.fromarray(value).convert("RGB"), (left + column * (tile + gap), y))
            for column, value in enumerate(outputs):
                error = np.abs(reference.astype(np.float32) - value.astype(np.float32)) / 255.0
                errors.paste(Image.fromarray(magma(error)), (left + column * (tile + gap), y))
    labels(examples, example_draw, ("référence", *NAMES))
    labels(errors, error_draw, NAMES)
    bar_x, bar_height = left + 5 * (tile + gap) + 12, len(sources) * (tile + gap) - gap
    errors.paste(Image.fromarray(magma(np.linspace(1, 0, bar_height)[:, None] * np.ones((1, 22)))), (bar_x, top))
    for value, anchor in ((1.0, "la"), (0.5, "lm"), (0.0, "ld")):
        error_draw.text((bar_x + 30, top + int((1 - value) * (bar_height - 1))), f"{value:.1f}".replace(".", ","),
                        fill="black", font=font, anchor=anchor)
    examples.save(OUT / "test-examples-sigma75.png")
    errors.save(OUT / "test-errors-sigma75.png")


def level_panels() -> None:
    """Rearrange the evaluator's six-row panel into two columns of three levels."""
    with Image.open(TEST / "fixed-noise-levels.png") as panel:
        half = panel.height // 2
        wide = Image.new("RGB", (panel.width * 2 + 32, half), "white")
        wide.paste(panel.crop((0, 0, panel.width, half)), (0, 0))
        wide.paste(panel.crop((0, half, panel.width, panel.height)), (panel.width + 32, 0))
    wide.save(OUT / "test-noise-levels.png")


def main():
    summary = read_json(TEST / "test-summary.json")
    if summary["freezeSha256"] != FREEZE_SHA or not summary["exploratory"]:
        raise ValueError("Unexpected test summary")
    tables, archives = {}, {}
    for seed in SEEDS:
        path = TEST / f"seed{seed}.zip"
        archives[str(seed)] = sha(path)
        if archives[str(seed)] != (TEST / f"seed{seed}.sha256").read_text(encoding="utf-8").strip():
            raise ValueError("Test archive changed")
        tables[seed] = {(int(r["sourceIndex"]), r["model"]): r for r in read_rows(path)}
    sources = sorted({key[0] for key in tables[17]})
    if len(sources) != 624 or sum(map(len, tables.values())) != summary["rows"]:
        raise ValueError("Unexpected test size")

    picks = np.random.default_rng(20261230).integers(0, len(sources), size=(1000, len(sources)))
    psnr = {(seed, key): np.array([float(tables[seed][s, key]["psnrDb"]) for s in sources])
            for seed in SEEDS for key in ALGORITHMS}
    paired = []
    for other in ("dncnn-200", "autoencoder-200", "gaussian"):
        differences = np.mean([psnr[seed, "unet-200"] - psnr[seed, other] for seed in SEEDS], axis=0)
        low, high = np.percentile(differences[picks].mean(axis=1), (2.5, 97.5))
        paired.append({"difference": f"unet-200-minus-{other}", "meanDifference": float(differences.mean()),
                       "percentiles95": [float(low), float(high)],
                       "sourcesWhereUnetIsHigher": int((differences > 0).sum())})

    seed = read_json(TEST / "fixed-noise-levels.json")["seed"]
    figures(seed, sources[:2])
    level_panels()
    names = ("test-examples-sigma75.png", "test-errors-sigma75.png", "test-noise-levels.png")
    write_json(OUT / "test.json", {
        "freezeSha256": FREEZE_SHA, "sigma": 75, "exploratory": True, "sources": len(sources),
        "rows": summary["rows"], "evaluatedOn": "2026-12-30", "archivesSha256": archives,
        "summarySha256": sha(TEST / "test-summary.json"), "results": summary["results"], "paired": paired,
        "figureSeed": seed, "figureSources": sources[:2], "figuresSha256": {n: sha(OUT / n) for n in names}})
    for item in paired:
        print(item)
    print(f"Wrote {OUT / 'test.json'}")


if __name__ == "__main__":
    main()
