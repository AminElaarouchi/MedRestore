# MedRestore 256 × 256 : résultats de validation

**Statut : campagne d'entraînement terminée et gelée sur validation.** Aucun modèle n'est approuvé pour le service. Ces résultats n'ont aucune valeur de validation clinique.

> **Mise à jour du 30 décembre 2026 :** le test à sigma 75 a été évalué après la rédaction de ce rapport (U-Net à 200 époques : 30,41 dB, SSIM 0,847 ; évaluation exploratoire). Les mentions « test non évalué » ci-dessous décrivent l'état au 29 décembre. Voir l'article `output/pdf/MedRestore_Smart_Article_Scientifique_v2.pdf`.

Protocole : [EXPERIMENT_V2_PROTOCOL.md](EXPERIMENT_V2_PROTOCOL.md). Date du rapport : 29 décembre 2026.

## 1. Résumé

Sur les images de validation, U-Net-lite obtient la plus faible erreur parmi les trois réseaux et le filtre gaussien. Le gel retient **U-Net à 200 époques**. Prolonger l'entraînement de 150 à 200 époques n'apporte qu'un gain marginal.

## 2. Données et plan d'expérience

- Source : PneumoniaMNIST 224 × 224, agrandie en 256 × 256 (bilinéaire). L'agrandissement n'ajoute aucun détail.
- Entraînement : 4 708 images. Validation : 516 images (524 officielles, moins 8 doublons exacts exclus).
- Bruit gaussien synthétique, sigma = 10, 15, 25, 35 et 50 (échelle 0–255). Chaque score global porte sur 2 580 images bruitées.
- Trois réseaux, trois seeds (17, 29, 43), jalons à 150 et 200 époques, sans arrêt anticipé. Batch 24.

## 3. Résultats globaux à 200 époques

Moyennes sur les trois seeds, calculées sur les PNG exportés. MSE plus basse, PSNR et SSIM plus hauts : meilleur.

| Méthode | Paramètres | MSE (× 10⁻⁴) | PSNR (dB) | SSIM |
|---|---:|---:|---:|---:|
| Entrée bruitée | — | 134,20 | 21,01 | 0,2844 |
| Filtre gaussien (1,5 px) | — | 7,00 | 32,80 | 0,8241 |
| DnCNN-lite | 65 569 | 4,31 | 34,62 | 0,8942 |
| Autoencodeur | 106 465 | 3,56 | 35,34 | 0,9113 |
| **U-Net-lite** | 487 009 | **2,96** | **36,10** | **0,9247** |

U-Net réduit la MSE d'environ 58 % par rapport au filtre gaussien (+3,30 dB de PSNR). Il devance l'autoencodeur de 0,76 dB et DnCNN de 1,48 dB, avec environ 4,6 fois et 7,4 fois plus de paramètres.

## 4. PSNR (dB) par niveau de bruit, à 200 époques

| Méthode | σ = 10 | σ = 15 | σ = 25 | σ = 35 | σ = 50 |
|---|---:|---:|---:|---:|---:|
| Entrée bruitée | 28,14 | 24,63 | 20,24 | 17,43 | 14,62 |
| Filtre gaussien | 36,88 | 35,50 | 32,88 | 30,68 | 28,08 |
| DnCNN-lite | 38,35 | 36,63 | 34,34 | 32,77 | 31,00 |
| Autoencodeur | 38,72 | 37,23 | 35,11 | 33,63 | 32,00 |
| **U-Net-lite** | **39,56** | **37,91** | **35,80** | **34,39** | **32,84** |

Le classement des trois réseaux est le même à chaque niveau de bruit.

## 5. Comparaison 150 / 200 époques

| Modèle | MSE à 150 (× 10⁻⁴) | MSE à 200 (× 10⁻⁴) | Écart-type entre seeds à 200 (× 10⁻⁴) | Gain de PSNR | Durée moyenne des 50 époques ajoutées (Tesla T4) |
|---|---:|---:|---:|---:|---:|
| U-Net-lite | 2,97 | 2,96 | 0,020 | +0,01 dB | 2,37 h |
| Autoencodeur | 3,59 | 3,56 | 0,040 | +0,04 dB | 1,97 h |
| DnCNN-lite | 4,31 | 4,31 | 0,015 | < 0,01 dB | 1,67 h |

Les 50 époques supplémentaires représentent environ 18 h de calcul sur les 71 h d'époques enregistrées, pour moins de 1 % de gain sur la MSE.

## 6. Exécution

La campagne a utilisé deux machines :

| Portion | Matériel | Logiciels |
|---|---|---|
| Seed 17 : autoencodeur, époques 1–150 ; DnCNN, époques 1–10 | RTX 2060 (local) | Python 3.12.0, PyTorch 2.6.0 |
| Tout le reste | Tesla T4 (Kaggle) | Python 3.13.16, PyTorch 2.11.0 |

Les enregistrements des deux machines indiquent les mêmes versions de NumPy, SciPy, Pillow et scikit-image. Côté Kaggle, le fichier `runtime.json` est réécrit à chaque lancement : les versions de Python et de PyTorch ci-dessus sont celles de la dernière exécution. Les durées des deux matériels ne sont pas directement comparables.

## 7. Limites

- **Validation uniquement.** Les checkpoints et le modèle sont choisis sur ces mêmes images : les scores sont probablement optimistes.
- **Filtre gaussien possiblement sous-réglé.** La valeur retenue, 1,5 px, est la plus grande testée (0,5 / 1 / 1,5) et l'erreur diminuait encore. Une valeur supérieure pourrait faire mieux.
- **Bruit synthétique** ajouté à des images MedMNIST ; il ne reproduit pas le bruit d'acquisition réel.
- **Test non évalué.** Sigma 75 n'a été vu ni à l'entraînement ni en validation. La partition de test officielle ayant déjà été consultée en 64 × 64, une évaluation ultérieure resterait exploratoire.
- **Matériel mixte** pour la seed 17 (section 6).
- Ces chiffres ne se comparent pas à ceux de la campagne 64 × 64.

## 8. Traçabilité

- Résultats : `runs/campaign-256-v2-kaggle-v27/campaign-256-v2/` (version 27 du notebook Kaggle ; dossier ignoré par Git).
- Gel : `final-freeze.json`, 18 checkpoints, `testEvaluated: false`, `approvedForServing: false`.
- SHA-256 du gel : `3a47be49b33b65bea8f66777fec6f150d063d4363b8c182ccb267f9ec84fa945`.
