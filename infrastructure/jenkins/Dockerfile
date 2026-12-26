# syntax=docker/dockerfile:1.7

FROM --platform=linux/amd64 maven:3.9.11-eclipse-temurin-21-alpine AS maven-src
FROM python:3.12-slim AS python-src

FROM jenkins/jenkins:2.595-1-jdk21

LABEL org.opencontainers.image.title="medrestore-jenkins" \
      org.opencontainers.image.description="Jenkins LTS (JDK 21) preconfigured for MedRestore Smart CI/CD"

USER root

# Base tools and Docker CLI + Compose v2 from Docker's official Debian Bookworm repo
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        gnupg \
        jq \
        unzip \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg \
    && chmod a+r /etc/apt/keyrings/docker.gpg \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
        > /etc/apt/sources.list.d/docker.list \
    && apt-get update && apt-get install -y --no-install-recommends \
        docker-ce-cli \
        docker-compose-plugin \
        docker-buildx-plugin \
    && rm -rf /var/lib/apt/lists/*

# Apache Maven 3.9.11 (matches backend/Dockerfile)
COPY --from=maven-src /usr/share/maven /usr/share/maven
RUN ln -sf /usr/share/maven/bin/mvn /usr/local/bin/mvn

# Python 3.12 from official Python image
COPY --from=python-src /usr/local/ /usr/local/
RUN ldconfig

# Node.js 22 LTS from official distribution with SHA-256 verification
# (avoids corrupted local node:22-bookworm-slim image and matches Debian 13 glibc)
RUN set -eu \
    && ARCH="$(dpkg --print-architecture)" \
    && case "$ARCH" in \
        amd64) NODE_ARCH="x64" ;; \
        arm64) NODE_ARCH="arm64" ;; \
        *) echo "Unsupported architecture: $ARCH" >&2; exit 1 ;; \
    esac \
    && NODE_TARBALL="$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | awk -v a="linux-${NODE_ARCH}.tar.gz" '$2 ~ a"$" {print $2; exit}')" \
    && test -n "$NODE_TARBALL" \
    && curl -fsSL "https://nodejs.org/dist/latest-v22.x/${NODE_TARBALL}" -o "/tmp/${NODE_TARBALL}" \
    && curl -fsSL "https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt" | grep "  ${NODE_TARBALL}\$" > /tmp/SHASUMS256.txt \
    && (cd /tmp && sha256sum -c SHASUMS256.txt) \
    && tar -xzf "/tmp/${NODE_TARBALL}" --strip-components=1 -C /usr/local \
    && rm -f "/tmp/${NODE_TARBALL}" /tmp/SHASUMS256.txt
# Pre-install Jenkins plugins
COPY infrastructure/jenkins/plugins.txt /usr/share/jenkins/ref/plugins.txt
RUN jenkins-plugin-cli --plugin-file /usr/share/jenkins/ref/plugins.txt

# Pre-seed Jenkins Configuration as Code and disable interactive setup wizard
COPY infrastructure/jenkins/casc.yaml /usr/share/jenkins/ref/casc.yaml

ENV CASC_JENKINS_CONFIG=/usr/share/jenkins/ref/casc.yaml \
    MAVEN_HOME=/usr/share/maven \
    MAVEN_CONFIG=/var/cache/m2 \
    npm_config_cache=/var/cache/npm \
    PIP_CACHE_DIR=/var/cache/pip \
    JAVA_OPTS="-Djenkins.install.runSetupWizard=false -Dhudson.model.DirectoryBrowserSupport.CSP="

# Prepare cache directories and verify toolchain parity at image build time
RUN mkdir -p /var/cache/m2/repository /var/cache/npm /var/cache/pip \
    && java -version \
    && mvn -version \
    && node -v \
    && npm -v \
    && python --version \
    && python3.12 --version \
    && pip --version \
    && docker --version \
    && docker compose version
