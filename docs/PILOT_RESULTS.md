# Résultats exécutés du pilote MedRestore

Le pilote `pilot-20261203-01` est terminé le 3 décembre 2026 : **20 époques par réseau**, seed 17, 4 708 sources train et 516 sources de validation, bruits 15/25. Les trois réseaux ont appris depuis zéro sur la RTX 2060 (CUDA 12.4), dans le même ordre de données et avec le même bruit. Le filtre a été réglé sur la même validation. Le [protocole du pilote](PILOT_PROTOCOL.md) précise l'optimisation, la reprise et les limites de l'environnement utilisé.

## Métriques observées

Moyennes sur **1 032 paires de validation**, après quantification, export PNG et décodage, avec `metrics-v1` :

| Algorithme | MSE moyenne ↓ | PSNR moyen (dB) ↑ | SSIM moyen ↑ |
|---|---:|---:|---:|
| Entrée bruitée, sans traitement | 0,00646340 | 22,4303 | 0,51858 |
| Filtre gaussien | 0,00110292 | 29,9599 | 0,84490 |
| Autoencodeur sans skips | 0,00128851 | 29,3598 | 0,83637 |
| DnCNN-lite | 0,00091692 | 30,7177 | 0,87421 |
| U-Net-lite | 0,00080061 | 31,3234 | 0,89248 |

Aucun PSNR infini n'a été observé dans ces sorties. Le PSNR moyen est la moyenne des PSNR par image, et non le PSNR calculé à partir de la MSE moyenne. Les résultats par bruit, dispersions, médianes et valeurs par paire sont dans [`validation-summary.json`](../runs/pilot-20261203-01/validation-summary.json) et [`validation-per-image.csv`](../runs/pilot-20261203-01/validation-per-image.csv).

Le filtre a retenu sigma=1 pixel : ses MSE de validation avant quantification sont 0,00276224 à sigma=0,5; 0,00110167 à sigma=1; 0,00146653 à sigma=1,5. Le même réglage est appliqué aux deux niveaux de bruit.

| Réseau | Paramètres vérifiés | Meilleure époque | MSE validation avant quantification | Temps cumulé entraînement + validation |
|---|---:|---:|---:|---:|
| Autoencodeur | 106 465 | 20 | 0,00128716 | 191,8 s |
| DnCNN | 65 569 | 19 | 0,00091569 | 186,9 s |
| U-Net | 487 009 | 20 | 0,00079937 | 225,8 s |

Ces temps décrivent le pilote avec batch 64, le chargement des données et la validation; ils ne sont pas des latences d'inférence batch 1.

## Courbes et exemples réels

![Pertes et MSE validation du pilote](../runs/pilot-20261203-01/learning-curves.png)

Les courbes montrent encore une baisse de MSE à la fin pour l'autoencodeur et U-Net. Le budget de 20 époques ne suffit donc pas à déclarer un optimum final. La perte DnCNN porte sur le résidu; la courbe validation porte toujours sur l'image restaurée.

![Exemples fixes des deux premières sources de validation, aux bruits 15 et 25](../runs/pilot-20261203-01/validation-examples.png)

![Cartes d'erreur absolue avec une échelle commune de 0 à 1](../runs/pilot-20261203-01/validation-error-maps.png)

Ces exemples sont les deux premières sources de validation conservées, aux deux niveaux de bruit, choisies indépendamment des scores. Ils sont recalculés sur CPU à partir des checkpoints GPU sélectionnés. Des différences numériques mineures entre appareils restent possibles. L'autoencodeur lisse visiblement plusieurs détails dans ces exemples; cette observation qualitative ne constitue pas une évaluation clinique.

## Vérifications réellement exécutées

- `python -m unittest discover -s ai/tests -v` avec `.venv/Scripts/python.exe` : **9 tests passent**. Le nouveau test simule une interruption et vérifie l'égalité exacte des poids et MSE après reprise sur CPU.
- Les trois historiques contiennent chacun 20 époques; les checkpoints retenus correspondent aux minima de MSE validation.
- Les **5 160 lignes de métriques** sont finies et portent sur exactement les mêmes **1 032 clés (sourceIndex, noiseSigma)** pour les cinq sorties.
- Les empreintes des fichiers Python du calcul et des meilleurs checkpoints correspondent aux empreintes enregistrées.
- Courbes et figures générées par `tools/report_pilot.py`, puis inspectées visuellement.

Les états complets de reprise, poids, historiques CSV/JSON, configurations, versions effectives et chemins des interpréteurs restent dans [`runs/pilot-20261203-01/`](../runs/pilot-20261203-01/), ignoré par Git. Les poids portent `best-UNAPPROVED.pt`; aucun n'est approuvé pour le service.

## Interprétation et suite

U-Net obtient ici les meilleures moyennes des trois métriques, aux deux niveaux de bruit. Ce résultat provient d'une seule seed et de la validation utilisée pour la sélection des checkpoints. Il ne mesure pas la variabilité entre seeds ni la généralisation au test. Le test et le bruit 50 n'ont pas été évalués pendant ce pilote.

La prochaine étape est une recherche limitée et déclarée sur validation (par exemple le taux 3e-4 comparé au 1e-3 déjà essayé, à budget identique), puis les entraînements retenus jusqu'à 100 époques avec arrêt anticipé et répétitions 17/29/43. Le choix doit être gelé avant l'évaluation finale sur test aux bruits 15/25/50.
