# Contrats API MedRestore et règles d'intégration

Statut : spécification préalable à l'implémentation. Les exemples sont des fixtures synthétiques, pas des résultats de modèle. Le frontend n'est pas choisi; Flutter est exclu du périmètre. Les fichiers OpenAPI copiés depuis l'ancien dossier documentaire doivent être revalidés ici avant toute implémentation.

Source of truth: `contracts/openapi/public.openapi.json` and `internal.openapi.json`, OpenAPI 3.0.3, baseline 1.0.0. The schemas define wire shapes; this document defines invariants that OpenAPI 3.0 cannot express. Examples are illustrative states, not observed model results. IDs/versions in examples are fixtures, not deployed resources.

## Common protocol

All public operations require `Authorization: Bearer <workspace-token>`. Token supplied at runtime, never a shipped secret. JSON calls use Content-Type application/json and Accept application/json; import uses multipart/form-data with one file; content uses Accept image/png. Errors always application/problem+json. Optional X-Correlation-ID is UUID; invalid values are replaced, echoed on every response. POST import/predictions/comparisons requires UUID Idempotency-Key. Same owner/operation/key/body returns same resource; a different body gives 409 IDEMPOTENCY_CONFLICT. Preserve the key after network ambiguity; a deliberate rerun uses a new key.

No caller-supplied callback URL, storage path, ownerId or checkpoint path. All public contentPath values are relative `/api/images/{id}/content`; le frontend les résout contre son origine API configurée et refuse toute autre origine. Internal servers are selected by operation x-service; the server array is not a failover list. All operations and response schemas are explicit in OpenAPI.

## Public operation matrix

| Operation | Owner / request → response | Success | Validation and failure | Deadline |
|---|---|---|---|---|
| POST /api/data/import | image / multipart file → Image | 201, Location /api/images/{id} | 400 missing/extra parts; 413 >5 MiB; 415 content mismatch; 422 dimensions/decode/mode | 30s |
| GET /api/images/{id} | image / UUID → Image | 200 | 400 bad UUID; 404 missing/foreign; 410 retained tombstone | 5s |
| GET /api/images/{id}/content | image / UUID → PNG bytes | 200 | same plus 503 storage unavailable | 30s |
| POST /api/predictions | restoration / PredictionRequest → Prediction | 202, Location /api/predictions/{id}, Retry-After: 2 | 404 image; 422 model ID/version/preprocessing mismatch; 503 model unavailable; 429 queue full | 5s |
| GET /api/predictions/{id} | restoration / UUID → Prediction | 200 including FAILED jobs | 404 missing/foreign | 5s |
| GET /api/predictions | restoration / limit,cursor → PredictionPage | 200 | 400 cursor invalid, expired, wrong owner or limit | 5s |
| GET /api/models | restoration / none → ModelList | 200 | 503 AI catalog inaccessible | 5s |
| POST /api/comparisons | comparison / ComparisonRequest → Observation | 202, Location /api/observations/{id}, Retry-After: 2 | 404 owned dependency absent; 409 prediction not succeeded; 422 different inputs/configs, same model twice, incompatible reference | 5s |
| GET /api/observations/{id} | comparison / UUID → Observation | 200 including FAILED jobs | 404 missing/foreign | 5s |
| GET /api/observations | comparison / limit,cursor → ObservationPage | 200 | 400 invalid cursor/limit | 5s |

Every operation may return 401 invalid token, 429 rate limit, 500 unexpected fault, 502 invalid downstream response, 503 unavailable dependency, or 504 request deadline. Header/path/body syntax errors are 400, valid JSON with violated semantic constraints is 422. Gateway errors use the same Problem schema. Contract files conservatively list the common error envelope; operation-specific domain error codes are in this document/module specifications.

Lists default limit=20/max=100; descending (createdAt,id) keyset pagination. Opaque signed cursor contains owner, endpoint, last tuple, expiry=24h. Clients must not construct cursors. Empty list has items=[] and nextCursor=null. Restorations and observations remain separate history tabs; no misleading globally merged pagination.

## Status invariants and client polling

Prediction SUCCEEDED requires canonicalInputImageId, restoredImageId, inferenceMs, processingMs, completedAt. These fields are null before completion. FAILED includes failure; other states omit failure. There is no progress percentage because the model does not expose meaningful fractional progress. Display Queued / Processing / Complete / Failed.

Observation PENDING metrics occur while processing. AVAILABLE requires referenceImageId, canonicalReferenceImageId, noisyMetrics, noisyErrorMapImageId and per-item metrics/map. UNAVAILABLE_NO_REFERENCE omits all metrics and map fields and has null reference fields. FAILED has failure and metricsStatus=FAILED; incomplete metric results are never exposed. MetricConfig is always present. Same inputImageId, preprocessingVersion and canonical input content hash are required across the requested restorations; two-item comparisons must contain DnCNN and U-Net, not two versions of one model. Reference source dimensions must equal source noisy dimensions and alignmentAsserted=true. The platform checks compatibility, not anatomical alignment; the user assertion is recorded.

Poll after 2s, then 2, 3, 5s capped at 5s, ±20% jitter; honor larger Retry-After on 429/503. Only one in-flight poll per resource. Stop on SUCCEEDED/FAILED, 401, 404/410, navigation away, app background or disposal. After 180s foreground polling, show “Still pending; check history” and stop timers; this does not mark the server job failed. Resume with one status read then bounded polling. Server deadline is 180s from acceptance and is enforced by its reaper. GET failures allow at most three transient retries; show recoverable connection state after that. Do not replay POST automatically without its original idempotency key. No cancellation API in this baseline.

## Internal contracts

All owned internal calls use service-specific bearer token, X-Owner-ID UUID, X-Correlation-ID. Owner comes from a validated public principal or persisted job, never a public header. Image-service authorizes caller routes: restoration may read source/store MODEL_INPUT or RESTORED; comparison may read source/derived/store REFERENCE or ERROR_MAP. Each derived write validates source ownership. AI accepts restoration token for infer/catalog and comparison token for metrics; image reaper tokens can query reference checks. Registry calls do not need an owner.

| Operation | Caller → provider | Body/output and constraints |
|---|---|---|
| GET /internal/v1/images/{id} and /content | restoration, comparison → image | Image or sanitized PNG; 404 foreign/missing; 410 expired |
| POST /internal/v1/images/derived | restoration, comparison → image | DerivedRequest; <=32768 base64 chars/slot; exactly L-mode 64×64 PNG; unique owner/producer/slot; 201 Image; 409 differing retry bytes |
| GET /internal/v1/predictions/{id} | comparison → restoration | Prediction, same owner |
| GET /internal/v1/restoration/image-references/{id} | image reaper → restoration | referenced=true if any retained/active prediction uses that source or output |
| GET /internal/v1/comparison/image-references/{id} | image reaper → comparison | referenced=true if any retained/active observation uses that image |
| GET /internal/v1/models | restoration → AI | ModelList from artifact registry; no training/job results invented |
| POST /internal/v1/infer | restoration → AI | InferRequest source PNG and pinned model/hash; InferResult canonical noisy/restored PNGs, measured times |
| POST /internal/v1/metrics | comparison → AI | MetricsRequest reference source plus canonical inputs/outputs; MetricsResult metrics/config/reference/maps |
| GET /health/live, /health/ready | Compose → AI | 200 UP or 503 DOWN; no auth, private network only |

Internal JSON base64 is a deliberate bounded MVP tradeoff. Uploaded file limit=5 MiB, sanitized RGB PNG limit=16 MiB, internal JSON limit=25 MiB, base64 field max=24,000,000 characters. Validate both encoded and decoded lengths before decoding images; do not buffer unbounded request bodies. Derived files are at most 24 KiB encoded PNG and 32 KiB base64. If data sizes grow, switch to streamed multipart through a versioned contract. No filesystem locations in these payloads.

Inference connect timeout=2s, read=65s, AI processing deadline=60s; metrics read=20s, AI deadline=15s; metadata connect=1s/read=2s; image transfer read=10s. Caller job deadline always wins. Stateless infer/metric retries allowed once on network/503 within job budget; invalid input/checkpoint mismatch does not retry. Derived writes are safely repeatable by producer slot. AI returns 429 AI_BUSY immediately when its single compute slot is occupied; worker backs off, rather than queueing indefinitely in Python.

## Concrete exchanges

Import request: `POST /api/data/import` with bearer, Idempotency-Key and multipart field `file=@noisy.png`. Example response:

```json
{"imageId":"11111111-1111-4111-8111-111111111111","kind":"SOURCE","width":64,"height":64,"channels":1,"sourceMime":"image/png","storedMime":"image/png","storedBytes":4228,"sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","contentPath":"/api/images/11111111-1111-4111-8111-111111111111/content","createdAt":"2026-10-27T10:00:00Z","expiresAt":"2026-11-26T10:00:00Z","preprocessingVersion":null}
```

Create prediction request:

```json
{"imageId":"11111111-1111-4111-8111-111111111111","modelId":"dncnn","modelVersion":"dncnn-gray64-v1"}
```

202 response (checkpoint hash is a fixture):

```json
{"restorationId":"22222222-2222-4222-8222-222222222222","imageId":"11111111-1111-4111-8111-111111111111","modelId":"dncnn","modelVersion":"dncnn-gray64-v1","checkpointSha256":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","preprocessingVersion":"gray64-v1","status":"QUEUED","canonicalInputImageId":null,"restoredImageId":null,"inferenceMs":null,"processingMs":null,"createdAt":"2026-10-27T10:01:00Z","startedAt":null,"completedAt":null}
```

Comparison request after both real jobs finish:

```json
{"restorationIds":["22222222-2222-4222-8222-222222222222","33333333-3333-4333-8333-333333333333"],"referenceImageId":"44444444-4444-4444-8444-444444444444","alignmentAsserted":true}
```

Validation failure (422):

```json
{"type":"urn:medrestore:problem:invalid-image","title":"Invalid image","status":422,"detail":"Each image dimension must be between 64 and 2048 pixels.","code":"INVALID_DIMENSIONS","correlationId":"55555555-5555-4555-8555-555555555555","errors":[{"field":"file","message":"Width is below 64 pixels."}]}
```

Missing resource (404, also foreign owner):

```json
{"type":"urn:medrestore:problem:not-found","title":"Not found","status":404,"detail":"The requested resource is unavailable.","code":"RESOURCE_NOT_FOUND","correlationId":"55555555-5555-4555-8555-555555555555"}
```

Inference request failure before job acceptance (503):

```json
{"type":"urn:medrestore:problem:model-unavailable","title":"Model unavailable","status":503,"detail":"The requested checkpoint is not ready.","code":"MODEL_UNAVAILABLE","correlationId":"55555555-5555-4555-8555-555555555555"}
```

After acceptance, `GET /api/predictions/{id}` returns 200 and the full Prediction with status FAILED and `failure={"code":"INFERENCE_TIMEOUT","message":"The model did not finish within the processing deadline.","retryable":true}`. HTTP success means status retrieval succeeded, not restoration succeeded. No fallback filter or substitute model is allowed.

Identical reference/prediction pixels yield `{"mse":0,"psnrDb":null,"psnrInfinite":true,"ssim":1}`. Infinity is represented by the flag, never a JSON nonfinite number. These are mathematical fixture values, not experimental results.

## Contract evolution and verification

Coordinator reviews OpenAPI first, provider/consumer fixtures second, implementation third. Validate schemas and operation IDs in CI, generate provider stubs or DTOs only when tool output is pinned and reviewed. Les adaptateurs du frontend retenu doivent passer les mêmes fixtures JSON. Snapshot generated springdoc/FastAPI output and compare the owned operations against canonical OpenAPI, allowing irrelevant documentation metadata only. Ensure multipart and binary response paths are covered; a happy-path JSON test alone is insufficient.
