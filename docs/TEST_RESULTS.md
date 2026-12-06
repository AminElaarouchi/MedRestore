# MedRestore — évaluation finale exécutée

L'évaluation des poids gelés s'est terminée le **4 décembre 2026 à 00:46:26 UTC**, sur **624 sources test PneumoniaMNIST 64×64**, avec les seeds 17/29/43 et les bruits 15/25/50. Les quatre algorithmes ont utilisé exactement les mêmes entrées bruitées dans chaque couple source/bruit/seed. L'inférence numérique des réseaux a utilisé la **RTX 2060, PyTorch 2.6.0+cu124, CUDA 12.4**.

**28 080 lignes de métriques** ont été calculées sur les PNG réellement exportés puis décodés, avant d'être revérifiées en relisant les archives. Aucun poids, taux, filtre ou choix de checkpoint n'a été modifié après lecture des scores test. Le gel d'origine conserve son empreinte `2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69`.

## Résultats par niveau de bruit

Chaque cellule est la moyenne des trois moyennes de run, chacune fondée sur 624 sources. Ces 1 872 réalisations par niveau ne représentent pas 1 872 patients indépendants. Les dispersions entre images, médianes et écarts types entre runs sont conservés séparément dans les fichiers détaillés.

| Bruit | Algorithme | MSE moyenne ↓ | PSNR moyen (dB) ↑ | SSIM moyen ↑ |
|---:|---|---:|---:|---:|
| 15 | Entrée bruitée | 0,00344491 | 24,6298 | 0,63555 |
| 15 | Gaussien | 0,00085403 | 31,0205 | 0,88690 |
| 15 | Autoencodeur | 0,00071030 | 31,8234 | 0,90781 |
| 15 | DnCNN | 0,00055924 | 32,6861 | 0,92001 |
| 15 | **U-Net** | **0,00048676** | **33,3151** | **0,93465** |
| 25 | Entrée bruitée | 0,00945839 | 20,2440 | 0,43361 |
| 25 | Gaussien | 0,00137530 | 28,7536 | 0,81502 |
| 25 | Autoencodeur | 0,00102200 | 30,1347 | 0,87285 |
| 25 | DnCNN | 0,00099891 | 30,1406 | 0,87017 |
| 25 | **U-Net** | **0,00079995** | **31,1357** | **0,90012** |
| 50, non vu | Entrée bruitée | 0,03470763 | 14,5996 | 0,20111 |
| 50, non vu | Gaussien | 0,00365927 | 24,4025 | 0,63027 |
| 50, non vu | Autoencodeur | 0,00223261 | 26,6643 | 0,77593 |
| 50, non vu | DnCNN | 0,00323163 | 24,9685 | 0,66813 |
| 50, non vu | **U-Net** | **0,00204466** | **27,0155** | **0,79365** |

![Résultats test par niveau de bruit](../runs/test-20261204-01/test-by-noise.png)

U-Net obtient les meilleures moyennes des trois métriques aux trois bruits. Son avantage PSNR apparié sur DnCNN est de **0,6290 dB à 15**, **0,9951 dB à 25** et **2,0470 dB à 50**. À 50, l'autoencodeur dépasse DnCNN sur les trois métriques : la hiérarchie observée aux bruits d'entraînement ne se conserve donc pas entièrement au bruit non vu. Ce résultat reste publié sans réentraînement sur le test.

Les intervalles descriptifs bootstrap par source de la différence PSNR U-Net moins DnCNN sont respectivement [0,6110; 0,6451], [0,9764; 1,0134] et [2,0192; 2,0741] dB. Les 1 000 rééchantillonnages (seed 20261204) conservent les trois réalisations de chaque source ensemble. L'indépendance entre patients n'est pas établie; ces intervalles décrivent ce benchmark et ne sont pas une preuve clinique. Les différences MSE/SSIM et la comparaison au filtre sont aussi conservées dans `paired-differences.json`.

## Latence et taille des réseaux

Mesures batch 1 sur une entrée PNG fixe de 64×64, 10 passages de chauffe puis 100 mesures. Les mesures CUDA synchronisent avant/après chaque opération. Le CPU est un **Intel Core i5-10300H @ 2,50 GHz**, avec un seul thread torch; le GPU est une **RTX 2060 de 6 Gio**, pilote 566.03. Le tableau utilise les checkpoints seed 29; les mesures GPU des trois seeds sont conservées.

| Algorithme | Appareil | Paramètres | Forward médiane / P95 (ms) | Pipeline PNG médiane / P95 (ms) |
|---|---|---:|---:|---:|
| Autoencodeur | GPU | 106 465 | 6,160 / 14,017 | 6,819 / 10,259 |
| DnCNN | GPU | 65 569 | 2,123 / 2,631 | 2,814 / 4,099 |
| U-Net | GPU | 487 009 | 6,082 / 8,132 | 7,292 / 9,602 |
| Autoencodeur | CPU | 106 465 | 6,320 / 9,317 | 6,706 / 10,040 |
| DnCNN | CPU | 65 569 | 8,862 / 14,271 | 9,442 / 15,464 |
| U-Net | CPU | 487 009 | 9,342 / 14,580 | 10,247 / 15,371 |
| Gaussien | CPU | 0 | 0,088 / 0,147 | 0,745 / 0,884 |

Le forward mesure uniquement le réseau (prédiction du résidu pour DnCNN) ou le noyau du filtre. Le pipeline PNG comprend décodage, prétraitement, transferts, restauration, quantification et encodage PNG; il **exclut HTTP, disque, services Java, files d'attente et métriques**. Il ne mesure pas une application déployée. Forward et pipeline sont deux séries de mesures distinctes, soumises à des variations de fréquence et de charge du poste Windows; les P95 ne s'additionnent pas.

DnCNN est plus petit et présente ici une latence GPU plus faible. U-Net apporte la meilleure qualité sur les métriques retenues. Le choix applicatif reste celui gelé sur validation, avec les deux réseaux disponibles pour leur futur export; il n'est pas redéfini à partir du test.

## Exemples et erreurs issus des archives

Les figures fixes montrent les deux premières sources test conservées, seed 29. Leurs pixels sont lus directement dans les archives évaluées, sans recalcul d'inférence pour les figures.

![Exemples fixes au bruit non vu 50](../runs/test-20261204-01/fixed-sigma50.png)

![Erreurs absolues sur une échelle commune de 0 à 1](../runs/test-20261204-01/errors-sigma50.png)

Les figures aux bruits [15](../runs/test-20261204-01/fixed-sigma15.png) et [25](../runs/test-20261204-01/fixed-sigma25.png), ainsi que les cartes d'erreur, sont aussi enregistrées. Les cas difficiles supplémentaires sont les trois plus fortes MSE du U-Net gelé seed 29, sélectionnés séparément à chaque bruit, avec départage par indice source. Cette règle et les indices sont dans `figure-selection.json`; les figures correspondantes sont `hard-sigma15.png`, `hard-sigma25.png` et `hard-sigma50.png`. Elles sont distinctes des exemples fixes et ne servent à aucun réglage.

## Traçabilité et vérifications réelles

- Les neuf poids, le manifeste de données, le gel et les sources d'entraînement ont été vérifiés avant l'accès aux images test. L'empreinte du gel a été revérifiée après les mesures.
- Le contrôle synthétique préalable a confirmé le round-trip PNG exact et la convention MSE=0 / SSIM=1 / PSNR infini explicite.
- Les **28 080 sorties** ont été relues depuis leurs archives : SHA-256, référence, entrée commune aux cinq sorties et métriques recalculées correspondent aux lignes CSV.
- Les quatre archives principales ont passé leurs CRC et leurs SHA-256 ont été vérifiés. Les **13 entrées de benchmark** conservent chacune 100 mesures forward et 100 pipeline, soit 2 600 durées finies et positives, en plus des passages de chauffe.
- Les sources de l'évaluateur et le protocole ont été copiés avec leurs empreintes. Les courbes test, les exemples fixes au bruit 50 et leurs cartes d'erreur ont été inspectés visuellement.

Les fichiers sont dans [`runs/test-20261204-01/`](../runs/test-20261204-01/) :

- `references.zip` et `seed17.zip` / `seed29.zip` / `seed43.zip` : PNG sans perte, avec `metrics.csv` dans chaque archive de seed. Chaque ligne identifie source, bruit, seed, version/hash des poids, configuration, chemins et hashes PNG, ainsi que MSE/PSNR/SSIM.
- `test-by-run.json`, `test-summary.json`, `paired-differences.json` : dispersion entre images, variabilité entre runs et comparaisons appariées.
- `latency.json`, `runtime.json`, `cpu-hardware.json` : mesures brutes, versions et matériel.
- `declaration.json`, `protocol-at-evaluation.md`, `evaluate_test-source.py`, `archives.json`, `reporting-assets.json` : protocole, sources, gel et empreintes.
- `figure-error-maps.zip` contient les PNG d'erreur des exemples fixes utilisés pour les figures; il ne contient pas toutes les cartes d'erreur du test.

Le stockage en archives ZIP a permis de conserver les PNG exacts avec le faible espace disponible. Les données, poids et runs restent exclus de Git; le dépôt parent ignore encore actuellement `MedRestore/` entier. Les dix tests du socle avaient passé avant cette étape; les contrôles ci-dessus portent sur l'évaluation réellement exécutée.

## Limites et prochaine étape

Les résultats concernent des images 2D de 64×64 et un bruit gaussien synthétique. Les références MedMNIST sont des cibles pédagogiques et ne sont pas physiquement exemptes de bruit. L'absence de doublons exacts entre train et test ne démontre pas une séparation par patient ni une robustesse à d'autres acquisitions, résolutions ou bruits réels.

Le test a désormais été observé. Toute nouvelle décision motivée par ses résultats doit être présentée comme une nouvelle expérience, avec une évaluation indépendante adaptée. Les checkpoints restent `approvedForServing=false` jusqu'à l'export documenté, aux model cards et aux contrôles de chargement des bundles d'inférence. La suite est la préparation du notebook exécuté et des artefacts versionnés pour FastAPI.
