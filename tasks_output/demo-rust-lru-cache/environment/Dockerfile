FROM rust:1.76.0-slim-bookworm@sha256:cb2e59df0e318f72c3d5260aa7b049684346e27a6fcae33bb5d81bc9ebaa3c02

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    bash \
    curl \
    patch \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Create non-root agent user (UID 1000) satisfying Harbor security standards
RUN useradd -m -s /bin/bash -u 1000 agent

WORKDIR /workspace

# Pre-install dependencies
# cargo build

RUN chown -R agent:agent /workspace

USER agent
