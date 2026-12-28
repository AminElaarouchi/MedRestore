# MedRestore Smart — Tests de performance avec Apache JMeter

## 1. Qu'est-ce qu'Apache JMeter ?

**Apache JMeter** est un outil open-source écrit en Java permettant d'exécuter des **tests de performance, de charge et de stress** sur des applications web et des API REST. Il simule des utilisateurs virtuels concurrents et mesure précisément les temps de réponse, la latence, le débit (requêtes/seconde) et le taux d'erreur.

## 2. Pourquoi l'utiliser dans MedRestore ?

L'architecture MedRestore repose sur un point d'entrée unique (`http://localhost:4730` via Nginx), une authentification **Keycloak (OIDC + PKCE S256)**, une **API Gateway**, trois microservices **Spring Boot** (`image-service`, `restoration-service`, `comparison-service`), **PostgreSQL**, **RabbitMQ** et le service d'inférence **FastAPI**.

JMeter permet de vérifier :
- La stabilité de la chaîne complète sous charge concurrente.
- Les temps de réponse des API synchrones (`/api/models`, `/api/images/{id}`, `/api/predictions`, `/api/observations`).
- Le comportement du découplage asynchrone RabbitMQ + PostgreSQL.
- La résistance de Keycloak lors des connexions OIDC simultanées.
- Les limites de l'infrastructure locale sans impacter la production (tests strictement locaux, sans `ngrok`).

---

## 3. Prérequis et installation sous Windows

### Prérequis Java
JMeter 5.6.x nécessite **Java 8 à Java 21** (`java -version`). Votre poste dispose déjà de Java ; vérifiez-le avec :
```powershell
java -version
```

### Installation d'Apache JMeter (sur `D:\tools`)
1. Télécharger l'archive officielle `apache-jmeter-5.6.3.zip` depuis [jmeter.apache.org](https://jmeter.apache.org/download_jmeter.cgi) (et vérifier son empreinte SHA-512).
2. Extraire dans `D:\tools\apache-jmeter-5.6.3`.
3. Ajouter `JMETER_HOME` et mettre à jour le `PATH` (session courante ou variables d'environnement Windows) :
   ```powershell
   $env:JMETER_HOME = "D:\tools\apache-jmeter-5.6.3"
   $env:Path = "$env:JMETER_HOME\bin;$env:Path"
   jmeter --version
   ```

---

## 4. Structure du dossier `performance-testing/`

```text
performance-testing/
├── README.md
├── config/test-config.properties     # Paramètres par défaut (hôte, timeouts, seuils stress)
├── data/
│   ├── users.csv                     # Modèle CSV (remplacer le placeholder localement ou utiliser env vars)
│   ├── sample-noisy.png              # Image bruitée de test (copie locale)
│   └── sample-reference.png          # Image de référence propre (copie locale)
├── plans/
│   ├── medrestore-smoke-test.jmx     # 1 utilisateur, parcours complet bout-en-bout
│   ├── medrestore-load-test.jmx      # Charge configurable (10 / 50 / 100 utilisateurs)
│   └── medrestore-stress-test.jmx    # Paliers progressifs + arrêt automatique de sécurité
├── results/                          # Fichiers .jtl et .log horodatés (jamais écrasés)
├── reports/                          # Tableaux de bord HTML horodatés (jamais écrasés)
└── scripts/
    ├── common.ps1
    ├── run-smoke-test.ps1
    ├── run-load-test.ps1
    └── run-stress-test.ps1
```

---

## 5. Configuration de l'authentification (avant le premier test)

Par sécurité, aucun mot de passe réel n'est stocké dans `data/users.csv` ni `config/test-config.properties`.
Keycloak utilise le flux **Authorization Code + PKCE (S256)** sur le client `medrestore-web` (les plans JMeter exécutent ce flux réel automatiquement).

Avant de lancer un test dans votre session PowerShell, définissez les identifiants du compte de test local (voir `docs/LOCAL_DEMO.md`) :

```powershell
$env:MEDRESTORE_TEST_USER = "demo"
$env:MEDRESTORE_TEST_PASSWORD = "<VOTRE_MOT_DE_PASSE_LOCAL>"
```

*(Alternative : passez directement `-Username` et `-Password`, ou un jeton déjà obtenu via `-AccessToken` / `$env:MEDRESTORE_ACCESS_TOKEN`.)*

---

## 6. Lancer les tests

Depuis `D:\MedRestore\performance-testing` :

### A. Smoke Test (1 utilisateur, validation fonctionnelle complète)
```powershell
cd D:\MedRestore\performance-testing
.\scripts\run-smoke-test.ps1
```

### B. Load Test (10, 50 ou 100 utilisateurs concurrents)
```powershell
# 10 utilisateurs (rampe 20s, durée 60s)
.\scripts\run-load-test.ps1 -Users 10 -RampUpSec 20 -DurationSec 60

# 50 utilisateurs (rampe 30s, durée 90s)
.\scripts\run-load-test.ps1 -Users 50 -RampUpSec 30 -DurationSec 90

# 100 utilisateurs (rampe 45s, durée 120s)
.\scripts\run-load-test.ps1 -Users 100 -RampUpSec 45 -DurationSec 120
```

### C. Stress Test (paliers progressifs avec arrêt de sécurité)
Le plan monte par paliers (`15` → `35` → `60` utilisateurs) et **s'arrête automatiquement** si le taux d'erreur dépasse **`15 %`** ou si le temps de réponse moyen dépasse **`5000 ms`** (après un minimum de 20 requêtes) afin de ne pas saturer le PC :
```powershell
.\scripts\run-stress-test.ps1
```

### Commande JMeter manuelle (mode non-GUI)
```powershell
cd D:\MedRestore\performance-testing
jmeter -n -t plans\medrestore-load-test.jmx -q config\test-config.properties -JAUTH_USER=demo -JAUTH_PASSWORD="<MOT_DE_PASSE>" -l results\load-test.jtl -e -o reports\load-test
```

---

## 7. Lire les métriques et identifier les goulots d'étranglement

Ouvrez le fichier `index.html` affiché à la fin de l'exécution dans votre navigateur :

| Indicateur HTML Report | Signification | Seuil d'alerte indicatif (local) |
|---|---|---|
| **Error %** | Pourcentage de requêtes en échec HTTP ou assertion | `> 1 %` en Load Test |
| **Average / Median** | Temps de réponse moyen et médian (ms) | `> 1500 ms` sur API synchrones |
| **90th / 95th / 99th pct** | Latence subie par les 5 % / 1 % requêtes les plus lentes | Pic élevé = saturation pool/CPU |
| **Throughput** | Débit en requêtes/seconde (`req/s`) | Stagne ou chute quand les threads montent |
| **Latency vs Elapsed** | `Latency` = temps jusqu'au 1er octet ; `Elapsed` = réponse complète | Grand écart sur `/content` = transfert binaire |

### Diagnostic rapide des goulots d'étranglement (avec Grafana)
Croisez les rapports JMeter avec votre dashboard Grafana (`http://localhost:3000`) :
1. **Erreurs `429 AI_BUSY` ou latence élevée sur `/api/predictions`** : le service `inference` limite volontairement la concurrence (`BoundedSemaphore(1)` dans `ai/serving/app.py`).
2. **Temps élevé sur `Keycloak 01/02/03`** : coût CPU du hachage de mot de passe lors des connexions simultanées.
3. **Hausse des connexions `pg_stat_database_numbackends` dans Grafana** : saturation du pool JDBC HikariCP ou verrouillage PostgreSQL.
4. **Accumulation dans `rabbitmq_queue_messages`** : les workers `restoration-service` / `comparison-service` consomment moins vite que les soumissions `POST`.
