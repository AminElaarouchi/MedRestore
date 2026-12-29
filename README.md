<p align="center"><img src="frontend/public/medrestore-mark.png" alt="MedRestore logo" width="120"></p>

# MedRestore: Medical Image Denoising Platform 🩻

MedRestore is an educational web platform that restores noisy 2D medical images and compares denoising methods on identical inputs. A user uploads an image, runs a Gaussian filter, an autoencoder, DnCNN-lite or U-Net-lite, and compares the outputs with PSNR, SSIM, MSE and absolute error maps.

> ⚠️ Educational project. It uses MedMNIST images with synthetic noise and is **not** clinically validated.

## Table of Contents

- [Software Architecture](#software-architecture-️)
- [Docker Configuration](#docker-configuration-)
- [Features](#features-)
- [Technical Stack](#technical-stack-)
- [Project Structure](#project-structure-)
- [Getting Started](#getting-started-)
- [Demo](#demo-)
- [Screenshots](#screenshots-)
- [Results](#results-)
- [Contributors](#contributors-)
- [Contact](#contact-)
- [Contributing](#contributing-)
- [License](#license-)
- [Acknowledgments](#acknowledgments-)

## Software Architecture 🏗️

![MedRestore architecture](docs/assets/architecture.png)

The React frontend and the Keycloak login share one browser origin through Nginx. Spring Cloud Gateway validates the access token and routes requests to three Spring Boot services, found through Eureka. Each service owns a PostgreSQL database. Restoration and comparison run as asynchronous jobs through RabbitMQ, and a FastAPI service executes the models and computes the metrics.

| Service | Role |
|---|---|
| `frontend` | React application served by Nginx |
| `api-gateway` | Single entry point, JWT validation, routing |
| `eureka-server` | Service registry |
| `image-service` | Image upload, storage and retrieval |
| `restoration-service` | Restoration jobs |
| `comparison-service` | Comparison jobs and history |
| `inference` | FastAPI model execution and metrics |
| `postgres`, `rabbitmq`, `keycloak` | Data, messaging and identity |

## Docker Configuration 🐳

The whole application is described in [`compose.yaml`](compose.yaml). Optional stacks are kept in separate files.

| File | Purpose |
|---|---|
| `compose.yaml` | Application |
| `compose.monitoring.yaml` | Prometheus and Grafana |
| `compose.jenkins.yaml` | Jenkins CI ([guide](infrastructure/jenkins/README.md)) |
| `compose.sonarqube.yaml` | SonarQube analysis ([guide](infrastructure/sonarqube/README.md)) |

### Run the application

```bash
docker compose up --build -d
docker compose ps
```

### Access points

| Service | URL |
|---|---|
| Web application | http://localhost:4730 |
| Swagger UI | http://localhost:4730/swagger-ui/index.html |
| Eureka dashboard | http://localhost:8761 |
| RabbitMQ management | http://localhost:15673 |

Demo sign-in: user `demo`, password `medrestore-demo`.

### Monitoring

```bash
docker compose -f compose.monitoring.yaml up -d --build
```

Grafana runs on http://localhost:3001 and Prometheus on http://localhost:9090. See the [monitoring guide](infrastructure/monitoring/README.md).

### Logs and shutdown

```bash
docker compose logs -f
docker compose down
```

> The passwords and tokens in the Compose files are for local demonstration only. Replace them before any other use.

## Features 🌟

- **Four restoration methods**: Gaussian filter, autoencoder, DnCNN-lite and U-Net-lite
- **Objective comparison**: PSNR, SSIM, MSE and absolute error maps when a clean reference is provided
- **Visual comparison** and compute times without a reference
- **Asynchronous processing** with RabbitMQ
- **History** of restorations and comparisons
- **Secure sign-in** with Keycloak
- **Traceability**: model versions and SHA-256 hashes

## Technical Stack 🛠

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite, keycloak-js, Nginx |
| Backend | Java 21, Spring Boot 3.5, Spring Cloud Gateway, Eureka, Maven |
| AI | Python, PyTorch, FastAPI, scikit-image |
| Data and messaging | PostgreSQL 16, RabbitMQ 4.1 |
| DevOps | Docker Compose, Jenkins, SonarQube, Prometheus, Grafana |

## Project Structure 📂

```text
MedRestore/
├── ai/               # Models, training, inference service and tests
├── backend/          # Spring Boot multi-module project
├── contracts/        # OpenAPI contracts and examples
├── docs/             # Protocols, results and UML/BPMN diagrams
├── frontend/         # React application
├── infrastructure/   # Keycloak, PostgreSQL, Jenkins, monitoring, SonarQube
├── test-images/      # Sample noisy and reference images
├── tools/            # Utility scripts
└── compose.yaml
```

## Getting Started 🚀

### Prerequisites

- [Git](https://git-scm.com/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (enough to run the application)
- For development only: JDK 21, Maven 3.9, Node.js and Python 3.12

### Installation

```bash
git clone https://github.com/AminElaarouchi/MedRestore.git
cd MedRestore
docker compose up --build -d
```

Open http://localhost:4730 and sign in with the demo account. The first start takes some time.

### Try it

1. Click **Use sample pair**, or choose a noisy PNG/JPEG image.
2. Select the models and click **Run restoration**.
3. Confirm the reference alignment and click **Compare results**.
4. Use **History** to reopen previous runs.

### Fixture mode and trained models

By default the application runs in **fixture mode**: deterministic filters stand in for the models so that the full workflow can be tested. Those measurements do not describe the trained networks. Model weights are not stored in Git. To use your own checkpoints, follow the [local demo guide](docs/LOCAL_DEMO.md#checkpoints).

### Tests

```bash
mvn -f backend/pom.xml verify
python -m pip install -r ai/serving/requirements.txt httpx==0.28.1
python -m unittest ai.tests.test_serving
```

## Demo 🎬

https://github.com/user-attachments/assets/c8700d65-160c-4212-8406-3828d76d2628

Demo video (54 s, no sound): sign-in, image import, restoration with the four models, comparison and history. [Video file](docs/demo/medrestore_demo.mp4)

The session runs in fixture mode (deterministic filters), not with the trained networks.

## Screenshots 📸

The results shown below come from fixture mode (deterministic filters), not from the trained networks.

### Sign-in
![Sign-in page](docs/screenshots/login.png)

### Restoration workspace
![Restoration workspace](docs/screenshots/workspace.png)

### Comparison of results
![Comparison with metrics and error maps](docs/screenshots/comparison.png)

### History
![History of comparisons](docs/screenshots/history.png)

### Monitoring (Grafana)
![Grafana dashboard](docs/screenshots/grafana.png)

### CI/CD pipeline (Jenkins)
![Jenkins pipeline](docs/screenshots/jenkins.png)

## Results 📊

Mean test results on 624 PneumoniaMNIST 64×64 source images, three seeds. Noise level 50 was not seen during training.

| Method | PSNR (dB) σ=15 | σ=25 | σ=50 | SSIM σ=15 | σ=25 | σ=50 |
|---|---:|---:|---:|---:|---:|---:|
| Noisy input | 24.63 | 20.24 | 14.60 | 0.636 | 0.434 | 0.201 |
| Gaussian | 31.02 | 28.75 | 24.40 | 0.887 | 0.815 | 0.630 |
| Autoencoder | 31.82 | 30.13 | 26.66 | 0.908 | 0.873 | 0.776 |
| DnCNN-lite | 32.69 | 30.14 | 24.97 | 0.920 | 0.870 | 0.668 |
| **U-Net-lite** | **33.32** | **31.14** | **27.02** | **0.935** | **0.900** | **0.794** |

![Test results by noise level](docs/evidence/figures/test-by-noise.png)

![Restoration examples at noise level 50](docs/evidence/figures/fixed-sigma50.png)

Details are in [the test report](docs/TEST_RESULTS.md) (French).

## Contributors 👥

- Amin El Aarouchi ([@AminElaarouchi](https://github.com/AminElaarouchi))
- Youness Benbakka ([@younessbakka7](https://github.com/younessbakka7))
- Yassir Moulzim El Alaoui ([@yassir003](https://github.com/yassir003))

École Marocaine des Sciences de l'Ingénieur (EMSI), Marrakech, Morocco.

## Contact 📧

Questions and feedback: alarrouchi@gmail.com

## Contributing 🤝

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push the branch
5. Open a pull request

See the [contributor guide](CONTRIBUTING.md).

## License 📄

This project is released under the [MIT License](LICENSE).

## Acknowledgments 🙏

- [MedMNIST](https://medmnist.com/) (PneumoniaMNIST, CC BY 4.0)
- The DnCNN and U-Net authors, whose architectures inspired the lightweight models
