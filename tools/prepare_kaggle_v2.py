"""Merge the original v2 transfer with a later, verified Drive campaign snapshot."""

from __future__ import annotations

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/kaggle-v2"
TRANSFER = ROOT / "output/colab-v2/MedRestore_v2_transfer.zip"
CAMPAIGN_PREFIX = "MedRestore_campaign_v2/"
DESTINATION_PREFIX = "runs/campaign-256-v2/"


def cell(source: str, *, markdown: bool = False) -> dict:
    value = {"cell_type": "markdown" if markdown else "code", "metadata": {},
             "source": source.splitlines(keepends=True)}
    if not markdown:
        value.update(execution_count=None, outputs=[])
    return value


def notebook() -> dict:
    cells = [
        cell("# MedRestore v2 — reprise sur Kaggle privé\n\n"
             "Attacher le Dataset privé contenant `MedRestore_v2_Kaggle_bundle.zip`, choisir un GPU, puis lancer **Save & Run All**. "
             "Chaque version entraîne au plus 120 époques d'un modèle et sauvegarde son dossier `campaign-256-v2`. "
             "Pour la version suivante, attacher la **sortie de la version précédente** comme entrée et relancer. "
             "Le test σ=75 n'est jamais exécuté par ce notebook.\n\n"
             "**Internet doit être activé** (options de session) : la deuxième cellule installe les versions NumPy/SciPy/Pillow/scikit-image "
             "de la campagne, car l'image Kaggle fournit d'autres versions et le contrôle `Pillow` du jeu de données audité les refuse.\n", markdown=True),
        cell("from pathlib import Path\n"
             "import hashlib, json, shutil, subprocess, sys\n"
             "import torch\n"
             "assert torch.cuda.is_available(), 'GPU CUDA requis : activer GPU dans les paramètres du notebook'\n"
             "print('GPU:', torch.cuda.get_device_name(0), 'PyTorch:', torch.__version__)\n"
             "inputs = Path('/kaggle/input')\n"
             "sources = [p.parents[1] for p in inputs.rglob('tools/kaggle_segment_v2.py') "
             "if (p.parents[1]/'data/pneumoniamnist_224.npz').is_file()]\n"
             "assert len(sources) == 1, f'Attacher exactement un Dataset MedRestore v2 extrait : {sources}'\n"
             "source = sources[0]\n"
             "expected = json.loads((source/'runs/campaign-256-v2/declaration.json').read_text())\n"
             "def progress(folder):\n"
             "    if not folder.is_dir(): return (-1, -1)\n"
             "    try:\n"
             "        if json.loads((folder/'declaration.json').read_text()) != expected: return (-1, -1)\n"
             "        milestones = sum((folder/f'seed{s}/models-{stage}.json').is_file() "
             "for s in (17, 29, 43) for stage in (150, 200))\n"
             "        epochs = sum(len(json.loads(p.read_text())) for p in folder.glob('seed*/**/history.json'))\n"
             "        return (milestones, epochs)\n"
             "    except (ValueError, OSError): return (-1, -1)\n"
             "candidates = [p.parent for p in inputs.rglob('declaration.json') "
             "if p.parent.name == 'campaign-256-v2']\n"
             "assert candidates, 'Aucun checkpoint de campagne trouvé'\n"
             "latest = max(candidates, key=progress)\n"
             "assert progress(latest) >= (0, 0)\n"
             "output = Path('/kaggle/working/campaign-256-v2')\n"
             "assert not output.exists(), 'Utiliser une session Kaggle propre pour Save & Run All'\n"
             "shutil.copytree(latest, output)\n"
             "print('Reprise depuis :', latest, 'progression :', progress(latest))\n"),
        cell("# Environnement numérique figé de la campagne (identique au notebook Colab). Nécessite Internet.\n"
             "pins = {'numpy': '2.2.4', 'scipy': '1.18.1', 'Pillow': '11.3.0', 'scikit-image': '0.25.2'}\n"
             "subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', *[f'{n}=={v}' for n, v in pins.items()]], check=True)\n"
             "# Contrôle dans un interpréteur neuf : le noyau a déjà chargé l'ancien NumPy via torch.\n"
             "probe = \"import importlib.metadata as m, json; print(json.dumps({n: m.version(n) for n in ('numpy', 'scipy', 'Pillow', 'scikit-image')}))\"\n"
             "installed = json.loads(subprocess.run([sys.executable, '-c', probe], capture_output=True, text=True, check=True).stdout)\n"
             "assert installed == pins, f'Versions installées différentes de la campagne : {installed}'\n"
             "print('Environnement figé :', installed)\n"),
        cell("command = [sys.executable, '-u', '-m', 'tools.kaggle_segment_v2', "
             "'--archive', str(source/'data/pneumoniamnist_224.npz'), "
             "'--manifest', str(source/'data/dataset-manifest-256-v2.json'), "
             "'--output', str(output), '--batch-size', '24', '--max-epochs', '120']\n"
             "subprocess.run(command, cwd=source, check=True)\n"
             "status = json.loads((output/'status.json').read_text())\n"
             "assert status['testEvaluated'] is False\n"
             "print('État sauvegardé :', status)\n"
             "print('Attacher cette version du notebook comme entrée du prochain Save & Run All.')\n"),
    ]
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drive-zip", type=Path, required=True)
    args = parser.parse_args()
    if not TRANSFER.is_file() or not args.drive_zip.is_file():
        raise FileNotFoundError("Original transfer or downloaded Drive campaign is missing")
    expected_transfer = (TRANSFER.parent / "MedRestore_v2_transfer.sha256").read_text().split()[0]
    if digest_file(TRANSFER) != expected_transfer:
        raise ValueError("Original transfer SHA-256 mismatch")
    with zipfile.ZipFile(TRANSFER) as transfer, zipfile.ZipFile(args.drive_zip) as drive:
        if transfer.testzip() or drive.testzip():
            raise ValueError("Corrupted input ZIP")
        declaration = json.loads(drive.read(CAMPAIGN_PREFIX + "declaration.json"))
        if declaration["schemaVersion"] != "campaign-256-v2" or declaration["batchSize"] != 24:
            raise ValueError("Unexpected campaign declaration")
        if digest_bytes(transfer.read("data/pneumoniamnist_224.npz")) != declaration["sourceArchiveSha256"]:
            raise ValueError("Dataset hash mismatch")
        if digest_bytes(transfer.read("data/dataset-manifest-256-v2.json")) != declaration["manifestSha256"]:
            raise ValueError("Manifest hash mismatch")
        for relative, expected in declaration["sourceHashes"].items():
            if digest_bytes(transfer.read(relative)) != expected:
                raise ValueError(f"Frozen source differs in original transfer: {relative}")
            if digest_bytes(drive.read(CAMPAIGN_PREFIX + "source-snapshot/" + relative)) != expected:
                raise ValueError(f"Frozen source differs in Drive snapshot: {relative}")
        status = json.loads(drive.read(CAMPAIGN_PREFIX + "status.json"))
        if status.get("testEvaluated") or status.get("complete"):
            raise ValueError("Expected an unfinished, test-free campaign snapshot")
        epochs = {}
        for name in ("autoencoder", "dncnn", "unet"):
            history = json.loads(drive.read(CAMPAIGN_PREFIX + f"seed17/{name}/history.json"))
            epochs[name] = len(history)
            if [row["epoch"] for row in history] != list(range(1, len(history) + 1)):
                raise ValueError(f"Non-contiguous history: {name}")
            if not drive.getinfo(CAMPAIGN_PREFIX + f"seed17/{name}/last.pt").file_size:
                raise ValueError(f"Empty checkpoint: {name}")
        if epochs["autoencoder"] != 150 or epochs["dncnn"] != 150 or not 1 <= epochs["unet"] < 150:
            raise ValueError(f"Unexpected checkpoint epochs: {epochs}")
        OUT.mkdir(parents=True, exist_ok=True)
        bundle = OUT / "MedRestore_v2_Kaggle_bundle.zip"
        with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as target:
            for name in transfer.namelist():
                if not name.startswith(DESTINATION_PREFIX):
                    target.writestr(name, transfer.read(name))
            target.write(ROOT / "tools/kaggle_segment_v2.py", "tools/kaggle_segment_v2.py")
            for name in drive.namelist():
                if name.startswith(CAMPAIGN_PREFIX) and not name.endswith("/"):
                    target.writestr(DESTINATION_PREFIX + name[len(CAMPAIGN_PREFIX):], drive.read(name))
        with zipfile.ZipFile(bundle) as check:
            if check.testzip():
                raise ValueError("Output bundle failed ZIP integrity check")
            if len(check.namelist()) != len(set(check.namelist())):
                raise ValueError("Duplicate output paths")
        manifest = {"schemaVersion": "kaggle-v2-transfer-1", "driveZipSha256": digest_file(args.drive_zip),
                    "originalTransferSha256": expected_transfer, "bundleSha256": digest_file(bundle),
                    "bundleBytes": bundle.stat().st_size, "checkpointEpochs": epochs,
                    "campaignStatus": status, "testEvaluated": False}
        (OUT / "bundle-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (OUT / "MedRestore_v2_Kaggle_resume.ipynb").write_text(
            json.dumps(notebook(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
