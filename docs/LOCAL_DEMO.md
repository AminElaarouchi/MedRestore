# Run MedRestore Smart locally

From the MedRestore repository root, start Docker Desktop, then run:

```powershell
docker compose up --build -d
docker compose ps
```

Open [localhost:4730](http://localhost:4730) and sign in as **demo** with password **medrestore-demo**. The services take a short time to start on the first run. The frontend and Eureka dashboard bind to localhost only. The bundled credentials and HTTP sign-in are for the local educational workspace.

The Eureka dashboard is available at [localhost:8761](http://localhost:8761). It lists the registered Spring services. FastAPI inference remains on the private Compose network.

The interactive [Swagger UI](http://localhost:4730/swagger-ui/index.html) groups the public image, restoration, and comparison APIs. Their OpenAPI JSON documents are also available at `/docs/image-service/v3/api-docs`, `/docs/restoration-service/v3/api-docs`, and `/docs/comparison-service/v3/api-docs` on the same origin.

## Sign-in theme

Compose builds the MedRestore login theme into Keycloak. A fresh `medrestore` realm selects it from the bundled realm file. For a realm that already exists, rebuild Keycloak with `docker compose up -d --build keycloak`, then open **Realm settings → Themes** in the Keycloak Admin Console, select **medrestore** under **Login theme**, and save. Only the login theme setting needs to change.

## Demo walkthrough

1. Click **Use sample pair** or choose a noisy PNG/JPEG. The sample pair uses procedurally generated grayscale images.
2. Keep the models you want selected and click **Run restoration**. Each selected model gets a result card after its job finishes.
3. Confirm the sample reference alignment and click **Compare results** to see PSNR, SSIM, MSE and absolute error maps. Remove the reference and compare again to see output images and compute times.
4. Use **History** to reopen restorations or comparisons. PostgreSQL keeps images and history across normal Compose restarts.

Fixture mode applies two deterministic filters to exercise the real upload, worker, image, and metrics paths. The fixture versions have distinct names and hashes. The measurements describe the output images from this run and do not represent the evaluated neural networks.

## How the stack fits together

React and the Keycloak login share a local browser origin through Nginx. Spring routes public API requests and checks the access token. Image, restoration, and comparison each own a PostgreSQL database. The image database also stores sanitized PNGs in its private PostgreSQL volume, so image metadata and bytes commit together. Restoration and comparison use their durable job rows as the dispatch source for RabbitMQ, and workers use leases to recover after interruptions. FastAPI handles model execution and reference metrics on the private Compose network.

## Checkpoints

The expected original DnCNN and U-Net artifacts and SHA-256 hashes are listed in the [frozen evaluation manifest](evidence/campaign/final-freeze.json). After checking provenance and completing serving approval, place copies with these names in the ignored `checkpoints/` directory:

| Weight file | Model version |
| --- | --- |
| `dncnn-gray64-v1.pt` | `dncnn-gray64-v1` |
| `unet-gray64-v1.pt` | `unet-gray64-v1` |

Place a JSON manifest with the same basename and a `.json` extension next to each file. Set `modelVersion` to the version in the table, `checkpointSha256` to its frozen hash, `preprocessingVersion` to `gray64-v1`, and `approvedForServing` to true after the serving review. FastAPI checks the manifest and exact SHA-256, strictly loads the weights, and runs a warmup before exposing a version as available.

To switch Compose to CPU checkpoint inference:

```powershell
$env:FIXTURE_MODE = 'false'
$env:INSTALL_TORCH = 'true'
docker compose up -d --build inference
```

If either checkpoint fails validation, its version is unavailable. To return to fixture mode, set `FIXTURE_MODE=true` and `INSTALL_TORCH=false` in the same shell and rebuild `inference`.

## Verification commands

```powershell
python tools/validate_contracts.py
mvn -f backend/pom.xml verify
python -m pip install -r ai/serving/requirements.txt httpx==0.28.1
python -m unittest ai.tests.test_serving
```

For the browser smoke test, run the stack in fixture mode, then run the following from `frontend/`:

```powershell
npm ci
npm run build
npx playwright install chromium
node smoke-demo.mjs
```

To use an already installed Chrome or Edge, set `PLAYWRIGHT_CHANNEL` to `chrome` or `msedge` before running the smoke script.
