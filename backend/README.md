# MedRestore · Socle Spring Boot

Projet Maven multi-module, Java 21. Consulter les [livrables des sprints 1 et 2](../docs/sprints/README.md) pour l'architecture, les processus et les contrats à implémenter.

| Module | Port local par défaut | Responsabilité cible |
|---|---:|---|
| api-gateway | 8080 | Entrée unique, validation du JWT et routage des opérations publiques |
| image-service | 8081 | Import, stockage et lecture des images |
| restoration-service | 8082 | Jobs de restauration et orchestration de l'inférence |
| comparison-service | 8083 | Jobs de comparaison et historique |

Lancer les services et leurs dépendances avec `docker compose up --build -d` depuis la racine. Voir la [procédure de démonstration](../docs/LOCAL_DEMO.md) pour l'authentification, les images d'exemple et les commandes de vérification.

Avec un JDK 21 et Maven 3.9, `mvn verify` construit les modules depuis ce dossier. Les services métier utilisent PostgreSQL. La restauration et la comparaison utilisent aussi RabbitMQ pour les traitements asynchrones. Les paramètres de connexion, les URL privées et les jetons sont fournis dans `compose.yaml`.
