# Pilote à budget fixe — 3 décembre 2026

Le pilote `runs/pilot-20261203-01/` utilise uniquement le train et la validation de PneumoniaMNIST 64×64, avec les huit exclusions de validation déjà décrites dans `DATA_AUDIT.md`. Il entraîne les trois réseaux depuis zéro et sélectionne leurs checkpoints sur validation, avant une comparaison des sorties PNG sur cette même validation. Cette étape prépare la recherche finale; elle ne constitue pas une évaluation indépendante.

## Budget fixé avant le lancement

- Réseaux : autoencodeur sans skips, DnCNN-lite et U-Net-lite, architectures décrites dans `ML_EXPERIMENT_PROTOCOL.md`.
- Train : 4 708 sources, bruits 15/25 alternés par source/époque; validation : 516 sources × 2 niveaux de bruit fixes.
- Seed 17, 20 époques par réseau, batch 64, Adam à 1e-3, clipping global à 1, calcul float32 sans augmentation.
- ReduceLROnPlateau sur MSE validation, facteur 0,5/patience 5/minimum 1e-6. Le compteur de stagnation est sauvegardé mais ne réduit pas le budget fixe du pilote.
- Choix du meilleur checkpoint par MSE de restauration avant quantification; une égalité garde le plus ancien. Évaluation des métriques après un export PNG en mémoire et son décodage.
- Filtre gaussien : sigma du filtre parmi 0,5/1/1,5 pixel, mode reflect et truncate 4, choisi sur MSE validation. Le score de l'entrée bruitée est conservé comme point de départ.
- Aucun tuning par le test, aucun entraînement au bruit 50, aucun modèle approuvé pour le service à l'issue du pilote.

## Exécution et reprise

Le CPU reste utilisable avec le `.venv` local :

```powershell
.\.venv\Scripts\python.exe -m ai.training.pilot --output runs\pilot-cpu-01 --device cpu --epochs 20
```

L'exécution GPU utilise l'interpréteur CUDA déjà installé dans `../medvision/.venv-seg/`, en ajoutant les paquets numériques installés sous `.venv/Lib/site-packages` au chemin d'import. Aucune logique, donnée ou poids de segmentation n'est utilisé par le pilote. Ce montage économise la duplication des bibliothèques CUDA mais ne constitue pas un environnement isolé; les chemins et versions effectifs sont enregistrés avec le rapport.

```powershell
..\medvision\.venv-seg\Scripts\python.exe -u -c "import sys,pathlib,runpy; sys.path.insert(0,str(pathlib.Path('.venv/Lib/site-packages').resolve())); sys.argv=['pilot','--output','runs/pilot-20261203-01','--device','cuda','--epochs','20']; runpy.run_module('ai.training.pilot',run_name='__main__')"
```

Relancer la même commande après interruption reprend à la dernière époque sauvegardée. Chaque `last.pt` contient modèle, optimiseur, scheduler, historique, meilleur score, compteur, RNG Python/NumPy/torch/CUDA et générateur de shuffle. Une époque incomplète est rejouée. Seuls les fichiers de reprise locaux créés par ce programme sont chargés avec `weights_only=False`. Les fichiers `best-UNAPPROVED.pt` ne contiennent que les paramètres du réseau. Les écritures sont remplacées après sauvegarde temporaire; un changement de configuration ou de sources Python refuse la reprise dans le même dossier.

Le test `test_resume.py` simule une interruption et vérifie l'égalité exacte entre les poids et les MSE obtenus après reprise et ceux d'une exécution continue sur CPU. Il ne prouve pas une reproductibilité bit à bit entre machines ou pilotes CUDA.

## Fichiers attendus à la fin

Configuration et hashes des sources, matériel, environnements observés, checkpoints non approuvés, historiques, essais du filtre, métriques par paire et par bruit, courbes CSV/PNG, exemples visuels de validation fixes et résumé des résultats. Les fichiers générés restent sous `runs/`, ignoré par Git. Le rapport de synthèse sera ajouté aux documents uniquement après la fin réelle du calcul.
