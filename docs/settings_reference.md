# OpenMemory Pipeline Settings

Complete reference for configuring the OpenMemory integration pipeline in Open WebUI.

---

## Overview

The OpenMemory pipeline connects Open WebUI to mem0ai, enabling persistent memory across conversations. Settings (Valves) are accessible in the Open WebUI admin panel under **Pipelines → openmemory → Valves**.

### How Settings Work

**Infrastructure Settings** (connections, models, credentials)
- Should be set to **"None"** in the UI
- Values read from `docker-compose.yml` environment variables
- Rarely changed after initial setup

**Runtime Settings** (behavior, tuning)
- Display default values in the UI
- Safe to modify for testing and optimization
- Changes take effect immediately

---

## Connection to LM Studio

> **💡 Tip:** Set these to "None" in Open WebUI to read from environment variables.

### OPENAI_API_KEY
**Default:** `lmstudio`  
**Type:** String  
**Set via:** Environment variable

API key for the LLM backend. LM Studio accepts any value — `lmstudio` is a placeholder.

---

### OPENAI_BASE_URL
**Default:** `http://192.168.1.100:1234/v1`  
**Type:** String (URL)  
**Set via:** Environment variable

Full base URL to your LM Studio instance.

**Format:** `http://<host>:<port>/v1`

---

## mem0 / Qdrant Configuration

> **💡 Tip:** Set these to "None" in Open WebUI to read from environment variables.

### MEM0_USER_ID
**Default:** `garciaba79`  
**Type:** String  
**Set via:** Environment variable

Your unique identifier in the memory system. All memories are stored/retrieved under this ID.

**Important:** Must match the user ID in OpenMemory UI for consistency.

---

### QDRANT_HOST
**Default:** `qdrant`  
**Type:** String  
**Set via:** Environment variable

Hostname or IP address of your Qdrant vector database instance.

**Docker setup:** Use the container name (e.g., `qdrant`) if on the same network.

---

### QDRANT_PORT
**Default:** `6333`  
**Type:** Integer  
**Set via:** Environment variable

Qdrant API port. Standard port is `6333`.

---

### QDRANT_COLLECTION
**Default:** `openmemory`  
**Type:** String  
**Set via:** Environment variable

Name of the Qdrant collection where memories are stored. Must match the collection name in OpenMemory UI.

---

## mem0 LLM Configuration (for memory processing)

> **⚙️ Note:** These settings control mem0's internal memory processing, not your chat model.

### MEM0_LLM_MODEL
**Default:** `liquidai_lfm2.5-1.2b-instruct`  
**Type:** String  
**Set via:** Environment variable

Model used by mem0 for summarization and fact extraction from conversations.

**Requirement:** Must be loaded in LM Studio.

---

### MEM0_LLM_TEMPERATURE
**Default:** `0.1`  
**Type:** Float (0.0–1.0)  
**Set via:** Environment variable

Temperature for mem0's summarization LLM calls. Lower values produce more consistent, deterministic memory extraction.

**Recommended:** Keep at `0.1` for reliable memory creation.

---

### MEM0_LLM_MAX_TOKENS
**Default:** `1500`  
**Type:** Integer  
**Set via:** Environment variable

Maximum tokens for mem0's internal LLM processing.

**Range:** 512–8192 (depends on model capabilities)

---

## mem0 Embedder Configuration

> **💡 Tip:** Set these to "None" in Open WebUI to read from environment variables.

### MEM0_EMBEDDER_MODEL
**Default:** `text-embedding-bge-m3`  
**Type:** String  
**Set via:** Environment variable

Embedding model used to vectorize memories for semantic search.

**Requirement:** Must be loaded in LM Studio and match Qdrant collection dimensions.

---

### MEM0_EMBEDDING_DIMS
**Default:** `1024`  
**Type:** Integer  
**Set via:** Environment variable

Vector dimension of the embedding model.

**Critical:** Must exactly match your Qdrant collection configuration.

| Model | Dimensions |
|-------|------------|
| BGE-M3 | 1024 |
| text-embedding-3-small | 1536 |
| text-embedding-ada-002 | 1536 |

---

## Logging Toggles

### ENABLE_COMMON_LOG
**Default:** `true`  
**Type:** Toggle  
**Set via:** Environment variable

Basic operational logs (pipeline startup, inlet/outlet triggers).

**Example output:** `🔵 Inlet: Processing user message`

---

### ENABLE_STATUS_LOG
**Default:** `true`  
**Type:** Toggle  
**Set via:** Environment variable

Status updates during execution.

**Example output:** `📊 Found 5 memories` `✅ Background mem0.add() completed successfully`

---

### ENABLE_VERBOSE_LOG
**Default:** `false`  
**Type:** Toggle  
**Set via:** Environment variable

Detailed payload dumps, search results, and execution timings.

**Warning:** Very noisy — only enable during troubleshooting.

**Example output:** `📝 Search result: {...}` `⏱️ Inlet execution time: 45ms`

---

### ENABLE_ERROR_LOG
**Default:** `true`  
**Type:** Toggle  
**Set via:** Environment variable

Error messages and stack traces.

**Recommendation:** Always keep enabled.

**Example output:** `❌ Inlet error: Connection refused` `🔴 Exception details: Traceback...`

---

## Additional Settings (Not in docker-compose)

These settings are available in the Open WebUI admin panel but are not currently set via environment variables in your docker-compose.yml. You can add them to docker-compose if needed, or configure them directly in the UI.

---

### MEM0_SESSION_ID
**Default:** *(empty)*  
**Type:** String

Isolates memories to a specific chat or conversation.

| Value | Behavior |
|-------|----------|
| Empty `""` | **Global persistence** — memories shared across all chats (recommended) |
| Unique string (e.g., `"project-alpha"`) | **Session isolation** — memories only recalled within this session |

**Use case:** Set a session ID when working on unrelated topics that shouldn't cross-contaminate context.

---

### MEM0_SEARCH_LIMIT
**Default:** `5`  
**Type:** Integer  
**Range:** 3–10

Maximum number of memories to retrieve and inject into the prompt.

| Value | Effect |
|-------|--------|
| 3–5 | Balanced — focused context without bloat |
| 6–10 | Rich context — higher risk of prompt overflow |

---

### MEM0_MEMORY_INJECTION_PREFIX
**Default:** `Relevant context from previous conversations:`  
**Type:** String

Header text displayed before the list of injected memories in the prompt.

**Customization example:**
```
"Background knowledge from past discussions:"
"Previously established context:"
"Key facts from your history:"
```

---

### MEM0_MIN_SCORE
**Default:** `0.0` *(disabled)*  
**Type:** Float (0.0–1.0)

Minimum relevance score threshold for injected memories.

| Value | Behavior |
|-------|----------|
| `0.0` | All retrieved memories injected (no filtering) |
| `0.5`–`0.7` | Only moderately relevant memories |
| `0.8`+ | Only highly relevant memories (very strict) |

**Use case:** Set to `0.7` to reduce noise from weak semantic matches.

---

### MEM0_MEMORY_TRUNCATE_LIMIT
**Default:** `2000`  
**Type:** Integer (characters)

Maximum length per injected memory. Prevents very long memories from consuming excessive prompt space.

| Value | Behavior |
|-------|----------|
| `0` | No truncation — full memory text |
| `1000`–`2000` | Balanced — preserves detail while controlling length |
| `500` | Aggressive truncation — summaries only |

**Note:** Truncated memories append `"..."` to indicate cutting.

---

### INJECTION_POSITION
**Default:** `new_system`  
**Type:** String (`new_system` | `prepend_user`)

Controls where memories are inserted in the prompt.

| Value | Behavior |
|-------|----------|
| `new_system` | Merges into the first system message (or creates one at the start) — **Recommended** |
| `prepend_user` | Adds as a prefix to the last user message |

**Why new_system is recommended:** Keeps memories in the model's "instruction zone" for better adherence.

---

### ENABLE_METADATA_FILTER
**Default:** `false`  
**Type:** Toggle

When enabled, searches only retrieve memories with matching metadata tags (see below).

| Value | Behavior |
|-------|----------|
| `false` | Search all memories (enables cross-app persistence) — **Recommended** |
| `true` | Restrict to memories tagged with `METADATA_FILTER_KEY:METADATA_FILTER_VALUE` |

**Use case:** Enable when you want to isolate OpenWebUI memories from other apps using the same Qdrant collection.

---

### METADATA_FILTER_KEY
**Default:** `app`  
**Type:** String

Metadata key used for filtering (when `ENABLE_METADATA_FILTER` is `true`).

---

### METADATA_FILTER_VALUE
**Default:** `openwebui`  
**Type:** String

Metadata value used for filtering (when `ENABLE_METADATA_FILTER` is `true`).

**Example:** Only retrieve memories where `metadata.app == "openwebui"`.

---

### METADATA_EXTRA
**Default:** `{}` *(empty)*  
**Type:** JSON object

Additional custom tags attached to every stored memory. Useful for organization and future filtering.

**Example:**
```json
{
  "project": "research",
  "priority": "high",
  "category": "technical"
}
```

**Note:** A `timestamp` field is automatically added on storage.

---

### ENABLE_GLOBAL
**Default:** `true`  
**Type:** Toggle

Master switch for the entire pipeline. Set to `false` to disable memory recall and storage without uninstalling the pipeline.

**Use case:** Quick testing with/without memory enhancement.

---

### PRIORITY
**Default:** `0`  
**Type:** Integer

Execution order when multiple filter pipelines are active. Lower numbers run first.

**Use case:** Leave at `0` unless coordinating with other custom pipelines.

---

### RETRY_COUNT
**Default:** `0`  
**Type:** Integer (0–5)

Number of retry attempts if memory storage fails due to transient errors (e.g., Qdrant timeout).

| Value | Behavior |
|-------|----------|
| `0` | No retries — fail fast |
| `1`–`3` | Retry with 1-second delays (recommended for flaky networks) |

---

### LOG_LEVEL
**Default:** `INFO`  
**Type:** String (`INFO` | `DEBUG`)

Global logging verbosity.

| Value | Output |
|-------|--------|
| `INFO` | Standard operational logs |
| `DEBUG` | Maximum detail including payloads and timing |

---

## Quick Reference

### Recommended Settings for Most Users

```yaml
# Leave as "None" in UI (read from environment via docker-compose)
OPENAI_API_KEY: lmstudio
OPENAI_BASE_URL: http://192.168.1.100:1234/v1
MEM0_USER_ID: garciaba79
QDRANT_HOST: qdrant
QDRANT_PORT: 6333
QDRANT_COLLECTION: openmemory
MEM0_LLM_MODEL: liquidai_lfm2.5-1.2b-instruct
MEM0_LLM_TEMPERATURE: 0.1
MEM0_LLM_MAX_TOKENS: 1500
MEM0_EMBEDDER_MODEL: text-embedding-bge-m3
MEM0_EMBEDDING_DIMS: 1024
ENABLE_COMMON_LOG: true
ENABLE_STATUS_LOG: true
ENABLE_VERBOSE_LOG: false
ENABLE_ERROR_LOG: true

# Additional settings to configure in UI (not in docker-compose)
MEM0_SESSION_ID: (empty for global persistence)
MEM0_SEARCH_LIMIT: 5
MEM0_MIN_SCORE: 0.0 (or 0.7 to filter noise)
MEM0_MEMORY_TRUNCATE_LIMIT: 2000
INJECTION_POSITION: new_system
ENABLE_METADATA_FILTER: false
ENABLE_GLOBAL: true
PRIORITY: 0
RETRY_COUNT: 0
```

### Troubleshooting Settings

```yaml
# Enable during debugging
LOG_LEVEL: DEBUG
ENABLE_VERBOSE_LOG: true
ENABLE_ERROR_LOG: true

# Disable to test without memory
ENABLE_GLOBAL: false
```

---

## Testing Changes

1. **Modify settings** in Open WebUI admin panel
2. **Click "Save"**
3. **Start a new chat** to test
4. **Check logs:**
   ```bash
   docker logs openmemory-pipelines --tail 50 -f
   ```

Changes take effect immediately — no restart required.

---

## Common Scenarios

### Scenario: Enable cross-app memory sharing
```
ENABLE_METADATA_FILTER: false
MEM0_SESSION_ID: (empty)
```
Memories from OpenMemory UI, other apps, and Open WebUI are all searchable.

---

### Scenario: Isolate a specific project
```
MEM0_SESSION_ID: "client-work-2026"
```
Only memories tagged with this session are recalled in this chat.

---

### Scenario: Reduce context noise
```
MEM0_MIN_SCORE: 0.75
MEM0_SEARCH_LIMIT: 3
```
Only highly relevant memories are injected, and limited to top 3 results.

---

### Scenario: Debug memory injection
```
LOG_LEVEL: DEBUG
ENABLE_VERBOSE_LOG: true
```
View full search results, payloads, and injection details in logs.

---

## Support

- **Logs location:** `docker logs openmemory-pipelines`
- **Admin panel:** Open WebUI → Settings → Pipelines → openmemory
- **Environment variables:** Edit `docker-compose.yml` → `docker-compose restart pipelines`

For issues with memory quality or retrieval, check:
1. LM Studio models are loaded (`liquidai_lfm2.5-1.2b-instruct`, `text-embedding-bge-m3`)
2. Qdrant collection exists and has correct dimensions (1024)
3. `MEM0_USER_ID` matches between pipeline and OpenMemory UI