# Use the official Open WebUI Pipelines base
FROM ghcr.io/open-webui/pipelines:main

# Pre-install the requirements specified in your openmemory.py
# This ensures a faster, more stable startup
RUN pip install --no-cache-dir \
    mem0ai==1.0.2 \
    pydantic==2.7.4 \
    qdrant-client
