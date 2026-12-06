"""Check local contract structure and synthetic fixture invariants.

This is not a full OpenAPI schema validator or an application test.
"""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
REQUIRED_PUBLIC = {
    ("/api/data/import", "post"),
    ("/api/predictions", "post"),
    ("/api/predictions/{id}", "get"),
    ("/api/comparisons", "post"),
    ("/api/observations/{id}", "get"),
    ("/api/models", "get"),
}
REQUIRED_INTERNAL = {
    ("/internal/v1/infer", "post"),
    ("/internal/v1/metrics", "post"),
    ("/internal/v1/models", "get"),
}


def walk(value: object):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def resolve_pointer(document: object, pointer: str) -> object:
    assert pointer.startswith("#/"), f"External or malformed reference: {pointer}"
    node = document
    for raw_part in pointer[2:].split("/"):
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            node = node[int(part)]
        else:
            assert isinstance(node, dict) and part in node, f"Missing reference: {pointer}"
            node = node[part]
    return node


def check_openapi(path: Path, required: set[tuple[str, str]]) -> tuple[int, int]:
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["openapi"] == "3.0.3", path
    assert isinstance(document.get("paths"), dict), path
    operations: set[tuple[str, str]] = set()
    operation_ids: list[str] = []
    for route, route_item in document["paths"].items():
        for method, operation in route_item.items():
            if method not in HTTP_METHODS:
                continue
            operations.add((route, method))
            operation_ids.append(operation["operationId"])
            assert operation.get("responses"), f"Missing responses: {method} {route}"
    assert required <= operations, f"Missing operations in {path.name}: {required - operations}"
    assert len(operation_ids) == len(set(operation_ids)), f"Duplicate operationId: {path.name}"
    references = 0
    for node in walk(document):
        if "$ref" in node:
            resolve_pointer(document, node["$ref"])
            references += 1
    assert "flutter" not in path.read_text(encoding="utf-8").lower(), path
    return len(operations), references


def check_fixtures() -> int:
    paths = sorted((CONTRACTS / "examples").glob("*.json"))
    assert len(paths) == 4, f"Expected 4 fixtures, found {len(paths)}"
    fixtures = {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in paths}

    no_reference = fixtures["observation-no-reference"]
    assert no_reference["status"] == "SUCCEEDED"
    assert no_reference["metricsStatus"] == "UNAVAILABLE_NO_REFERENCE"
    assert no_reference["referenceImageId"] is None
    assert no_reference["canonicalReferenceImageId"] is None
    assert "noisyMetrics" not in no_reference
    assert "noisyErrorMapImageId" not in no_reference
    assert all("metrics" not in item and "errorMapImageId" not in item for item in no_reference["items"])

    failed = fixtures["prediction-failed"]
    assert failed["status"] == "FAILED" and failed["failure"]["code"]
    assert failed["restoredImageId"] is None and failed["inferenceMs"] is None

    succeeded = fixtures["prediction-succeeded"]
    assert succeeded["status"] == "SUCCEEDED"
    assert succeeded["restoredImageId"] and succeeded["canonicalInputImageId"]
    assert succeeded["inferenceMs"] >= 0 and succeeded["processingMs"] >= 0

    identity = fixtures["observation-identical-synthetic-images"]
    assert identity["metricsStatus"] == "AVAILABLE"
    metric_sets = [identity["noisyMetrics"]] + [item["metrics"] for item in identity["items"]]
    assert all(m == {"mse": 0, "psnrDb": None, "psnrInfinite": True, "ssim": 1} for m in metric_sets)
    return len(paths)


def main() -> None:
    public = check_openapi(CONTRACTS / "openapi" / "public.openapi.json", REQUIRED_PUBLIC)
    internal = check_openapi(CONTRACTS / "openapi" / "internal.openapi.json", REQUIRED_INTERNAL)
    fixtures = check_fixtures()
    print(f"PASS: public {public[0]} operations/{public[1]} local refs; internal {internal[0]} operations/{internal[1]} local refs; {fixtures} synthetic fixtures")
    print("Scope: JSON parsing, local references, operation inventory, and selected fixture invariants only.")


if __name__ == "__main__":
    main()
