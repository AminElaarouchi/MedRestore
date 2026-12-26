# MedRestore Smart — Jenkins CI/CD

Cette configuration ajoute un serveur **Jenkins LTS (JDK 21)** et un pipeline déclaratif complet (`Jenkinsfile`) **sans modifier** le code applicatif ni `compose.yaml`.

## Contenu

| Fichier | Rôle |
|---|---|
| `compose.jenkins.yaml` | Démarre Jenkins isolé sur `http://127.0.0.1:8085` avec volumes de cache persistants |
| `infrastructure/jenkins/Dockerfile` | Image Jenkins avec **JDK 21**, **Maven 3.9.11**, **Node 22 LTS** (officiel + SHA-256), **Python 3.12** (`venv` + `pip`), **Docker CLI + Compose v2** |
| `infrastructure/jenkins/plugins.txt` | Liste minimale des plugins requis |
| `infrastructure/jenkins/casc.yaml` | Provisionnement automatique (JCasC) + création du job **`MedRestore-CI-CD`** |
| `infrastructure/jenkins/verify-stack.sh` | Vérifications post-déploiement (conteneurs, Postgres, RabbitMQ, Keycloak, FastAPI, Spring Actuator, garde JWT `401`) |
| `Jenkinsfile` | Pipeline déclaratif CI/CD complet avec paramètres et étapes parallèles |

## Prérequis importants

1. **Docker Desktop** démarré.
2. **Espace disque** : vérifiez que le disque virtuel Docker Desktop (Settings → Resources → Disk image location) dispose d’au moins **10 Go libres** (sur cette machine, `C:` est presque plein — utilisez `D:`).

## Démarrage rapide

Depuis la racine du dépôt (`D:\MedRestore`) :

```powershell
docker compose -f compose.jenkins.yaml up -d --build
docker compose -f compose.jenkins.yaml ps
```

Ouvrir ensuite `http://localhost:8085` :

- Identifiant par défaut : `admin`
- Mot de passe par défaut : `medrestore-jenkins`
- (Surchargeables via les variables `JENKINS_ADMIN_USER` et `JENKINS_ADMIN_PASSWORD` dans un `.env` local.)

Le job **`MedRestore-CI-CD`** est déjà créé automatiquement par JCasC. Cliquez sur **Build with Parameters** puis **Build**.

## Étapes exécutées par le pipeline

1. **Pre-flight** : vérification des versions (`java`, `mvn`, `node`, `python`, `docker`, `docker compose`) et fichiers requis.
2. **Validate Contracts & Syntax** : `tools.validate_contracts`, `tools.validate_sprint_design` et `python -m compileall ai tools`.
3. **CI Checks (en parallèle)** :
   - **Backend** : `mvn -B -ntp -f backend/pom.xml verify` (JDK 21 + cache `/var/cache/m2`).
   - **Frontend** : `npm --prefix frontend ci && npm --prefix frontend run build` (Node 22 + cache `/var/cache/npm`).
   - **AI Serving & Primitives** : tests `ai.tests.test_primitives` et `ai.tests.test_serving` dans un venv Python 3.12 isolé. Si `RUN_ML_TESTS=true`, installe PyTorch CPU et exécute aussi `test_data_and_models` et `test_resume`.
4. **Build Docker Images** *(si `BUILD_IMAGES=true`)* : `docker compose -f compose.yaml build`.
5. **Deploy Stack** *(si `DEPLOY_STACK=true` et `BUILD_IMAGES=true`)* : `docker compose -f compose.yaml up -d --remove-orphans`.
6. **Post-Deploy Verification** : exécute `infrastructure/jenkins/verify-stack.sh` pour vérifier les 9 services et le rejet `401` sans JWT sur `/api/models`.

## Connexion au webhook GitHub (avec ngrok)

1. Installer et lancer ngrok sur le port de Jenkins (`8085`) :
   ```powershell
   winget install Ngrok.Ngrok
   ngrok config add-authtoken <VOTRE_TOKEN>
   ngrok http 8085
   ```
2. Dans GitHub → **Settings → Webhooks → Add webhook** :
   - **Payload URL** : `https://<votre-url>.ngrok-free.app/github-webhook/`
   - **Content type** : `application/json`
   - **Événement** : `Just the push event`
3. Le trigger `githubPush()` est déjà activé dans `casc.yaml`.

## Arrêt / Nettoyage

```powershell
# Arrêter Jenkins (conserve la configuration et les caches)
docker compose -f compose.jenkins.yaml down

# Supprimer aussi les volumes Jenkins (réinitialisation complète)
docker compose -f compose.jenkins.yaml down -v
```

## Notes de sécurité

- Le conteneur Jenkins monte `/var/run/docker.sock` avec `user: "0:0"` **uniquement pour le développement local**. Ne pas exposer Jenkins publiquement sans reverse proxy HTTPS, authentification forte et agent de build dédié.
- Le port `8085` est lié exclusivement à `127.0.0.1`.
- Aucune modification n’est effectuée sur `compose.yaml`, `backend/`, `frontend/` ou `ai/`.
