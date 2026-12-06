# Campagne exécutée : taux, entraînements longs et trois seeds

La campagne `campaign-20261203-01` est terminée : les **neuf runs longs ont atteint 100 époques chacun**, soit **900 époques réellement exécutées sur la NVIDIA GeForce RTX 2060**, avec PyTorch 2.6.0+cu124 / CUDA 12.4. Le scheduler et l'arrêt anticipé étaient actifs; aucun run n'a atteint la patience d'arrêt avant le plafond de 100 époques. Les durées cumulées entraînement + validation des historiques représentent 9 144,2 secondes, environ 2 h 32 min; elles ne sont pas des latences d'inférence.

Le train comporte 4 708 sources et la validation 516 sources après les huit exclusions de doublons. Chaque validation comporte les deux niveaux de bruit 15/25, soit 1 032 paires. Les seeds 17/29/43 contrôlent initialisation, shuffle et bruit. Le test et le bruit 50 restent **non évalués**.

## Réglages retenus avant les runs longs

Les [six essais de taux](TUNING_RESULTS.md), à seed 17 et budget égal de 20 époques, ont retenu `1e-3` pour l'autoencodeur, DnCNN et U-Net. La sélection et son empreinte ont été inscrites avant les runs longs. Le filtre gaussien conserve sigma=1 pixel. Les architectures, paramètres et critères sont décrits dans le [protocole de campagne](CAMPAIGN_PROTOCOL.md).

## Résultats réels de validation

Les métriques utilisent les PNG uint8 exportés puis décodés avec `metrics-v1`. Le tableau présente la moyenne des trois moyennes de run, suivie de leur écart type d'échantillon, calculé sur trois valeurs (`ddof=1`). Il ne représente pas un intervalle de confiance.

| Algorithme | MSE moyenne ± écart type entre runs ↓ | PSNR moyen ± écart type (dB) ↑ | SSIM moyen ± écart type ↑ |
|---|---:|---:|---:|
| Entrée bruitée | 0,006460 ± 0,000005 | 22,4325 ± 0,0029 | 0,51865 ± 0,00014 |
| Filtre gaussien | 0,001101 ± 0,000002 | 29,9679 ± 0,0070 | 0,84517 ± 0,00023 |
| Autoencodeur sans skips | 0,000865 ± 0,000011 | 31,0198 ± 0,0570 | 0,88492 ± 0,00146 |
| DnCNN-lite | 0,000772 ± 0,000010 | 31,4639 ± 0,0537 | 0,88973 ± 0,00103 |
| U-Net-lite | **0,000635 ± 0,000005** | **32,2941 ± 0,0325** | **0,91346 ± 0,00127** |

Les moyennes de PSNR sont calculées par image puis agrégées; elles ne correspondent pas au PSNR de la MSE moyenne. Aucun PSNR infini n'a été observé dans ces 15 480 lignes de validation. Les dispersions entre images et les résultats par bruit sont conservés séparément dans les fichiers `validation-summary.json` de chaque seed.

| Réseau | Seed | Époques exécutées | Meilleure époque | Meilleure MSE validation avant quantification |
|---|---:|---:|---:|---:|
| Autoencodeur | 17 | 100 | 100 | 0,000851412 |
| DnCNN | 17 | 100 | 100 | 0,000782229 |
| U-Net | 17 | 100 | 99 | 0,000628318 |
| Autoencodeur | 29 | 100 | 100 | 0,000871524 |
| DnCNN | 29 | 100 | 98 | 0,000765821 |
| U-Net | 29 | 100 | 100 | 0,000633921 |
| Autoencodeur | 43 | 100 | 99 | 0,000869444 |
| DnCNN | 43 | 100 | 98 | 0,000764941 |
| U-Net | 43 | 100 | 99 | 0,000638415 |

## Figures issues des sorties réelles

![Courbes des neuf entraînements](../runs/campaign-20261203-01/long-learning-curves.png)

![Moyennes et variation entre les trois runs](../runs/campaign-20261203-01/validation-run-variation.png)

Les courbes et les exemples fixes de chaque seed sont disponibles dans `long-seed17/`, `long-seed29/` et `long-seed43/`. Les exemples et cartes d'erreur ont été recalculés sur CPU pour les figures à partir des poids sélectionnés; les entraînements ont tous utilisé CUDA. Les figures utilisent les premières sources de validation conservées et une échelle commune [0,1] pour les erreurs. Les différences numériques entre appareils restent possibles.

## Vérifications exécutées et artefacts

- **10 tests passent**, dont les formes/gradients des trois architectures, SSIM analytique, prétraitement, exclusions, rejet d'une archive modifiée, reprise exacte CPU et persistance de l'arrêt anticipé.
- Le contrôle de compatibilité entre l'ancien entraîneur du pilote et son extension a donné des poids et MSE exactement égaux sur un cas CPU contrôlé.
- Les **neuf checkpoints** correspondent aux minima de leurs historiques et leurs SHA-256 sont vérifiés. Les sources actuelles et leurs copies figées correspondent à la déclaration de campagne.
- Les **15 480 lignes de métriques** sont finies. Chaque seed contient 5 160 lignes, avec les mêmes 1 032 clés `(sourceIndex, noiseSigma)` pour les cinq sorties. Les conventions MSE/PSNR/SSIM et l'absence de PSNR infini ont été contrôlées sur les exports.
- Les courbes agrégées ont été rendues et inspectées. Les figures par seed sont générées par le même outil que les figures du pilote.

Le dossier [`runs/campaign-20261203-01/`](../runs/campaign-20261203-01/) contient déclaration, sources figées, journal, versions/chemins effectifs, choix de taux, états complets de reprise, poids, métriques par paire, synthèses et figures. Les poids restent marqués `best-UNAPPROVED.pt`. Les données, environnements et runs sont locaux et ignorés par Git; le dépôt parent ignore aussi actuellement le dossier `MedRestore/` entier.

## Gel et limites

Selon les règles fixées avant test, U-Net est recommandé par sa moyenne des meilleures MSE validation sur les trois seeds. Le checkpoint représentatif de **chacun** des deux réseaux imposés est celui de la seed médiane en MSE validation : **seed 29 pour DnCNN et U-Net**. Tous les neuf checkpoints restent conservés pour l'évaluation comparative.

Le gel est enregistré dans [`final-freeze.json`](../runs/campaign-20261203-01/final-freeze.json), SHA-256 `2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69`. Il contient les décisions, neuf empreintes de poids, manifeste, taux et réglage gaussien, avec `testEvaluated=false` et `approvedForServing=false`.

Ces scores proviennent de la validation employée pour le réglage et la sélection des checkpoints; ils ne mesurent pas une généralisation indépendante. Les trois seeds varient aussi le bruit et le shuffle, pas seulement l'initialisation. La séparation entre patients n'est pas démontrée. Le runtime CUDA existant a été réutilisé avec les paquets numériques locaux, sans copie des modèles de segmentation; cet environnement n'est pas encore totalement isolé.

La suite est l'[évaluation finale déclarée](FINAL_EVALUATION_PROTOCOL.md) des poids gelés sur le test aux bruits 15/25/50, avec métriques, comparaisons appariées et latences mesurées. Aucun modèle n'est encore approuvé pour le service.

Mise à jour du 4 décembre 2026 : cette évaluation est désormais terminée; ses résultats distincts des scores de validation ci-dessus sont publiés dans [`TEST_RESULTS.md`](TEST_RESULTS.md).
