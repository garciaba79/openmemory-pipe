# OpenMemory Pipeline Setup & Testing Guide

## 📋 Installation Steps

### 1. Deploy the Pipeline Script
```bash
# Copy the pipeline script to your pipelines_data folder
# Save mem0_memory_pipeline.py to ./pipelines_data/

# Verify file is in place
ls -la ./pipelines_data/mem0_memory_pipeline.py
```

### 2. Update Docker Compose
```bash
# Replace your existing docker-compose.yml with the updated version
# Then restart the pipelines container

docker-compose restart pipelines
```

### 3. Verify Pipeline Loading
```bash
# Watch logs to see pipeline initialization
docker logs -f openmemory-pipelines

# You should see:
# 🔵 Pipeline initialized
# 📊 User ID: garciaba79
# 📊 Qdrant: qdrant:6333
# 📊 Collection: openmemory
```

---

## 🧪 Testing Workflow

### Test 1: Verify Pipeline is Loaded in Open WebUI

1. Open Open WebUI at `http://localhost:10000`
2. Go to **Settings → Connections → Pipelines**
3. You should see: `OpenMemory Integration Pipeline` listed
4. Enable the pipeline for your chat

### Test 2: First Conversation (Memory Addition)

**Step 1: Start a new chat in OW**

Send this message:
```
My name is Brian and I live in Crestview, Florida.
```

**Step 2: Check logs**
```bash
docker logs -f openmemory-pipelines
```

**Expected output:**
```
📥 Inlet: Processing user message
📝 User message: My name is Brian and I live in Crestview, Florida.
🔍 Searching memories for user: garciaba79
📊 mem0.search() completed
📊 No relevant memories found
📤 Outlet: Storing conversation turn
💾 Adding conversation to mem0 for user: garciaba79
✅ mem0.add() completed successfully
```

### Test 3: Second Conversation (Memory Retrieval)

**Step 1: In the SAME chat, send:**
```
Where do I live?
```

**Step 2: Check logs**
```bash
docker logs -f openmemory-pipelines
```

**Expected output:**
```
📥 Inlet: Processing user message
🔍 Searching memories for user: garciaba79
✨ Found 1 relevant memories
💉 Injected memories into message context at position 0
📤 Outlet: Storing conversation turn
✅ mem0.add() completed successfully
```

**Step 3: Verify LLM Response**

The LLM should now respond with context like:
```
Based on previous conversations, you live in Crestview, Florida.
```

### Test 4: Verify in OpenMemory UI

1. Open OpenMemory UI at `http://localhost:10004`
2. Navigate to memories section
3. You should see new memories stored:
   - "User's name is Brian"
   - "User lives in Crestview, Florida"

---

## 🐛 Troubleshooting

### Issue 1: Pipeline Not Loading

**Check:**
```bash
docker logs openmemory-pipelines | grep -i error
```

**Common causes:**
- Script syntax error → Check Python indentation
- Missing dependencies → Wait for auto-install, check logs for `pip install mem0ai`

### Issue 2: No Memories Retrieved

**Verify Qdrant connection:**
```bash
# Test from pipelines container
docker exec openmemory-pipelines curl http://qdrant:6333/collections/openmemory
```

**Expected response:** JSON with collection info

**If fails:**
- Check Qdrant container is running: `docker ps | grep qdrant`
- Verify QDRANT_HOST=qdrant (not localhost)

### Issue 3: mem0.add() Fails

**Check LM Studio is accessible:**
```bash
# Test from pipelines container
docker exec openmemory-pipelines curl http://192.168.1.100:1234/v1/models
```

**Expected response:** List of models including `liquidai_lfm2.5-1.2b-instruct`

**If fails:**
- Verify LM Studio is running on host
- Check Windows Firewall allows port 1234
- Verify IP address matches your Windows machine

### Issue 4: Chat Works But No Logs

**Enable verbose logging:**
```bash
# Edit docker-compose.yml, change:
- ENABLE_VERBOSE_LOG=true

# Restart
docker-compose restart pipelines
```

---

## 📊 Log Level Reference

| Variable | Purpose | Recommended For |
|----------|---------|----------------|
| `ENABLE_COMMON_LOG` | Flow control (inlet/outlet execution) | Initial testing |
| `ENABLE_STATUS_LOG` | mem0 operations (search/add results) | Always during testing |
| `ENABLE_VERBOSE_LOG` | Full data dumps (messages, memories) | Deep debugging only |
| `ENABLE_ERROR_LOG` | Errors and exceptions | Always enabled |

**Production settings:**
```yaml
- ENABLE_COMMON_LOG=false
- ENABLE_STATUS_LOG=false
- ENABLE_VERBOSE_LOG=false
- ENABLE_ERROR_LOG=true
```

---

## 🔧 Advanced Configuration

### Adjust Memory Retrieval Limit
```yaml
# Return more memories per query (default: 10)
- MEM0_SEARCH_LIMIT=20
```

### Customize Memory Injection Message
```yaml
# Change the prefix for injected memories
- MEM0_MEMORY_INJECTION_PREFIX=Here's what I remember about our previous conversations:
```

### Performance Tuning
```yaml
# Reduce token usage for memory processing
- MEM0_LLM_MAX_TOKENS=800

# Increase determinism
- MEM0_LLM_TEMPERATURE=0.05
```

---

## ✅ Success Checklist

- [ ] Pipeline script copied to `./pipelines_data/`
- [ ] Docker Compose updated and containers restarted
- [ ] Pipeline appears in OW Settings → Pipelines
- [ ] First test message logs show "mem0.add() completed"
- [ ] Second test message logs show "Found X relevant memories"
- [ ] LLM responses include context from previous conversations
- [ ] Memories visible in OpenMemory UI at `http://localhost:10004`

---

## 🆘 Getting Help

If you encounter issues:

1. **Collect full logs:**
   ```bash
   docker logs openmemory-pipelines > pipeline_logs.txt
   docker logs openmemory-qdrant > qdrant_logs.txt
   docker logs openmemory-mcp > mcp_logs.txt
   ```

2. **Check environment variables:**
   ```bash
   docker exec openmemory-pipelines env | grep MEM0
   docker exec openmemory-pipelines env | grep QDRANT
   ```

3. **Verify mem0 installation:**
   ```bash
   docker exec openmemory-pipelines pip show mem0ai
   ```

4. **Test mem0 directly (if installed):**
   ```bash
   docker exec -it openmemory-pipelines python
   >>> from mem0 import AsyncMemory
   >>> # If this works, mem0 is installed correctly
   ```

---

## 🎯 Next Steps

Once everything works:

1. **Disable verbose logging** for production use
2. **Test with multiple chat sessions** to verify memory isolation
3. **Experiment with different models** (adjust MEM0_LLM_MODEL)
4. **Monitor memory growth** in Qdrant collection
5. **Integrate with other apps** (Continue VS Code, LM Studio chat)

---

**Your OpenMemory + Open WebUI integration is now complete! 🎉**
