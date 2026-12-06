# Journal de reprise — 3 décembre 2026

## Étape 0 : vérification du dossier

- `MedRestore/` ne contenait initialement que `README_MEDRESTORE_SMART.md`.
- Le dépôt Git a pour racine le dossier parent. Les anciennes spécifications suivies à cette racine apparaissent supprimées; `../medvision/` et `MedRestore/` apparaissent non suivis. Rien n'a été restauré, déplacé ou supprimé dans `../medvision/`.
- `../medvision/` contient les anciens documents MedRestore et des recherches MedVision/Kvasir-SEG. Aucun code applicatif MedRestore ou artefact de débruitage entraîné n'a été trouvé dans le dossier de travail inspecté.
- Conflit de périmètre identifié : les anciens documents imposent Flutter; le cadrage actuel l'exclut. Le frontend reste à choisir.

## Étape 1 : base documentaire locale

- Ajout de `README.md` comme point d'entrée de ce dossier.
- Reprise locale des deux contrats OpenAPI et des quatre fixtures JSON existants; leurs contenus ne mentionnent pas Flutter. Les anciens originaux sont conservés dans `../medvision/`.
- Formalisation du protocole dans `docs/ML_EXPERIMENT_PROTOCOL.md` : MedMNIST, préparation et bruit déterministes, quatre algorithmes, budget et sélection sur validation, métriques sur PNG exportés, artefacts et limites.
- Adaptation de `docs/API_CONTRACTS.md` à un frontend non choisi, avec l'authentification, l'idempotence, les traitements asynchrones, les erreurs, l'absence de métriques sans référence et les appels internes.
- Ajout de `.gitignore` pour exclure données, checkpoints, secrets et sorties locales futurs.

## Contrôles réellement exécutés

| Commande | Résultat observé | Portée |
|---|---|---|
| `python tools/validate_contracts.py` | PASS : 10 opérations publiques, 11 internes, 362 références locales résolues, 4 fixtures synthétiques | Syntaxe JSON, inventaire, références locales et invariants sélectionnés |
| `python -m compileall -q tools/validate_contracts.py` | Code retour 0 | Syntaxe Python du validateur local |
| Contrôle PowerShell des liens Markdown locaux de `README.md`, du cadrage et des documents de ce dossier | PASS : aucun lien local manquant | Existence des chemins ciblés uniquement |

Le contrôle OpenAPI complet avec `openapi-spec-validator` n'a **pas** été exécuté : le paquet n'est pas installé dans l'interpréteur courant. Les tests de services, données, entraînement, inférence, métriques expérimentales et déploiement n'ont pas été exécutés. La disponibilité et les conditions d'usage de la variante MedMNIST ciblée devront être vérifiées avant téléchargement; les effectifs du protocole sont des assertions à contrôler sur les fichiers réellement obtenus.

## Vérification préalable de la source et de l'environnement

La [métadonnée officielle MedMNIST](https://github.com/MedMNIST/MedMNIST/blob/main/medmnist/info.py) et la [description MedMNIST+](https://github.com/MedMNIST/MedMNIST/blob/main/on_medmnist_plus.md) ont été consultées : archive 64×64 dédiée, effectifs annoncés 4 708/524/624, MD5 publié et licence CC BY 4.0. Ce contrôle porte sur la documentation source, pas sur l'archive locale. L'environnement courant a Python 3.12.0, PyTorch 2.6.0 CPU, NumPy 2.2.4 et SciPy 1.18.1; `medmnist`, `scikit-image`, Pillow et `pytest` manquent à cet interpréteur. Un ancien environnement de segmentation contient PyTorch 2.6.0+cu124 et voit la RTX 2060 (6 Gio), mais il n'est pas encore isolé/validé pour MedRestore. L'espace libre observé sur C: est d'environ 887 Mio; aucun téléchargement de données n'a été lancé.

Ce relevé précédait le téléchargement. Une nouvelle mesure a ensuite indiqué environ 3,9 Go libres sur C:, permettant l'archive de 20,6 Mo.

## Étape 2 : données et premiers contrôles numériques exécutés

- Téléchargement de l'archive officielle dans `data/`, dossier ignoré par Git. `python tools/audit_dataset.py` a vérifié le MD5 publié, calculé le SHA-256, les formes et types des six tableaux et écrit `data/dataset-manifest.json`.
- Résultat : 4 708 images train, 524 validation, 624 test; 27 groupes de doublons exacts, dont 8 entre train et validation. Les indices de validation exclus sont `61, 105, 172, 236, 244, 253, 302, 473`, donnant 516 images de validation effectives. Détails dans `docs/DATA_AUDIT.md`.
- `python -m unittest discover -s ai/tests -v` : **3 tests passés** sur la détermination du bruit, la quantification et les cas synthétiques MSE/PSNR/carte d'erreur. Aucun test SSIM n'a été exécuté.
- Création d'un `.venv` local réutilisant les paquets système. L'installation de Pillow, scikit-image et pytest a échoué : d'abord accès réseau refusé dans le sandbox, puis erreur de certificat TLS PyPI après autorisation réseau. Aucune vérification de certificat n'a été désactivée. Le code testé utilisait l'interpréteur Python courant et `unittest`.
- Le `.gitignore` du dépôt parent contient `/MedRestore/` : Git ignore donc actuellement **tout ce dossier**, y compris les nouveaux documents et scripts. Ce réglage parent n'a pas été modifié. Le `.gitignore` local protégera les données et l'environnement si le dossier est ultérieurement suivi.

## Suite

Installer les dépendances manquantes avec une chaîne TLS valide, puis vérifier SSIM contre scikit-image. Ajouter les tests sur les vraies images et l'exclusion des huit doublons au chargeur de données avant tout entraînement. Une validation OpenAPI complète et une revue des consommateurs/fournisseurs restent nécessaires avant de coder les services. Aucun checkpoint ou score de débruitage n'existe à ce stade.

## Étape 3 : dépendances, chargeur et contrôle court exécutés

La suite ci-dessus a été réalisée le 3 décembre 2026 : certificats Windows ajoutés au bundle local de confiance, puis installation réussie de Pillow, scikit-image et pytest avec TLS vérifié. `pip check` passe. Le `.venv` hérite encore des paquets système et utilise PyTorch CPU.

Le chargeur valide l'archive et les hashes de pixels, vérifie la règle d'exclusion, garde les indices sources et produit du bruit fixe pour validation/test. Les bruits du test sont 15/25/50; le script de contrôle court n'utilise que train/validation. Les modèles DnCNN et U-Net suivent le protocole, avec respectivement 65 569 et 487 009 paramètres. Les **8 tests ont passé sans skip**.

`python -m ai.training.smoke --output runs/smoke-20261203-01`, exécuté avec `.venv/Scripts/python.exe`, a terminé une époque de quatre batches par réseau. Les sorties réelles, la configuration, les empreintes et les limites sont résumées dans `docs/SMOKE_RUN.md`; le rapport complet et les poids non approuvés sont dans `runs/` ignoré par Git. Aucun modèle n'est sélectionné ou approuvé pour l'inférence finale. La prochaine étape est un pilote à budget égal des quatre algorithmes et un script d'entraînement reprenable.

## Étape 4 : pilote des quatre algorithmes terminé

Ajout de l'autoencodeur spécifié, du programme `ai/training/pilot.py` et d'un test d'interruption/reprise. Les **9 tests passent**, dont l'égalité exacte des poids et MSE après reprise sur CPU. Un contrôle préalable de forward/backward déterministe CUDA a passé pour U-Net sur la RTX 2060.

Le pilote a réellement exécuté 20 époques par réseau (60 au total), batch 64, seed 17, sur le train complet et la validation filtrée. Le filtre gaussien a essayé les trois sigmas prévus et retenu 1 pixel. Les 5 160 lignes de métriques PNG sont finies et appariées sur 1 032 clés identiques; les hashes de sources/checkpoints et les minima de validation sont vérifiés. Les courbes, exemples et cartes d'erreur à échelle commune ont été rendus et inspectés. Le rapport `docs/PILOT_RESULTS.md` donne les résultats observés et les limites; les données détaillées restent dans `runs/pilot-20261203-01/`.

Le runtime GPU réutilise les bibliothèques CUDA existantes avec les dépendances numériques locales; ce montage et les commandes exactes figurent dans `docs/PILOT_PROTOCOL.md`. Aucun artefact de segmentation n'a servi au calcul. Le test n'a pas été évalué et les poids restent non approuvés. La suite est le réglage limité sur validation, les entraînements longs et les répétitions entre seeds avant le test final.

## Étape 5 : taux réglés, entraînements longs lancés

Le second taux `3e-4` a terminé 20 époques sur chaque architecture. La sélection déclarée a retenu `1e-3` pour les trois réseaux; `docs/TUNING_RESULTS.md` consigne les six résultats réels. Les sources du pilote initial sont conservées dans son `source-snapshot/`. Les primitives numériques des deux essais ont les mêmes empreintes, et un contrôle CPU de compatibilité de l'ancien et du nouvel entraîneur a produit des poids et MSE exactement égaux.

Les dix tests passent, dont le cumul des petites améliorations pour l'arrêt anticipé, la reprise exacte et le non-redémarrage d'un run déjà arrêté. `ai/training/campaign.py` a déclaré les seeds 17/29/43, le plafond de 100 époques et le critère d'arrêt avant le lancement. La sélection et son empreinte sont figées avant les runs longs. Le runtime est CUDA (`torch 2.6.0+cu124`) et `nvidia-smi` a confirmé le processus Python actif sur la RTX 2060. Le fichier `runs/campaign-20261203-01/status.json` indique la progression réelle; les neuf runs longs ne sont pas encore annoncés comme terminés.

## Étape 5 terminée : neuf entraînements GPU vérifiés

La campagne a terminé avec code retour 0 et `status.json` indique `complete=true`, `testEvaluated=false`. Les neuf runs ont réellement atteint 100 époques (900 au total). Les historiques totalisent 9 144,2 secondes d'entraînement/validation. Les contrôles GPU ont confirmé l'exécution sur la RTX 2060, notamment 83 % puis 86 % d'utilisation observée; aucune boucle d'entraînement long n'a basculé sur CPU.

`tools/report_campaign.py` a vérifié les neuf checkpoints, les minima de validation, l'appariement des sorties et les sources figées, puis produit les agrégats et les courbes. Un contrôle supplémentaire a vérifié les sources actuelles, les 15 480 lignes finies, les conventions MSE/PSNR/SSIM et les 900 époques. Les figures de chaque seed ont été rendues séquentiellement après la fin de l'entraînement pour limiter la consommation de ressources. Les courbes agrégées et la figure de variabilité ont été inspectées visuellement.

La synthèse réelle est `docs/CAMPAIGN_RESULTS.md`. Le gel `final-freeze.json`, empreinte `2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69`, recommande U-Net sur validation et retient la seed médiane 29 pour les exports représentatifs de DnCNN/U-Net. Les neuf poids restent conservés, non approuvés. Le test et le bruit 50 n'ont pas été évalués. La prochaine étape est leur évaluation selon `docs/FINAL_EVALUATION_PROTOCOL.md`.

## Étape 6 terminée : évaluation finale du 4 décembre 2026

`tools/evaluate_test.py` a évalué les poids gelés sur 624 sources test, trois seeds et les bruits 15/25/50, sur CUDA. Les 28 080 lignes ont été recalculées depuis les PNG archivés, avec vérification des hashes, de l'appariement et des poids. Les quatre archives principales conservent sans perte les références, entrées et sorties, et le CSV par seed. Le gel initial est inchangé; aucun réentraînement ou réglage n'a eu lieu après observation du test.

Les statistiques par bruit et par run, différences appariées et bootstrap descriptif par source ont été enregistrés. Les mesures batch 1 comportent 10 passages de chauffe et 100 observations par série : neuf checkpoints GPU, trois baselines CPU seed 29 et le filtre CPU, avec forward et pipeline PNG séparés. Les 13 entrées comportent 2 600 durées positives et finies. Le processeur a été identifié via le registre Windows après refus d'accès CIM : i5-10300H; les détails matériel/versions sont conservés.

Le rapport `docs/TEST_RESULTS.md` contient les scores réellement observés, les latences, les limites et la liste des artefacts. Les figures fixes, cas difficiles et erreurs à échelle commune sont générés depuis les PNG évalués. La courbe test, les exemples sigma 50 et leurs cartes d'erreur ont été inspectés. U-Net reste la meilleure moyenne des trois métriques aux trois bruits; DnCNN est moins performant que l'autoencodeur au bruit non vu 50, résultat conservé sans correction des modèles.

Les scripts, déclarations, snapshots et empreintes sont dans `runs/test-20261204-01/`; `status.json` indique `complete=true`, `testEvaluated=true`, `approvedForServing=false`. Le protocole antérieur est préservé sans modification dans `docs/FINAL_EVALUATION_PROTOCOL.md` et dans le snapshot de l'évaluation. La prochaine étape est le notebook exécuté, les model cards et les bundles d'inférence versionnés. L'espace C: disponible était d'environ 43 Mio à la fin de la génération des figures; les prochains environnements ou déploiements nécessitent de libérer de l'espace.
