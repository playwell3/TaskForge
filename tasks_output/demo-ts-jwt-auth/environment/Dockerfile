FROM node:20.11.1-bookworm-slim@sha256:72c499c086ebc0c7a82c40c6c4c5a31a9805903b44b82fb8f1d35503b0c618dc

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
# pnpm install --frozen-lockfile

RUN chown -R agent:agent /workspace

USER agent
