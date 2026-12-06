# MedRestore Smart · Sprints 1 et 2

Le dossier répond au sujet de conception microservices en deux sprints. Les applications Java 21 sont dans [backend](../../backend/README.md). L'inférence FastAPI, le stockage, les workers et les API métier sont décrits ici pour l'étape de développement.

| Livrable | Fichier |
|---|---|
| Architecture globale, fiches, communications, technologies, bases et justification | [Sprint 1](sprint-1-architecture.md) |
| Processus d'import, de restauration et de comparaison | [Import BPMN](bpmn/import.bpmn), [Restauration BPMN](bpmn/restoration.bpmn), [Comparaison BPMN](bpmn/comparison.bpmn) |
| Cas d'utilisation global et descriptions textuelles | [UML global](uml/global-use-cases.puml), [Descriptions](sprint-2-conception.md) |
| Cas d'utilisation, classes, séquences, architecture interne par service | [Index UML](sprint-2-conception.md#diagrammes-uml) |
| Modèles de données, API REST et événements par service | [Catalogues du sprint 2](sprint-2-conception.md) et [schémas des événements](events/schemas.json) |

Les fichiers BPMN 2.0 incluent le placement des éléments et s'ouvrent dans un modeleur compatible, par exemple Camunda Modeler ou bpmn.io. Les fichiers `.puml` s'ouvrent avec PlantUML. La [galerie](../../output/diagrams/index.html) réunit les aperçus et l'[architecture modifiable](../../output/diagrams/architecture.drawio) s'ouvre dans diagrams.net.

Depuis la racine du dépôt, lancer `python -m tools.validate_contracts` pour contrôler les contrats REST et `python -m tools.validate_sprint_design` pour vérifier la couverture REST, les schémas événementiels et les références BPMN.
