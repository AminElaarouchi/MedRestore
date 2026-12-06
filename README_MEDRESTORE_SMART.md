# MedRestore Smart

> **Mise à jour documentaire du 3 décembre 2026 :** [`README.md`](README.md), [`docs/ML_EXPERIMENT_PROTOCOL.md`](docs/ML_EXPERIMENT_PROTOCOL.md), [`docs/API_CONTRACTS.md`](docs/API_CONTRACTS.md) et [`contracts/openapi/`](contracts/openapi/) constituent désormais la base de référence dans ce dossier. Les descriptions ci-dessous de fichiers encore situés sous `medvision/` relatent l'état initial de la reprise; elles ne rétablissent pas Flutter dans le périmètre.

Plateforme pédagogique de restauration d'images médicales et biomédicales 2D par débruitage supervisé, avec DnCNN et U-Net.

**Sujet de référence : 3.6 — [SAI-2] MedRestore Smart — Restauration intelligente d'images.**

Ce README est le document de cadrage et de reprise du projet. Il distingue le plan cible de l'état constaté dans l'espace de travail le 3 décembre 2026. Le développement doit suivre les étapes décrites ci-dessous, en conservant des résultats réellement exécutés et reproductibles.

## 1. Équipe

- Amin EL aarouchi
- youness benbakka
- yassir moulzim el alaoui

## 2. Périmètre et état initial

L'objectif est de transformer une image bruitée en une image restaurée et de comparer cette restauration à une référence propre lorsqu'elle existe.

| Élément | Choix du projet |
|---|---|
| Tâche | Restauration et débruitage d'images 2D |
| Données autorisées | MedMNIST, sous-ensemble 2D |
| Apprentissage | Supervisé, sur paires image bruitée / image de référence |
| Réseau de référence imposé | DnCNN léger, prédiction du résidu de bruit |
| Réseau avancé imposé | U-Net léger, prédiction de l'image propre |
| Métriques principales | PSNR, SSIM, MSE |
| Mesures complémentaires | Latence, temps d'entraînement, paramètres, mémoire, courbes et cartes d'erreur |
| Interface | Frontend à définir; aucune obligation mobile |
| Backend métier | Microservices Java / Spring Boot |
| Inférence | Python / FastAPI / PyTorch |
| Déploiement local | Docker Compose |

**État constaté le 3 décembre 2026 :** des spécifications d'architecture, un protocole ML, des contrats OpenAPI, des exemples de contrats et `AGENTS.md` existaient sous [`../medvision/`](../medvision/README.md), malgré le nom trompeur de ce dossier. Le [relevé de validation](../medvision/docs/SPECIFICATION_VALIDATION.md) consigne des contrôles documentaires réussis le 27 octobre 2026; ils n'ont pas été relancés lors de cette mise à jour et ne valident ni application ni modèles. Aucun notebook de débruitage exécuté, checkpoint MedRestore entraîné ou résultat PSNR/SSIM/MSE n'a été trouvé. Le code applicatif MedRestore, son déploiement et ses tests d'intégration restent à réaliser.

Le dernier commit Git contient ces spécifications à la racine, mais l'arbre de travail actuel les présente comme supprimées à cet emplacement et contient `medvision/` comme dossier non suivi. Ce README ne restaure, ne déplace ni ne supprime ces fichiers. Stabiliser leur emplacement avant l'implémentation et vérifier ensuite les liens et contrats.

Le précédent travail de segmentation MedVision/Kvasir-SEG concernait le mauvais sujet. Ses poids, masques, scores Dice/IoU et article ne constituent pas des résultats MedRestore. Le nouveau projet doit repartir des données et objectifs de restauration. Une configuration GPU peut être réutilisée après vérification; les checkpoints de segmentation ne doivent pas être présentés comme des modèles de débruitage entraînés.

Le présent cadrage exclut **Flutter** pour ce projet. Les spécifications existantes sous `medvision/` décrivent encore Flutter : elles doivent être révisées avant l'implémentation du frontend. Leur validation de 2026-10-27 ne couvre pas ce changement de périmètre.

## 3. Fonctionnement attendu

1. Importer une image bruitée et afficher son aperçu.
2. Choisir DnCNN ou U-Net, avec une version de modèle explicite.
3. Envoyer une demande de restauration au backend.
4. Afficher l'état du traitement, puis l'image restaurée.
5. Comparer image bruitée, image restaurée et référence propre, si disponible.
6. Calculer PSNR, SSIM et MSE uniquement en présence d'une référence adaptée.
7. Afficher les cartes d'erreur absolue avec une échelle commune.
8. Consulter l'historique, les versions des modèles et les métadonnées des expériences.

Pour une image utilisateur sans référence propre, afficher la comparaison visuelle et la latence. Les métriques de référence restent indisponibles : elles ne sont jamais estimées ou inventées.

## 4. Données et préparation

### Source et sous-ensemble

- Source autorisée : [MedMNIST](https://medmnist.com/) et [dépôt officiel](https://github.com/MedMNIST/MedMNIST).
- Point de départ proposé : **PneumoniaMNIST 2D, variante native 64 × 64**, en niveaux de gris. Vérifier sa disponibilité, sa provenance et ses conditions d'utilisation avant téléchargement, puis figer ce choix dans le manifeste.
- Les étiquettes de classification ne sont pas utilisées pour apprendre la restauration.
- Les images d'origine servent de références pédagogiques « propres ». Elles ne sont pas des acquisitions physiquement exemptes de bruit ni une vérité clinique.
- Commencer à 64 × 64. Une expérience à 128 × 128 doit préciser si les données sont natives ou interpolées; agrandir une image ne crée pas de nouveaux détails.

### Contrôles obligatoires

Vérifier décodage, dimensions, canaux, valeurs des pixels, doublons et correspondances des identifiants. Conserver l'URL source, la version du dataset, les conditions d'utilisation et les empreintes des fichiers.

Conserver les partitions officielles train/validation/test si elles conviennent au protocole. Examiner les doublons entre partitions avant de figer l'expérience. Documenter toute correction nécessaire. Si les identifiants patients ne sont pas disponibles, ne pas prétendre garantir une séparation par patient.

**Séparer les images sources avant d'ajouter du bruit.** Toutes les variantes d'une même image restent dans sa partition. Le manifeste figé contient les identifiants, les partitions, les hashes et les paramètres de préparation.

### Intensités et bruit

Pour une référence `x` en niveaux de gris, normalisée dans `[0, 1]` :

```text
epsilon ~ Normal(0, (sigma / 255)^2)
y_float = clip(x + epsilon, 0, 1)
y = floor(255 * y_float + 0.5) / 255
entrée = y
cible = x, inchangée
```

Plan initial : entraînement avec `sigma ∈ {15, 25}`; validation sur ces deux niveaux; test avec `sigma ∈ {15, 25, 50}`. Le niveau `50` reste non vu pendant l'entraînement et la sélection sur validation.

Les niveaux sont exprimés dans les unités d'intensité uint8, puis divisés par 255. Le bruit, le clipping et la quantification doivent être identiques pour tous les algorithmes comparés. Pour DnCNN, le résidu cible est `y - x`, ce qui inclut ces effets.

Utiliser des seeds stables par image, partition, époque et intensité. Figer le bruit validation/test et réutiliser exactement les mêmes entrées entre modèles. Ne pas utiliser `hash()` Python pour produire une seed persistante.

## 5. Algorithmes à comparer

La comparaison doit comporter au moins quatre algorithmes, conformément à la consigne comparative précédente :

| Algorithme | Rôle | Sortie |
|---|---|---|
| Filtre gaussien simple | Baseline traditionnelle, réglée uniquement sur validation | Image filtrée |
| Autoencodeur convolutionnel léger sans skip connections | Comparateur neuronal supplémentaire | Image propre prédite |
| DnCNN-lite | Réseau résiduel imposé | Bruit prédit, soustrait à l'entrée |
| U-Net-lite | Architecture avancée imposée | Image propre prédite |

Ajouter aussi le score de l'image bruitée sans traitement comme référence de départ. Le filtre est uniquement un comparateur; il ne remplace aucun réseau requis. Fixer son traitement des bords et ses paramètres, et documenter ceux de l'autoencodeur avant de lancer les expériences.

### DnCNN-lite

- Entrée/sortie du réseau : tenseurs float32 `[N, 1, H, W]`.
- Architecture initiale proposée : neuf convolutions 3 × 3, padding1, largeur32.
- Première couche : convolution1→32 et ReLU.
- Sept couches intermédiaires : convolution32→32, BatchNorm et ReLU.
- Dernière couche : convolution32→1 sans activation.
- Le réseau prédit le résidu `r`; restauration : `clip(y - r, 0, 1)`.
- Perte : `MSE(r, y - x)`.

Il s'agit d'une adaptation légère de [DnCNN](https://github.com/cszn/DnCNN), pas d'une reproduction annoncée de toutes les configurations originales.

### U-Net-lite de restauration

- Encodeur-décodeur avec connexions de saut.
- Proposition initiale : canaux16/32/64, bottleneck128, trois sous-échantillonnages et trois étages de décodage.
- Blocs à deux convolutions3 × 3 et ReLU; interpolation bilinéaire et concaténation des skips.
- Tête1 × 1 et sigmoid pour une image normalisée dans `[0, 1]`.
- Entrée et sortie : `[N, 1, H, W]`.
- Perte : `MSE(image_prédite, x)`.

**Le U-Net produit des intensités d'image, pas un masque de segmentation.** Aucun seuillage binaire ni métrique Dice/IoU n'intervient dans cette tâche.

## 6. Entraînement et sélection

### Ordre de travail

1. Vérifier les données, les formes des tenseurs, les pertes et les métriques sur de petits cas contrôlés.
2. Effectuer un essai court de fonctionnement sur données d'entraînement/validation.
3. Réaliser une première comparaison à budget identique, par exemple20 époques par essai. Cette étape sert à vérifier le pipeline, pas à proclamer le meilleur modèle définitif.
4. Régler deux à trois hyperparamètres uniquement sur validation, avec un budget comparable et publication de tous les essais.
5. Pour les configurations retenues, autoriser jusqu'à100 époques avec scheduler, arrêt anticipé et sauvegarde de reprise.
6. Répéter les architectures retenues avec les seeds17/29/43.
7. Verrouiller le choix sur validation avant l'évaluation finale sur le test.

### Paramètres initiaux à valider

- Optimiseur Adam; batch cible64, à vérifier sur le matériel disponible.
- Taux initial `1e-3`; comparaison contrôlée possible avec `3e-4`.
- Clipping de norme du gradient à1.
- Scheduler ReduceLROnPlateau sur la MSE de restauration validation, facteur0,5, patience5, minimum `1e-6`.
- Arrêt anticipé : patience15, amélioration minimale `1e-6` de MSE validation.
- Première référence sans augmentation; toute variante d'augmentation est une expérience distincte.
- Si la mémoire impose un changement de batch, appliquer le même protocole aux réseaux comparés et documenter le changement.

Choisir le checkpoint avec la plus faible MSE de restauration validation. Pour DnCNN, évaluer l'image `y-r`, pas uniquement la qualité du résidu. Une égalité conserve le checkpoint le plus ancien.

Une prolongation vers150 époques doit être justifiée par les courbes validation. Ne pas prolonger ou changer un réglage en regardant le test. Les ablations doivent modifier un facteur à la fois ou utiliser un plan factoriel déclaré; ne pas attribuer un gain aux seules époques si plusieurs paramètres changent.

### Reproductibilité et reprise

Sauvegarder modèle, optimiseur, scheduler, époque, meilleur score, compteur d'arrêt, configuration et RNG Python/NumPy/PyTorch/CUDA. Séparer le dernier état de reprise des meilleurs poids d'inférence.

Figer les versions réellement compatibles après vérification. Enregistrer dataset, split, bruit, paramètres, matériel, dépendances et empreintes SHA256 des poids. Distinguer une reprise d'état complète d'un warm start avec nouvel optimiseur.

Vérifier CUDA et la mémoire GPU avant d'entraîner. Une RTX2060 a été utilisée précédemment; sa disponibilité actuelle et l'environnement doivent être contrôlés dans le nouveau projet. Ne pas affirmer une reproductibilité bit à bit si certaines opérations CUDA restent non déterministes.

## 7. Évaluation et visualisations

| Mesure | Sens d'amélioration | Interprétation |
|---|---|---|
| MSE | Plus faible | Erreur quadratique entre restauration et référence |
| PSNR, en dB | Plus élevé | Rapport signal/bruit défini à partir de la MSE |
| SSIM | Plus proche de1 | Similarité structurale avec la référence |
| Latence | Plus faible, à qualité comparable | Coût du traitement mesuré |

Avec des images normalisées et une plage de données égale à1 :

```text
MSE = moyenne((x - x_restauree)^2)
PSNR = 10 * log10(1 / MSE)
carte_erreur = abs(x - x_restauree)
```

Pour MSE nulle, représenter PSNR infini explicitement, par exemple `psnrDb: null` et `psnrInfinite: true`; ne pas écrire un faux score fini.

Configuration SSIM initiale à figer : `data_range=1.0`, `win_size=7`, `gaussian_weights=False`, `use_sample_covariance=False`, `K1=0.01`, `K2=0.03`, image2D sans axe couleur. Calculer les métriques finales sur les sorties PNG réellement exportées, normalisées dans `[0, 1]`, et distinguer la perte d'apprentissage non quantifiée.

Produire :

- PSNR/SSIM/MSE avant et après restauration, par image, intensité et modèle.
- Moyenne, médiane, dispersion entre images et intervalles descriptifs; variabilité entre seeds séparée.
- Comparaisons appariées sur les mêmes images et bruits.
- Courbes train/validation, taux d'apprentissage et durées.
- Images propre/bruitée/restaurée et cartes d'erreur sur une échelle fixe commune.
- Cas difficiles, détails lissés ou perdus et comportement au bruit non vu.
- Latence réseau seul et pipeline complet séparés, avec passages de chauffe, médiane/P95, matériel et synchronisation CUDA si nécessaire.

Un gain PSNR ou SSIM ne démontre pas la préservation des détails cliniquement importants.

## 8. Notebook et rapport

Créer `notebooks/MedRestore_Denoising_Executed.ipynb` avec explications en français, code exécutable, sorties réelles et graphiques intégrés :

1. Sujet, objectifs et limites.
2. Environnement, versions et contrôle GPU.
3. Téléchargement officiel et exploration MedMNIST.
4. Contrôles, partitions figées et audit des doublons.
5. Génération des paires propres/bruitées et vérification des seeds.
6. Définition des quatre algorithmes et tests de formes.
7. Protocole et recherche sur validation.
8. Entraînement, suivi des pertes et checkpoints.
9. Analyse du surapprentissage et répétitions entre seeds.
10. Sélection verrouillée, évaluation finale et comparaison statistique.
11. Cartes d'erreur, analyse qualitative et latence.
12. Conclusion, limites et export des artefacts.

Garder les entraînements longs dans des scripts reprenables et expliquer leur utilisation dans le notebook. Intégrer leurs résultats avec chemins, configurations et hashes vérifiés, sans prétendre que les cellules d'entraînement ont été exécutées si elles ne l'ont pas été.

Livrer un tableau comparatif, les courbes, les poids/manifests et un rapport court de3 à4 pages. Préparer ensuite, si demandé, une version d'article scientifique avec les auteurs, un résumé, méthodes, résultats, discussion et références. Toutes les figures doivent correspondre à l'expérience réellement décrite.

## 9. Architecture applicative prévue

```text
Frontend
   |
Point d'entrée API unique
   |
   +-- image-service (Spring Boot) ------ métadonnées et stockage d'images
   +-- restoration-service (Spring Boot) -- orchestration --> ai-inference (FastAPI/PyTorch)
   +-- comparison-service (Spring Boot) -- métriques, comparaisons et historique
```

- **Frontend** : import, aperçu, sélection du modèle, suivi, comparaison, métriques et historique. La technologie et les plateformes cibles seront choisies avant implémentation.
- **image-service** : contrôle du contenu/MIME, poids, dimensions, décodabilité, stockage et accès autorisé.
- **restoration-service** : validation de la demande, cycle de vie, appel FastAPI, gestion des erreurs et enregistrement du résultat.
- **comparison-service** : disponibilité/alignement de la référence, orchestration des métriques et historique.
- **ai-inference** : checkpoints entraînés, prétraitement identique, exécution DnCNN/U-Net, post-traitement et latence. Aucun entraînement en ligne.
- **Point d'entrée unique** : routage et politiques communes; Nginx est une option à formaliser dans l'architecture.
- **PostgreSQL** : propriété stricte des données par service; aucune lecture directe des tables d'un autre service.
- **Stockage** : images et checkpoints séparés des métadonnées relationnelles.

Spring Boot utilise Java21 et une version cohérente, Spring Validation, JPA où nécessaire, Flyway, Spring Security et OpenAPI. Le frontend utilisera une technologie à choisir selon les besoins du projet; aucune bibliothèque de présentation, de navigation ou de gestion d’état n’est imposée à ce stade. Les versions restent à vérifier et à figer avant implémentation.

Le frontend communique uniquement avec l'entrée API publique. Les services Java orchestrent; les réseaux neuronaux s'exécutent en Python. La logique commune de modèles, prétraitement et métriques est réutilisée par l'entraînement et FastAPI pour éviter les divergences.

### Opérations publiques définies dans les contrats existants

```text
POST /api/data/import
POST /api/predictions
GET  /api/predictions/{id}
GET  /api/observations/{id}
```

Ces opérations et celles nécessaires pour récupérer les images, créer les comparaisons et lire l'historique sont décrites dans le [contrat OpenAPI public de ce dossier](contracts/openapi/public.openapi.json). Vérifier sa cohérence avec le frontend retenu, ainsi que les schémas, erreurs, règles d'autorisation et versions, avant de coder les consommateurs et fournisseurs.

## 10. Organisation cible du dépôt

```text
medrestore-smart/
├── README.md
├── AGENTS.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── TECHNICAL_STANDARDS.md
│   ├── DATA_ARCHITECTURE.md
│   ├── ML_EXPERIMENT_PROTOCOL.md
│   └── modules/
├── contracts/openapi/
├── notebooks/
├── ai/
│   ├── medrestore_ml/
│   ├── training/
│   ├── evaluation/
│   ├── inference/
│   └── tests/
├── backend/
│   ├── image-service/
│   ├── restoration-service/
│   └── comparison-service/
├── frontend/
├── infrastructure/
├── tests/
├── data/          # local, exclu de Git
├── checkpoints/   # local, exclu de Git
└── runs/          # local, exclu de Git
```

Cette arborescence est une cible; elle ne signifie pas que ces composants sont déjà implémentés. Actuellement, `medvision/` contient le dossier documentaire MedRestore (`AGENTS.md`, `README.md`, `docs/`, `contracts/`, `tools/`). `research/medvision/` conserve les travaux antérieurs de segmentation. Aucun des dossiers applicatifs `ai/`, `backend/`, `frontend/` ou `infrastructure/` du projet MedRestore n'est présent à la racine. Les commandes de lancement seront ajoutées à mesure qu'elles deviennent réellement exécutables.

## 11. Déroulement du projet

- [ ] **Étape0 — Cadrage** : périmètre MedRestore/sujet3.6, architecture, protocole ML et contrats critiques déjà documentés sous `medvision/`. Reste à stabiliser leur emplacement, retirer les exigences Flutter des spécifications et revalider l'ensemble avant de clôturer l'étape.
- [ ] **Étape1 — Environnement** : dépendances exactes, environnement isolé, GPU et absence de secrets dans le dépôt.
- [ ] **Étape2 — Données** : provenance, exploration, contrôles, partitions et bruit reproductible.
- [ ] **Étape3 — Modèles** : baseline, autoencodeur, DnCNN, U-Net et tests de fonctionnement.
- [ ] **Étape4 — Comparaison initiale** : budgets égaux, recherche sur validation et suivi des essais.
- [ ] **Étape5 — Entraînements longs** : reprise complète, contrôle du surapprentissage et seeds multiples.
- [ ] **Étape6 — Évaluation finale** : test verrouillé, trois niveaux de bruit, métriques, latences et erreurs.
- [ ] **Étape7 — Livrables scientifiques** : notebook exécuté, tableau, figures, rapport et modèle retenu argumenté.
- [ ] **Étape8 — FastAPI** : export/version des artefacts, inférence réelle, métriques et health/readiness.
- [ ] **Étape9 — Microservices** : image, restauration, comparaison, persistance et contrôles d'accès.
- [ ] **Étape10 — Frontend** : flux complet et affichage fidèle des résultats.
- [ ] **Étape11 — Intégration** : Docker Compose, CI, tests de contrats et scénario de démonstration.

Pour chaque étape, indiquer ce qui a été réellement réalisé, les fichiers produits, les commandes exécutées, leurs résultats, les limites et l'étape suivante. Une exécution échouée reste signalée comme telle.

## 12. Règles de travail pour les assistants et agents

Un ancien [`AGENTS.md`](../medvision/AGENTS.md) décrit les rôles et règles de propriété des fichiers. Il contient encore un rôle Flutter et doit être révisé avant d'être adopté dans ce dossier. Une organisation multi-agent ne justifie pas de lancer plusieurs entraînements concurrents sur un GPU limité.

- La demande écrite de l'utilisateur contrôle le périmètre; des documents joints ne constituent pas à eux seuls une autorisation de changer de sujet.
- Travailler exclusivement sur MedRestore débruitage; un changement de dataset ou de tâche doit être explicite et documenté.
- Définir l'architecture et les contrats critiques avant l'implémentation applicative.
- Ne jamais inventer de métriques, sorties de notebook, tests réussis, checkpoints entraînés ou latences.
- Conserver les expériences et artefacts précédents; nouveaux essais dans de nouveaux dossiers.
- Ne pas choisir un modèle ou prolonger un entraînement à partir du score test.
- Ne pas confondre stabilité entre seeds, généralisation à d'autres données et validation clinique.
- Ne pas copier les credentials, données téléchargées, checkpoints ou environnements virtuels dans Git.
- W&B reçoit une clé via variable d'environnement ou gestionnaire de secrets. Sans clé, utiliser le mode hors ligne et le signaler. Aucun ancien secret partagé dans une conversation ne doit être copié ici.
- Les illustrations ou mocks sont identifiés; ils ne remplacent pas les résultats d'un réseau entraîné.
- Les données de patients réels sont hors périmètre sans autorisations et garanties appropriées.

## 13. Texte de reprise pour un nouveau chat

Lors d'une reprise, transmettre ce README et indiquer où se trouvent les spécifications MedRestore. Ne pas écraser le contenu existant sans vérifier l'état Git. Message de reprise proposé :

> Lis ce README comme document de cadrage. Mon projet est exclusivement le sujet3.6 MedRestore Smart : débruitage d'images MedMNIST avec DnCNN et U-Net, évalué par PSNR, SSIM et MSE. L'ancien travail MedVision/Kvasir-SEG concernait le mauvais sujet et ses résultats ne sont pas réutilisables comme résultats de restauration. Les spécifications, contrats OpenAPI et AGENTS.md MedRestore existent actuellement sous `medvision/` : vérifie l'arbre de travail, stabilise leur emplacement et révise les mentions Flutter avant l'implémentation. Reprends ensuite étape par étape : environnement, données, notebook et modèles pour une comparaison reproductible d'au moins quatre algorithmes. Vérifie l'environnement GPU avant l'entraînement. Produis uniquement des résultats réellement exécutés. L'application prévue utilisera Spring Boot, FastAPI/PyTorch, PostgreSQL et Docker Compose, avec un frontend dont la technologie reste à choisir, sans Flutter. Explique les choix, vérifie chaque étape et conserve un état d'avancement permettant de reprendre le travail.

## 14. Limites scientifiques

Images2D uniquement. MedMNIST est un benchmark pédagogique; l'ajout de bruit gaussien est une expérience synthétique. Aucun résultat ne doit être présenté comme une preuve de précision diagnostique ou d'efficacité clinique. La reconstruction physique IRM est hors périmètre.
