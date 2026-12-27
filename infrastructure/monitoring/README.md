# MedRestore Smart — Monitoring (Prometheus + Grafana)

Surcouche de monitoring **isolée** (`compose.monitoring.yaml`) qui ne modifie pas `compose.yaml` et se connecte au réseau interne `medrestore_default`.

## Démarrage

```powershell
# 1. Reconstruire les 5 services instrumentés (Spring + FastAPI)
docker compose -f compose.yaml up -d --build api-gateway image-service restoration-service comparison-service inference

# 2. Lancer Prometheus, Grafana et postgres-exporter
docker compose -f compose.monitoring.yaml up -d --build
```

## Accès

| Outil | URL locale | Identifiants |
|---|---|---|
| **Grafana** | `http://localhost:3001` | `admin` / `medrestore-grafana` |
| **Prometheus** | `http://localhost:9090` | *(sans authentification, lié à `127.0.0.1`)* |

Le dashboard **`MedRestore Smart — Vue d'ensemble`** est provisionné automatiquement dès le démarrage.

## Cibles collectées

- `api-gateway:8080/actuator/prometheus`
- `image-service:8081/actuator/prometheus`
- `restoration-service:8082/actuator/prometheus`
- `comparison-service:8083/actuator/prometheus`
- `inference:8000/metrics` (métriques HTTP + `medrestore_models_available`, `medrestore_inference_total`, `medrestore_inference_duration_seconds`, `medrestore_metrics_requests_total`)
- `rabbitmq:15692/metrics` (plugin `rabbitmq_prometheus` natif)
- `postgres-exporter:9187/metrics` (PostgreSQL `image_db`, `restoration_db`, `comparison_db`)

> **Sécurité** : Nginx ne proxy pas `/actuator/` ni `/metrics`, et les ports `9090`/`3000` sont liés strictement à `127.0.0.1`.
