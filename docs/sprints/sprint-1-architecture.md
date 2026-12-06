# Sprint 1 · Architecture microservices

## Besoins et acteurs

| ID | Besoin fonctionnel | Acteur |
|---|---|---|
| F1 | Déposer une image 2D bruitée et, au besoin, une image de référence. Consulter les PNG autorisés. | Utilisateur authentifié |
| F2 | Choisir une version disponible de DnCNN ou U-Net, demander une restauration et suivre son état. | Utilisateur authentifié |
| F3 | Comparer une ou deux restaurations, visualiser les sorties et consulter l'historique. Avec une référence alignée, obtenir MSE, PSNR, SSIM et cartes d'erreur. | Utilisateur authentifié |
| F4 | Déployer et contrôler les modèles approuvés, suivre la santé et les traitements en échec. | Exploitant |
| F5 | Émettre des jetons utilisateur et publier les clés de validation. | Fournisseur d'identité OIDC |

Le périmètre est pédagogique et couvre le débruitage d'images biomédicales 2D. Les traitements utilisent une entrée canonique en niveaux de gris de 64 × 64.

| ID | Exigence non fonctionnelle | Critère de conception |
|---|---|---|
| NF1 | Isolation par propriétaire | Jeton Bearer, propriétaire issu d'un principal vérifié, filtrage par propriétaire sur chaque ressource. |
| NF2 | Bornes et réactivité | Téléversement limité à 5 Mio, dimensions 64–2048 px par axe, échéance REST de 5 s pour les opérations JSON publiques hors transfert et 30 s pour les transferts. Échéance d'un travail de 180 s. |
| NF3 | Reprise et cohérence | Idempotence des POST, reprise des publications, déduplication des traitements et transitions d'état atomiques. |
| NF4 | Traçabilité | Identifiant de corrélation, modèle/version/hash et prétraitement figés, latences mesurées, aucun contenu pixel ni secret dans les journaux. |
| NF5 | Déploiement indépendant | Bases et comptes séparés, contrats versionnés, images Docker et une composition de développement prévue. |

## Diagramme d'architecture globale

![Architecture MedRestore Smart](../../output/diagrams/architecture.png)

[Fichier draw.io modifiable](../../output/diagrams/architecture.drawio) · La matrice ci-dessous détaille les appels REST entre les services métier.

<details>
<summary>Flux détaillés par service</summary>

```mermaid
flowchart LR
    U["Utilisateur / interface"] -->|"HTTPS + Bearer"| G["API Gateway"]
    IDP["Identité OIDC / JWKS"] -. "Validation des jetons" .-> G

    subgraph Private["Réseau privé Docker Compose"]
      G -->|"REST import / images"| I["image-service"]
      G -->|"REST modèles / prédictions"| R["restoration-service"]
      G -->|"REST comparaisons / observations"| C["comparison-service"]
      R -->|"REST images / sorties"| I
      C -->|"REST images / sorties"| I
      C -->|"REST prédiction réussie"| R
      I -->|"REST références de rétention"| R
      I -->|"REST références de rétention"| C
      R -->|"REST catalogue / inférence"| A["ai-inference"]
      C -->|"REST métriques"| A
      R -->|"outbox → job de restauration"| MQ["RabbitMQ"]
      C -->|"outbox → job de comparaison"| MQ
      MQ -->|"file restoration.requests.v1"| R
      MQ -->|"file comparison.requests.v1"| C
      I --- IDB[("image_db")]
      I --- PNG[("Volume PNG privé")]
      R --- RDB[("restoration_db")]
      C --- CDB[("comparison_db")]
      A --- W[("Bundles approuvés en lecture seule")]
      OPS["Actuator / Prometheus / OpenTelemetry"] -.-> G & I & R & C & A
    end
```

</details>

## Fiches des services

| Service / domaine | Responsabilités | Entrées et sorties | Données possédées |
|---|---|---|---|
| `api-gateway` / accès | Vérifie les JWT et applique les limites en périphérie, propage la corrélation, route les chemins publics. | HTTPS et jeton utilisateur → réponse du service propriétaire ou Problem. | Aucune donnée métier. |
| `image-service` / patrimoine image | Valide format, taille, décodage et dimensions. Sanitize en PNG, conserve contenu et métadonnées, vérifie la rétention. | Fichier utilisateur ou PNG dérivé → imageId et chemin public. Lecture → métadonnées ou PNG. | Images, emplacements privés, tombstones, clés d'import. |
| `restoration-service` / restauration | Valide l'image et la version exacte du modèle, accepte le job, pilote FastAPI, enregistre les deux images dérivées et les latences. | imageId et modèle/version → restorationId, état, sortie. | Prédictions, idempotence et outbox. |
| `comparison-service` / observations | Vérifie la compatibilité des jobs et de la référence facultative, délègue le calcul, conserve résultats et historique. | 1–2 restorationIds et référence facultative → observationId, état, sorties, métriques si disponibles. | Observations, items, métriques, idempotence et outbox. |
| `ai-inference` / calcul numérique | Vérifie les bundles au chargement, expose le catalogue, normalise l'entrée, restaure, calcule métriques et cartes. | PNG et modèle verrouillé → PNG et temps. PNG et référence → mesures et cartes. | Registre chargé en mémoire et bundles versionnés montés en lecture seule. |

## Matrice des communications

| Source | Destination | Mode | Contrat / usage |
|---|---|---|---|
| Interface | Gateway | HTTPS REST | API publique et lecture des états. |
| Gateway | Image, restauration, comparaison | HTTP REST privé | Routage par opération publique ; propagation du Bearer et de la corrélation. |
| Restauration | Image | REST | Lire la source, stocker MODEL_INPUT et RESTORED. |
| Comparaison | Restauration | REST | Lire de 1 à 2 prédictions du propriétaire. |
| Comparaison | Image | REST | Lire sources et sorties, stocker REFERENCE et ERROR_MAP. |
| Image | Restauration et comparaison | REST | Vérifier les références avant expiration ; différer la purge si la vérification est indisponible. |
| Restauration | IA | REST | Lire le catalogue, demander une inférence avec version et hash verrouillés. |
| Comparaison | IA | REST | Calculer métriques et cartes pour une référence compatible. |
| Restauration | RabbitMQ → worker de restauration | AMQP asynchrone | `restoration.requested.v1`, file `restoration.requests.v1`. |
| Comparaison | RabbitMQ → worker de comparaison | AMQP asynchrone | `comparison.requested.v1`, file `comparison.requests.v1`. |

Bases et volume sont accessibles uniquement à leurs services propriétaires. Les identifiants transfrontières sont des références logiques.

## Technologies et bases

| Composant | Technologies prévues | Stockage |
|---|---|---|
| Gateway | Java 21, Spring Boot 3.5, Spring Cloud Gateway Server MVC, Spring Security OAuth2 Resource Server | Aucun |
| Image | Java 21, Spring MVC, Validation, Spring Data JPA, Flyway | PostgreSQL `image_db`, volume PNG privé |
| Restauration | Java 21, Spring MVC, RestClient, JPA, Flyway, Spring AMQP | PostgreSQL `restoration_db` |
| Comparaison | Java 21, Spring MVC, RestClient, JPA, Flyway, Spring AMQP | PostgreSQL `comparison_db` |
| IA | Python, FastAPI, Pydantic, PyTorch et primitives numériques du dépôt | Bundles immuables et registre en mémoire |
| Infrastructure | Docker Compose, DNS Compose, variables d'environnement et secrets montés, RabbitMQ, OIDC, Actuator, Prometheus et OpenTelemetry | RabbitMQ durable ; applications sans écritures hors espaces propriétaires |

## Rapport de justification

**Découpage.** L'image a un cycle de vie et des contrôles d'accès propres. La restauration organise l'exécution d'un modèle et la comparaison travaille sur des restaurations terminées. Le calcul reste en Python pour réutiliser le prétraitement et les métriques du dépôt. PostgreSQL apporte des transactions et des contraintes pour les états et l'outbox. Un même serveur PostgreSQL local peut héberger les trois bases avec des rôles distincts. Les blobs restent dans un volume dédié à l'image.

**Échanges.** REST et Spring RestClient conviennent aux lectures et aux calculs bornés qui exigent une réponse. RabbitMQ apporte files de travail, accusés de réception et dead letters aux jobs acceptés en HTTP 202. L'état et le message outbox sont écrits dans la même transaction. Le sondage client lit l'état métier via REST. Les échanges synchrones gardent les formes des [contrats existants](../API_CONTRACTS.md).

**Découverte et configuration.** La gateway est le point d'entrée. Le DNS de Docker Compose tient lieu de registre de découverte pour un déploiement mono-hôte et les paramètres d'environnement tiennent lieu de Config Server. Le projet évite d'exploiter Eureka et Spring Cloud Config à cette échelle. Hôtes, clés et jetons sont fournis au déploiement. Java 21 et l'association Spring Boot 3.5.15 / Spring Cloud 2025.0.3 sont fixés dans Maven. [Release Spring Cloud](https://spring.io/blog/2026/06/11/spring-cloud-2025-0-3-aka-northfields-has-been-released/)

**Sécurité.** La cible utilise le Bearer utilisateur émis par un fournisseur OIDC. La gateway et les services métier valident le JWT, son émetteur, expiration et audience. L'identité est associée à un UUID propriétaire stable. La gateway élimine les en-têtes d'identité fournis par le client. En interne, chaque appel utilise un jeton propre au service et un owner issu du principal ou du job persisté. Les routes internes, services métier, AI et broker restent privés. Le stockage d'image contrôle les rôles de lecture/écriture et la propriété avant les accès.

**Résilience et exploitation.** Délais par appel et par job, reprise bornée des appels transitoires selon le contrat, limitation de concurrence IA et circuit breaker pour les dépendances. Une tâche de réconciliation clôt les jobs dépassant 180 s et les réclamations expirées peuvent reprendre avant cette échéance. L'absence de poids prêts produit une indisponibilité explicite. Prometheus mesure erreurs, latence REST et IA, file et âge de l'outbox ; les traces OpenTelemetry relient HTTP et AMQP par la corrélation, sans consigner d'image ni de jeton. Le socle actuel expose les endpoints Actuator de santé en local.
