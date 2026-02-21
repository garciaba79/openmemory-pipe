"""
title: openmemory-pipelines
author: BillyJoe Garcia
date: 2026-01-21
version: 1.0
license: MIT
description: Full long-term memory filter for OpenWebUI with OpenMemory integration. Retrieves relevant memories in inlet and injects into system prompt. Adds both user message and assistant response as separate memories in outlet. Supports local LM Studio for LLM and embedder. Uses shared Qdrant collection for persistence. Handles raw add to avoid empty summarization.
requirements: mem0ai==1.0.2, pydantic==2.7.4, qdrant-client
"""

import json
import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from mem0 import AsyncMemory
import asyncio
import traceback
from utils.pipelines.main import get_last_user_message, get_last_assistant_message


# ============================================================================
# GLOBAL DEFAULTS (used as ultimate fallbacks)
# ============================================================================
DEFAULT_USER_ID = "garciaba79"
DEFAULT_QDRANT_HOST = "qdrant"
DEFAULT_QDRANT_PORT = 6333
DEFAULT_QDRANT_COLLECTION = "openmemory"
DEFAULT_OPENAI_API_KEY = "lmstudio"
DEFAULT_OPENAI_BASE_URL = "http://192.168.1.100:1234/v1"
MEM0_MEM0_LLM_MODEL = "liquidai_lfm2.5-1.2b-instruct"
DEFAULT_MEM0_LLM_TEMPERATURE = 0.1
DEFAULT_MEM0_LLM_MAX_TOKENS = 1500
DEFAULT_MEM0_EMBEDDER_MODEL = "text-embedding-bge-m3"
DEFAULT_MEM0_EMBEDDING_DIMS = 1024

DEFAULT_MEM0_MEMORY_INJECTION_PREFIX = "Relevant context from previous conversations"
DEFAULT_MEM0_INFER = False
DEFAULT_MEM0_SEARCH_LIMIT = 5
DEFAULT_MEM0_MIN_SCORE = 0.5
DEFAULT_MEM0_TRUNCATE_LIMIT = 4000
DEFAULT_INJECTION_POSITION = "new_system"
DEFAULT_METADATA_FILTER_KEY = "app"
DEFAULT_METADATA_FILTER_VALUE = "openwebui"
DEFAULT_RETRY_COUNT = 0
DEFAULT_LOG_LEVEL = "INFO"


# BGE-M3 relevant scores usually are greater than 0.5–0.6 but you can use 0.0 for testing
# Test out 0.45 or 0.5 for relevant memories
# Set it to 0.70–0.75 as the new minimum to improve memories
#
# 0.70 → Good balance (recommended first try)
# 0.72–0.75 → Stricter, fewer but higher-quality memories
# 0.65 → Risky (might still leak some irrelevant stuff)
# 0.80+ → Very strict (only near-perfect matches; might miss useful context)


# ============================================================================
# LOGGING CONFIGURATION
# ============================================================================
class PipelineLogger:
    """Granular logging with environment variable toggles and global level"""
    
    def __init__(self, log_level: str = DEFAULT_LOG_LEVEL):
        self.common_log = os.getenv("ENABLE_COMMON_LOG", "false").lower() == "true"
        self.status_log = os.getenv("ENABLE_STATUS_LOG", "false").lower() == "true"
        self.verbose_log = os.getenv("ENABLE_VERBOSE_LOG", "false").lower() == "true"
        self.error_log = os.getenv("ENABLE_ERROR_LOG", "true").lower() == "true"
        
        level = logging.DEBUG if log_level == "DEBUG" else logging.INFO
        logging.basicConfig(level=level, format='%(asctime)s - %(levelname)s - %(message)s')
        self.logger = logging.getLogger(__name__)
    
    def common(self, message: str):
        if self.common_log:
            self.logger.info(f"🔵 {message}")
    
    def status(self, message: str):
        if self.status_log:
            self.logger.info(f"📊 {message}")
    
    def verbose(self, message: str):
        if self.verbose_log:
            self.logger.info(f"📝 {message}")
    
    def error(self, message: str, exception: Optional[Exception] = None):
        if self.error_log:
            self.logger.error(f"❌ {message}")
            if exception and self.verbose_log:
                self.logger.error(f"🔴 Exception details: {traceback.format_exc()}")


# ============================================================================
# PIPELINE CLASS
# ============================================================================
class Pipeline:
    """OpenMemory integration pipeline for Open WebUI"""
    
    class Valves(BaseModel):
        """Pipeline configuration from environment variables and UI"""
        
        # Pipeline Loading
        pipelines: List[str] = Field(default=["*"], description="Target pipeline IDs. Use ['*'] to apply to all models.")

        # LM Studio Connection
        OPENAI_API_KEY: Optional[str] = Field(default=None, description="LM Studio API key.")
        OPENAI_BASE_URL: Optional[str] = Field(default=None, description="LM Studio base URL.")

        # mem0 / Qdrant Core
        MEM0_USER_ID: Optional[str] = Field(default=None, description="User ID in mem0.")
        MEM0_SESSION_ID: Optional[str] = Field(default=None, description="Session ID for isolating memories per chat. Leave empty for global/cross-chat persistence.")
        USE_SESSION_MEMORIES: bool = Field(default=False, description="Enable per-chat memory isolation (true) or global cross-chat (false).")
        QDRANT_HOST: Optional[str] = Field(default=None, description="Qdrant hostname.")
        QDRANT_PORT: Optional[int] = Field(default=None, description="Qdrant port.")
        QDRANT_COLLECTION: Optional[str] = Field(default=None, description="Qdrant collection name.")

        # LLM for mem0
        MEM0_LLM_MODEL: Optional[str] = Field(default=None, description="LLM model for mem0.")
        MEM0_LLM_TEMPERATURE: Optional[float] = Field(default=None, description="LLM temperature.")
        MEM0_LLM_MAX_TOKENS: Optional[int] = Field(default=None, description="LLM max tokens.")

        # Embedder for mem0
        MEM0_EMBEDDER_MODEL: Optional[str] = Field(default=None, description="Embedder model.")
        MEM0_EMBEDDING_DIMS: Optional[int] = Field(default=None, description="Embedding dimensions.")

        # Memory Retrieval & Injection
        MEM0_INFER: bool = Field(default=False, description="Whether to enable LLM fact/category extraction (infer=True) or store raw text only.")
        MEM0_FACT_PROMPT: Optional[str] = Field(default=None, description="Custom prompt for fact/category extraction when infer=true. Leave empty for default.")
        MEM0_SEARCH_LIMIT: Optional[int] = Field(default=None, description="Number of relevant memories to retrieve.")
        MEM0_MEMORY_INJECTION_PREFIX: Optional[str] = Field(default=None, description="Header text injected before memories.")
        MEM0_MIN_SCORE: Optional[float] = Field(default=None, description="Minimum relevance score for memories (0.0 = disabled).")
        MEM0_MEMORY_TRUNCATE_LIMIT: Optional[int] = Field(default=None, description="Char limit per memory (0 = no truncation).")
        INJECTION_POSITION: Optional[str] = Field(default=None, description="Injection: 'new_system' (merge preferred) or 'prepend_user'.")

        # Metadata & Filtering
        ENABLE_METADATA_FILTER: bool = Field(default=False, description="Restrict searches to tagged memories (False = all for cross-app).")
        METADATA_FILTER_KEY: Optional[str] = Field(default=None, description="Metadata key for filtering.")
        METADATA_FILTER_VALUE: Optional[str] = Field(default=None, description="Metadata value for filtering.")
        METADATA_EXTRA: Optional[dict] = Field(default=None, description="Custom tags for stored memories (e.g. {'project': 'research'}).")

        # Pipeline Control & Reliability
        ENABLE_GLOBAL: bool = Field(default=True, description="Toggle to enable/disable the pipeline globally.")
        PRIORITY: Optional[int] = Field(default=None, description="Execution priority (lower = earlier in filter chain).")
        RETRY_COUNT: Optional[int] = Field(default=None, description="Retries for add() failures (0 = none).")

        # Logging
        LOG_LEVEL: Optional[str] = Field(default=None, description="Global log level: 'INFO' or 'DEBUG'.")
        ENABLE_COMMON_LOG: bool = Field(default=True, description="Enable basic logs.")
        ENABLE_STATUS_LOG: bool = Field(default=True, description="Enable status logs.")
        ENABLE_VERBOSE_LOG: bool = Field(default=True, description="Enable detailed logs.")
        ENABLE_ERROR_LOG: bool = Field(default=True, description="Enable error logs.")

        @field_validator('pipelines', mode='before')
        @classmethod
        def ensure_pipelines_list(cls, v):
            if v is None or v == "" or v == []:
                return ["*"]
            if isinstance(v, str):
                return [v.strip()]
            if isinstance(v, list):
                return v
            return ["*"]

    def __init__(self):
        self.type = "filter"
        self.id = "openmemory_filter"
        self.name = "OpenMemory Integration"
        
        self.valves = self.Valves()
        self.logger = PipelineLogger(self._get_setting('LOG_LEVEL'))
        self.memory: Optional[AsyncMemory] = None
        self._background_tasks = set()

        self._log_all_settings()                            # WARNING uncomment to log all settings on startup (comment out after test)
        self.logger.verbose_log = True                      # Force verbose for debugging metadata
        self.logger.common("Pipeline initialized")

    def _log_all_settings(self):
        """Log all valves fields with resolved values and sources (UI/env/default)."""
        self.logger.common("Logging all settings:")
        for field_name, field_info in self.Valves.model_fields.items():
            value = self._get_setting(field_name)
            source = (
                "UI valve" if getattr(self.valves, field_name) is not None else
                "env var" if os.getenv(field_name.upper()) is not None else
                "default"
            )
            self.logger.verbose(f"{field_name}: value={value}, source={source}, description={field_info.description or 'N/A'}")

    def _get_setting(self, field_name: str, expected_type: type = str, default: Any = None) -> Any:
        # 1. Try to get value from Valve
        value = getattr(self.valves, field_name, None)
        
        # Check if Valve is "unset" (None or empty string for non-bools)
        # Note: Bools are never "None" in the UI, they are True/False
        is_unset = value is None or (expected_type != bool and value == "")

        # 2. Fallback to Environment Variable if Valve is unset
        if is_unset:
            value = os.getenv(field_name.upper())

        # 3. Fallback to Global Default if still None
        if value is None:
            value = default

        # 4. TYPE SAFETY CHECKS (The "Old Code" logic restored)
        try:
            if value is None: # Extreme fallback if default itself was None
                return None
        
            # Handle Booleans
            if expected_type == bool:
                if isinstance(value, bool):
                    return value
                return str(value).lower() in ("true", "1", "yes", "on")

            # Handle Integers/Floats
            if expected_type == int:
                return int(value)
            if expected_type == float:
                return float(value)

            # Handle Dictionaries (e.g., METADATA_EXTRA)
            if expected_type == dict:
                if isinstance(value, dict):
                    return value
                return json.loads(value) if isinstance(value, str) else value

            # Handle Lists (e.g., Comma-separated strings)
            if expected_type == list:
                if isinstance(value, list):
                    return value
                return [item.strip() for item in str(value).split(",")] if value else []

            return value
        except Exception as e:
            self.logger.error(f"Error casting {field_name} to {expected_type}: {e}")
            return default

    async def on_startup(self):
        self.logger.common("Pipeline starting up")

    async def on_shutdown(self):
        self.logger.common("Pipeline shutting down")

    def _build_mem0_config(self) -> Dict[str, Any]:

        custom_fact_prompt = """Extract separate facts and assign each a category.
        Format: Return ONLY a JSON object with two keys: "facts" (list of strings) and "categories" (list of strings, same order).
        Example: {"facts": ["User has 32GB RAM", "User has Nvidia 5070 TI GPU with 16 GB VRAM"], "categories": ["Hardware"]}
        Text: {messages}"""

        try:
            config = {
                "vector_store": {
                    "provider": "qdrant",
                    "config": {
                        "host": self._get_setting('QDRANT_HOST', str, default=DEFAULT_QDRANT_HOST),
                        "port": self._get_setting('QDRANT_PORT', int, default=DEFAULT_QDRANT_PORT),
                        "collection_name": self._get_setting('QDRANT_COLLECTION', str, default=DEFAULT_QDRANT_COLLECTION),
                        "embedding_model_dims": self._get_setting('MEM0_EMBEDDING_DIMS', int, default=DEFAULT_MEM0_EMBEDDING_DIMS)
                    }
                },
                "embedder": {
                    "provider": "openai",
                    "config": {
                        "model": self._get_setting('MEM0_EMBEDDER_MODEL', str, default=DEFAULT_MEM0_EMBEDDER_MODEL),
                        "embedding_dims": self._get_setting('MEM0_EMBEDDING_DIMS', int, default=DEFAULT_MEM0_EMBEDDING_DIMS),
                        "api_key": self._get_setting('OPENAI_API_KEY', str, default=DEFAULT_OPENAI_API_KEY),
                        "openai_base_url": self._get_setting('OPENAI_BASE_URL', str, default=DEFAULT_OPENAI_BASE_URL)
                    }
                },
                "llm": {
                    "provider": "lmstudio",
                    "config": {
                        "model": self._get_setting('MEM0_LLM_MODEL', str, default=MEM0_MEM0_LLM_MODEL),
                        "temperature": self._get_setting('MEM0_LLM_TEMPERATURE', float, default=DEFAULT_MEM0_LLM_TEMPERATURE),
                        "max_tokens": self._get_setting('MEM0_LLM_MAX_TOKENS', int, default=DEFAULT_MEM0_LLM_MAX_TOKENS),
                        "api_key": self._get_setting('OPENAI_API_KEY', str, default=DEFAULT_OPENAI_API_KEY),
                        "lmstudio_base_url": self._get_setting('OPENAI_BASE_URL', str, default=DEFAULT_OPENAI_BASE_URL),
                        "lmstudio_response_format": {"type": "text"}
                    }
                }
            }

            # mem0 (v1.0.2) does not support a custom_fact_extraction_prompt field, commented out below
            # check for valve prompt otherwise fallback to hard coded
            mem0_infer = self._get_setting('MEM0_INFER', bool, default=DEFAULT_MEM0_INFER)
            # if mem0_infer:
            #     valve_prompt = self._get_setting('MEM0_FACT_PROMPT', str)
            #     fact_prompt = valve_prompt if valve_prompt else custom_fact_prompt
            #     config["llm"]["config"]["custom_fact_extraction_prompt"] = fact_prompt
            #     config["version"] = "v1.1"  # required for custom prompts
            self.logger.verbose(f"MEM0 infer: {mem0_infer}")
            # self.logger.verbose(f"MEM0 custom prompt: {fact_prompt}")
            self.logger.verbose(f"MEM0 config: {config}")
            
            return config

        except Exception as e:
            self.logger.error(f"Failed to build mem0 config: {str(e)}", e)
            self.logger.error("Memory features will be disabled.")
            return {}

                # use this code if you want to use openai with, infer and the text format
                # "llm": {
                #     "provider": "openai",
                #     "config": {
                #         "model": self._get_setting('MEM0_LLM_MODEL', str, default=MEM0_MEM0_LLM_MODEL),
                #         "temperature": self._get_setting('MEM0_LLM_TEMPERATURE', float, default=DEFAULT_MEM0_LLM_TEMPERATURE),
                #         "max_tokens": self._get_setting('MEM0_LLM_MAX_TOKENS', int, default=DEFAULT_MEM0_LLM_MAX_TOKENS),
                #         "api_key": self._get_setting('OPENAI_API_KEY', str, default=DEFAULT_OPENAI_API_KEY),
                #         "openai_base_url": self._get_setting('OPENAI_BASE_URL', str, default=DEFAULT_OPENAI_BASE_URL),
                #     }
                # }

                # use this code if you want to use lmstudio with, infer and the text format
                # "llm": {
                #     "provider": "lmstudio",
                #     "config": {
                #         "model": self._get_setting('MEM0_LLM_MODEL', str, default=MEM0_MEM0_LLM_MODEL),
                #         "temperature": self._get_setting('MEM0_LLM_TEMPERATURE', float, default=DEFAULT_MEM0_LLM_TEMPERATURE),
                #         "max_tokens": self._get_setting('MEM0_LLM_MAX_TOKENS', int, default=DEFAULT_MEM0_LLM_MAX_TOKENS),
                #         "api_key": self._get_setting('OPENAI_API_KEY', str, default=DEFAULT_OPENAI_API_KEY),
                #         "lmstudio_base_url": self._get_setting('OPENAI_BASE_URL', str, default=DEFAULT_OPENAI_BASE_URL),
                #         "lmstudio_response_format": {"type": "text"}
                #     }
                # }

                # Use this code for the llm response if you want to have facts and categories
                # Right now the openai provider does not support the response_format format yet
                # The lmstudio provider supports the lmstudio_response_format format but the model doesn't support
                # It's possible to use lmstudio_response_format if you use a model that supports tools or formats
                #
                # "llm": {
                #     "provider": "lmstudio",
                #     "config": {
                #         "model": self._get_setting('MEM0_LLM_MODEL', str, default=MEM0_MEM0_LLM_MODEL),
                #         "temperature": self._get_setting('MEM0_LLM_TEMPERATURE', float, default=DEFAULT_MEM0_LLM_TEMPERATURE),
                #         "max_tokens": self._get_setting('MEM0_LLM_MAX_TOKENS', int, default=DEFAULT_MEM0_LLM_MAX_TOKENS),
                #         "api_key": self._get_setting('OPENAI_API_KEY', str, default=DEFAULT_OPENAI_API_KEY),
                #         "lmstudio_base_url": self._get_setting('OPENAI_BASE_URL', str, default=DEFAULT_OPENAI_BASE_URL),
                #         "lmstudio_response_format": {
                #             "type": "json_schema",
                #             "json_schema": {
                #                 "name": "memory_extraction",
                #                 "strict": True,
                #                 "schema": {
                #                     "type": "object",
                #                     "properties": {
                #                         "facts": {
                #                             "type": "array",
                #                             "items": {"type": "string"},
                #                             "description": "Flat list of concise atomic facts. No nesting, no sub-arrays."
                #                         },
                #                         "categories": {
                #                             "type": "array",
                #                             "items": {"type": "string"},
                #                             "description": "Flat list of categories. No nesting."
                #                         }
                #                     },
                #                     "required": ["facts", "categories"],
                #                     "additionalProperties": False
                #                 }
                #             }
                #         }
                #     }
                # }

    async def _initialize_memory(self) -> bool:
        new_config = self._build_mem0_config()
        
        # If self.memory exists AND the config hasn't changed, do nothing
        if self.memory is not None and getattr(self, '_current_config', None) == new_config:
            return True
        
        try:
            self.logger.common("Settings changed or first run: Initializing/Refreshing mem0")
            self.memory = await AsyncMemory.from_config(new_config)
            self._current_config = new_config # Store the current config to detect future changes
            self.logger.status("mem0 AsyncMemory initialized successfully")
            return True
        except Exception as e:
            self.logger.error(f"Failed to initialize mem0: {str(e)}")
            return False
    
    async def inlet(self, body: dict, __user__: Optional[dict] = None) -> dict:
        if not self._get_setting('ENABLE_GLOBAL', bool, default=True):
            self.logger.common("Inlet: the pipeline is disabled with the ENABLE_GLOBAL setting")
            return body
        
        self.logger.common("Inlet: processing user message")
        self.logger.common(f"Inlet: body type={type(body)}, keys={list(body.keys()) if isinstance(body, dict) else 'NONE'}")
        start_time = datetime.now()

        try:
            if not await self._initialize_memory():
                self.logger.error("Inlet: Failed to initialize mem0, continuing without memories")
                return body
            
            messages = body.get("messages", []).copy()

            if not messages:
                self.logger.verbose("Inlet: no messages found in body")
                return body
            
            user_message = get_last_user_message(messages)

            if not user_message:
                self.logger.verbose("Inlet: no user message found")
                return body
            
            if "chat_history" in user_message.lower():
                self.logger.verbose("Inlet: skipping internal Open WebUI tool call")
                return body
            
            user_id = self._resolve_user_id(__user__)
            session_id = self._resolve_session_id(body, "inlet")
            limit = self._get_setting('MEM0_SEARCH_LIMIT', int, default=DEFAULT_MEM0_SEARCH_LIMIT)
            min_score = self._get_setting('MEM0_MIN_SCORE', float, default=DEFAULT_MEM0_MIN_SCORE)
            truncate_limit = self._get_setting('MEM0_MEMORY_TRUNCATE_LIMIT', int, default=DEFAULT_MEM0_TRUNCATE_LIMIT)
            prefix = self._get_setting('MEM0_MEMORY_INJECTION_PREFIX', str, default=DEFAULT_MEM0_MEMORY_INJECTION_PREFIX)
            position = self._get_setting('INJECTION_POSITION', str, default=DEFAULT_INJECTION_POSITION)
            enable_metadata_filter = self._get_setting('ENABLE_METADATA_FILTER', bool, default=False)
            metadata_filter_key = self._get_setting('METADATA_FILTER_KEY', str, default=DEFAULT_METADATA_FILTER_KEY)
            metadata_filter_value = self._get_setting('METADATA_FILTER_VALUE', str, default=DEFAULT_METADATA_FILTER_VALUE)
            metadata_filter = {metadata_filter_key: metadata_filter_value} if enable_metadata_filter else None
            
            self.logger.verbose(f"User message: {user_message[:100]}...")
            self.logger.common(f"Searching mem0 for memories for user {user_id}")
            
            results = await self.memory.search(
                query=user_message,
                user_id=user_id,
                run_id=session_id or None,
                limit=limit,
                filters=metadata_filter,
                threshold=min_score
            )

            self.logger.status("Searching mem0 for memories completed")
            self.logger.verbose(f"Search results: count before filtering {len(results.get('results', []))}")
            self.logger.verbose(f"Search results: has results {'results' in results if isinstance(results, dict) else False}, result type {type(results)}")
            self.logger.verbose(f"Search results: \n\n{results}\n\n")
            
            memories = []
            if results and isinstance(results.get("results"), list):
                for result in results["results"]:

                    memory_text = result.get("memory", "")
                    payload = result.get("metadata", {}) or {} # ISSUE there is no payload, changing to metadata
                    metadata_keys = list(payload.keys()) # ISSUE there is no metadata keys
                    self.logger.verbose(f"Memory: {memory_text[:50]}...")
                    self.logger.verbose(f"Metadata keys: {metadata_keys}")
                    self.logger.verbose(f"Payload: {json.dumps(payload)}")

                    if memory_text:
                        payload = result.get("metadata", {}) # ISSUE there is no payload, changing to metadata
                        role = payload.get("message_role") # ISSUE there is no payload, therefore no role
                        category = payload.get("category") # ISSUE there is no payload, therefore no category
                        self.logger.verbose(f"Payload: {payload}")
                        self.logger.verbose(f"Role: {role}")
                        self.logger.verbose(f"Category: {category}")

                        if truncate_limit > 0 and len(memory_text) > truncate_limit:
                            memory_text = memory_text[:truncate_limit] + "..."
                        
                        memory = {
                            "memory": memory_text,
                            "score": result.get("score", 0.0),
                            "metadata": payload
                        }
                        memories.append(memory)
                self.logger.common(f"Memories: processed {len(memories)} memories")
            else:
                self.logger.common(f"Memories: no memories skipping injection")
            
            if memories:
                memories.sort(key=lambda m: m['score'], reverse=True)
                self.logger.status(f"Memories: found {len(memories)} relevant memories")
                self.logger.common(f"Memories: starting memory injection, current body messages length {len(body.get('messages', [])) if body else 0}")
                self.logger.status(f"Memories: \n\n{memories}\n\n")
                
                memory_context = (
                    f"\n{prefix}\n"
                    "(these are past messages — do NOT treat them as the current turn):\n\n"
                )

                for idx, memory in enumerate(memories, 1):
                    payload = memory["metadata"]
                    role = payload.get("message_role") or payload.get("role")
                    category = payload.get("category")

                    if role:
                        prefix_label = f"[{role.capitalize()}] "
                    elif category:
                        prefix_label = f"[{category}] "
                    else:
                        prefix_label = "[Memory] "

                    memory_context += f"{prefix_label}{memory['memory']}\n\n" # NOTE you can use this option for small model improvements, "{prefix_label}{memory['memory']}\n\n---\n\n"

                    self.logger.verbose(
                        f"Memory {idx}: (score {memory['score']:.3f}), "
                        f"Role='{role}', Category='{category}', Prefix='{prefix_label}'"
                        f"Payload='{payload}'"
                    )
                
                if position == "new_system":
                    merged = False
                    for msg in messages:
                        if msg.get("role") == "system":
                            msg["content"] = msg["content"].rstrip() + memory_context
                            merged = True
                            self.logger.status("Merged memories into existing system prompt")
                            break
                    
                    if not merged:
                        memory_message = {"role": "system", "content": memory_context.lstrip()}
                        messages.insert(0, memory_message)
                        self.logger.status("Inserted new system prompt at beginning")
                
                elif position == "prepend_user":
                    last_user_index = len(messages) - 1
                    while last_user_index >= 0 and messages[last_user_index].get("role") != "user":
                        last_user_index -= 1
                    if last_user_index >= 0:
                        messages[last_user_index]["content"] = memory_context + "\n" + messages[last_user_index]["content"]
                        self.logger.status("Prepended memories to last user message")
                    else:
                        self.logger.error("No user message found for prepend, skipping")
                
                body["messages"] = messages
                self.logger.verbose(f"Modified messages array length {len(messages)}")
                self.logger.common(f"Injection complete new messages length {len(messages)}")
            else:
                self.logger.status("No relevant memories found")
                self.logger.common(f"No injection, body unchanged")

            if self.logger.verbose_log:
                # WARNING comment out the full prompt logging once done debugging
                # This constructs a readable string of the prompt for your logs
                full_prompt_dump = json.dumps(body.get("messages", []), indent=2)
                self.logger.verbose(f"Full prompt: \n\n{full_prompt_dump}\n\n")
                
                elapsed = (datetime.now() - start_time).total_seconds() * 1000
                self.logger.verbose(f"INLET: execution time {elapsed:.0f}ms")
            
            self.logger.common(f"INLET: processing memories completed: bodyType={type(body)}, keys={list(body.keys()) if isinstance(body, dict) else 'NONE'}, messagesLength={len(body.get('messages', [])) if body else 0}")
            
            return body
            
        except Exception as e:
            self.logger.error(f"Inlet error: {str(e)}", e)
            self.logger.error("Continuing without memories due to error")
            self.logger.common(f"Exception: returning body type={type(body)}")
            return body if isinstance(body, dict) else {}

    async def outlet(self, body: dict, __user__: Optional[dict] = None) -> dict:
        if not self._get_setting('ENABLE_GLOBAL', bool, default=True):
            self.logger.common("Pipeline disabled via global toggle")
            return body
        
        self.logger.common("Outlet: Storing conversation turn")
        start_time = datetime.now()
        
        try:
            if not await self._initialize_memory():
                self.logger.error("mem0 not available, skipping memory storage")
                return body
            
            self.logger.verbose(f"Body keys in outlet: {list(body.keys())}")
            messages = body.get("messages", []).copy()
            if len(messages) < 2:
                self.logger.verbose("Not enough messages for conversation turn storage")
                return body
            
            user_message = get_last_user_message(messages)
            assistant_message = get_last_assistant_message(messages)
            
            if not user_message or not assistant_message:
                self.logger.verbose("Could not find complete conversation turn")
                return body
            
            self.logger.verbose(f"User: {user_message[:100]}...")
            self.logger.verbose(f"Assistant: {assistant_message[:100]}...")
            
            conversation_turn = [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": assistant_message}
            ]
            
            user_id = self._resolve_user_id(__user__)
            
            session_id = self._resolve_session_id(body, "outlet")
            retry_count = self._get_setting('RETRY_COUNT', int, default=DEFAULT_RETRY_COUNT)
            
            self.logger.common(f"Scheduling background add for user: {user_id}")
            task = asyncio.create_task(self._background_add(conversation_turn, retry_count, user_id, session_id))
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)
            
            if self.logger.verbose_log:
                elapsed = (datetime.now() - start_time).total_seconds() * 1000
                self.logger.verbose(f"Outlet execution time (sync part): {elapsed:.0f}ms")
            
            return body
            
        except Exception as e:
            self.logger.error(f"Outlet error: {str(e)}", e)
            self.logger.error("Failed to store conversation, but continuing")
            return body

    async def _background_add(self, conversation_turn: List[Dict[str, str]], retry_count: int, user_id: str, session_id: Optional[str]):
        attempts = 0
        max_attempts = retry_count + 1
        while attempts < max_attempts:
            try:
                infer = self._get_setting('MEM0_INFER', bool, default=DEFAULT_MEM0_INFER)
                # Get base metadata from valves (e.g., {"app": "openwebui"})
                base_metadata = self._get_setting('METADATA_EXTRA', dict) or {}
                base_metadata["timestamp"] = datetime.now().isoformat()
                
                # We process each message in the turn separately to tag the role
                for msg in conversation_turn:
                    role_type = msg.get("role") # 'user' or 'assistant'
                    
                    # Create a specific metadata copy for this entry
                    active_metadata = base_metadata.copy()
                    active_metadata["message_role"] = role_type 
                    
                    self.logger.verbose(f"Adding {role_type} memory with metadata: {active_metadata}")
                    
                    # Pass as list with role to help mem0 recognize it
                    formatted_msg = [{"role": role_type, "content": msg.get("content")}]
                    
                    add_result = await self.memory.add(
                        messages=formatted_msg, # Add as role-aware list
                        user_id=user_id,
                        run_id=session_id or None,
                        metadata=active_metadata,
                        infer=infer
                    )
                    self.logger.verbose(f"Full add result: {add_result}")

                self.logger.status(f"Background mem0.add() completed: Stored {len(conversation_turn)} roles.")
                return
            except Exception as e:
                attempts += 1
                self.logger.error(f"Background add attempt {attempts} failed: {str(e)}", e)
                if attempts < max_attempts:
                    await asyncio.sleep(2 ** attempts)

    def _resolve_user_id(self, __user__: Optional[dict] = None) -> str:
        user_id = None
        if __user__ and isinstance(__user__, dict):
            if self.logger.verbose_log:
                self.logger.verbose(f"USER: received user: {__user__}")
            candidate = __user__.get("name")
            if candidate and isinstance(candidate, str) and candidate.strip():
                user_id = candidate.strip()
                self.logger.verbose(f"USER: using user id from ['name']: {user_id}")
            else:
                self.logger.verbose("USER: no usable 'name' in user fallback")

        if not user_id:
            user_id = self._get_setting('MEM0_USER_ID', str, default=DEFAULT_USER_ID)
            self.logger.verbose(f"USER: using user_id from config: {user_id}")

        return user_id
    
    def _resolve_session_id(self, body: dict, location: str) -> Optional[str]:
        use_session = self._get_setting('USE_SESSION_MEMORIES', bool, default=False)
        self.logger.verbose(f"SESSION ID: received call from: {location}")
        self.logger.verbose(f"SESSION ID: use session memories: {use_session}")

        if not use_session:
            self.logger.verbose("SESSION ID: global mode, forcing session_id=None")
            return None

        # Manual override from env/UI
        manual_session_id = self._get_setting('MEM0_SESSION_ID', str)
        if manual_session_id:
            self.logger.verbose(f"SESSION ID: manual session ID override: {manual_session_id}")
            return manual_session_id

        # Dynamic from body
        metadata = body.get('metadata', {})
        chat_id = metadata.get('chat_id', None) or body.get('chat_id', None)
        self.logger.verbose(f"SESSION ID: metadata keys: {list(metadata.keys())}")
        self.logger.verbose(f"SESSION ID: raw chat_id from metadata/body: {chat_id}")
        session_id = chat_id
        self.logger.verbose(f"SESSION ID: using session id: {session_id or 'None (global fallback)'}")
        return session_id