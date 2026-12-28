"""Capture reproducible local startup and HTTP evidence for the realization PDF."""

import json
import os
from pathlib import Path
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
OUT = BACKEND / "api-gateway/target/diagram-render/realisation-evidence"
SERVICES = ("api-gateway", "image-service", "restoration-service", "comparison-service")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    java = str(Path(os.environ["JAVA_HOME"]) / "bin/java")
    evidence = []
    for service in SERVICES:
        jar = BACKEND / service / "target" / f"{service}-0.1.0-SNAPSHOT.jar"
        log = OUT / f"{service}.log"
        with log.open("w", encoding="utf-8") as handle:
            process = subprocess.Popen(
                [java, "-jar", str(jar), "--server.port=0", "--server.address=127.0.0.1",
                 "--spring.security.oauth2.resourceserver.jwt.issuer-uri="],
                stdout=handle, stderr=subprocess.STDOUT,
            )
            try:
                deadline = time.monotonic() + 45
                port = None
                while time.monotonic() < deadline and process.poll() is None:
                    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
                    for line in lines:
                        if "Tomcat started on port " in line:
                            port = int(line.split("Tomcat started on port ", 1)[1].split()[0])
                    if port and any("Started " in line and "Application in " in line for line in lines):
                        break
                    time.sleep(0.2)
                if not port:
                    raise RuntimeError(f"No startup port for {service}; see {log}")
                responses = {}
                for suffix, key in (("", "health"), ("/liveness", "liveness"), ("/readiness", "readiness")):
                    with urlopen(f"http://127.0.0.1:{port}/actuator/health{suffix}", timeout=5) as response:
                        body = response.read().decode("utf-8")
                        assert response.status == 200 and json.loads(body)["status"] == "UP"
                        responses[key] = {"http": response.status, "body": body}
                gateway_denial = None
                if service == "api-gateway":
                    try:
                        urlopen(f"http://127.0.0.1:{port}/api/models", timeout=5)
                        raise RuntimeError("Unauthenticated gateway call was allowed")
                    except HTTPError as error:
                        assert error.code in (401, 403)
                        gateway_denial = error.code
                lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
                startup = [line for line in lines if "Tomcat started on port " in line or
                           ("Started " in line and "Application in " in line)]
                assert len(startup) >= 2
                evidence.append({"service": service, "port": port, "startup": startup[-2:],
                                 "responses": responses, "gateway_denial": gateway_denial})
                print(f"{service}: startup; health, liveness, readiness HTTP 200 UP"
                      + (f"; unauthenticated API HTTP {gateway_denial}" if gateway_denial else ""))
            finally:
                process.terminate()
                process.wait(timeout=15)
    (OUT / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print(OUT / "evidence.json")


if __name__ == "__main__":
    main()
