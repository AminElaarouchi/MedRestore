"""Private MedRestore inference and metrics provider."""
import base64
import binascii
import hashlib
import io
import json
import os
import secrets
import time
from pathlib import Path
from threading import BoundedSemaphore
from typing import Literal
from uuid import UUID, uuid4

import numpy as np
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from PIL import Image, ImageFilter
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from ai.medrestore_ml.metrics import error_map, metric_set
from ai.medrestore_ml.preprocessing import canonical_pixels

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
slot = BoundedSemaphore(1)
FIXTURE = os.getenv("FIXTURE_MODE", "false").lower() == "true"
MODEL_DIR = Path(os.getenv("MODEL_DIR", "checkpoints"))
SPECS = {
    "gaussian": (hashlib.sha256(b"gaussian-gray64-v1").hexdigest(), ImageFilter.GaussianBlur(1.4)),
    "autoencoder": (hashlib.sha256(b"autoencoder-gray64-v1").hexdigest(), ImageFilter.SMOOTH_MORE),
    "dncnn": ("a5f4cdf8e16f21abdfc0c6d277177896c10abc5a76e8dfb9dfe4b83f6517a00f", ImageFilter.MedianFilter(3)),
    "unet": ("828eda9142ab678ce2e88192c8c4d1b7026cd87c17a508e1cb7cc740ed2f93b9", ImageFilter.GaussianBlur(0.8)),
}
METRIC_CONFIG = dict(version="metrics-v1", dataRange=1, winSize=7, gaussianWeights=False,
                     useSampleCovariance=False, k1=.01, k2=.03, channelAxis="none",
                     quantization="uint8-half-up", resolution=64)


def registry():
    models = {}
    engines = {}
    for name, (frozen_hash, fixture_filter) in SPECS.items():
        version = f"{name}-fixture-v1" if FIXTURE else f"{name}-gray64-v1"
        digest = hashlib.sha256(version.encode()).hexdigest() if FIXTURE else frozen_hash
        model_card = "Deterministic demo fixture" if FIXTURE else "MedRestore seed-29 serving bundle"
        entry = dict(modelId=name, modelVersion=version, checkpointSha256=digest,
                     preprocessingVersion="gray64-v1", available=False, reason="Bundle unavailable",
                     inputShape=[1, 1, 64, 64], parameterCount=1, trainingDataset="Fixture" if FIXTURE else "MedMNIST",
                     trainingSigmas=[15, 25], experimentId="demo-fixture" if FIXTURE else "campaign-20261203-01",
                     modelCard=model_card)
        if FIXTURE:
            engines[name] = lambda pixels, flt=fixture_filter: np.asarray(Image.fromarray(pixels).filter(flt))
        elif name == "gaussian":
            engines[name] = lambda pixels, flt=fixture_filter: np.asarray(Image.fromarray(pixels).filter(flt))
        else:
            try:
                import torch
                from ai.medrestore_ml.models import Autoencoder, DnCNN, UNet

                path = MODEL_DIR / f"{version}.pt"
                manifest = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
                if name == "autoencoder":
                    digest = hashlib.sha256(path.read_bytes()).hexdigest()
                    entry["checkpointSha256"] = digest
                if (manifest.get("approvedForServing") is not True
                        or manifest.get("checkpointSha256") != digest
                        or manifest.get("modelVersion") != version
                        or manifest.get("preprocessingVersion") != "gray64-v1"):
                    raise ValueError("Invalid serving manifest")
                weights = path.read_bytes()
                if hashlib.sha256(weights).hexdigest() != digest:
                    raise ValueError("Checkpoint hash mismatch")
                net = {"autoencoder": Autoencoder, "dncnn": DnCNN, "unet": UNet}[name]()
                net.load_state_dict(torch.load(io.BytesIO(weights), map_location="cpu", weights_only=True))
                net.eval()
                entry["parameterCount"] = sum(p.numel() for p in net.parameters())

                def restore(pixels, model=net, residual=name == "dncnn"):
                    noisy = torch.from_numpy(pixels.copy()).float()[None, None] / 255
                    with torch.inference_mode():
                        forward = model(noisy)
                        result = (noisy - forward if residual else forward).clamp(0, 1)
                    if result.shape != noisy.shape or not torch.isfinite(result).all():
                        raise ValueError("Invalid model output")
                    return np.floor(result[0, 0].numpy() * 255 + .5).astype(np.uint8)

                restore(np.zeros((64, 64), dtype=np.uint8))
                engines[name] = restore
            except (ImportError, OSError, ValueError, RuntimeError, TypeError):
                pass
        if name in engines:
            entry.update(available=True, reason=None)
        models[name] = entry
    return models, engines


models, engines = registry()

HTTP_REQUESTS = Counter(
    "medrestore_http_requests_total",
    "Total HTTP requests handled by MedRestore inference service",
    ["method", "path", "status"],
)
HTTP_DURATION = Histogram(
    "medrestore_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)
MODELS_AVAILABLE = Gauge(
    "medrestore_models_available",
    "Availability of each model in the inference registry (1=available, 0=unavailable)",
    ["model_id", "model_version"],
)
INFERENCE_REQUESTS = Counter(
    "medrestore_inference_total",
    "Total restoration inference executions",
    ["model_id", "outcome"],
)
INFERENCE_DURATION = Histogram(
    "medrestore_inference_duration_seconds",
    "Model forward inference duration in seconds",
    ["model_id"],
)
METRICS_REQUESTS = Counter(
    "medrestore_metrics_requests_total",
    "Total comparison metrics computations",
    ["outcome"],
)
for _entry in models.values():
    MODELS_AVAILABLE.labels(_entry["modelId"], _entry["modelVersion"]).set(1 if _entry["available"] else 0)


def problem(request, status, code, detail):
    return JSONResponse(dict(type=f"urn:medrestore:problem:{code.lower()}", title=code,
                             status=status, detail=detail, code=code,
                             correlationId=request.state.correlation),
                        status, media_type="application/problem+json")


class ProtocolMiddleware:
    def __init__(self, application):
        self.application = application

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.application(scope, receive, send)

        request = Request(scope)
        try:
            correlation = str(UUID(request.headers.get("X-Correlation-ID", "")))
        except ValueError:
            correlation = str(uuid4())
        request.state.correlation = correlation

        async def with_correlation(message):
            if message["type"] == "http.response.start":
                message["headers"].append((b"x-correlation-id", correlation.encode()))
            await send(message)

        async def reject(status, code, detail):
            await problem(request, status, code, detail)(scope, receive, with_correlation)

        path = request.url.path
        if not path.startswith("/internal/"):
            start = time.perf_counter()
            status_code = 500

            async def track_status(message):
                nonlocal status_code
                if message["type"] == "http.response.start":
                    status_code = message["status"]
                await with_correlation(message)

            try:
                return await self.application(scope, receive, track_status)
            finally:
                if path != "/metrics":
                    HTTP_REQUESTS.labels(request.method, path, str(status_code)).inc()
                    HTTP_DURATION.labels(request.method, path).observe(time.perf_counter() - start)
        token = os.getenv("COMPARISON_TOKEN" if path.endswith("/metrics") else "RESTORATION_TOKEN", "")
        provided = request.headers.get("Authorization", "").encode()
        if not token or not secrets.compare_digest(provided, f"Bearer {token}".encode()):
            return await reject(401, "UNAUTHORIZED", "Service authentication required.")
        if request.method != "POST":
            return await self.application(scope, receive, with_correlation)

        try:
            UUID(request.headers.get("X-Owner-ID", ""))
        except ValueError:
            return await reject(400, "INVALID_OWNER", "Owner UUID is required.")

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > 25 * 1024 * 1024:
                return await reject(413, "BODY_TOO_LARGE", "Request exceeds 25 MiB.")
            if not message.get("more_body", False):
                break
        upstream = receive

        async def replay():
            nonlocal body
            if body is None:
                return await upstream()
            data = bytes(body)
            body = None
            return {"type": "http.request", "body": data, "more_body": False}

        await self.application(scope, replay, with_correlation)


app.add_middleware(ProtocolMiddleware)


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    malformed = any(error["type"] == "json_invalid" for error in exc.errors())
    return problem(request, 400 if malformed else 422, "INVALID_REQUEST", "Check the request fields.")


@app.get("/health/live")
def live():
    return {"status": "UP"}


@app.get("/health/ready")
def ready():
    return JSONResponse({"status": "UP" if engines else "DOWN"}, 200 if engines else 503)


@app.get("/metrics")
def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/internal/v1/models")
def catalog():
    return {"items": list(models.values())}


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Infer(Payload):
    jobId: UUID
    modelId: Literal["gaussian", "autoencoder", "dncnn", "unet"]
    modelVersion: str
    checkpointSha256: str
    preprocessingVersion: Literal["gray64-v1"]
    imagePngBase64: str = Field(max_length=24_000_000)


class MetricInput(Payload):
    restorationId: UUID
    restoredPngBase64: str = Field(max_length=32768)


class Metrics(Payload):
    jobId: UUID
    preprocessingVersion: Literal["gray64-v1"]
    metricConfigVersion: Literal["metrics-v1"]
    referencePngBase64: str = Field(max_length=24_000_000)
    canonicalInputPngBase64: str = Field(max_length=32768)
    restorations: list[MetricInput] = Field(min_length=1, max_length=4)


def read_pixels(encoded, canonical=False):
    data = base64.b64decode(encoded, validate=True)
    if canonical:
        with Image.open(io.BytesIO(data)) as image:
            if image.size != (64, 64) or image.mode != "L":
                raise ValueError("Expected canonical pixels")
    return canonical_pixels(data)


def encode_pixels(pixels):
    output = io.BytesIO()
    Image.fromarray(pixels).save(output, format="PNG")
    return base64.b64encode(output.getvalue()).decode("ascii")


@app.post("/internal/v1/infer")
def infer(body: Infer, request: Request):
    model = models[body.modelId]
    if any(getattr(body, field) != model[field] for field in ("modelVersion", "checkpointSha256")):
        return problem(request, 422, "MODEL_MISMATCH", "Model version or hash does not match.")
    if not model["available"]:
        return problem(request, 503, "MODEL_UNAVAILABLE", "The requested model is unavailable.")
    if not slot.acquire(blocking=False):
        return problem(request, 429, "AI_BUSY", "The inference slot is occupied.")
    try:
        start = time.perf_counter()
        pixels = read_pixels(body.imagePngBase64)
        forward_start = time.perf_counter()
        restored = engines[body.modelId](pixels)
        forward_elapsed = time.perf_counter() - forward_start
        inference_ms = forward_elapsed * 1000
        INFERENCE_DURATION.labels(body.modelId).observe(forward_elapsed)
        INFERENCE_REQUESTS.labels(body.modelId, "ok").inc()
        result = body.model_dump(exclude={"jobId", "imagePngBase64"})
        result.update(canonicalInputPngBase64=encode_pixels(pixels), restoredPngBase64=encode_pixels(restored),
                      inferenceMs=inference_ms, processingMs=(time.perf_counter() - start) * 1000)
        return result
    except (ValueError, OSError, binascii.Error):
        INFERENCE_REQUESTS.labels(body.modelId, "invalid_image").inc()
        return problem(request, 422, "INVALID_IMAGE", "Cannot process the supplied PNG.")
    finally:
        slot.release()


@app.post("/internal/v1/metrics")
def metrics(body: Metrics, request: Request):
    if not slot.acquire(blocking=False):
        return problem(request, 429, "AI_BUSY", "The metrics slot is occupied.")
    try:
        reference = read_pixels(body.referencePngBase64)
        noisy = read_pixels(body.canonicalInputPngBase64, canonical=True)
        items = []
        for item in body.restorations:
            restored = read_pixels(item.restoredPngBase64, canonical=True)
            items.append(dict(restorationId=str(item.restorationId), metrics=metric_set(reference, restored),
                              errorMapPngBase64=encode_pixels(error_map(reference, restored))))
        METRICS_REQUESTS.labels("ok").inc()
        return dict(metricConfig=METRIC_CONFIG, canonicalReferencePngBase64=encode_pixels(reference),
                    noisyMetrics=metric_set(reference, noisy),
                    noisyErrorMapPngBase64=encode_pixels(error_map(reference, noisy)), items=items)
    except (ValueError, OSError, binascii.Error):
        METRICS_REQUESTS.labels("invalid_image").inc()
        return problem(request, 422, "INVALID_IMAGE", "Cannot process the supplied PNG.")
    finally:
        slot.release()
