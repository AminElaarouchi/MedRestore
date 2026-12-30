# MedRestore Smart

Projet pédagogique de restauration d'images 2D de **MedMNIST** par débruitage supervisé. Le périmètre impose **DnCNN-lite** et **U-Net-lite**, avec évaluation par **PSNR, SSIM et MSE**. Le frontend reste à choisir; **Flutter est exclu**.

## État initial vérifié le 3 décembre 2026

Ce dossier contenait seulement [`README_MEDRESTORE_SMART.md`](README_MEDRESTORE_SMART.md) au début de cette étape. Les spécifications et contrats antérieurs se trouvaient dans le dossier frère `../medvision/`; l'ancien travail exécuté sous `../medvision/research/medvision/` concerne la segmentation Kvasir-SEG et ne fournit aucun résultat MedRestore. L'arbre Git montre les anciens fichiers suivis comme supprimés à la racine du dépôt et le dossier `../medvision/` comme non suivi. Aucun code de service MedRestore, notebook de débruitage exécuté, checkpoint DnCNN/U-Net entraîné ou score expérimental PSNR/SSIM/MSE n'a été constaté. Aucun entraînement ni test applicatif n'a été exécuté pendant cette étape documentaire.

Les documents de référence de **ce dossier** sont :

- [`docs/ML_EXPERIMENT_PROTOCOL.md`](docs/ML_EXPERIMENT_PROTOCOL.md) : données, bruit, quatre comparateurs, entraînement, sélection, métriques et artefacts.
- [`docs/API_CONTRACTS.md`](docs/API_CONTRACTS.md) : règles de requête, cycle de vie, erreurs, métriques absentes et compatibilité.
- [`contracts/openapi/public.openapi.json`](contracts/openapi/public.openapi.json) et [`contracts/openapi/internal.openapi.json`](contracts/openapi/internal.openapi.json) : formes des opérations et schémas réseau.
- [`contracts/examples/`](contracts/examples/) : exemples **synthétiques** de contrat, sans mesure de modèle.
- [`docs/WORK_LOG.md`](docs/WORK_LOG.md) : vérifications exécutées, limites et prochaine étape.
- [`docs/DATA_AUDIT.md`](docs/DATA_AUDIT.md) : archive réellement téléchargée, empreintes, doublons et partitions effectives.

Le [cadrage détaillé initial](README_MEDRESTORE_SMART.md) reste utile pour les étapes du projet. Les documents dans `../medvision/` sont des antécédents et ne gouvernent pas le choix du frontend de ce dossier.

## Parcours prévu

1. Importer une image bruitée et, éventuellement, une référence propre alignée.
2. Choisir une version **exacte et disponible** de DnCNN ou U-Net, puis créer un traitement asynchrone.
3. Récupérer l'image restaurée et comparer une ou deux restaurations sur la même entrée.
4. Calculer PSNR, SSIM, MSE et cartes d'erreur absolue seulement avec une référence compatible. Sans référence, afficher la comparaison visuelle et la latence, avec métriques explicitement indisponibles.

Les [livrables des sprints 1 et 2](docs/sprints/README.md) détaillent l'architecture et la conception. Le [socle Spring Boot](backend/README.md) regroupe la gateway et les modules `image-service`, `restoration-service` et `comparison-service`. Les traitements métier et le service FastAPI/PyTorch restent à implémenter. Chaque service possède ses données et seul `image-service` lit ou écrit les images.

L'archive officielle 64×64 est dans `data/` (ignoré par Git), avec un manifeste audité et les exclusions de doublons appliquées. Après les 10 tests du socle, le pilote, les essais de taux et les [neuf entraînements GPU de 100 époques](docs/CAMPAIGN_RESULTS.md), l'[évaluation finale gelée](docs/TEST_RESULTS.md) est terminée : **28 080 lignes test** aux bruits 15/25/50, PNG et hashes conservés, comparaisons appariées et latences mesurées. U-Net obtient les meilleures moyennes des trois métriques à chaque bruit. Les poids restent non approuvés pour le service en attente des bundles documentés et du notebook exécuté.

Le [manuscrit scientifique MedRestore](output/pdf/MedRestore_Smart_Article_Scientifique.pdf) synthétise les méthodes, résultats exécutés et limites dans un PDF de projet. Il est généré par `tools/build_scientific_report.py` à partir des artefacts gelés, sans nouvel entraînement ni nouvelle évaluation.

La [présentation MedRestore Smart](output/presentation/final/MedRestore_Smart_Presentation_2026-12-16.pptx) expose l'application cible, les architectures et les résultats réellement exécutés de la campagne 64 × 64. La campagne 256 × 256 y est explicitement indiquée comme en cours.

## Nouvelle campagne 256 × 256 (déclarée, non exécutée)

Le [protocole expérimental v2](docs/EXPERIMENT_V2_PROTOCOL.md) déclare une nouvelle campagne sur l'archive officielle PneumoniaMNIST+ 224 × 224, redimensionnée à 256 × 256 : entraînement/validation aux bruits 10/15/25/35/50, bruit 75 non vu, checkpoints après 150 puis 200 époques sur les mêmes runs GPU, et figures étiquetées par niveau. L'[audit des données v2](docs/DATA_AUDIT_V2.md), le chargement des paires 256 × 256 et la [vérification GPU d'une époque par réseau](docs/SMOKE_V2.md) ont été exécutés le 15 décembre 2026. Le 16 décembre, la sauvegarde Drive vérifiée contenait l'autoencodeur et DnCNN seed 17 à l'époque 150, et U-Net seed 17 à l'époque 3. L'entraînement Colab est interrompu ; aucun entraînement Kaggle n'a encore été exécuté. Le [paquet et le notebook Kaggle](docs/KAGGLE_V2.md) sont préparés pour une reprise par sessions GPU. Le jalon de validation complet, le gel de sélection et le test sigma 75 restent à exécuter. Les résultats 64 × 64 ci-dessus restent les seuls scores finaux de modèles observés.

Pour reprendre le développement, lire le [guide des contributeurs](CONTRIBUTING.md) et les [preuves expérimentales publiables](docs/evidence/README.md). Les résumés figés permettent de reconstruire l'article sans les gros fichiers locaux. Les poids et archives PNG/CSV complets ne figurent pas dans Git; aucun modèle n'est encore approuvé pour le service.

**Historique Git :** le dépôt parent ignore `/MedRestore/`. Ce projet est préparé comme un dépôt Git autonome afin de publier ses sources et sa documentation sans inclure `data/`, `.venv/`, `runs/` ou les checkpoints.

## Ordre de réalisation

1. Vérifier et figer la provenance, les partitions et le manifeste MedMNIST.
2. Implémenter et tester les primitives de préparation, de bruit et de métriques sur cas contrôlés.
3. Entraîner et comparer filtre gaussien, autoencodeur, DnCNN et U-Net avec les mêmes entrées et un budget déclaré.
4. Verrouiller la sélection sur validation, puis évaluer une fois sur le test; conserver résultats, configurations, versions et empreintes réels.
5. Implémenter FastAPI et les microservices contre les contrats vérifiés, puis choisir et construire le frontend sans Flutter.
6. Intégrer et tester le parcours complet avec Docker Compose.

Ne pas réutiliser des scores Dice/IoU, poids ou figures de segmentation comme résultats de débruitage. MedMNIST et le bruit synthétique ne constituent pas une validation clinique.
