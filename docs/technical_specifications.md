# Technical Specification: OpenMemory Filter Pipeline for Open WebUI

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [System Overview and Infrastructure](#system-overview-and-infrastructure)
3. [Open WebUI Pipeline Architecture](#open-webui-pipeline-architecture)
4. [mem0ai SDK Configuration](#mem0ai-sdk-configuration)
5. [Pipeline Logic and Workflow](#pipeline-logic-and-workflow)
6. [Configuration and Valves](#configuration-and-valves)
7. [Observability and Error Management](#observability-and-error-management)
8. [Environment Variables](#environment-variables)
9. [Critical Gotchas and Known Issues](#critical-gotchas-and-known-issues)
10. [Implementation Summary](#implementation-summary)
11. [Code Examples and Snippets](#code-examples-and-snippets)

---

## Executive Summary

OpenMemory (OM) is a self-hosted memory management system powered by mem0ai, designed to store, retrieve, and manage long-term contextual data using vector databases like Qdrant for semantic search and persistence. It integrates with local LLMs and embedders via LM Studio, ensuring privacy and low-latency operations. Open WebUI (OW) is a user-friendly interface for interacting with AI models, supporting containerized deployments and extensible pipelines for customizing chat workflows.

This specification outlines a production-grade **Filter Pipeline** that bridges OM and OW, acting as intelligent middleware. The pipeline intercepts user prompts in OW to inject relevant long-term memories from OM (enhancing context-aware responses) and captures conversation turns to store them back in OM (building a persistent memory profile). The primary purpose is to create a "multiplier" effect: transforming standard OW chats into memory-augmented experiences where the AI recalls past interactions across sessions or apps, improving personalization, focus, and utility without compromising performance or privacy. Built for a self-hosted Docker environment, it leverages AsyncMemory for concurrency, ensures non-blocking operations, and provides configurable options for robustness in multi-user or multi-chat scenarios.

This document is based on mem0ai v1.0.2, Open WebUI pipelines:main, and aligned with self-hosted stacks (Qdrant, LM Studio). It incorporates best practices for async handling, error isolation, and optional features like session isolation and metadata filtering to support cross-app persistence while maintaining sharp, focused conversations.

---

## System Overview and Infrastructure

The system is designed for a containerized, self-hosted deployment where OW communicates with a dedicated Pipelines server. This middleware integrates OM's persistent memory (via Qdrant) with OW's real-time chat interface, using LM Studio for local LLM and embedding operations.

### Key Components

- **Open WebUI (OW)**: Handles user chats and model inference; pipelines extend its functionality.
- **OpenMemory (OM)**: Manages long-term memory storage/retrieval using mem0ai; UI for manual memory management.
- **Pipelines Server**: Standalone container (ghcr.io/open-webui/pipelines:main) that loads the filter script.
- **Qdrant**: Vector database at `http://qdrant:6333` (internal Docker network); shared collection `openmemory`.
- **LM Studio**: Local inference server at `http://192.168.1.100:1234/v1`; hosts LLM (`liquidai_lfm2.5-1.2b-instruct`) and embedder (`text-embedding-bge-m3`, 1024 dims).

### Deployment Requirements

- **Runtime**: Python 3.11+.
- **Port Mapping**: Pipelines listens on `9099` (exposed as host `10005`).
- **Dependencies**: Auto-installed via script header: `mem0ai==1.0.2`, `pydantic==2.7.4`, `qdrant-client`.
- **Networking**: All containers (OW, Pipelines, Qdrant) on the same Docker network (e.g., `openmemory_default`) for hostname resolution (e.g., `qdrant`).
- **Local Parameters**: Fixed user_id `garciaba79`; collection `openmemory`; embedder dims 1024.

---

## Open WebUI Pipeline Architecture

The pipeline adheres to OW's filter type, modifying requests/responses without serving as the inference endpoint.

### Class Structure

The script file (e.g., `openmemory.py`) is loaded dynamically. It must define a `Pipeline` class with async methods.

### Body Structure

- **Inlet Body**: Contains `messages` array (system/user/assistant history, ending with latest user), `model`, and params.
- **Outlet Body**: Same, but appended with LLM's assistant response.

### Utility Functions

Importable from `utils.pipelines.main`: `get_last_user_message(messages)` and `get_last_assistant_message(messages)` for clean content extraction.

### Lifecycle Hooks

- `on_startup`: One-time init (e.g., global logging setup).
- `on_shutdown`: Cleanup (optional).
- `inlet`: Pre-LLM; modifies body for context injection.
- `outlet`: Post-LLM; performs storage without modifying response.

---

## mem0ai SDK Configuration

Uses `AsyncMemory` for non-blocking operations in OW's async environment.

### Core Configuration

Full config dict passed to `AsyncMemory.from_config()`:

- **Vector Store**: Qdrant provider with host/port/collection/dims.
- **Embedder**: OpenAI-compatible (LM Studio) with model/dims/api_key/api_base.
- **LLM**: OpenAI-compatible with model/temperature/max_tokens/api_key/api_base.

### Method Usage

- **Search**: `await memory.search(query, user_id=..., limit=5, session_id=None, filter=None)` — retrieves relevant memories.
- **Add**: `await memory.add(messages, user_id=..., session_id=None, metadata=None)` — stores conversation turns.

### Advanced Features

- Optional session_id for per-chat isolation.
- Optional metadata for tagging/filtering (e.g., {'app': 'openwebui'}).

---

## Pipeline Logic and Workflow

Follows a sequential, integrity-focused flow.

### Initialization

- Lazy: Create `AsyncMemory` on first inlet/outlet call.
- Reuse across requests.

### Input Processing (Inlet — Pre-LLM)

1. Check global enable toggle.
2. Extract last user message (using utility).
3. Search mem0 with optional session_id/filter/min_score.
4. If results: Format as numbered list (configurable prefix); inject as new system message after existing systems (configurable position).
5. Handle truncation if enabled.
6. Return modified body; on error, return original.

### Output Processing (Outlet — Post-LLM)

1. Check global enable toggle.
2. Extract last user/assistant messages (using utilities).
3. Build clean messages list.
4. Schedule background `add()` with optional session_id/metadata/retries.
5. Return unmodified body; on error, skip storage.

---

## Configuration and Valves

Valves (Pydantic BaseModel) enable admin-panel tweaks and env var defaults.

### Required Valves

- ENABLE_GLOBAL: bool (default True) — Pipeline on/off.
- PRIORITY: int (default 0) — Filter execution order.
- MEM0_USER_ID: str (default "garciaba79").
- MEM0_SEARCH_LIMIT: int (default 5).

### Optional/Advanced Valves

- MEM0_SESSION_ID: Optional[str] (default None) — For per-chat isolation.
- ENABLE_METADATA_FILTER: bool (default False) — Restrict searches to tagged memories.
- METADATA_FILTER_KEY/VALUE: str (defaults "app"/"openwebui").
- METADATA_EXTRA: dict (default {}) — Custom tags for adds.
- MEM0_MIN_SCORE: float (default 0.0) — Filter weak search results.
- MEM0_MEMORY_TRUNCATE_LIMIT: int (default 2000) — Char limit per memory; 0 disables.
- INJECTION_POSITION: str (default "new_system") — "new_system" or "prepend_user".
- RETRY_COUNT: int (default 0) — Add retries.
- LOG_LEVEL: str (default "INFO") — "INFO" or "DEBUG".

---

## Observability and Error Management

### Logging Categories (Toggleable via Valves/Env)

- COMMON: High-level (e.g., "Inlet triggered").
- STATUS: Metrics (e.g., "Found 5 memories").
- VERBOSE: Payloads/timings.
- ERROR: Exceptions/tracebacks.

### Error Handling

- Wrap all mem0 calls in try/except.
- Non-blocking: Return original body on failure.
- Background tasks for outlet (asyncio.create_task).
- Retries for transient errors if enabled.

---

## Environment Variables

Under pipelines service in docker-compose; defaults for Valves.

- PIPELINES_URLS: file:///app/pipelines/openmemory.py
- OPENAI_API_KEY: lmstudio
- OPENAI_BASE_URL: http://192.168.1.100:1234/v1
- MEM0_USER_ID: garciaba79
- QDRANT_HOST: qdrant
- QDRANT_PORT: 6333
- QDRANT_COLLECTION: openmemory
- MEM0_LLM_MODEL: liquidai_lfm2.5-1.2b-instruct
- MEM0_LLM_TEMPERATURE: 0.1
- MEM0_LLM_MAX_TOKENS: 1500
- MEM0_EMBEDDER_MODEL: text-embedding-bge-m3
- MEM0_EMBEDDING_DIMS: 1024
- ENABLE_COMMON_LOG: true
- ... (similar for other logs and advanced options)

---

## Critical Gotchas and Known Issues

- Config keys: Use "api_base" for openai provider.
- Model limitations: Small LLMs may not support mem0's json_schema; test with liquidai model.
- Dims mismatch: Lock to 1024.
- Async only: Avoid sync Memory.
- Clean extraction: Use utilities to prevent duplicate storage.
- Docker networking: Use "qdrant" hostname.
- LM Studio: Load both models.
- Injection: Avoid bloating with truncation/min_score.

---

## Implementation Summary

- **Inlet**: Initialize if needed; search/inject context.
- **Outlet**: Extract pair; background add.
- Ensure robustness: Configurable via Valves, error-isolated, async.

---

## Code Examples and Snippets

While technical specifications typically focus on requirements rather than full implementations, selective code snippets can clarify complex aspects (e.g., config dict, injection logic). These are provided here for reference, based on best practices.

### mem0 Config Dict Example

```python
config = {
    "vector_store": {
        "provider": "qdrant",
        "config": {
            "host": self.valves.QDRANT_HOST,
            "port": self.valves.QDRANT_PORT,
            "collection_name": self.valves.QDRANT_COLLECTION,
            "embedding_model_dims": self.valves.MEM0_EMBEDDING_DIMS
        }
    },
    "embedder": {
        "provider": "openai",
        "config": {
            "model": self.valves.MEM0_EMBEDDER_MODEL,
            "embedding_dims": self.valves.MEM0_EMBEDDING_DIMS,
            "api_key": self.valves.OPENAI_API_KEY,
            "api_base": self.valves.OPENAI_BASE_URL
        }
    },
    "llm": {
        "provider": "openai",
        "config": {
            "model": self.valves.MEM0_LLM_MODEL,
            "temperature": self.valves.MEM0_LLM_TEMPERATURE,
            "max_tokens": self.valves.MEM0_LLM_MAX_TOKENS,
            "api_key": self.valves.OPENAI_API_KEY,
            "api_base": self.valves.OPENAI_BASE_URL
        }
    }
}
self.memory = AsyncMemory.from_config(config)
```

### Inlet Injection Example (New System Message)

```python
memory_context = f"\n{self.valves.MEM0_MEMORY_INJECTION_PREFIX}\n"
for idx, mem in enumerate(memories, 1):
    memory_context += f"{idx}. {mem['text']}\n"
memory_message = {"role": "system", "content": memory_context}
insert_index = 0
for idx, msg in enumerate(messages):
    if msg.get("role") == "system":
        insert_index = idx + 1
    else:
        break
messages.insert(insert_index, memory_message)
```

### Outlet Background Add Example

```python
async def _background_add(self, conversation_turn: List[Dict[str, str]]):
    try:
        add_result = await self.memory.add(
            messages=conversation_turn,
            user_id=self.valves.MEM0_USER_ID,
            session_id=self.valves.MEM0_SESSION_ID,
            metadata={"app": "openwebui", "timestamp": datetime.now().isoformat()}
        )
    except Exception as e:
        # Log error
        pass

asyncio.create_task(self._background_add(conversation_turn))
```