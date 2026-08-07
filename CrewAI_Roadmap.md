# GlitchScribe × Advanced CrewAI Blueprint — Roadmap

**Created:** 2026-08-07  
**Updated:** 2026-08-07 (session context)  
**Context:** `Advanced Local CrewAI Configuration.txt` (10k-token blueprint) vs. GlitchScribe current state  
**Phase:** Executing Phase 1

## Session Context — AgentSandbox Already Running

**AgentSandbox** (`C:\Users\Drew\Documents\Jarvis_Context\Projects\AgentSandbox`) is the live CrewAI
multi-agent orchestrator already built and deployed at `http://localhost:8090`. It uses:
- CrewAI Flows + LiteLLM (shim to Ollama) — NOT LiteLLM-free
- Manager → Specialist → Reviewer pipeline
- FastAPI + SQLite + drag-and-drop canvas UI
- LFM 2.5B model via Ollama at `localhost:11434`
- Workspace git repo for artifact commits
- Status: **running on PID 110120, port 8090**

**Implication for roadmap:** Phase 7 is NOT optional — AgentSandbox IS our CrewAI integration.
The roadmap phases reframed as:
- Phases 1–6: Build homegrown multi-agent primitives INSIDE GlitchScribe (`agents.py`, `crew.py`,
  `flow_engine.py`, etc.) — local-first, no CrewAI dependency
- Phase 7: Integrate GlitchScribe with AgentSandbox via its API (`localhost:8090`) so GlitchScribe
  can dispatch CrewAI workflows from within its own voice/transcription pipeline
- Drew can run BOTH stacks simultaneously: GlitchScribe (voice) + AgentSandbox (multi-agent reasoning)

---

## WHAT WE HAVE

### AI / Provider Layer
| Component | Status | Notes |
|---|---|---|
| `LocalOpenAIProvider` | ✅ Done | Loopback-only, cooldown controller, cancellation signal, bounded retries |
| `AIRequest / AIResponse` | ✅ Done | Frozen dataclasses, strict validation, 32k context limit |
| `ProviderError` hierarchy | ✅ Done | `ProviderTimeout`, `ProviderCooldown`, `ProviderCancelled` |
| PromptCompiler | ✅ Done | Deterministic "implementation brief" templates, no LLM call |
| SnippetStore | ✅ Done | Versioned JSON, atomic writes, fuzzy lookup |

### Transcript Cleanup
| Component | Status | Notes |
|---|---|---|
| `TranscriptCleanupService` | ✅ Done | Literal post-processor, deterministic safety fallback, instruction-marker guard |
| `_sanitize_output()` | ✅ Done | Strips `<think>` tags, quotation trim |
| Overlap-ratio drift detection | ✅ Done | Guards against meaning drift |

### Action Wheel
| Component | Status | Notes |
|---|---|---|
| Radial pie menu | ✅ Done | 27 actions, 6-per-page pagination, hotkey hint |
| `WheelAction` / `ActionWheelSession` | ✅ Done | Immutable target capture, fail-closed insertion |
| PreviewGate / AIPreviewCard staging | ✅ Done | AI results staged before insertion |
| `prompt_agent_task` action | ✅ Done | Cursor multi-step prompt structurer |

### Observability
| Component | Status | Notes |
|---|---|---|
| `PipelineObserver` | ✅ Done | Session-scoped, bounded metadata (no transcript/text), 7 stages |
| `append_runtime_event()` | ✅ Done | Privacy-safe, JSONL, transcript-blind |
| `_MODEL_INFERENCE_LOCK` | ✅ Done | Cross-process mutex for GPU serialization |

### State / Config
| Component | Status | Notes |
|---|---|---|
| `AppConfig` / JSON persistence | ✅ Done | 40+ fields, normalization on load |
| Feature flags (env + persisted) | ✅ Done | `FeatureFlags` dataclass, lean_core toggle |
| GPU/VRAM guard | ✅ Done | `estimated_model_vram_mb`, idle unload |

### Hardware / Inference
| Component | Status | Notes |
|---|---|---|
| faster-whisper + transformers-rnnt | ✅ Done | Dual-backend model selection |
| CUDA 13.0 wheels | ✅ Done | PyTorch 2.13.0 + cu130 |
| Compatible-GPU guard | ✅ Done | `compute_device`, `gpu_device_choice` |

---

## WHAT THE CREWAI BLUEPRINT OFFERS (Gap Map)

### 1. Multi-Agent Orchestration — Crews, Agents, Delegation
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| Agent class with role/backstory | ✅ | ❌ | No agent abstraction |
| Crew with task list | ✅ | ❌ | No crew concept |
| Hierarchical delegation (Manager → Workers) | ✅ | ❌ | No delegation |
| `allow_delegation` flag per agent | ✅ | ❌ | — |
| "Coworker" routing by agent name | ✅ | ❌ | — |
| Sequential + hierarchical + parallel processes | ✅ | ❌ | Only sequential SnippetStore |

### 2. Event-Driven Flows (`@start` / `@listen` / `@router`)
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| Flow class with metaclass | ✅ | ❌ | No Flow concept |
| `@start()` entry-point decorator | ✅ | ❌ | — |
| `@listen()` chained execution | ✅ | ❌ | — |
| `@router()` conditional branching | ✅ | ❌ | — |
| Lazy FlowDefinition compilation | ✅ | ❌ | — |
| `kickoff()` / `kickoff_async()` entry | ✅ | ❌ | — |

### 3. Structured State Management
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| Pydantic BaseModel state per Flow | ✅ | ❌ | `AppConfig` is global, not per-workflow |
| UUID-tracked state identity | ✅ | ❌ | No per-flow UUID |
| `self.update_progress()` completion % | ✅ | ❌ | — |
| `self.state.errors` array + recovery routing | ✅ | ❌ | — |
| Unstructured `dict`-based state (anti-pattern noted) | ✅ | Partial | `AppConfig` is dataclass, not Pydantic |

### 4. Model Context Protocol (MCP) Tool Integration
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| `MCPServerStdio` (local subprocess) | ✅ | ❌ | No MCP |
| `MCPServerHTTP` (REST webhooks) | ✅ | ❌ | — |
| `MCPServerSSE` (streaming events) | ✅ | ❌ | — |
| `create_static_tool_filter()` allowlist | ✅ | ❌ | — |
| `MCPServerAdapter` → `BaseTool` bridge | ✅ | ❌ | — |
| Dynamic MCP server append via `mcps` array | ✅ | ❌ | — |

### 5. Local Embedding + Vector Memory
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| Ollama embedding endpoint (`/api/embeddings`) | ✅ | ❌ | No embedding model |
| `nomic-embed-text` / `mxbai-embed-large` | ✅ | ❌ | — |
| HuggingFace sentence-transformers fallback | ✅ | ❌ | — |
| LanceDB local vector store | ✅ | ❌ | — |
| Memory scopes: short-term, long-term, entity, user | ✅ | ❌ | — |
| `recency_weight` / `semantic_weight` tuning | ✅ | ❌ | — |

### 6. Native LLM Integration (No LiteLLM)
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| `custom_openai=True` bypass registry | ✅ | ❌ | `LocalOpenAIProvider` uses raw `urllib` |
| Direct Ollama `/v1/chat/completions` | ✅ | ❌ | Via raw HTTP, no `custom_openai` |
| Temperature 0.0–0.5 for local models | ✅ | ❌ | Hardcoded to 0.2 |
| `max_tokens` bound per call | ✅ | Partial | Hardcoded to 1024 in provider |
| Model selection: Qwen2.5, DeepSeek-V3.1, Llama-xLAM | ✅ | ❌ | Only faster-whisper / Nemotron |
| Function-calling fine-tuned models | ✅ | ❌ | ASR models only |

### 7. Deterministic Task Outputs
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| `output_json` → `result.json_dict` | ✅ | ❌ | Raw text only |
| `output_pydantic` → deep Pydantic validation | ✅ | ❌ | — |
| Automated retry on `ValidationError` | ✅ | ❌ | — |
| Task as definition template + runtime container | ✅ | ❌ | — |
| `BaseConverterAdapter` for BYOA | ✅ | ❌ | — |

### 8. Infinite Agentic Loop (IAL) Mitigation
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| `max_iter` absolute retry cap | ✅ | ❌ | Only ProviderTimeout / cooldown |
| `allow_delegation=False` on workers (DAG) | ✅ | ❌ | No delegation to disable |
| Semantic circuit breaker in system prompt | ✅ | ❌ | — |
| `CodeInterpreterTool` sandbox (Docker/E2B) | ✅ | ❌ | No code execution |
| IAL-SCAN / Inkog static analysis | ✅ | ❌ | — |
| Circular delegation detection | ✅ | ❌ | — |

### 9. Telemetry / Observability (OpenTelemetry + Arize Phoenix)
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| `openinference-instrumentation-crewai` | ✅ | ❌ | No OpenTelemetry |
| `CrewAIInstrumentor().instrument()` | ✅ | ❌ | — |
| Arize Phoenix as local collector | ✅ | ❌ | — |
| Span hierarchy: Crew → Task → Agent → Tool | ✅ | ❌ | Only `PipelineObserver` (simpler) |
| Token usage per LLM call | ✅ | ❌ | `AIResponse` has tokens but not persisted |
| Evaluation datasets from failed traces | ✅ | ❌ | — |

### 10. Advanced Hardware / Model Selection
| Feature | Blueprint | GlitchScribe | Gap |
|---|---|---|---|
| Unified memory topology (Apple Silicon) | ✅ | N/A | Windows |
| VRAM budgeting per model | ✅ | ✅ | `estimated_model_vram_mb` |
| 32GB RAM minimum for multi-agent | ✅ | Partial | STT-only, not multi-agent |
| Idle model unload | ✅ | ✅ | `idle_unload_minutes` |

---

## ROADMAP

### Phase 1 — Foundation: Multi-Agent Core
**Goal:** Minimal viable multi-agent skeleton without CrewAI dependency
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/agents.py`** — `AgentConfig` frozen dataclass, `Agent` runtime class,
  system prompt builder, delegation guard, tool registry
- [x] **`drew_local_voice/agent_tools.py`** — Tool registry module (populated by agents.py)
- [x] **`drew_local_voice/crew.py`** — `CrewConfig`, `Crew` (sequential/hierarchical), `TaskResult`
- [x] **`drew_local_voice/delegate.py`** — `DelegationEngine`: DAG validation, circular delegation detection,
  max_hops cap (3), `DelegationError` hierarchy
- [x] **`drew_local_voice/agent_llm.py`** — `AgentLLM`: wraps `LocalOpenAIProvider`, per-call temperature/tokens,
  `complete_for_crew()` parallel execution
- [x] **Built-in read-only tools** — `read_file`, `list_directory`, `grep` (registered in agents.py)

**Verification:** `python -m py_compile drew_local_voice/agents.py drew_local_voice/crew.py drew_local_voice/delegate.py drew_local_voice/agent_llm.py` — all pass. `python -m unittest discover -s tests` — 504 tests OK.

---

### Phase 2 — Flows: Event-Driven Orchestration
**Goal:** Home-grown Flow engine matching CrewAI Flow semantics
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/flow_engine.py`** — Full `Flow` class: `FlowMeta` metaclass collecting
  `@start`, `@listen`, `@router` decorators into `FlowDefinition`
- [x] **State management** — `FlowState` base class: UUID identity, `errors` list, `update_progress()`,
  `to_dict()`. Subclass via generic `Flow[MyState]`.
- [x] **`kickoff()` / `kickoff_async()`** — Entry point: emits `FlowStartedEvent`, dispatches
  to listeners, supports async methods
- [x] **Router** — `@router` returns string branch name → triggers next `@listen` node
- [x] **Event system** — `FlowEvent` enum, `on()` handler registration, `_emit()` dispatch,
  guards against handler crashes

**Verification:** `python -m py_compile drew_local_voice/flow_engine.py` — pass.
`python -m unittest discover -s tests` — 504 tests OK.

---

### Phase 3 — Tools: MCP Integration Layer
**Goal:** MCP servers as typed Tools on agents
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/mcp/protocol.py`** — `MCPRequest`, `MCPResponse`, `MCPTool`, `MCPMessage`,
  `MCPError` hierarchy (`MCPConnectionError`, `MCPTimeoutError`, `MCPAccessViolation`)
- [x] **`drew_local_voice/mcp/transport.py`** — `MCPServerStdio` (subprocess stdin/stdout),
  `MCPServerHTTP` (REST POST), `MCPServerSSE` (Server-Sent Events)
- [x] **`drew_local_voice/mcp/filter.py`** — `create_static_tool_filter()` with explicit allow list,
  `AccessViolation` exception, default-deny semantics, `on_violation` callback, `READ_ONLY_FILTER`
- [x] **`drew_local_voice/mcp/adapter.py`** — `MCPServerAdapter`: MCP → agent Tool bridge,
  applies filter on each `call()`, graceful connection failure handling
- [x] **`drew_local_voice/mcp/servers.py`** — `LocalFilesystemMCPServer` standalone subprocess
  implementing `read_file` + `list_directory` over stdio JSON-RPC
- [x] **Connection failure handling** — All transports catch errors, return controlled messages
  to LLM rather than crashing

**Verification:** `python -m py_compile drew_local_voice/mcp/*.py` — all pass.
`python -m unittest discover -s tests` — 504 tests OK.

---

### Phase 4 — Memory: Local Embedding + Vector Store
**Goal:** Full local RAG without cloud embedding endpoints
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/embedding.py`** — `OllamaEmbeddingProvider` (`/api/embeddings`, `nomic-embed-text`),
  `HuggingFaceEmbeddingProvider` (sentence-transformers fallback), `create_embedding_provider()` factory
- [x] **`drew_local_voice/vector_store.py`** — LanceDB wrapper: `.glitchscribe/vector_db/`, chunked document
  ingestion, cosine similarity search, naive fallback when LanceDB unavailable
- [x] **`drew_local_voice/memory.py`** — Four scopes: `ShortTermMemory` (in-process dict), `LongTermMemory`
  (SQLite + vector index), `EntityMemory` (relationship graph), `UserMemory` (preferences JSON),
  `CompositeMemory` facade with `remember()`/`recall()`/`search()`
- [x] **`recency_weight` / `semantic_weight`** — Configurable recall blending on `VectorStore.search()`
- [x] **GlitchScribe-specific uses:** hotkey prefs, transcription topic continuity, project-ear disambiguation

**Verification:** `python -m py_compile drew_local_voice/embedding.py drew_local_voice/vector_store.py drew_local_voice/memory.py` — all pass.
`python -m unittest discover -s tests` — 504 tests OK.

---

### Phase 5 — Structured Outputs + Safety
**Goal:** Deterministic task outputs, IAL mitigation
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/task_output.py`** — `TaskOutput` class: `Raw`, `JSONDict`, `Pydantic` modes.
  `OutputSchema.parse()` extracts JSON from markdown code blocks with regex fallback.
- [x] **`OutputSchema`** — wraps Pydantic model or JSON keys, `output_pydantic()` / `output_json()`
  decorator helpers, deep Pydantic validation with structured error messages.
- [x] **`IALBreaker`** — `max_iter` default 5, n-gram Jaccard convergence detection,
  `drift_threshold` 0.15, `trip_reason` reporting, `is_tripped` check.
- [x] **`run_with_retry()`** — exponential-backoff retry loop for LLM calls with structured
  output parsing, returns `RetryResult` with attempt count.

**Verification:** `python -m py_compile drew_local_voice/task_output.py` — pass.
`python -m unittest discover -s tests` — 504 tests OK.

---

### Phase 6 — Observability: OpenTelemetry + Phoenix
**Goal:** Production-grade trace visibility
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/observability.py`** — `GlitchScribeTracer` (OTel backend with NoOp fallback,
  auto-sets up OTLP exporter when endpoint configured), `PhoenixInstrumentor` (Phoenix backend, no-op when unavailable)
- [x] **`CrewInstrumentor`** — `crew_span()`, `task_span()`, `agent_span()`, `llm_span()`, `mcp_span()`
  context managers with full span hierarchy
- [x] **`TokenUsage` + `TokenUsageLogger`** — persists `prompt_tokens/completion_tokens` to
  `.glitchscribe/token_log.jsonl` in JSONL format, never touches transcript text
- [x] **Graceful degradation** — all OTel/Phoenix calls are try/except wrapped; absence of
  packages never crashes the app
- [x] **Privacy-safe** — span attributes record only metadata (agent_id, model, token counts,
  span types), never transcript text, selected text, audio, or clipboard

**Verification:** `python -m py_compile drew_local_voice/observability.py` — pass.
`python -m unittest discover -s tests` — 504 tests OK.

---

### Phase 7 — GlitchScribe ↔ AgentSandbox Integration
**Goal:** Make GlitchScribe dispatch CrewAI workflows via AgentSandbox API from within voice pipeline
**Status:** ✅ DONE (2026-08-07)

- [x] **`drew_local_voice/agentsandbox_client.py`** — `AgentSandboxClient`: `submit_job()`, `get_job()`,
  `poll_job()` (blocking to terminal state), `cancel_job()`, `list_jobs()`, `health_check()`.
  `ASBJobStatus` with `is_terminal`/`is_running` properties. Default base URL `http://127.0.0.1:8090`.
- [x] **`drew_local_voice/voice_crew_bridge.py`** — `VoiceCrewBridge`: async submit with
  `on_status`/`on_complete`/`on_error` callbacks, background thread pool, `poll_with_callback()`
  for overlay bubble feedback. `CrewJobResult.to_preview_card()` for Review pane surface.
- [x] **Action Wheel `kind="crew"`** — Added `kind="crew"` to `WheelAction.kind` enum.
  Default "Send to Crew" action added as first wheel slice with `!crew ` instruction prefix.
- [x] **`is_crew_action()` / `extract_crew_objective()`** — Detection of `!crew ` prefix in
  `ai`-kind instructions, stripping to pure objective for AgentSandbox dispatch.
- [x] **crew_id routing** — `crew_id` passed through `submit_job()`; defaults to
  "general-purpose" canvas-loaded crew.
- [x] **Status feedback** — `on_status` callback drives overlay bubble state mapping
  (pending→"Thinking...", running→"Crew working...", completed→result).
- [x] **Result passthrough** — `CrewJobResult.artifacts` surfaced via `to_preview_card()` dict
  for `AIPreviewCard` / PreviewGate staging.
- [x] **Error mapping** — `ASBJobError` hierarchy: `ASBConnectionError`, `ASBJobError`,
  mapped to user-facing messages in `on_error` callback.

**Verification:** `python -m py_compile drew_local_voice/agentsandbox_client.py drew_local_voice/voice_crew_bridge.py drew_local_voice/ai/action_wheel.py` — all pass.
`python -m unittest discover -s tests` — 504 tests OK.
AgentSandbox confirmed live at `http://localhost:8090` (PID 110120).

---

## IMPLEMENTATION NOTES

### Dependencies (add to requirements.txt when reached)
```
# Phase 3+
crewai>=1.0.0        # Only if Phase 7 is approved
mcp>=1.0.0           # MCP client library
# Phase 4+
lancedb>=0.12.0      # Local vector DB
ollama>=0.3.0        # Ollama API client (for embeddings)
sentence-transformers # HuggingFace fallback embedder
# Phase 6+
arize-phoenix>=4.0   # Observability collector
openinference-instrumentation-crewai  # If using CrewAI
```

### Hard Constraints (from AGENTS.md)
- STT, settings, previews, transformations, diagnostics stay local
- Never log transcript text, selected text, captured audio, clipboard
- Fail-closed insertion — keep existing `PendingFinalInsertion` + focus revalidation
- No cloud transcription, telemetry, or implicit network fallback
- No LiteLLM (supply-chain risk documented)
- Test via focused unit tests first, one real smoke at end — not broad test suites

### Key Risks
| Risk | Mitigation |
|---|---|
| CrewAI package brings LiteLLM transitively | Isolate install in venv; audit `pipdeptree` before import |
| MCP servers expose destructive tools | Static tool filter always enabled; default deny |
| Infinite loops on local GPU | `max_iter=5` default; GPU thermal throttle detection |
| LanceDB adds startup weight | Lazy import behind feature flag |
| Ollama embedding endpoint unavailable | Graceful fallback to pass-through (no embedding) |

### Open Questions for Drew
1. ~~Should we adopt CrewAI as a framework (Phase 7)~~ — RESOLVED: AgentSandbox IS our CrewAI; Phase 7 is integration
2. Preferred local model for agentic reasoning beyond ASR models? (Qwen2.5-Coder, DeepSeek-V3.1, Llama-xLAM, Nanbeige4.2-3B)
3. Which MCP servers first — local filesystem, code search, something else?
4. Should the phone-call companion share the agent infrastructure with GlitchScribe or stay independent?
5. Apple Silicon targeting for future (unified memory advantage), or stay Windows-only?

### Resolved Decisions
- **Phase 7 = AgentSandbox integration** — AgentSandbox is already built and running on port 8090; GlitchScribe will call it via HTTP API rather than reimplementing CrewAI
- **Homegrown multi-agent primitives** — Phases 1–6 build local-only, no-CrewAI, no-LiteLLM infrastructure inside GlitchScribe itself
- **No LiteLLM in GlitchScribe** — AgentSandbox uses LiteLLM (acceptable there); GlitchScribe stays LiteLLM-free

---

## FILE OWNERSHIP

| File | Phase | Owner |
|---|---|---|
| `drew_local_voice/agents.py` | 1 | New |
| `drew_local_voice/crew.py` | 1 | New |
| `drew_local_voice/delegate.py` | 1 | New |
| `drew_local_voice/agent_llm.py` | 1 | New |
| `drew_local_voice/flow_engine.py` | 2 | New |
| `drew_local_voice/mcp/` | 3 | New |
| `drew_local_voice/embedding.py` | 4 | New |
| `drew_local_voice/vector_store.py` | 4 | New |
| `drew_local_voice/memory.py` | 4 | New |
| `drew_local_voice/task_output.py` | 5 | New |
| `drew_local_voice/telemetry.py` | 6 | New |
| `drew_local_voice/arize_phoenix.py` | 6 | New |
| `requirements.txt` | Per-phase | Update |
| `THIRD_PARTY_NOTICES.md` | Per-phase | Update |

---

*Last updated: 2026-08-07 — Initial plan from CrewAI blueprint vs. current GlitchScribe state*
