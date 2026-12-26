#!/bin/sh
# Post-deployment verification script for the MedRestore Docker Compose stack.
# Runs HTTP checks from inside the internal Compose network via the `inference`
# container (which guarantees Python 3.12 + urllib without exposing internal ports).

set -eu

COMPOSE_FILE="${COMPOSE_FILE:-compose.yaml}"
TIMEOUT_SECONDS="${VERIFY_TIMEOUT_SECONDS:-150}"
INTERVAL_SECONDS="${VERIFY_INTERVAL_SECONDS:-5}"

EXPECTED_SERVICES="frontend api-gateway image-service restoration-service comparison-service inference postgres rabbitmq keycloak"

log() {
    printf '[verify-stack] %s\n' "$*"
}

fail() {
    printf '[verify-stack][ERROR] %s\n' "$*" >&2
    exit 1
}

check_running_services() {
    running="$(docker compose -f "$COMPOSE_FILE" ps --status running --services)"
    missing=""
    for svc in $EXPECTED_SERVICES; do
        if ! printf '%s\n' "$running" | grep -qx "$svc"; then
            missing="$missing $svc"
        fi
    done
    if [ -n "$missing" ]; then
        log "Services not yet running:$missing"
        return 1
    fi
    return 0
}

check_infra_health() {
    docker compose -f "$COMPOSE_FILE" exec -T postgres \
        pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 || {
            log "postgres is not ready yet"
            return 1
        }
    docker compose -f "$COMPOSE_FILE" exec -T rabbitmq \
        rabbitmq-diagnostics -q check_running >/dev/null 2>&1 || {
            log "rabbitmq is not ready yet"
            return 1
        }
    return 0
}

check_http_endpoints() {
    docker compose -f "$COMPOSE_FILE" exec -T inference python - <<'PY'
import json
import sys
import urllib.error
import urllib.request


def get(url, expected_status=200, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        if err.code == expected_status:
            return err.code, err.read().decode("utf-8", errors="replace")
        raise


checks = [
    ("frontend", "http://frontend:80/", lambda s, b: s == 200 and "<html" in b.lower()),
    ("keycloak", "http://keycloak:8080/auth/realms/medrestore/.well-known/openid-configuration",
     lambda s, b: s == 200 and "issuer" in json.loads(b)),
    ("inference/live", "http://127.0.0.1:8000/health/live",
     lambda s, b: s == 200 and json.loads(b).get("status") == "UP"),
    ("inference/ready", "http://127.0.0.1:8000/health/ready",
     lambda s, b: s == 200 and json.loads(b).get("status") == "UP"),
    ("api-gateway/health", "http://api-gateway:8080/actuator/health",
     lambda s, b: s == 200 and json.loads(b).get("status") == "UP"),
    ("image-service/health", "http://image-service:8081/actuator/health",
     lambda s, b: s == 200 and json.loads(b).get("status") == "UP"),
    ("restoration-service/health", "http://restoration-service:8082/actuator/health",
     lambda s, b: s == 200 and json.loads(b).get("status") == "UP"),
    ("comparison-service/health", "http://comparison-service:8083/actuator/health",
     lambda s, b: s == 200 and json.loads(b).get("status") == "UP"),
    ("api-gateway/auth-guard", "http://api-gateway:8080/api/models",
     lambda s, b: s == 401),
]

failures = []
for name, url, validator in checks:
    expected = 401 if name == "api-gateway/auth-guard" else 200
    try:
        status, body = get(url, expected_status=expected)
        if not validator(status, body):
            failures.append(f"{name}: unexpected response (status={status})")
    except Exception as exc:
        failures.append(f"{name}: {exc}")

if failures:
    for item in failures:
        print(f"[verify-stack] pending -> {item}")
    sys.exit(1)

print("[verify-stack] all 9 HTTP & security checks passed")
PY
}

log "Verifying MedRestore stack (timeout: ${TIMEOUT_SECONDS}s)..."
elapsed=0
while [ "$elapsed" -lt "$TIMEOUT_SECONDS" ]; do
    if check_running_services && check_infra_health && check_http_endpoints; then
        log "Stack is UP and verified."
        docker compose -f "$COMPOSE_FILE" ps
        exit 0
    fi
    sleep "$INTERVAL_SECONDS"
    elapsed=$((elapsed + INTERVAL_SECONDS))
done

log "Diagnostics after timeout:"
docker compose -f "$COMPOSE_FILE" ps || true
docker compose -f "$COMPOSE_FILE" logs --tail=30 || true
fail "MedRestore stack did not become healthy within ${TIMEOUT_SECONDS}s."
