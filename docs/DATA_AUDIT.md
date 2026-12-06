# Audit exécuté de PneumoniaMNIST 64×64

Date : 3 décembre 2026. Commande : `python tools/audit_dataset.py` depuis `MedRestore/`. Le script et l'archive téléchargée sont distincts : `tools/audit_dataset.py` est versionnable; `data/pneumoniamnist_64.npz` et `data/dataset-manifest.json` sont locaux et ignorés par Git.

## Source et intégrité

- Archive : [`pneumoniamnist_64.npz`](https://zenodo.org/records/10519652/files/pneumoniamnist_64.npz?download=1), 20 606 998 octets.
- MD5 calculé : `8f4eceb4ccffa70c672198ea285246c6`, identique au [MD5 publié par MedMNIST](https://github.com/MedMNIST/MedMNIST/blob/main/medmnist/info.py).
- SHA-256 calculé : `97c5a52c65a74f6c5b77a3d8b3bb8aba58276d5a1aaa3b0340d079e54f8e9756`.
- Licence indiquée par le projet source : CC BY 4.0. Les éventuelles obligations de citation de la source primaire restent à examiner pour le rapport final.

## Structure et doublons exacts

| Partition officielle | Forme des images | Images conservées pour l'expérience | Exclusions |
|---|---:|---:|---:|
| Train | 4 708 × 64 × 64, uint8 | 4 708 | 0 |
| Validation | 524 × 64 × 64, uint8 | 516 | 8 |
| Test | 624 × 64 × 64, uint8 | 624 | 0 |

L'audit a détecté **27 groupes de doublons exacts**, dont **8 traversent des partitions**. Les huit images de validation aux indices source `61, 105, 172, 236, 244, 253, 302, 473` ont exactement les mêmes octets de pixels qu'au moins une image du train. La règle figée est de conserver le train et d'exclure d'une partition ultérieure toute image dont le hash de pixels figure dans une partition antérieure. Aucun doublon exact test/train ou test/validation n'a été constaté. Les doublons internes au train restent présents et sont consignés dans le manifeste.

L'audit porte sur l'égalité exacte des pixels. Il ne prouve ni absence de quasi-doublons ni indépendance entre patients; aucun identifiant patient n'a été vérifié. Les étiquettes de classification ne serviront pas de cibles de débruitage. Aucun PSNR, SSIM, MSE expérimental ou checkpoint n'a été produit.
