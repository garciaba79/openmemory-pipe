# OpenMemory Pipeline for Open WebUI

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-%230db7ed.svg?logo=docker&logoColor=white)](https://www.docker.com/)

An intelligent middleware pipeline that bridges **Open WebUI** with the **mem0** SDK. This project enables local LLMs to maintain long-term, persistent memory across chat sessions by integrating with **Qdrant** and **LM Studio**.

---

## 🧠 Core Features

- **Semantic Memory Retrieval** — Automatically injects relevant past conversations into your current prompt using vector search.
- **Automated Memory Capture** — Seamlessly stores new facts and interactions into a shared Qdrant collection.
- **Local-First Architecture** — Designed for privacy-conscious setups using **LM Studio** and **Qdrant**.
- **Async Execution** — Utilizes `AsyncMemory` to ensure memory operations don't block or slow down the chat interface.
- **Dynamic Configuration** — Tune search thresholds and injection points directly via Open WebUI Valves.

---

## 🛠 Prerequisites

- **Open WebUI** (Containerized)
- **LM Studio** (Serving an LLM and embedding model, e.g., BGE-M3)
- **Qdrant** (Vector database)
- **Docker & Docker Compose**
- **This project requires the openmemory_default network. Ensure the mem0/openmemory stack is up and running before starting this pipe.**

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/garciaba79/openmemory.git
cd openmemory
```

### 2. Configure Environment

Edit the `environment` section in `docker-compose.yml` to match your local network:

| Variable | Description |
|---|---|
| `OPENAI_BASE_URL` | Your LM Studio API URL (e.g., `http://192.168.1.100:1234/v1`) |
| `QDRANT_HOST` | The hostname or IP of your Qdrant container |
| `MEM0_USER_ID` | Your unique user identifier (default: `garciaba79`) |

### 3. Deploy

This project includes a `Makefile` to simplify deployment:

```bash
make build    # Prepares folders and builds the Docker image
make up       # Starts the pipeline services
```

---

## 📂 Project Structure

```
.
├── openmemory.py       # Primary pipeline script
├── Dockerfile          # Custom build that pre-installs mem0ai and qdrant-client
├── test.py             # Diagnostic tool to verify memory counts and search results
├── docs/
│   ├── technical_specifications.md
│   ├── setup_guide.md
│   └── settings_reference.md
└── archives/           # Previous iterations and version history
```

---

## 🔧 Configuration (Valves)

Adjust pipeline behavior in the **Open WebUI Admin Panel** under **Settings → Pipelines → Valves**:

| Valve | Default | Description |
|---|---|---|
| `MEM0_SEARCH_LIMIT` | `5` | Maximum number of memories to retrieve per turn |
| `MEM0_MIN_SCORE` | `0.60` | Relevance threshold (0.0 to 1.0) |
| `INJECTION_POSITION` | `new_system` | Where to place memories in the prompt stack |
| `MEM0_INFER` | `false` | Set to `true` to enable mem0's internal fact extraction |

---

## 📜 License

Distributed under the MIT License. See the [`LICENSE`](LICENSE) file for details.

Maintained by **BillyJoe Garcia** ([@garciaba79](https://github.com/garciaba79))