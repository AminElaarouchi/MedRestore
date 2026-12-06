# Contributing to MedRestore Smart

## Scope and current state

MedRestore Smart is an educational 2D MedMNIST denoising project. The required architectures are DnCNN-lite and U-Net-lite; the reported metrics are MSE, PSNR and SSIM. The comparisons also include a Gaussian filter, a convolutional autoencoder and the noisy input. Flutter and the older MedVision segmentation experiment are outside this repository's scope.

The data audit, numerical tests, GPU training campaign and frozen test evaluation are complete. The [Spring Boot foundation](backend/README.md) and [design deliverables](docs/sprints/README.md) are available. The business endpoints, FastAPI service, model-serving bundles, notebook and frontend are pending. Existing checkpoints are awaiting serving approval. The benchmark is educational.

## Set up a development checkout

Use Python 3.12 and an isolated virtual environment. Install a PyTorch 2.6 build appropriate for your CPU or CUDA environment using the [official PyTorch installer](https://pytorch.org/get-started/previous-versions/), then install NumPy 2.2.4, SciPy 1.18.1, Pillow 11.3.0, scikit-image 0.25.2 and pytest 8.4.2. [`ai/requirements-smoke.txt`](ai/requirements-smoke.txt) records the CPU environment used for the initial smoke tests; it is not a universal CUDA installation recipe.

From the repository root:

```powershell
python -m pytest -q ai/tests
python -m tools.validate_contracts
```

The first command checks numerical primitives, model contracts and exact resume behavior. Two real-data tests skip until the official archive and audited manifest are placed in `data/`; with those files present, the executed local run passed all 10 tests. The second command checks local OpenAPI structure and example consistency; it is **not** a full OpenAPI standards validator.

## Data and evidence

Download the official [PneumoniaMNIST 64 × 64 archive](https://zenodo.org/records/10519652/files/pneumoniamnist_64.npz?download=1) into `data/pneumoniamnist_64.npz`. Its expected SHA-256 is `97c5a52c65a74f6c5b77a3d8b3bb8aba58276d5a1aaa3b0340d079e54f8e9756`. Before using the frozen campaign configuration, copy `docs/evidence/data/dataset-manifest.json` to `data/dataset-manifest.json` and verify the archive hash. The manifest retains the exact eight validation exclusions. Regenerating the manifest changes its `createdAt` and byte hash, so treat that as a new provenance record.

[`docs/evidence/`](docs/evidence/README.md) contains compact, exact copies of the executed summaries, declaration, freeze and figures. The large source archive, full test PNG/CSV archives, optimizer states and checkpoints are deliberately absent from Git. Ask the project owner for those local artifacts if work requires exact weights or per-image replay. Never substitute random or smoke weights for the evaluated checkpoints.

## Experiments and reports

Read [`docs/ML_EXPERIMENT_PROTOCOL.md`](docs/ML_EXPERIMENT_PROTOCOL.md) and [`docs/FINAL_EVALUATION_PROTOCOL.md`](docs/FINAL_EVALUATION_PROTOCOL.md) before changing the training or evaluation code. The latter is the historical pre-test protocol and should remain unchanged. The test has already been viewed; changes chosen after reviewing its scores are new experiments and need a separate, independent evaluation.

The report can be rebuilt from the committed evidence snapshots with ReportLab installed:

```powershell
python tools/build_scientific_report.py
```

Training scripts write to an explicit `--output` directory. Use a new run ID for new experiments and record device, package versions, seeds, settings and hashes. GPU training must explicitly select CUDA; do not silently fall back to CPU. Do not commit `data/`, `runs/`, `.venv/`, checkpoints, private keys or credentials.

## Changes and review

Keep source changes separate from claims of experimental results. Add a test when it checks a real behavioral risk, and update protocol or report text only for outcomes actually executed. For APIs, consult [`docs/API_CONTRACTS.md`](docs/API_CONTRACTS.md) and the versioned OpenAPI files. Submit a focused pull request describing what changed, how it was verified and any effect on the frozen experiment.
