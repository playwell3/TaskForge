FROM python:3.11.8-slim-bookworm@sha256:d19ae46a81b22e11e3b6eb43e18a8039dfdfbc576a927a4e6ff1b37b0eb3c46d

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
# poetry install --no-interaction

RUN chown -R agent:agent /workspace

USER agent
