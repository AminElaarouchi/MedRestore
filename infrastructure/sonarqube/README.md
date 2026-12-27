# MedRestore Smart — SonarQube (Analyse de qualité de code)

Surcouche **isolée** (`compose.sonarqube.yaml`) connectée au réseau `medrestore-jenkins_default` pour que Jenkins analyse le projet via `http://sonarqube:9000`.

## 1. Démarrage

```powershell
cd D:\MedRestore
docker compose -f compose.sonarqube.yaml up -d
```

Attendre ~1 minute puis ouvrir **[http://localhost:9000](http://localhost:9000)** :
- Identifiants initiaux par défaut : **`admin` / `admin`** (SonarQube demande de changer le mot de passe au 1er login).

## 2. Créer le token et le lier à Jenkins

1. Dans **SonarQube** (`http://localhost:9000`) :
   - **Administration → Security → Users → Tokens → Generate Tokens**
   - Nom : `jenkins-medrestore` (type : *Global Analysis Token* ou *User Token*)
   - Copiez le token généré.
2. Dans **Jenkins** (`http://localhost:8085`) :
   - **Manage Jenkins → Credentials → System → Global credentials → Add Credentials**
   - **Kind** : `Secret text`
   - **ID** : `sonar-token` *(exactement ce nom)*
   - **Secret** : collez le token SonarQube → **Create**.

## 3. Lancer l'analyse depuis Jenkins

Dans le job **`MedRestore Smart CI/CD` → Build with Parameters** :
- Cocher **`RUN_SONAR`** ☑ puis **Build**.

*(Par défaut `RUN_SONAR=false` pour que les builds normaux restent rapides même si SonarQube est arrêté.)*

## 4. Arrêt (conserve les analyses et projets)

```powershell
docker compose -f compose.sonarqube.yaml stop
```
