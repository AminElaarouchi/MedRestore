# Protocole déclaré : MedRestore 256 × 256

Statut : **campagne GPU en cours depuis le 15 décembre 2026 ; jalons 150/200 non atteints**. Cette campagne est distincte de `gray64-v1` et ne modifie aucun résultat, poids ou rapport de la campagne 64 × 64. Les décisions ci-dessous ont été validées par l'utilisateur le 14 décembre 2026, après lecture du rapport antérieur. Les critères ci-dessous sont des décisions de protocole, pas des résultats finaux.

## Données et pixels

- Source : archive officielle MedMNIST+ `pneumoniamnist_224.npz`, MD5 publié `d6a3c71de1b945ea11211b03746c1fe1`, avec les partitions et indices officiels train/val/test. [Source et méthode MedMNIST+](https://github.com/MedMNIST/MedMNIST/blob/main/on_medmnist_plus.md), [archive officielle](https://zenodo.org/records/10519652).
- Vérifier MD5, SHA-256, nombres d'images et types réels avant tout entraînement. Les empreintes de chaque image après transformation sont consignées dans un nouveau manifeste. Exclure de validation/test les doublons exacts d'une partition antérieure **après** transformation 256 × 256 ; conserver la liste et les effectifs observés, sans recopier les exclusions 64 × 64 par hypothèse.
- Transformer chaque image source L 224 × 224 en L 256 × 256 par Pillow `Resampling.BILINEAR`, une seule fois, puis la garder en uint8. Version du contrat : `gray256-from224-v2`. L'interpolation change la grille de pixels et n'ajoute aucun détail natif. Les cibles MedMNIST restent des références pédagogiques et ne sont pas des radiographies physiquement exemptes de bruit.
- Les modèles reçoivent `[N,1,256,256]` en float32 sur [0,1]. Le bruit est ajouté **après** cette transformation. Il est gaussien indépendant, d'écart type `sigma/255`, écrêté à [0,1], puis quantifié en uint8 par `floor(255*x+0.5)`. La cible propre ne change pas. Les seeds sont dérivées de SHA-256 de l'archive, partition, indice source, époque, sigma et seed du run ; l'époque de validation/test est toujours 0.

## Bruit et comparateurs

- Entraînement et validation : **sigma = 10, 15, 25, 35, 50**, en unités uint8. Chaque source voit chacun des cinq niveaux une fois par cycle de cinq époques. La validation contient les cinq versions fixes de chaque source retenue.
- **Sigma = 75 n'est vu ni en entraînement ni en validation.** Il est réservé à l'évaluation finale. Le sigma 50 de l'ancienne campagne perd son statut « non vu » dans cette nouvelle campagne.
- Entraîner de zéro DnCNN-lite, U-Net-lite et l'autoencodeur comparateur, avec les mêmes données, seeds et budget. Publier aussi l'entrée bruitée et le filtre gaussien ; régler l'écart type spatial du filtre sur la validation 256 × 256, séparément de l'écart type du **bruit**.
- Régler le filtre parmi 0,5/1/1,5 pixel sur la validation de la seed 17 à l'étape 150, puis appliquer ce réglage à tous les autres runs et à l'étape 200.
- Conserver les trois seeds 17, 29 et 43. Les anciennes valeurs de taux d'apprentissage sont un point de départ déclaré, à évaluer sur la validation 256 × 256, sans sélectionner sur le test. Les comparaisons ne mélangent jamais les résultats 64 et 256 comme si la résolution était identique.

## Entraînement et sélection

- Utiliser **CUDA uniquement**. Contrôler d'abord la mémoire sur la RTX 2060 6 Go, choisir un batch commun aux trois réseaux et consigner le batch, les versions, la mémoire maximale et la durée observée. Arrêter si CUDA est indisponible ; ne jamais basculer silencieusement sur CPU.
- Pour chaque réseau et seed, partir de poids aléatoires et exécuter **150 époques complètes**, sans arrêt anticipé. Enregistrer l'état complet (modèle, optimiseur, scheduler, états RNG et ordre de mélange), la courbe, le meilleur checkpoint de validation et les métriques de validation PNG à cette étape.
- Reprendre **ce même état** jusqu'à **200 époques complètes** avec la même configuration. Conserver séparément les checkpoints et métriques des étapes 150 et 200. Le checkpoint retenu pour chaque étape minimise la MSE de restauration sur validation de l'époque 1 à l'étape considérée ; une égalité retient la première époque. La comparaison 150/200 doit montrer aussi le coût en temps et la variabilité entre seeds.
- Après export PNG des checkpoints, sélectionner le couple modèle/étape par la plus faible **moyenne des MSE de validation PNG entre les trois seeds**. Une égalité retient l'étape 150, puis le nom de modèle par ordre alphabétique. Cette décision et toutes les empreintes sont figées avant le test.
- Une reprise vérifie l'empreinte du manifeste, la configuration et les sources. Le run est enregistré dans un nouveau dossier. Les poids restent non approuvés pour le service tant que le contrat d'inférence 256 n'est pas implémenté et vérifié.

## Évaluation et figures

- Le choix de modèle et les réglages sont gelés sur validation **avant** l'évaluation du sigma 75. La MSE, le PSNR et la SSIM sont calculés sur les PNG uint8 canoniques de même résolution, avec le contrat `metrics-v1` hormis la forme 256 × 256. Même image bruitée pour tous les comparateurs d'un couple source/sigma/seed.
- Produire pour une même source des panneaux « propre / bruité / restauré » pour chaque niveau 10, 15, 25, 35, 50 et 75 ; indiquer explicitement `sigma = ...` et la résolution 256 × 256. Fixer les sources avant de lire les scores test. Les cartes d'erreur, si affichées, gardent l'échelle absolue commune [0,1].
- Le test officiel de cette partition a déjà été consulté lors de la campagne 64 × 64. Cette nouvelle évaluation sur la même partition sera annoncée comme **exploratoire**, même si sigma 75 est inédit pour les nouveaux modèles. Aucune prétention de test indépendant inédit ou de validation clinique.

## Prérequis observés le 14 décembre 2026

- Environ 189 Mo libres sur C: au contrôle local, contre **214,4 Mo pour la seule archive 224 × 224** annoncée par Zenodo. Aucun téléchargement lancé.
- La RTX 2060 6 Go est visible par `nvidia-smi`, mais l'environnement PyTorch CUDA de la campagne précédente (`..\medvision\.venv-seg`) n'est plus présent ; le Python local contient PyTorch CPU. Aucun nouvel entraînement lancé.

Ces deux constats historiques ont été résolus le 15 décembre : l'[archive 224 a été auditée](DATA_AUDIT_V2.md) et PyTorch 2.6.0+cu124 installé dans `.venv`. La [vérification GPU d'une époque par réseau](SMOKE_V2.md) a passé. La campagne longue s'exécute dans `runs/campaign-256-v2/` et sauvegarde son état après chaque époque. Une interruption de la machine après l'époque 12 de l'autoencodeur seed 17 a été suivie d'une reprise exacte depuis `last.pt` ; les journaux originaux et de reprise sont conservés localement.

Un processus de suivi local (`tools.run_full_v2 --wait-for-existing`) attend la fin des 200 époques, puis exécutera le gel sur validation et l'évaluation exploratoire à sigma 75. Si la machine redémarre, `tools/resume_campaign_v2.ps1` reprend la campagne sauvegardée et enchaîne les mêmes étapes. Les journaux et PIDs sont dans `runs/campaign-256-v2/`, ignoré par Git.

## Exécution prévue une fois les prérequis disponibles

Depuis la racine du dépôt, dans un environnement Python doté de PyTorch CUDA et des autres dépendances du projet :

```powershell
# Télécharger l'archive officielle à l'URL ci-dessus vers data/pneumoniamnist_224.npz.
python -m tools.audit_dataset_v2
python -m ai.training.campaign_v2 --probe-only --batch-size 4
python -m ai.training.campaign_v2 --batch-size 4
python -m tools.freeze_v2
python -m tools.evaluate_test_v2 --batch-size 4
```

L'audit refuse une archive dont le MD5 ne correspond pas à la valeur officielle. Le probe GPU mesure la mémoire sur données **synthétiques** et ne produit aucun score de qualité. Ajuster le batch commun avant de commencer la campagne si le probe échoue ; ne pas changer le batch entre les étapes 150 et 200. Le script de campagne conserve la même configuration pour reprendre exactement les états sauvegardés. Il refuse de réutiliser un dossier de résultats si le manifeste, les sources ou la configuration changent. Le gel doit exister avant toute évaluation du test ; le script d'évaluation vérifie les empreintes figées.
