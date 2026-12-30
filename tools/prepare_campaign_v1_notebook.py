"""Generate the unexecuted notebook for the first MedRestore campaign (64x64, 100 epochs).

The 2026-12-03 campaign was run by scripts, not by a notebook. This generator writes a
notebook that chains those same scripts. It writes only the .ipynb file, with no outputs.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "campaign-v1" / "MedRestore_v1_Campagne_100_epoques.ipynb"


def lines(text: str) -> list[str]:
    parts = text.strip("\n").split("\n")
    return [part + "\n" for part in parts[:-1]] + [parts[-1]]


def markdown(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": lines(text)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": lines(text)}


INTRO = """
# MedRestore — première campagne (64 × 64, 100 époques) : rejouer et régénérer l'article

**Ce notebook n'a pas été exécuté et ne contient aucun résultat.** La campagne `campaign-20261203-01` et l'article `MedRestore_Smart_Article_Scientifique.pdf` n'ont pas été produits par un notebook : l'entraînement a été lancé par `ai/training/pilot.py` puis `ai/training/campaign.py`, et le PDF par `tools/build_scientific_report.py`. Ce fichier a été assemblé le 17 décembre 2026 à partir de ces scripts, pour les rejouer dans l'ordre. Il ne remplace pas les résultats publiés.

## Ce qu'il fait

1. **Prépare un espace de reproduction** `runs/repro-v1/` (ignoré par Git) à partir de `runs/campaign-20261203-01/source-snapshot/`, en vérifiant les empreintes SHA-256 de `declaration.json`. Les sources actuelles de `ai/` ont changé depuis la campagne (`metrics.py`, `noise.py`, `pilot.py`, plus des fichiers v2) : seules les sources figées sont donc utilisées.
2. **Pilote** : seed 17, 20 époques, taux 1e-3, trois réseaux.
3. **Campagne** : essai du taux 3e-4, gel des taux sur validation, puis 3 seeds (17, 29, 43) × 3 réseaux, **100 époques maximum**, arrêt anticipé patience 15. Sur la RTX 2060 d'origine, les neuf runs ont duré environ 2 h 32 min (`docs/CAMPAIGN_RESULTS.md`).
4. **Rapport de campagne** sur validation, puis comparaison avec la campagne d'origine.
5. **Vérifie les preuves publiées** dans `docs/evidence/` (lecture seule) et **régénère le PDF** à partir d'elles.

## Ce qu'il ne fait pas

- **Il ne rejoue pas l'évaluation sur test.** Le test (624 sources, bruits 15/25/50) a déjà été lu le 4 décembre 2026. `tools/evaluate_test.py` est lié à l'empreinte du gel d'origine et refuse d'autres poids. Une nouvelle décision fondée sur le test serait une nouvelle expérience.
- Il ne modifie ni `runs/campaign-20261203-01/`, ni `runs/test-20261204-01/`, ni `docs/evidence/`, ni le manifeste de données.
- Un réentraînement ne redonnera pas forcément les mêmes poids : `docs/PILOT_PROTOCOL.md` précise que la reprise exacte n'est pas prouvée entre machines ou pilotes CUDA. La comparaison finale l'affiche sans conclure à une réussite.
- Tous les checkpoints restent `approvedForServing=false`. Aucune validation clinique.

## Environnement attendu

À lancer depuis le noyau du `.venv` de `MedRestore` (Python 3.12.0, PyTorch 2.6.0+cu124, CUDA 12.4, comme à l'origine) avec un GPU CUDA. Pour seulement vérifier les preuves et refaire le PDF, mettre `ENTRAINER = False` dans la première cellule de code. L'étape du PDF exige ReportLab, absent du `.venv` au 17 décembre 2026 (`%pip install reportlab`), et les polices Windows Georgia/Calibri.
"""

SETUP = """
import hashlib, json, os, platform, shutil, subprocess, sys
from datetime import datetime
from pathlib import Path

ENTRAINER = True  # False : ne pas réentraîner, seulement vérifier les preuves et régénérer le PDF

# Racine MedRestore : le dossier parent qui contient tools/build_scientific_report.py
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / 'tools' / 'build_scientific_report.py').is_file())
ORIGINAL = ROOT / 'runs' / 'campaign-20261203-01'
WORK = ROOT / 'runs' / 'repro-v1'
EXPECTED_FREEZE = '2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def run(args, cwd):
    # Affiche la sortie du script dans la cellule (un simple subprocess.run écrirait dans le terminal du noyau).
    env = {**os.environ, 'PYTHONPATH': str(WORK), 'PYTHONUTF8': '1'}
    process = subprocess.Popen([str(a) for a in args], cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    for line in process.stdout:
        print(line, end='', flush=True)
    if process.wait() != 0:
        raise subprocess.CalledProcessError(process.returncode, args)

print('Racine :', ROOT)
print('Python', platform.python_version(), '|', sys.executable)
if ENTRAINER:
    import torch
    assert torch.cuda.is_available(), 'GPU CUDA requis pour entraîner (mettre ENTRAINER = False pour ignorer)'
    print('PyTorch', torch.__version__, '| CUDA', torch.version.cuda, '|', torch.cuda.get_device_name(0))
    declaration = json.loads((ORIGINAL / 'declaration.json').read_text())
    for rel, expected in declaration['sourceHashes'].items():
        rel = rel.replace('\\\\', '/')
        source = ORIGINAL / 'source-snapshot' / rel
        assert sha(source) == expected, f'Source figée modifiée : {rel}'
        target = WORK / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copyfile(source, target)
    for name in ('pneumoniamnist_64.npz', 'dataset-manifest.json'):
        target = WORK / 'data' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copyfile(ROOT / 'data' / name, target)
    assert sha(WORK / 'data' / 'dataset-manifest.json') == declaration['manifestSha256'], 'Manifeste différent de celui de la campagne'
    print(f"{len(declaration['sourceHashes'])} sources figées vérifiées; espace de reproduction prêt :", WORK)
"""

PILOT = """
## Étape 1 — Pilote (seed 17, 20 époques, taux 1e-3)

Reprend l'essai de référence que `campaign.py` attend sous `runs/pilot-20261203-01/`. Une exécution déjà terminée n'est pas relancée; une exécution interrompue reprend à la dernière époque sauvegardée.
"""

PILOT_CODE = """
if ENTRAINER:
    pilot = WORK / 'runs' / 'pilot-20261203-01'
    if (pilot / 'models.json').exists():
        print('Pilote déjà terminé :', pilot)
    else:
        run([sys.executable, '-u', '-m', 'ai.training.pilot', '--output', pilot, '--device', 'cuda', '--epochs', '20'], cwd=WORK)
"""

CAMPAIGN = """
## Étape 2 — Campagne : taux 3e-4, gel des taux, 3 seeds × 3 réseaux, 100 époques maximum

`campaign.py` écrit `declaration.json` (qui doit rester identique à celle d'origine), essaie le taux 3e-4, fige `selection.json` sur la MSE de validation, puis entraîne chaque réseau depuis zéro aux seeds 17, 29 et 43 : 100 époques maximum, ReduceLROnPlateau, arrêt anticipé patience 15 et amélioration minimale 1e-6. Le test n'est pas lu. Un run terminé n'est pas relancé; relancer la cellule reprend après une interruption.
"""

CAMPAIGN_CODE = """
if ENTRAINER:
    campaign = WORK / 'runs' / 'campaign-20261203-01'
    run([sys.executable, '-u', '-m', 'ai.training.campaign', '--output', campaign], cwd=WORK)
    new_declaration = json.loads((campaign / 'declaration.json').read_text())
    print('Déclaration identique à celle d\\'origine :', new_declaration == json.loads((ORIGINAL / 'declaration.json').read_text()))
"""

REPORT = """
## Étape 3 — Rapport de validation et gel de sélection

`tools/report_campaign.py` vérifie les neuf checkpoints, l'appariement et les sources figées, puis écrit le résumé de validation et `final-freeze.json` dans l'espace de reproduction. Il ne lit pas le test.
"""

REPORT_CODE = """
if ENTRAINER:
    campaign = WORK / 'runs' / 'campaign-20261203-01'
    (WORK / 'tools').mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'tools' / 'report_campaign.py', WORK / 'tools' / 'report_campaign.py')
    run([sys.executable, 'tools/report_campaign.py', '--run', campaign], cwd=WORK)
"""

COMPARE = """
## Étape 4 — Comparaison avec la campagne d'origine (information, pas un verdict)

Affiche, pour chacun des neuf runs, les époques effectuées, la meilleure époque et la meilleure MSE de validation de l'origine et du réentraînement, ainsi que l'empreinte du gel. Une différence est attendue si le matériel ou le pilote CUDA diffèrent; elle ne signifie pas que les résultats publiés sont faux.
"""

COMPARE_CODE = """
if ENTRAINER:
    campaign = WORK / 'runs' / 'campaign-20261203-01'
    old = {(r['model'], r['seed']): r for r in json.loads((ORIGINAL / 'verified-checkpoints.json').read_text())}
    new = {(r['model'], r['seed']): r for r in json.loads((campaign / 'verified-checkpoints.json').read_text())}
    print(f"{'run':16} {'époques (orig → new)':22} {'meilleure (orig → new)':24} MSE validation (orig → new)")
    for key in sorted(old):
        o, n = old[key], new.get(key)
        if n is None:
            print(f'{key[0]:>12} s{key[1]:<3} absent du réentraînement')
            continue
        print(f"{key[0]:>12} s{key[1]:<3} {o['completedEpochs']:>4} → {n['completedEpochs']:<4}"
              f"        {o['bestEpoch']:>4} → {n['bestEpoch']:<4}"
              f"        {o['bestValidationMse']:.9f} → {n['bestValidationMse']:.9f}")
    print('Empreinte du gel identique à celle publiée :', sha(campaign / 'final-freeze.json') == EXPECTED_FREEZE)
"""

TEST = """
## Évaluation sur test — volontairement non rejouée

Le test a été lu une fois, le 4 décembre 2026, sur les poids gelés (28 080 lignes, `runs/test-20261204-01/`). `tools/evaluate_test.py` exige l'empreinte de gel `2099a251…` : un réentraînement, même fidèle, donnerait des poids différents et le script refuserait de s'exécuter. Les résultats publiés sont donc lus dans `docs/evidence/` à l'étape suivante.
"""

EVIDENCE = """
## Étape 5 — Vérification des preuves publiées (lecture seule)

Compare les fichiers de `docs/evidence/` aux dossiers d'exécution d'origine (`runs/`) et contrôle les invariants utilisés par le générateur du PDF.
"""

EVIDENCE_CODE = """
import filecmp
evidence = ROOT / 'docs' / 'evidence'
pairs = [(ORIGINAL / n, evidence / 'campaign' / n) for n in ('status.json', 'final-freeze.json', 'validation-aggregate.json', 'verified-checkpoints.json')]
test_run = ROOT / 'runs' / 'test-20261204-01'
pairs += [(test_run / n, evidence / 'test' / n) for n in ('status.json', 'declaration.json', 'test-summary.json', 'paired-differences.json', 'latency.json', 'archives.json')]
for source, snapshot in pairs:
    if not source.exists():
        print('absent de runs/ (non comparé) :', source.relative_to(ROOT))
    else:
        print(('identique ' if filecmp.cmp(source, snapshot, shallow=False) else 'DIFFÉRENT '), snapshot.relative_to(ROOT))
freeze = json.loads((evidence / 'campaign' / 'final-freeze.json').read_text())
checks = json.loads((evidence / 'campaign' / 'verified-checkpoints.json').read_text())
test_status = json.loads((evidence / 'test' / 'status.json').read_text())
print('Empreinte du gel publié :', sha(evidence / 'campaign' / 'final-freeze.json') == EXPECTED_FREEZE)
print('Runs longs :', len(checks), '| époques :', sorted({c['completedEpochs'] for c in checks}), '| architecture recommandée :', freeze['recommendedArchitecture'])
print('Test : complete =', test_status['complete'], '| lignes =', test_status['metricRows'], '| approvedForServing =', test_status['approvedForServing'])
"""

PDF = """
## Étape 6 — Régénérer le PDF

`tools/build_scientific_report.py` ne fait ni entraînement ni inférence : il lit les instantanés de `docs/evidence/` et écrit `output/pdf/MedRestore_Smart_Article_Scientifique.pdf`. Il remplace ce fichier; la version existante est d'abord copiée à côté sous un nom daté. Nécessite ReportLab et les polices Windows.
"""

PDF_CODE = """
try:
    import reportlab
except ImportError as error:
    raise ImportError("ReportLab n'est pas installé dans ce noyau : exécuter `%pip install reportlab` dans une cellule, puis relancer celle-ci") from error
pdf = ROOT / 'output' / 'pdf' / 'MedRestore_Smart_Article_Scientifique.pdf'
if pdf.exists():
    backup = pdf.with_name(f"{pdf.stem}.avant-notebook-{datetime.now():%Y%m%d-%H%M%S}.pdf")
    shutil.copy2(pdf, backup)
    print('Copie de sécurité :', backup.name)
run([sys.executable, str(ROOT / 'tools' / 'build_scientific_report.py')], cwd=ROOT)
print('PDF écrit :', pdf, '|', pdf.stat().st_size, 'octets')
"""


def notebook() -> dict:
    cells = [
        markdown(INTRO),
        code(SETUP),
        markdown(PILOT),
        code(PILOT_CODE),
        markdown(CAMPAIGN),
        code(CAMPAIGN_CODE),
        markdown(REPORT),
        code(REPORT_CODE),
        markdown(COMPARE),
        code(COMPARE_CODE),
        markdown(TEST),
        markdown(EVIDENCE),
        code(EVIDENCE_CODE),
        markdown(PDF),
        code(PDF_CODE),
    ]
    return {"cells": cells,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 5}


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(notebook(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Notebook écrit :", OUT)


if __name__ == "__main__":
    main()
