# Sprint 2 · Conception détaillée

## Processus et cas d'utilisation

| Cas | Acteur, déclencheur et préconditions | Scénario nominal | Variantes et état final |
|---|---|---|---|
| UC1 Importer et lire | Utilisateur authentifié, fichier PNG/JPEG 2D, clé d'idempotence UUID. | La gateway transmet le multipart. Image valide, convertit en PNG, calcule le hash et associe l'objet au propriétaire. Il renvoie 201 et son identifiant. L'utilisateur peut lire les métadonnées et les octets. | Média incorrect 415 ; taille > 5 Mio 413 ; dimensions/mode/décodage 422 ; requête répétée identique → même ressource ; même clé avec contenu différent → 409. |
| UC2 Restaurer | Utilisateur authentifié, image détenue, version exacte du modèle et clé UUID. | Restauration valide image et modèle, crée QUEUED et l'outbox, répond 202. Le worker récupère la source via Image, appelle l'IA, fait stocker entrée canonique et restauration, puis marque SUCCEEDED. Le client suit le job via GET. | Modèle inconnu ou incompatible 422 ; indisponibilité 503 avant acceptation. Échec définitif ou échéance après acceptation → état FAILED avec cause et lecture HTTP 200. |
| UC3 Comparer | Utilisateur authentifié, un ou deux jobs SUCCEEDED détenus, clé UUID. | Comparaison vérifie les sources, prétraitements et hashes canoniques. Elle accepte le job et publie via l'outbox. Si une référence est fournie, l'utilisateur confirme son alignement et le worker demande les mesures à l'IA, puis fait stocker les cartes et la référence canonique. | Sans référence, SUCCEEDED avec UNAVAILABLE_NO_REFERENCE et comparaison visuelle. Jobs non terminés → 409 ; référence incompatible ou deux versions d'un même modèle → 422. Échec du worker → FAILED sans résultats partiels. |
| UC4 Consulter modèles et historique | Utilisateur authentifié. | Lire le catalogue par la gateway. Consulter prédictions et observations, paginées séparément, avec curseur signé lié à l'opération et à l'utilisateur. Lire les PNG associés via Image. | Ressource étrangère → 404 ; image expirée du propriétaire → 410 ; curseur invalide → 400 ; catalogue inaccessible → 503. |
| UC5 Contrôler la disponibilité | Exploitant, réseau privé. | Monter les bundles approuvés, charger et vérifier l'empreinte et le manifeste, consulter santé, traces et métriques. | La readiness signale l'indisponibilité du service IA selon le contrat. Un modèle sans bundle vérifié est indisponible. |

[UML global](uml/global-use-cases.puml) · BPMN 2.0 [Import](bpmn/import.bpmn), [Restauration](bpmn/restoration.bpmn), [Comparaison](bpmn/comparison.bpmn). Ces BPMN modélisent la collaboration métier ; les séquences UML détaillent REST, AMQP et les écritures. Les couloirs distinguent les services impliqués.

## Diagrammes UML

Les vues de classes décrivent la conception cible. Elles précisent les attributs et opérations, les DTO, les dépendances et les cardinalités principales. Les noms de champs échangés suivent les contrats OpenAPI.

| Service | Cas d'utilisation | Classes | Séquence principale et variantes | Architecture interne |
|---|---|---|---|---|
| Gateway | [UC](uml/gateway-use-cases.puml) | [Classes](uml/gateway-classes.puml) | [Authentification et routage](uml/gateway-sequence.puml) | [Composants](uml/gateway-components.puml) |
| Image | [UC](uml/image-use-cases.puml) | [Classes](uml/image-classes.puml) | [Import et stockage](uml/image-sequence.puml) | [Composants](uml/image-components.puml) |
| Restauration | [UC](uml/restoration-use-cases.puml) | [Classes](uml/restoration-classes.puml) | [Acceptation et exécution](uml/restoration-sequence.puml) | [Composants](uml/restoration-components.puml) |
| Comparaison | [UC](uml/comparison-use-cases.puml) | [Classes](uml/comparison-classes.puml) | [Comparaison avec ou sans référence](uml/comparison-sequence.puml) | [Composants](uml/comparison-components.puml) |
| IA | [UC](uml/inference-use-cases.puml) | [Classes](uml/inference-classes.puml) | [Chargement, inférence et métriques](uml/inference-sequence.puml) | [Composants](uml/inference-components.puml) |

## Modèles de données

Les bases PostgreSQL appartiennent chacune à un service. PK = clé primaire, FK = clé étrangère interne, UQ = unicité. Les UUID de ressources externes sont contrôlés par REST. Le modèle ci-dessous décrit le stockage logique, les contrats OpenAPI décrivent les DTO.

| Service | Entité (champs principaux) | Clés, cardinalités et contraintes |
|---|---|---|
| Image | `image(image_id uuid, owner_id uuid, kind enum, width int, height int, channels int, source_mime text, stored_bytes bigint, sha256 char(64), object_key text?, source_image_id uuid?, producer_id uuid?, slot text?, preprocessing_version text?, created_at timestamptz, expires_at timestamptz, deleted_at timestamptz?)` | PK image_id. UQ object_key et (owner_id, producer_id, slot) pour les dérivés. FK (owner_id, source_image_id) vers image avec cible UQ (owner_id, image_id). Un dérivé a une source ; une source a 0..n dérivés. L'object_key reste privé. Tombstone conservé après purge pour 410. |
| Image | `idempotency(owner_id uuid, operation text, key uuid, request_hash char(64), resource_id uuid, expires_at timestamptz)` | PK (owner_id, operation, key), FK ressource Image. |
| Restauration | `prediction(restoration_id uuid, owner_id uuid, image_id uuid, model_id text, model_version text, checkpoint_sha256 char(64), preprocessing_version text, status enum, canonical_input_image_id uuid?, canonical_input_sha256 char(64)?, restored_image_id uuid?, inference_ms double?, processing_ms double?, created_at timestamptz, started_at timestamptz?, completed_at timestamptz?, deadline_at timestamptz, lease_until timestamptz?, failure jsonb?)` | PK restoration_id. Index (owner_id, created_at DESC, restoration_id DESC), index sur les 3 identifiants d'image pour la rétention. Sorties et latences complètes en SUCCEEDED ; échec uniquement en FAILED. |
| Comparaison | `observation(observation_id uuid, owner_id uuid, input_image_id uuid, canonical_input_image_id uuid, reference_image_id uuid?, canonical_reference_image_id uuid?, alignment_asserted boolean, status enum, metrics_status enum, metric_config jsonb, noisy_metrics jsonb?, noisy_error_map_image_id uuid?, created_at timestamptz, started_at timestamptz?, completed_at timestamptz?, deadline_at timestamptz, lease_until timestamptz?, failure jsonb?)` | PK observation_id. Historique indexé par propriétaire, date et id. Références d'image et carte indexées pour la rétention. Une référence fournie exige alignment_asserted=true. Les métriques et cartes existent seulement en AVAILABLE. |
| Comparaison | `observation_item(observation_id uuid, position smallint, restoration_id uuid, model_id text, model_version text, restored_image_id uuid, inference_ms double, metrics jsonb?, error_map_image_id uuid?)` | PK (observation_id, position), FK observation. 1..2 items, position 1 ou 2, UQ (observation_id, restoration_id) et (observation_id, model_id). |
| Restauration et comparaison | `idempotency(owner_id uuid, operation text, key uuid, request_hash char(64), resource_id uuid, expires_at timestamptz)` | Instances locales, PK (owner_id, operation, key) et FK vers le job local. |
| Restauration et comparaison | `outbox(event_id uuid, job_id uuid, event_type text, payload jsonb, created_at timestamptz, published_at timestamptz?, attempts int, next_attempt_at timestamptz)` | PK event_id, FK job local, UQ (job_id, event_type). Un job accepté a exactement un événement d'acceptation. Index pour les publications dues. |
| Gateway | Routes et paramètres de sécurité | Configuration versionnée avec surcharges d'environnement, aucun stockage transactionnel. |
| IA | `ModelBundle(model_id, model_version, checkpoint_sha256, preprocessing_version, approved_for_serving, ready)` | Registre en mémoire indexé par (model_id, model_version). Un bundle référence un manifeste et des poids immuables. Les PNG, métriques et cartes transitent dans les DTO de réponse. |

États persistés de job `QUEUED → PROCESSING → SUCCEEDED / FAILED`. Une reprise technique peut reprendre un lease expiré avant l'échéance. Le worker compare le bail en finalisant pour empêcher une ancienne tentative d'écraser le résultat. Les sorties utilisent des slots stables par producteur. Pour la rétention, un job créé protège ses entrées référencées ; les vérifications indisponibles diffèrent la purge. Les métadonnées de référence ne quittent jamais leur périmètre propriétaire.

## Catalogue REST

Les [contrats public](../../contracts/openapi/public.openapi.json) et [interne](../../contracts/openapi/internal.openapi.json) spécifient tous les champs des DTO, contraintes, en-têtes, media types, exemples et enveloppes d'erreur. Les POST publics exigent Idempotency-Key UUID ; les réponses 202 comprennent Location et Retry-After. Les JWT sont vérifiés sur les routes publiques. Les appels internes utilisent jeton de service, corrélation et X-Owner-ID quand une ressource du propriétaire est concernée.

| Propriétaire | Méthode et chemin | Entrée → sortie | Succès et erreurs métier principales |
|---|---|---|---|
| Image | POST /api/data/import | multipart file → Image | 201 ; 400, 409, 413, 415, 422 |
| Image | GET /api/images/{id} | UUID → Image | 200 ; 404, 410 |
| Image | GET /api/images/{id}/content | UUID → PNG | 200 ; 404, 410, 503 |
| Image | GET /internal/v1/images/{id} | UUID → Image | 200 ; 404, 410 |
| Image | GET /internal/v1/images/{id}/content | UUID → PNG | 200 ; 404, 410, 503 |
| Image | POST /internal/v1/images/derived | DerivedRequest → Image | 201 ; 404, 409, 422 |
| Restauration | POST /api/predictions | PredictionRequest → Prediction | 202 ; 404, 409, 422, 429, 503 |
| Restauration | GET /api/predictions | limit, cursor → PredictionPage | 200 ; 400 |
| Restauration | GET /api/predictions/{id} | UUID → Prediction | 200 ; 404 |
| Restauration | GET /api/models | — → ModelList | 200 ; 503 |
| Restauration | GET /internal/v1/predictions/{id} | UUID → Prediction | 200 ; 404 |
| Restauration | GET /internal/v1/restoration/image-references/{id} | UUID → ReferenceCheck | 200 ; 503 |
| Comparaison | POST /api/comparisons | ComparisonRequest → Observation | 202 ; 404, 409, 422, 429, 503 |
| Comparaison | GET /api/observations/{id} | UUID → Observation | 200 ; 404 |
| Comparaison | GET /api/observations | limit, cursor → ObservationPage | 200 ; 400 |
| Comparaison | GET /internal/v1/comparison/image-references/{id} | UUID → ReferenceCheck | 200 ; 503 |
| IA | GET /internal/v1/models | — → ModelList | 200 ; 503 |
| IA | POST /internal/v1/infer | InferRequest → InferResult | 200 ; 422, 429, 503 |
| IA | POST /internal/v1/metrics | MetricsRequest → MetricsResult | 200 ; 422, 429, 503 |
| IA | GET /health/live | — → Health | 200 ; 503 |
| IA | GET /health/ready | — → Health | 200 ; 503 |

**Gateway.** Publie les routes publiques de ce tableau avec les mêmes DTO et codes. Les erreurs transversales suivent Problem (`application/problem+json`) : syntaxe 400, authentification 401, limitation 429, erreur interne 500, réponse amont invalide 502, indisponibilité 503 et délai 504. Le socle Java expose aussi GET /actuator/health, /actuator/health/liveness et /actuator/health/readiness (réponse Actuator 200 UP ou 503 DOWN) pour les quatre applications Java.

## Catalogue des événements métier

| Événement | Producteur → abonné | Exchange / routing key | File de travail / file de quarantaine |
|---|---|---|---|
| Restauration acceptée | Outbox Restauration → worker Restauration | `medrestore.jobs.v1` / `restoration.requested.v1` | `restoration.requests.v1` / `restoration.dead.v1` |
| Comparaison acceptée | Outbox Comparaison → worker Comparaison | `medrestore.jobs.v1` / `comparison.requested.v1` | `comparison.requests.v1` / `comparison.dead.v1` |
| Gateway, Image et IA | Aucun producteur ou consommateur AMQP dans cette version. Les effets de ces services sont exposés par REST. | — | — |

L'enveloppe [JSON Schema](events/schemas.json) contient eventId, type, occurredAt, correlationId, ownerId et restorationId ou observationId dans payload. Aucun pixel ni secret ne traverse le broker. L'exchange de travail est direct et durable. Les queues de travail et de quarantaine sont durables, liées par clé de routage à leurs exchanges respectifs. Les rejets définitifs passent par `medrestore.jobs.dead.v1` avec la même routing key. Les messages sont persistants. L'outbox attend la confirmation de publication et détecte les messages non routés avant de marquer une ligne publiée. Les workers relisent leur base, contrôlent ownerId et réclament atomiquement le job. Ils acquittent après persistance d'un état terminal ou d'après la stratégie de reprise, sans boucle de requeue immédiate. Une livraison concurrente ne peut pas remplacer un bail actif. Le reaper remet en circulation les traitements interrompus avant leur échéance et ferme les jobs expirés en FAILED. La terminaison est observable par les GET publics.

## Cohérence

- Les routes et DTO sont repris des contrats existants. Le modèle et son empreinte restent identiques de la validation à l'inférence.
- Image possède tous les PNG, y compris les sorties, références canoniques et cartes d'erreur. Restauration et Comparaison en conservent les identifiants.
- Les BPMN séparent les réponses d'acceptation et la fin du travail. Les séquences détaillent la frontière transactionnelle outbox et le suivi REST.
- Les résultats sans référence ne contiennent ni métriques fictives ni cartes. PSNR infini est exprimé avec `psnrDb=null` et `psnrInfinite=true`.
