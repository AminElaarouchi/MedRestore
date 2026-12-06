# Exécution courte du 3 décembre 2026

Le pipeline DnCNN/U-Net a été exécuté sur CPU, avec un seul thread, seed 17, une époque, batch 16 et Adam à 1e-3. Il a utilisé les 64 premières images train et les 16 premières images de validation conservées, chacune aux bruits 15 et 25. Aucun pixel test n'a servi à l'entraînement ou aux métriques de ce run. Ce petit sous-ensemble valide le fonctionnement du pipeline; il ne sert pas à sélectionner une architecture ni à annoncer une performance finale.

## Commandes et résultats réels

Depuis la racine MedRestore, sous PowerShell :

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s ai\tests -v
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ai.training.smoke --output runs\smoke-20261203-01
```

Les **8 tests passent**, sans skip dans cet environnement : SSIM sur constantes analytiques, bruit déterministe, quantification, MSE/PSNR, prétraitement PNG, exclusions des données réelles, rejet d'une empreinte d'archive modifiée, formes et gradients des réseaux. `pip check` ne signale aucune dépendance cassée. Les deux passes d'entraînement ont terminé avec des pertes finies et des rapports enregistrés.

| Architecture | Paramètres | MSE validation avant quantification | MSE moyenne PNG | PSNR moyen PNG (dB) | SSIM moyen PNG |
|---|---:|---:|---:|---:|---:|
| DnCNN-lite | 65 569 | 0,00877864 | 0,00889057 | 20,77557 | 0,52262 |
| U-Net-lite | 487 009 | 0,03134495 | 0,03103406 | 15,63463 | 0,31560 |

Ces valeurs sont celles du **contrôle court sur 32 paires de validation**, après quatre mises à jour par réseau. Elles ne constituent pas une comparaison finale. Les métriques PNG utilisent un export PNG en mémoire suivi du décodage et la configuration `metrics-v1`. Le bruit d'entrée et les indices sont communs aux deux réseaux.

## Artefacts et environnement

Les fichiers locaux `runs/smoke-20261203-01/report.json` et `environment-freeze.txt` contiennent les métriques par paire, les pertes par batch et les dépendances observées. Les poids portent explicitement `smoke-UNAPPROVED` et ne peuvent pas être promus comme modèles de démonstration.

- SHA-256 DnCNN : `97654119d61b3211cec4f4fbee94b98d600de92668bcc9da726bf753b39f56dc`.
- SHA-256 U-Net : `70a7bd1cc3c90e49d5cec166e578186ef56ff077d98277dd6870c9e004dff515`.
- SHA-256 du manifeste utilisé : `8f95a45906943706b9261768661b7b13369acdfd8ff1b06806b00b4bb1c54583`.

Environnement réellement utilisé : Python 3.12.0, PyTorch 2.6.0+cpu, NumPy 2.2.4, SciPy 1.18.1, Pillow 11.3.0, scikit-image 0.25.2 et pytest 8.4.2. Le `.venv` hérite des paquets système pour économiser l'espace disque; il ne constitue donc pas encore un environnement complètement isolé et verrouillé. Le paquet `medmnist` n'est pas requis par le chargeur actuel, qui lit directement l'archive officielle vérifiée avec NumPy. Ce choix évite ses dépendances de classification inutilisées et ne change ni les images ni les partitions.

L'erreur TLS précédente a été résolue en ajoutant les certificats du magasin Windows à un bundle local sous `.venv/`, puis en utilisant `pip --cert`. La vérification TLS est restée active. CUDA n'est pas disponible dans cet interpréteur CPU; le GPU précédemment constaté n'a pas été utilisé.

La suite est le pilote à budget égal des quatre algorithmes sur tout le train et la validation effective, avec scripts de reprise, paramètres figés et courbes. Le script de contrôle court ne remplace pas ces scripts d'entraînement final.
