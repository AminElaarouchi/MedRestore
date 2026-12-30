"""Package the frozen v2 sources, data, and saved campaign for Colab resume."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/colab-v2"
ZIP = OUT / "MedRestore_v2_transfer.zip"
NOTEBOOK = OUT / "MedRestore_v2_Colab_resume.ipynb"
CAMPAIGN = ROOT / "runs/campaign-256-v2"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def cell(source: str, *, markdown: bool = False) -> dict:
    value = {"cell_type": "markdown" if markdown else "code", "metadata": {}, "source": source.splitlines(keepends=True)}
    if not markdown:
        value.update(execution_count=None, outputs=[])
    return value


def notebook(bundle_sha: str, checkpoint_epoch: int) -> dict:
    cells = [
        cell("# MedRestore v2 — reprise sur Colab\n\n"
             f"Paquet préparé depuis le checkpoint DnCNN graine 17, époque {checkpoint_epoch}. "
             "Sélectionnez **GPU** dans *Exécution > Modifier le type d'exécution*. "
             "Exécutez les cellules dans l'ordre. Les checkpoints sont écrits sur Drive à chaque époque ; "
             "après une coupure, ouvrez une nouvelle session GPU et relancez les cellules. "
             "Le test σ=75 reste réservé à la dernière cellule, après le gel de la validation.\n", markdown=True),
        cell("from google.colab import drive\n"
             "drive.mount('/content/drive')\n"),
        cell("from pathlib import Path\n"
             "import hashlib, json, shutil, zipfile\n"
             "bundle = Path('/content/drive/MyDrive/MedRestore_v2_transfer.zip')\n"
             "assert bundle.is_file(), f'Paquet absent : {bundle}'\n"
             "def sha256(path):\n"
             "    h = hashlib.sha256()\n"
             "    with open(path, 'rb') as f:\n"
             "        for block in iter(lambda: f.read(1024 * 1024), b''):\n"
             "            h.update(block)\n"
             "    return h.hexdigest()\n"
             f"assert sha256(bundle) == '{bundle_sha}', 'Paquet corrompu ou remplacé'\n"
             "root = Path('/content/MedRestore')\n"
             "root.mkdir(exist_ok=True)\n"
             "campaign_link = root/'runs/campaign-256-v2'\n"
             "if campaign_link.is_symlink():\n"
             "    campaign_link.unlink()  # ne jamais extraire le ZIP sur les checkpoints Drive\n"
             "with zipfile.ZipFile(bundle) as z:\n"
             "    bad = z.testzip()\n"
             "    assert bad is None, f'Entrée ZIP corrompue : {bad}'\n"
             "    z.extractall(root)\n"
             "print('Paquet vérifié et extrait')\n"),
        cell("%pip install -q 'numpy==2.2.4' 'scipy==1.18.1' 'Pillow==11.3.0' 'scikit-image==0.25.2'\n"
             "import torch\n"
             "assert torch.cuda.is_available(), 'Aucun GPU CUDA : choisir le runtime GPU'\n"
             "print('GPU :', torch.cuda.get_device_name(0), 'Torch :', torch.__version__)\n"),
        cell("import sys\n"
             "sys.path.insert(0, str(root))\n"
             "declaration = json.loads((root/'runs/campaign-256-v2/declaration.json').read_text())\n"
             "assert sha256(root/'data/pneumoniamnist_224.npz') == declaration['sourceArchiveSha256']\n"
             "assert sha256(root/'data/dataset-manifest-256-v2.json') == declaration['manifestSha256']\n"
             "for relative, expected in declaration['sourceHashes'].items():\n"
             "    assert sha256(root/relative) == expected, f'Source modifiée : {relative}'\n"
             "    assert sha256(root/'runs/campaign-256-v2/source-snapshot'/relative) == expected\n"
             "state = torch.load(root/'runs/campaign-256-v2/seed17/dncnn/last.pt', map_location='cpu', weights_only=False)\n"
             "assert state['config']['batchSize'] == 24 and state['epoch'] >= 10\n"
             "print('Sources, données et checkpoint vérifiés ; époque DnCNN :', state['epoch'])\n"),
        cell("drive_campaign = Path('/content/drive/MyDrive/MedRestore_campaign_v2')\n"
             "local_campaign = root/'runs/campaign-256-v2'\n"
             "if not drive_campaign.exists():\n"
             "    shutil.copytree(local_campaign, drive_campaign)\n"
             "assert (drive_campaign/'declaration.json').read_bytes() == (local_campaign/'declaration.json').read_bytes()\n"
             "assert (drive_campaign/'seed17/dncnn/last.pt').is_file()\n"
             "shutil.rmtree(local_campaign)  # copie extraite ; la version persistante est sur Drive\n"
             "local_campaign.symlink_to(drive_campaign, target_is_directory=True)\n"
             "print('Checkpoints persistants sur :', drive_campaign)\n"
             "print('État :', json.loads((drive_campaign/'status.json').read_text()))\n"),
        cell("import subprocess\n"
             "subprocess.run([sys.executable, '-m', 'ai.training.campaign_v2', '--probe-only', '--batch-size', '24'], cwd=root, check=True)\n"
             "print('Le batch 24 tient sur ce GPU')\n"),
        cell("# Cette cellule entraîne jusqu'au prochain arrêt Colab ou à la fin de la campagne.\n"
             "# Relancer les cellules précédentes dans une nouvelle session pour continuer.\n"
             "subprocess.run([sys.executable, '-u', '-m', 'ai.training.campaign_v2', '--batch-size', '24'], cwd=root, check=True)\n"),
        cell("# À exécuter seulement quand la cellule d'entraînement s'est terminée normalement.\n"
             "status = json.loads((drive_campaign/'status.json').read_text())\n"
             "assert status == {'stage': 200, 'complete': True, 'testEvaluated': False}\n"
             "subprocess.run([sys.executable, '-u', '-m', 'tools.freeze_v2'], cwd=root, check=True)\n"
             "print('Sélection gelée ; bruit 75 encore non évalué')\n"),
        cell("# Évaluation exploratoire finale après le gel de validation.\n"
             "assert (drive_campaign/'final-freeze.json').is_file()\n"
             "subprocess.run([sys.executable, '-u', '-m', 'tools.evaluate_test_v2', '--batch-size', '24'], cwd=root, check=True)\n"
             "print('Évaluation finale enregistrée sur Drive')\n"),
    ]
    return {"cells": cells, "metadata": {"colab": {"provenance": []}, "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}


def main() -> None:
    if not CAMPAIGN.is_dir():
        raise FileNotFoundError(CAMPAIGN)
    state = torch.load(CAMPAIGN / "seed17/dncnn/last.pt", map_location="cpu", weights_only=False)
    epoch = state["epoch"]
    if epoch < 1 or len(state["history"]) != epoch:
        raise ValueError("Invalid DnCNN resume checkpoint")
    declaration = json.loads((CAMPAIGN / "declaration.json").read_text(encoding="utf-8"))
    included = [*sorted((ROOT / "ai").rglob("*.py")), *sorted((ROOT / "tools").glob("*.py")),
                ROOT / "data/pneumoniamnist_224.npz", ROOT / "data/dataset-manifest-256-v2.json"]
    included.extend(path for path in sorted(CAMPAIGN.rglob("*")) if path.is_file() and
                    path.suffix not in {".log", ".tmp"} and path.name not in
                    {"process-id.txt", "watcher-pid.txt", "launch-history.txt"})
    for relative, expected in declaration["sourceHashes"].items():
        if digest(ROOT / relative) != expected or digest(CAMPAIGN / "source-snapshot" / relative) != expected:
            raise ValueError(f"Frozen source mismatch: {relative}")
    if digest(ROOT / "data/pneumoniamnist_224.npz") != declaration["sourceArchiveSha256"]:
        raise ValueError("Archive mismatch")
    if digest(ROOT / "data/dataset-manifest-256-v2.json") != declaration["manifestSha256"]:
        raise ValueError("Manifest mismatch")
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as target:
        for path in included:
            target.write(path, path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(ZIP) as source:
        if source.testzip() is not None:
            raise ValueError("ZIP verification failed")
    sha = digest(ZIP)
    NOTEBOOK.write_text(json.dumps(notebook(sha, epoch), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (OUT / "MedRestore_v2_transfer.sha256").write_text(f"{sha}  {ZIP.name}\n", encoding="utf-8")
    print(json.dumps({"checkpointEpoch": epoch, "files": len(included), "bundleBytes": ZIP.stat().st_size,
                      "bundleSha256": sha, "bundle": str(ZIP), "notebook": str(NOTEBOOK)}, indent=2))


if __name__ == "__main__":
    main()
