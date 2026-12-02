FROM python:3.10-slim-bookworm@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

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

RUN git clone https://github.com/pallets/click.git /workspace \
    && git checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1

# Pre-install repository dependencies
RUN pip install --no-cache-dir -e . pytest==8.3.4

RUN chown -R agent:agent /workspace

USER agent
