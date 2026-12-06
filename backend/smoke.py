"""Start the packaged Spring Boot applications and verify their health endpoints."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


BACKEND = Path(__file__).resolve().parent
SERVICES = ("api-gateway", "image-service", "restoration-service", "comparison-service")


def wait_for_port(process, log):
    deadline = time.monotonic() + 45
    while process.poll() is None and time.monotonic() < deadline:
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if "Tomcat started on port " in line:
                return int(line.split("Tomcat started on port ", 1)[1].split()[0])
        time.sleep(0.25)
    raise RuntimeError(log.read_text(encoding="utf-8", errors="replace"))


def require_healthy(port):
    deadline = time.monotonic() + 10
    while True:
        try:
            for suffix in ("", "/liveness", "/readiness"):
                with urlopen(f"http://127.0.0.1:{port}/actuator/health{suffix}", timeout=2) as response:
                    if json.load(response)["status"] != "UP":
                        raise RuntimeError(f"Unhealthy endpoint on port {port}: {suffix}")
            return
        except URLError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.25)


def check_service(service, java, log_dir):
    jar = BACKEND / service / "target" / f"{service}-0.1.0-SNAPSHOT.jar"
    log = log_dir / f"{service}.log"
    with log.open("w", encoding="utf-8") as output:
        command = [
            java, "-jar", str(jar), "--server.port=0", "--server.address=127.0.0.1",
            "--spring.security.oauth2.resourceserver.jwt.issuer-uri=",
        ]
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        try:
            port = wait_for_port(process, log)
            require_healthy(port)
            print(f"{service}: health, liveness and readiness UP")
            if service == "api-gateway":
                try:
                    with urlopen(f"http://127.0.0.1:{port}/api/models", timeout=2):
                        raise RuntimeError("Gateway accepted an unauthenticated request")
                except HTTPError as error:
                    if error.code not in {401, 403}:
                        raise
                    print(f"{service}: unauthenticated request denied ({error.code})")
        finally:
            process.terminate()
            process.wait(timeout=15)


if __name__ == "__main__":
    java_home = os.environ.get("JAVA_HOME")
    java = str(Path(java_home) / "bin" / "java") if java_home else "java"
    with tempfile.TemporaryDirectory(prefix="medrestore-smoke-") as logs:
        for service in SERVICES:
            check_service(service, java, Path(logs))
