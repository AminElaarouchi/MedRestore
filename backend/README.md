# MedRestore · Socle Spring Boot

Projet Maven multi-module, Java 21. Consulter les [livrables des sprints 1 et 2](../docs/sprints/README.md) pour l'architecture, les processus et les contrats à implémenter.

| Module | Port local par défaut | Responsabilité cible |
|---|---:|---|
| api-gateway | 8080 | Entrée unique, validation du JWT et routage des opérations publiques |
| image-service | 8081 | Import, stockage et lecture des images |
| restoration-service | 8082 | Jobs de restauration et orchestration de l'inférence |
| comparison-service | 8083 | Jobs de comparaison et historique |

Depuis ce dossier, avec un JDK 21 actif et Maven 3.9 :

```powershell
mvn verify
java -jar image-service/target/image-service-0.1.0-SNAPSHOT.jar
```

Dans des terminaux distincts, utiliser la même commande avec `restoration-service`, `comparison-service` et `api-gateway`. Vérifier ensuite `http://127.0.0.1:8080/actuator/health` et les ports 8081, 8082 et 8083. Le serveur écoute en local par défaut. `SERVER_PORT` et `SERVER_ADDRESS` permettent une surcharge. Démarrer les services Java ne nécessite ni base ni broker.

Après le build, `python smoke.py` vérifie le démarrage des quatre JAR sur des ports libres, les trois sondes Actuator et le refus d'une requête non authentifiée à la gateway.

La gateway est fermée par défaut sur `/api/**`. Pour activer la validation JWT lors de l'intégration, renseigner `SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_ISSUER_URI` et `SPRING_SECURITY_OAUTH2_RESOURCESERVER_JWT_AUDIENCES` avec les valeurs de votre fournisseur OIDC. Les trois URL cibles se règlent avec `IMAGE_SERVICE_URL`, `RESTORATION_SERVICE_URL` et `COMPARISON_SERVICE_URL`. Les routes publiques correspondent aux contrats OpenAPI. Les endpoints métier, la vérification des propriétaires, PostgreSQL, les workers RabbitMQ, le service FastAPI et le déploiement Compose sont des éléments de la conception, à implémenter après les deux sprints. Les endpoints Actuator sont ceux du socle et n'indiquent pas la disponibilité du métier.
