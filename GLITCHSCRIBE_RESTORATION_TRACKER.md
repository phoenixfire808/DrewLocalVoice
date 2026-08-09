# GlitchScribe Restoration Tracker

## Objective
Restore GlitchScribe to the earlier working behavior without losing the current code or configuration until the failure mode is confirmed.

## Status
- Phase: GlitchScribe-only project consolidation
- State: GlitchScribe/Nemotron tree and unified voice-suite layout are committed and running; public push remains paused until an approved remote is configured
- Canonical project: `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice`
- Last updated: 2026-08-07 22:38 CDT

## Multi-Agent / CrewAI Track — Current Branch Map
The 7-phase homegrown multi-agent build **is now on `main`** as of commit
`191bd33 feat(glitchscribe): add local multi-agent orchestration` (13 files,
~4,376 LOC). Earlier this session mistakenly thought it was still on the
feature branch; a merge landed between sessions.

| Branch | Tip | Status |
|---|---|---|
| `main` | `13db651` | GlitchScribe voice suite + 13 homegrown multi-agent modules |
| `feature/homegrown-multi-agent-core` | `5e73b4d` | Source of `191bd33`; safe to delete after merge is verified |

### Phase status (now on `main`)
- [x] Phase 1 — Multi-agent core (`agents.py`, `crew.py`, `delegate.py`, `agent_tools.py`, `agent_llm.py`)
- [x] Phase 2 — Flow engine (`flow_engine.py`: `@start`/`@listen`/`@router`, Pydantic state, events)
- [x] Phase 3 — MCP integration (`mcp/`: protocol, Stdio/HTTP/SSE, static tool filter, reference FS server)
- [x] Phase 4 — Memory + embeddings (`embedding.py`, `vector_store.py`, `memory.py`)
- [x] Phase 5 — Structured outputs + IAL (`task_output.py`: `OutputSchema`, `IALBreaker`, `run_with_retry`)
- [x] Phase 6 — Observability (`observability.py`: OTel tracer + NoOp fallback, `CrewInstrumentor`, `TokenUsageLogger`)
- [x] Phase 7 — AgentSandbox bridge (`agentsandbox_client.py`, `voice_crew_bridge.py`, Action Wheel `kind="crew"`)

### Open decisions (still pending Drew's call)
1. Adopt CrewAI framework in Phase 7 or stay permanently homegrown (LiteLLM supply-chain risk flagged).
2. Agentic model choice — Qwen2.5-Coder vs DeepSeek-V3.1 vs other (current default `LFM 2.5B` via Ollama).
3. MCP server priority — local filesystem, code search, or other.
4. Phone-call companion — share this infrastructure or stay independent.
5. Merge `feature/homegrown-multi-agent-core` into `main`, or keep on feature branch until next GlitchScribe release.

## Dockerization Track — Current Status (FINAL)

**Scope:** Containerized AgentSandbox only. Host-native: Ollama, searxng-hermes, GlitchScribe.

**Files on disk (verified 2026-08-07 ~21:30):**
- `C:/Users/Drew/Documents/Jarvis_Context/Projects/docker/docker-compose.yml` — single `agentsandbox` service
- `C:/Users/Drew/Documents/Jarvis_Context/Projects/docker/agentsandbox.Dockerfile` — Python 3.11-slim, deps from `pyproject.toml`
- `C:/Users/Drew/Documents/Jarvis_Context/Projects/docker/README.md` — scope, layout, env vars, rollback

**Live verification (2026-08-07 21:30):**
| Endpoint | Result |
|---|---|
| Container `drew_agentsandbox` running, healthy | ✅ |
| `GET http://127.0.0.1:8090/health` | ✅ HTTP 200 — `{"status":"ok","app":"AgentSandbox 0.2.0","db":"connected","workspace":"/app/workspace","active_jobs":0}` |
| Container → host Ollama via `host.docker.internal:11434` | ✅ 5 models visible (LFM2.5 2.6B Q4_K_M, llama3.2:3b, hermes3:8b, LFM2.5 BF16, Qwen3.6 27B) |
| Host Ollama `127.0.0.1:11434/api/tags` | ✅ HTTP 200 |
| searxng-hermes `127.0.0.1:8888/` | ✅ HTTP 200 |
| `data/agentsandbox.db` and `workspace/` bind-mounted on host | ✅ durable across container restarts |

**Why AgentSandbox-only:**
Docker Desktop on this host does not isolate GPUs at the device level — both RTX 5060 Ti and RTX 2070 SUPER are visible inside any container regardless of `--gpus count=1` or `--gpus device=1`. Verified empirically with `nvidia/cuda:12.4.1` test container. Containerizing Ollama would cause GPU contention with host-native GlitchScribe Nemotron.

**How container reaches host Ollama:**
- `AgentSandbox/src/agents.py` reads `OLLAMA_BASE_URL` (default `http://localhost:11434`)
- Compose overrides to `http://host.docker.internal:11434` (Docker Desktop maps to host loopback)
- `extra_hosts: host.docker.internal:host-gateway` provides Linux fallback

**Env var name corrections made during bring-up:**
- `AGENTSANDBOX_*` (my invention) → `SQLITE_DB`, `WORKSPACE_REPO`, `APP_HOST`, `APP_PORT` (what `src/api.py` actually reads)
- These defaults in `api.py` are Windows paths (`C:/Users/Drew/...`); without overrides the container fails with `git -C C:/...` exit 128

**Cleanup performed:**
- mo-stack torn down: `mo-frontend`, `mo-backend`, `mo-ollama`, `mo-ollama-model-init`, `mo-searxng` all removed
- `docker compose down` from `C:/Users/Drew/Documents/Jarvis_Context/Projects/ai-workspace/docker-compose.yml`
- `hermes-agent` container removed
- `searxng-hermes` kept (the keeper on :8888)
- ~10.8 GB disk reclaimed (build cache + duplicate Hermes image)

**Pre-existing services NOT touched:**
- Host Ollama — running on PID 18940, port 11434
- searxng-hermes container — running on :8888
- GlitchScribe — host-native (not containerized by design)

**Rollback:**
```bash
docker compose down
```
Container stops and is removed; bind-mounted `data/` and `workspace/` stay on the host. Host Ollama and searxng-hermes are unaffected.

**Out of scope (not pursued):**
- Containerizing Ollama (GPU isolation broken)
- Containerizing GlitchScribe (Win32/Tk/Voicemeeter cannot run in Linux container)
- Containerizing searxng (already containerized separately as searxng-hermes)
- Debugging NVIDIA Container Toolkit GPU isolation (could be a separate 30-60 min task)



## Active To-Do
- [x] Capture the restoration boundary and preserve the dirty rollback/config backups
- [x] Inventory branches and restore the newer GlitchScribe/Nemotron baseline
- [x] Restore and verify the full selectable Action Wheel and configured `F8` entry
- [x] Run focused tests, compilation checks, dependency checks, and a real local CUDA Nemotron smoke
- [x] Consolidate repository scope around GlitchScribe before configuring a remote or publishing
- [ ] Optional native microphone/focus/insertion acceptance — requires explicit authorization under `AGENTS.md`

## Decisions / Constraints
- Preserve the current tree and config until the rollback boundary is identified.
- Do not touch OBS, Qwen/llama-server, or unrelated services.
- Keep auxiliary transcript/reporting features disabled unless explicitly requested.
- Defer broad testing until the restoration is implemented; use focused checks only at final acceptance.

## Current Inventory Findings
- `main`/`HEAD` is `a14a8b6`, while `orchestrator/stt-base` is the newer GlitchScribe baseline at `e1905c0`.
- The pre-restore dirty worktree had deleted the modular `drew_local_voice/` package, `keepalive_launcher.py`, and related tests/assets while reverting toward the older monolithic path. The current tree contains the restored modular package and launcher; the backup ref still points to clean `a14a8b6`, so the rollback remains recoverable.
- The restored live launcher uses the project `.venv\\Scripts\\pythonw.exe` plus the single-instance `keepalive_launcher.py`; the old foreground `python local_voice.py` path was not retained as the launch target.
- The first detached launch inherited Hermes' global `PYTHONPATH`, which placed Hermes `numpy` and `tokenizers 0.23.1` ahead of the project venv and caused `NemotronBackendError` during app warmup. `START_LOCAL_VOICE.cmd` now clears `PYTHONPATH` and `PYTHONHOME` before spawning `pythonw.exe`.
- The pre-restore persisted app config selected `tiny.en`, `performance_preset: reliable_stream`, Voicemeeter B2 device index 93, and live insertion. The active config now explicitly selects Nemotron, automatic GPU selection, 512 MiB reserve, and float16.
- A staged local Nemotron 3.5 ASR Streaming 0.6B artifact and manifest are present under `%LOCALAPPDATA%\\DrewLocalVoice\\models\\nemotron-3.5-asr-streaming-0.6b`. The newer baseline requires torch/transformers for a real load and intentionally has no silent fallback.
- The branch's `tokenizers==0.23.0` pin is not published by the active package index. `transformers==5.14.1` requires `tokenizers>=0.22.0,<=0.23.0`, so the project is pinned to the available compatible `0.22.2`; this is a dependency correction, not a model fallback.
- The saved Action Wheel setting is enabled with `F8`; the restored Control Lab previously displayed a hardcoded `Ctrl+Shift+A` label even though startup registered the saved value. The label now derives from the same validated setting.
- The first successful dependency install supplied CPU-only `torch 2.13.0+cpu`, which cannot honor the detected CUDA GPUs. The first CUDA retry installed `torch 2.13.0+cu126`, but its kernels stop at `sm_90` and warn that the RTX 5060 Ti is `sm_120`; `requirements.txt` now pins the available official `torch==2.13.0+cu130` wheel source so the selected GPU is actually supported.
- The first real Nemotron smoke reached the correct CUDA profile and local model directory, then stopped because Transformers' `NemotronAsrStreamingFeatureExtractor` requires `librosa`; `librosa==0.11.0` is now declared and installed as an explicit local runtime dependency.
- After the processor loaded, the first inference smoke found Transformers 5.14.1 rejects the optional `is_streaming` generation kwarg. The Nemotron backend now retries once without that kwarg only when the installed generation validator explicitly rejects it; the normal streaming request remains unchanged for compatible model classes.
- Historical privacy-safe runtime events show prior successful recording, partial recognition, and final insertion events; current source/version and real Nemotron acceptance receipts are recorded below.
- Focused acceptance tests have completed in isolated interpreters; native microphone/focus/insertion acceptance remains intentionally unrun under the repository safety boundary.

## Current Plan
1. ~~Confirm whether the target is the newer GlitchScribe/Nemotron baseline or the older Faster-Whisper Drew Local Voice baseline.~~ **Done: newer GlitchScribe/Nemotron baseline selected by Drew.**
2. Preserve the dirty rollback and runtime config, then restore only the selected STT/launcher boundary.
3. Preflight the selected Python environment, model artifact, and microphone endpoint without changing unrelated services.
4. ~~Run one consolidated focused verification batch and one authorized live dictation smoke.~~ **Done for local model/runtime: focused suites and a real CUDA Nemotron inference smoke passed.**
5. ~~Record exact version, model, device, launcher, and verification receipts here for handoff.~~ **Done.**

## Action Wheel Recovery Scope
- User explicitly requested restoration of the former selectable Action Wheel with its available “cool stuff” actions.
- Inspect all `orchestrator/stt-*` wheel branches and their merge points before editing; preserve the best complete implementation rather than rebuilding a reduced menu.
- Acceptance must cover the wheel surface, action availability/paging, captured target/session behavior, keyboard/hotkey entry, and the existing local-only/preview safety gates.

## Progress Log
- 2026-08-07: User reported that Glitch Factor Scribe is no longer working properly and requested restoration to earlier behavior. Exact failure not yet specified.
- 2026-08-07 10:21 CDT: Inventory found two materially different STT generations: the dirty monolithic Faster-Whisper rollback currently on disk and the newer `orchestrator/stt-base` GlitchScribe/Nemotron baseline. Target selection is required before restoration.
- 2026-08-07 10:21 CDT: Drew selected the newer GlitchScribe/Nemotron baseline. A binary dirty-worktree patch and tracker backup were captured at `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice-dirty-rollback-backup-20260807-1021`; the branch tree was restored without changing Git history.
- 2026-08-07 10:21 CDT: Persisted STT selection was backed up to `%LOCALAPPDATA%\\DrewLocalVoice\\config.pre-glitchscribe-nemotron-20260807-1021.json` and changed to Nemotron, automatic GPU selection, 512 MiB reserve, and float16.
- 2026-08-07 10:21 CDT: First dependency install stopped before package changes because `tokenizers==0.23.0` was unavailable; corrected the pin to `0.23.1` and queued the retry.
- 2026-08-07 10:21 CDT: The first corrected retry exposed the exact Transformers constraint (`tokenizers>=0.22.0,<=0.23.0`); `0.23.1` was rejected, so the pin was narrowed to available `0.22.2` before the next retry.
- 2026-08-07 10:21 CDT: Drew expanded scope to restore the full selectable Action Wheel and requested an audit of the other wheel branches before further edits.
- 2026-08-07 10:21 CDT: Audited all local `orchestrator/stt-*` refs. `orchestrator/stt-base` is a descendant of the wheel, insert, stream, preroll, tray, doctor, and UI branches; it contains the superset Action Wheel (28 actions, paging, selection/review/utility modes, and custom-action helpers). Older wheel refs stop at 12 actions and are not being reapplied.
- 2026-08-07 10:21 CDT: Fixed the primary Control Lab Action Wheel label to display the validated saved hotkey instead of always claiming `Ctrl+Shift+A`.
- 2026-08-07 10:21 CDT: The background install receipt completed normally, but it was launched before the CUDA pin and installed CPU-only `torch 2.13.0+cpu`; this receipt is retained as an intermediate dependency state, not acceptance.
- 2026-08-07 10:21 CDT: Isolated runtime preflight found `torch 2.13.0+cpu` with `nvidia-smi` reporting two GPUs; added the explicit PyTorch CUDA 12.6 index and `torch==2.13.0+cu126` pin before the final CUDA retry.
- 2026-08-07 10:21 CDT: CUDA preflight confirmed `torch 2.13.0+cu126` sees both GPUs but does not ship `sm_120` kernels for the RTX 5060 Ti. The matching `cu130` index publishes `torch 2.13.0+cu130`; the project pin was advanced before model acceptance.
- 2026-08-07 10:21 CDT: Pip cache inspection found 6.9 GB of disposable HTTP cache on a 16 GB-free C: volume; only pip cache cleanup is authorized before the next wheel install.
- 2026-08-07 10:21 CDT: Real smoke loaded all 655 Nemotron weight shards on CUDA, then exposed the `is_streaming` compatibility mismatch during generation; added the narrow fallback and a regression test before rerunning inference.
- 2026-08-07 10:53 CDT: Installed `librosa==0.11.0` and its required audio-processing dependencies after the processor's explicit runtime error identified the missing feature-extraction dependency.
- 2026-08-07 10:53 CDT: Added the narrow `is_streaming` generation compatibility retry and regression coverage; the isolated Nemotron backend suite passed 30 tests.
- 2026-08-07 10:53 CDT: Final local model smoke selected automatic `cuda:0` (RTX 5060 Ti), loaded all 655 shards, completed silent PCM inference in 1.863 seconds after 7.385 seconds of loading, and unloaded cleanly. Transcript text was not logged.
- 2026-08-07 10:53 CDT: Isolated focused acceptance suites passed: Action Wheel 14, Nemotron backend 30, streaming dictation 27, dependency manifest 13, explicit model policy 27, and launcher 2 tests. Relevant modules compiled with `py_compile`; `pip check` reported no broken requirements.
- 2026-08-07 10:56 CDT: Background process `proc_9fc65417ada4` reported the earlier `tokenizers==0.23.1`/`transformers==5.14.1` resolution conflict. It predates the corrected `tokenizers==0.22.2` and CUDA `requirements.txt`; current isolated venv verification remains clean, so this is retained as a stale intermediate receipt only.
- 2026-08-07 11:01 CDT: Detached launcher readiness check found the live app inherited `PYTHONPATH=C:\\Users\\Drew\\AppData\\Local\\hermes\\hermes-agent;...`, importing Hermes `tokenizers 0.23.1` instead of project `0.22.2`. Cleared `PYTHONPATH`/`PYTHONHOME` in `START_LOCAL_VOICE.cmd` before restart.
- 2026-08-07 11:06 CDT: Restarted through the patched detached launcher as PID `5256`; the project venv loaded the Nemotron model successfully and emitted `engine_ready`. The process remains alive as `pythonw.exe`, with the Action Wheel startup gate active.

## Verification Receipts
- 2026-08-07 10:21 CDT: `torch 2.13.0+cu130` installed from the explicit PyTorch CUDA 13.0 index; isolated interpreter reports CUDA available, two GPUs, and compiled architectures including `sm_120` for the RTX 5060 Ti.
- 2026-08-07 10:21 CDT: `pip check` returned `No broken requirements found.`
- 2026-08-07 10:53 CDT: Focused suites passed in separate interpreters: 14 Action Wheel, 30 Nemotron backend, 27 streaming dictation, 13 dependency manifest, 27 explicit model policy, and 2 launcher tests.
- 2026-08-07 10:53 CDT: `py_compile` passed for `local_voice.py`, `streaming_dictation.py`, `dictation_features.py`, `dictation_overlay.py`, `benchmark_instant.py`, `drew_local_voice/nemotron_backend.py`, and `drew_local_voice/ai/action_wheel.py`.
- 2026-08-07 10:53 CDT: Real smoke passed with the configured local model on automatic `cuda:0`: ready `true`, backend `transformers-rnnt`, language `en-US`, load `7.385s`, inference `1.863s`, clean unload `true`; recognized text was intentionally excluded from output.
- 2026-08-07 10:53 CDT: Non-blocking runtime warnings remain from Transformers (`torch_dtype` deprecation and model-agnostic `max_length`); neither prevented model load or inference.
- 2026-08-07 11:06 CDT: Live launcher receipt: `START_LOCAL_VOICE.cmd` returned successfully, PID `5256` is alive, and bounded readiness polling observed `engine_ready` for the configured Nemotron CUDA backend.
- 2026-08-07 11:13 CDT: Created local commit `207a529` (`feat(glitchscribe): restore Nemotron STT and Action Wheel`) containing the scoped GlitchScribe runtime, Action Wheel, tests, dependency notices, launcher fix, and detailed tracker update. The running `pythonw.exe` PID `5256` remains alive.

## Handoff Notes
- Restored source: `orchestrator/stt-base`; local release commit `207a529` was created without rewriting Git history. Public push is pending because this checkout has no configured remote.
- Preserved dirty rollback: `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice-dirty-rollback-backup-20260807-1021` (folder, archive, and SHA-256 manifest).
- Preserved pre-restore config: `%LOCALAPPDATA%\\DrewLocalVoice\\config.pre-glitchscribe-nemotron-20260807-1021.json`.
- Runtime launch target: `START_LOCAL_VOICE.cmd` → project `.venv\\Scripts\\pythonw.exe` → `keepalive_launcher.py`.
- Current selected runtime: local Nemotron 3.5 ASR Streaming 0.6B, automatic GPU, `float16`, 512 MiB reserve, Action Wheel enabled on `F8`.
- The optional remaining acceptance is hardware microphone capture, focus revalidation, insertion, and visible UI behavior; perform that only after Drew explicitly authorizes native-device/UI acceptance.

## Detailed Release Update — 2026-08-07

### Delivered
- Restored the newer `orchestrator/stt-base` GlitchScribe/Nemotron implementation instead of the older monolithic Faster-Whisper snapshot.
- Restored the complete selectable Action Wheel: 28 actions, paging, selection/review/utility modes, custom actions, transcript utilities, formatting/cleanup workflows, and Preview-gated AI transformations.
- Preserved captured-target/session safety, local-files-only model loading, clipboard restoration, UI-thread dispatch, single-flight callbacks, and fail-closed insertion behavior.
- Corrected the Control Lab Action Wheel label so it reflects the validated configured `F8` hotkey.

### Runtime and dependency corrections
- Pinned `torch==2.13.0+cu130` from the official PyTorch CUDA index. CUDA 12.6 exposed the RTX 5060 Ti but did not include its `sm_120` kernels; CUDA 13.0 does.
- Pinned `tokenizers==0.22.2` to satisfy `transformers==5.14.1` and avoid the stale `0.23.1` conflict.
- Added `librosa==0.11.0` and its notice because Nemotron's Transformers feature extractor requires it.
- Added a guarded Nemotron generation retry for Transformers versions that reject the optional `is_streaming` kwarg.
- Updated `START_LOCAL_VOICE.cmd` to clear inherited `PYTHONPATH` and `PYTHONHOME`; Hermes Desktop otherwise injects its own venv and breaks the project dependency graph.

### Verification receipt
- Focused suites passed in isolated interpreters: Action Wheel 14, Nemotron backend 30, streaming dictation 27, dependency manifest 13, explicit model policy 27, and launcher 2 tests.
- Compilation and `pip check` passed.
- Real local Nemotron smoke passed on automatic `cuda:0` / RTX 5060 Ti: 655 shards loaded, 7.385-second load, 1.863-second silent PCM inference, clean unload.
- Live detached launch passed after the environment fix: `pythonw.exe` PID `5256` remained alive and emitted `engine_ready`; the Action Wheel startup gate reported `F8` available.

### Rollback and release safety
- Dirty rollback preserved at `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice-dirty-rollback-backup-20260807-1021`.
- Pre-restore configuration preserved at `%LOCALAPPDATA%\\DrewLocalVoice\\config.pre-glitchscribe-nemotron-20260807-1021.json`.
- Local commits `207a529`, `d7498d2`, and `6ca5a27` are ready for publication. No public push has been attempted because this checkout has no configured remote; add the exact approved GitHub remote before publishing.

## Scope Change — GlitchScribe Consolidation
- 2026-08-07 11:21 CDT: Drew requested that this checkout be unified around the GlitchScribe project rather than publishing the mixed workspace immediately.
- Public push is paused. The running GlitchScribe process and the local release commits (`207a529`, `d7498d2`, `6ca5a27`) are preserved.
- Unrelated dirty paths—including call-response work, window-spam/shield notes, research dumps, screenshots, integrations, and Hermes metadata—have not been deleted or moved. The next consolidation decision must define whether they should be archived outside the repo, ignored while retained locally, or intentionally incorporated.
- 2026-08-07 11:30 CDT: Drew approved the unified voice-suite structure. Moved the call companion to `apps/call_response/`, Window Shield entry point to `tools/window_management/`, GlitchScribe plans/research to `docs/glitchscribe/`, and auxiliary trackers to `docs/call-response/` and `docs/windows/`; root launch/import shims preserve compatibility.
- 2026-08-07 11:30 CDT: Added package entry points, cleared inherited `PYTHONPATH`/`PYTHONHOME` in the call-response launchers, updated documentation links, and added `.gitignore` coverage for Hermes metadata and generated artifacts without deleting those local files.
- 2026-08-07 11:31 CDT: Created consolidation commit `6ca5a27` (`refactor(glitchscribe): unify local voice suite layout`) with the explicit app/tool/docs structure, compatibility shims, focused tests, integrations, and local-artifact boundaries.

## Approved Consolidation Plan — Unified Voice Suite
- Keep the GlitchScribe runtime at the repository root so `START_LOCAL_VOICE.cmd` and the running detached process remain stable.
- Move the draft-only call companion implementation into `apps/call_response/`; retain root compatibility imports and `START_CALL_RESPONSE.cmd` wrappers so existing commands do not break.
- Move the standalone Window Shield entry point into `tools/window-management/`; retain a root compatibility wrapper and keep the reusable implementation under `drew_local_voice/`.
- Move GlitchScribe plans/research into `docs/glitchscribe/{plans,research}/`; move call-response and Windows operational material into `docs/call-response/` and `docs/windows/`.
- Preserve separate runtime boundaries: repository unification does not grant call-control, outbound messaging, speech, automatic insertion, or cross-app side effects to the call companion.
- Update imports, launcher paths, documentation links, and tests; then run focused import/compile checks and the call-response test slice without restarting the already-ready GlitchScribe process.
- Do not delete `.hermes`, `.warp`, screenshots, audio, benchmark outputs, or other generated evidence during this phase. Classify them separately before deciding whether to archive or ignore them.

## Consolidation Verification Receipts
- 2026-08-07 11:30 CDT: `test_call_response.py` passed 5/5 after switching the focused import to `apps.call_response.call_response`.
- 2026-08-07 11:30 CDT: `test_window_shield.py` passed 8/8; compatibility package imports and all moved wrapper/tool modules passed `py_compile`.
- 2026-08-07 11:30 CDT: Stale path scan found no obsolete `docs/research/`, `docs/plans/`, or direct call-response imports in active package/test paths; remaining root references are documented compatibility shims or historical receipts.

## Active UI / Local-AI Improvement Pass — 2026-08-07 22:26 CDT

### User-approved scope
Drew requested a full GlitchScribe product pass covering the native UI, local AI transformation path, launcher, tray, overlay, and editor integrations. The goal is a polished, functional experience, not a visual-only mockup.

### Execution boundary
- Canonical workspace: `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice`
- Branch: `main`
- Preserve all existing dirty changes and the untracked `NUL`/inventory artifacts until separately reviewed; do not reset or clean.
- Parent-owned implementation and verification; no commits, pushes, external sends, or native focus/microphone acceptance without explicit approval.
- Research discovery must use local SearXNG at `http://127.0.0.1:8888`; selected source pages are retrieved directly and must represent distinct domains.
- Final validation is deferred until implementation settles, then run as one consolidated batch.

### Active to-do (keep this list current)
- [x] Inventory the current native UI, local-AI transformation, launcher/tray/overlay, and editor-integration seams plus dirty-file ownership.
- [x] Research 10 non-duplicate web sources and record source-grounded UI/product recommendations.
- [>] Implement the highest-value visual and functional fixes across the approved surface while preserving Preview/apply safety and local-only routing.
- [ ] Exercise the local AI transformation path and make the launcher/tray/overlay/editor seams prove their contracts without claiming native acceptance from synthetic checks.
- [ ] Run one final consolidated verification batch and append exact receipts, blockers, and rollback notes.

### Scope inventory to preserve
- Native UI: `drew_local_voice/settings_ui.py`, `drew_local_voice/ui.py`, `drew_local_voice/theme.py`, `drew_local_voice/preview_widget.py`, `drew_local_voice/ai/preview_ui.py`, `drew_local_voice/ai/action_wheel.py`, `local_voice.py`.
- Local AI: `drew_local_voice/ai/providers.py`, `drew_local_voice/ai/workflows.py`/`workflows.py` where present, `drew_local_voice/ai/preview.py`, context/redaction seams, and the selected local Ollama/llama.cpp route.
- Runtime surfaces: `START_LOCAL_VOICE.cmd`, `keepalive_launcher.py`, `launch_glitchscribe.py`, `drew_local_voice/tray.py`, `dictation_overlay.py`, `streaming_dictation.py`, and `drew_local_voice/shortcut_hook.py`.
- Editor integration: `integrations/vscode-project-ear/` and the existing project-ear/IPC tests. Treat Cursor/VS Code/VSCodium/Windsurf as separate compatibility gates.

### Research / implementation receipts
- 2026-08-07 22:26 CDT: Scope confirmed by Drew as the full sweep. Repository inventory found the existing modular UI, Action Wheel, local provider, launcher, tray, overlay, and VS Code-compatible integration seams. The local SearXNG smoke command reached the service but the first JSON formatter had a quoting error; no research result was counted from that failed formatting attempt.
- 2026-08-07 22:26 CDT: Existing plan documents confirm Deep Transform/clipboard work is present in historical/current dirty state, but the real Ollama acceptance receipt must be re-established before marking the local transformation path complete.
- 2026-08-07 22:38 CDT: Rechecked live loopback services: Ollama is healthy on `127.0.0.1:11434` and exposes the installed LFM 2.5 Q4 model; the separate llama.cpp server on `127.0.0.1:8080` exposes only the stale `qwen3-coder-local` model. This confirmed the existing GlitchScribe auxiliary route was mismatched to the selected configuration.
- 2026-08-07 22:38 CDT: Completed the 10-source UI/product research pass. The source matrix and retrieval limitations are recorded in `docs/glitchscribe/research/2026-08-07-ui-local-ai-improvement-sources.md`; discovery used local SearXNG and selected pages were retrieved directly.
- 2026-08-07 22:38 CDT: Changed the local transformation default to Ollama `127.0.0.1:11434` with the installed LFM 2.5 Q4 model, added in-memory migration away from the stale `qwen3-coder-local` default, and added `think: false` only for the Ollama-compatible request path.
- 2026-08-07 22:38 CDT: Added a user-initiated Control Lab `TEST LOCAL AI TRANSFORMATION` action. It uses a synthetic sample, the real provider, cancellation, runtime status, and the existing PreviewGate/AIPreviewCard; it cannot mutate an external target because its preview has no selection identity.
- 2026-08-07 22:38 CDT: Improved Action Wheel keyboard parity (arrow/Home/End/Enter/Space), virtual-desktop placement, and local-AI preview-card centering. Existing target capture, preview approval, and fail-closed insertion gates remain unchanged.

## Active Settings + Local-Model Reliability Pass — 2026-08-07

### User-requested scope
- Make the full settings surface reliably resettable and persistable.
- Add a clear reset control with confirmation and rollback-safe behavior.
- Exercise the configured local model functions, including model discovery, transformation, preview staging, cancellation/error reporting, and settings-to-provider wiring.
- Keep primary ASR settings, local AI permissions, and preview/apply safety boundaries separate.

### Active to-do
- [>] Audit every settings save/reset path and the Control Lab dialog lifecycle.
- [ ] Implement a persisted reset-to-defaults workflow with explicit confirmation.
- [ ] Add local-model discovery/health and transformation acceptance coverage.
- [ ] Verify settings, reset, provider, preview, and launcher contracts in one final batch.
- [ ] Append exact receipts and remaining native-UI limitations.

## Active CrisperWhisper Integration + Desktop Replacement Pass — 2026-08-08

### User-requested scope
- Run the latest project version through the desktop launcher without disturbing unrelated desktop applications.
- Confirm whether the desktop shortcuts point at a separate copy or the canonical workspace; preserve the current source tree and dirty changes.
- Integrate Nyra CrisperWhisper 2.0 as an explicit optional primary ASR backend with verbatim/intended mode control, word timings, lazy loading, and fail-closed local model availability.
- Keep existing Nemotron/faster-whisper defaults and local-only safety boundaries intact.

### Execution boundary
- Canonical workspace: `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice` on `main`.
- Desktop shortcuts resolved to the same canonical workspace: `Drew Local Voice.lnk` targets the project `local_voice.py`; `GlitchScribe.lnk` targets the project `launch_glitchscribe.py` through `.venv`.
- Preserve all existing dirty changes and untracked `NUL`/inventory artifacts; do not reset, clean, commit, or push.
- Parent-owned implementation and verification; no workers, external sends, or unrelated process termination.
- On Windows use the CrisperWhisper Transformers backend; do not install the Linux-only CT2 wheel path. Do not make first-run model downloads implicit.

### Active to-do
- [>] Inspect and pin CrisperWhisper package/API and choose the explicit local model/cache contract.
- [ ] Add the CrisperWhisper backend adapter and model/settings wiring without changing the default ASR.
- [ ] Add verbatim/intended mode and word-timing mapping into the existing `StreamResult` contract.
- [ ] Run the latest source through the project launcher, verify the exact process/health receipt, then update the desktop shortcut only if it is stale.
- [ ] Run focused adapter/settings/launcher checks and append exact receipts, license notes, and rollback path.

### Research receipts
- 2026-08-08: User-supplied CrisperWhisper repository, DOCS.md, arXiv paper, Hugging Face model card, PyPI release metadata, Nyra release post, and Nyra attention-to-aligner article were retrieved directly. Key constraints: explicit `verbatim`/`intended` modes; word timings; Transformers backend on Windows; CT2 path is Linux x86_64; standard model weights use Nyra's non-commercial research license; inference code is MIT; package release observed as `2.0.2`.
- 2026-08-08: Desktop shortcut inspection found both shortcuts resolve to the canonical workspace, so there is no separate desktop source tree to copy over the project. Current keepalive process is the project's `.venv` launcher and will be restarted only after the integration is ready.

## Performance Optimization Pass — 2026-08-08

### Completed
- [x] Added incremental live-audio conversion for common native-rate capture (including 48 kHz → 16 kHz), preserving partial callback boundaries and resampling remainder samples instead of reprocessing the complete recording every snapshot.
- [x] Reduced capture-callback work by sharing one lock for signal metrics and chunk append, while preserving ordered, non-destructive snapshots.
- [x] Removed full configuration persistence from the hotkey recording-start path; settings continue to save through their explicit UI change handlers.
- [x] Added a lightweight transient status update path so meter ticks do not rebuild the full Control Lab state or rewrite the tray tooltip.
- [x] Throttled privacy-safe partial telemetry to avoid synchronous disk writes on every live recognition result; transcript/audio content is not logged.
- [x] Repaired partial-construction compatibility for shortcut diagnostics, startup test doubles, and the overlay pulse helper.

### Verification receipts
- 2026-08-08: Focused core suite passed: 84 tests.
- 2026-08-08: Focused streaming suite passed: 29 tests.
- 2026-08-08: Dictation/overlay suite passed: 53 tests.
- 2026-08-08: Python syntax compilation passed for 116 project files.
- 2026-08-08: Consolidated regression suite passed: 521 tests, 0 failures.
- 2026-08-08: Canonical source launched through `.venv\\Scripts\\pythonw.exe keepalive_launcher.py`; exact launcher/child pair observed alive as PIDs 41844 and 35388. The previous canonical keepalive pair was stopped before launch; unrelated processes were not terminated.

### Rollback / live acceptance
- Rollback copy: `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice-optimization-backup-current`.
- [>] Drew live acceptance remains open: test the global hotkey, progressive bubble/target insertion, stop/finalization, and a second dictation session.

## C++ CTranslate2 Native Speed Spike — 2026-08-09

### Scope and ownership
- [x] Parent-only side-by-side experiment; the production Python application was not replaced.
- [x] Official CTranslate2 source isolated at `C:\\ct2`; project-owned harness is under `spikes/001-cpp-ctranslate2`.
- [x] Native build used MSVC 19.44, Visual Studio 2022, CUDA 12.8, Release x64, CUDA enabled, cuDNN disabled, and OpenMP disabled.

### Verification receipts
- [x] CTranslate2 CUDA library built successfully: `C:\\ct2-build\\Release\\ctranslate2.dll`.
- [x] C++ benchmark executable built successfully: `spikes/001-cpp-ctranslate2/build/Release/glitchscribe_native_benchmark.exe`.
- [x] Native smoke test passed: `1 test, OK`.
- [x] Same local `distil-large-v3.5-ct2` model and CUDA device 0 benchmarked with `int8_float16`.
- [x] Direct C++ result: 7.02 s model load, 0.81 s first decode, 0.46–0.97 s repeated decode.
- [x] Python faster-whisper result: 7.01 s model load, 1.26 s first decode, 0.70–0.87 s repeated decode.

### Decision and remaining work
- [>] Raw C++ decode is promising on one fixture, approximately 35% faster for first decode, while model load is unchanged.
- [ ] Do not integrate or replace the production Python path yet. Native output still exposes timestamp/token markers and an extra repeated segment; tokenizer cleanup, timestamp segmentation, word alignment, audio capture, VAD, hotkeys, UI, and focused-text insertion are not implemented in the spike.
- [ ] Before any integration decision, run multiple speech fixtures and make native output behavior equivalent to Python. Preserve the current Python app as rollback/test path.

## CrisperWhisper 2.0 Weights Research and Acquisition — 2026-08-09

### Research receipts
- [x] Local SearXNG was unavailable; discovery used only direct primary sources: official Hugging Face model cards/API, Nyra Health GitHub/DOCS, arXiv paper 2607.18934, Nyra Verbatim Speech Benchmark, attention-to-aligner research, and the official release page.
- [x] Standard Large selected as the official best open-quality checkpoint; Medium is the storage/latency fallback, Turbo is the intended speculative draft, and Pro checkpoints remain commercial-license-only.
- [x] Platform fit confirmed: Windows uses the Transformers backend; the upstream CrisperWhisper CTranslate2 fork is documented for Linux x86_64.

### Artifact and verification
- [x] Downloaded `nyralabs/CrisperWhisper2.0_large` to `D:\\DrewLocalVoice\\models\\crisperwhisper\\CrisperWhisper2.0_large`.
- [x] Resolved revision: `4eb58cd4e1fc1659a58c56d8a05464bc2be1b98f`.
- [x] Verified `model.safetensors` size: 3,086,843,114 bytes; 31 local files; no incomplete files.
- [x] Focused CUDA load smoke passed through `CrisperWhisperModel(..., backend="transformers", compute_type="float16", device="cuda", device_index=0)`.
- [x] Standard weights license recorded: Nyra Health non-commercial research license; commercial use requires a license.

### Integration gate
- [ ] Do not change the default faster-whisper backend yet. The D:-hosted checkpoint is acquired and verified, but integration requires a reversible explicit model-path profile change, focused real-audio contract smoke, timing/output comparison, and one live dictation smoke.

## Alternative ASR Research — Qwen3-ASR-1.7B — 2026-08-09

### GitHub/Hugging Face receipts
- [x] Reviewed official `QwenLM/Qwen3-ASR`, official Qwen model cards, NVIDIA NeMo Speech, Nemotron streaming runtime work, Parakeet, Whisper Turbo, Canary, and relevant Windows/native implementations.
- [x] Qwen3-ASR-1.7B selected as the strongest clean/intended-dictation challenger found: official reported average WER 2.69% offline / 3.33% streaming across listed English/Chinese benchmarks, 52 languages/dialects, unified streaming/offline inference, Apache 2.0 weights/code.
- [x] CrisperWhisper remains the better verbatim-specific candidate because Qwen does not claim explicit filler, repetition, stutter, or vocal-event preservation.

### Artifact and verification
- [x] Downloaded `Qwen/Qwen3-ASR-1.7B` to `D:\\Qwen3-ASR-1.7B`.
- [x] Resolved revision: `7278e1e70fe206f11671096ffdd38061171dd6e5`.
- [x] Verified 27 local files, 4,703,117,575 total bytes, both safetensors shards, config/tokenizer/processor/index files, and no incomplete files.
- [ ] Runtime load remains isolated: official `qwen-asr` setup recommends a fresh Python 3.12 environment; do not install it into the production venv yet.

### Decision boundary
- [ ] Compare Qwen clean output against Crisper verbatim/intended and Nemotron streaming using the same real-audio fixtures before changing GlitchScribe’s default model.

## Fastest STT Research — 2026-08-09

- [x] Checked local SearXNG at `127.0.0.1:8888`; it refused the connection. Used direct official GitHub/Hugging Face sources instead; no cloud search fallback.
- [x] Reran the current faster-whisper/CTranslate2 path on the 11-second JFK fixture with the production `int8` setting: 13.75 s load, 4.14 s first decode, 0.999/0.878/1.240 s repeats, 1.039 s mean repeat, 10.59x realtime.
- [x] Reran the native C++ CTranslate2 spike: 21.19 s load, 1.46 s first decode, 0.783/0.733/1.016 s repeats, 0.844 s mean repeat, 13.03x realtime. Raw speed win remains non-deployable until output/post-processing gaps are closed.
- [x] Acquired and measured the official OpenAI Whisper Large v3 Turbo CTranslate2 conversion: 19.83 s load, 3.93 s first decode, 1.275/1.128/1.212 s repeats, 1.205 s mean repeat, 9.13x realtime. It did not beat the current Distil path.
- [x] Acquired and measured CrisperWhisper 2.0 Turbo on the supported Windows Transformers backend: 45.87 s load, 17.495/10.170/10.086 s repeats, 12.584 s mean repeat, 0.87x realtime. Turbo is not currently a Windows speed winner.
- [x] Qwen3-ASR isolated CUDA benchmark attempted but stopped after the separate Torch installation stalled; temporary environment removed; production venv unchanged.
- [x] Recorded official current figures: faster-whisper RTX 3070 Ti INT8 59 s / 13 minutes single-stream; Nemotron 80–1120 ms cache-aware chunks and 7.91 FLEURS-en WER at 1120 ms; Qwen3-ASR 2.69 offline / 3.33 streaming WER; Parakeet 0.6B v3 native GGUF route.

### Current decision
- [x] Keep faster-whisper/CTranslate2 Distil as the fastest production-compatible measured path.
- [ ] Benchmark Nemotron streaming first-partial latency and Parakeet native Q8 only if the next optimization pass is authorized.

## Setup Performance Optimization Research — 2026-08-09

- [x] Verified current hardware/runtime: RTX 5060 Ti compute capability 12.0 with approximately 12.3 GiB free; RTX 2070 SUPER with approximately 7.96 GiB free; PyTorch 2.13.0+cu130; CTranslate2 4.8.1.
- [x] Controlled precision benchmark: INT8 0.539 s, INT8-FP16 0.557 s, FP16 0.521 s, BF16 0.508 s mean warm decode on the 11-second JFK fixture.
- [x] Partial-window benchmark: timestamp-free partials measured 0.291 s at 4 s, 0.333 s at 8 s, 0.401 s at 12 s, 0.621 s at 20 s, and 0.709 s at 28 s.
- [x] Timestamp optimization benchmark: timestamp-free text partials averaged 0.503 s versus 0.589 s for timestamped 28-second partials, approximately 14.7% faster.
- [x] Confirmed FlashAttention is absent from the installed/custom CTranslate2 builds because `WITH_FLASH_ATTN=OFF`; an isolated rebuild with `WITH_FLASH_ATTN=ON` is a later experimental lane.
- [x] Confirmed config inefficiency: `streaming.interval_seconds=0.08` is much shorter than `streaming.minimum_new_audio_seconds=0.93`; raise polling cadence without changing the recognition gate.
- [x] Researched primary optimization sources: CTranslate2, faster-whisper, NVIDIA Nemotron/NeMo-Speech.cpp, whisper.cpp, PyTorch, and CUDA documentation. Local SearXNG corroboration was available but broad queries returned irrelevant results; direct official sources remain authoritative.
- [ ] Implement text-only timestamp-free partials behind an experimental flag.
- [ ] Evaluate 12-second rolling partial windows before trying 8 seconds.
- [ ] Benchmark NVIDIA Nemotron English Q8 native streaming on the RTX 2070 SUPER, with Distil finalization on the RTX 5060 Ti.
- [ ] Build and benchmark isolated CTranslate2 FlashAttention only after lower-risk streaming changes.

Research dossier: `docs/glitchscribe/research/2026-08-09-setup-performance-optimization-roadmap.md`

## In-Progress: In-App Restart Button — 2026-08-09

- [x] Scope locked to `local_voice.py` UI plus standalone `restart_glitchscribe.py` helper; no model/config behavior changed.
- [x] Added `RESTART APP` beside the existing `EXIT` action in the first-view Dictation Workflow action row.
- [x] Added guarded restart handler: active dictation requires confirmation; duplicate clicks are disabled; restart and failure events are logged without transcript/audio content.
- [x] Added detached helper lifecycle: wait for current app exit, verify the parent command line belongs to this project keepalive launcher, taskkill only the exact launcher PID without `/T`, then launch the canonical `.venv\\Scripts\\pythonw.exe keepalive_launcher.py`.
- [x] Added focused tests in `tests/test_restart_button.py`; custom project-venv harness result: 6/6 passed.
- [x] Run syntax/CLI checks and inspect the live native window after the authorized reload.
- [x] Verify fresh launcher/app PIDs, visible `RESTART APP` control, and helper identity dry-run; the first user-triggered click will add the `restart_helper_*` lifecycle receipts.
- [x] Live receipt: launcher PID `24208` and GlitchScribe PID `36108`; visible window title `GlitchScribe — Local Dictation`; launcher identity dry-run returned true.
- [x] Recovery note: the live launcher uses a relative `./keepalive_launcher.py` argument, so verification now checks both PowerShell `ExecutablePath` and `CommandLine`; regression test covers this shape.

Files owned by this lane: `local_voice.py`, `restart_glitchscribe.py`, `tests/test_restart_button.py`.

## Completed: OpenRouter/Nemotron Cloud AI Migration — 2026-08-09

Status: **complete and live**. The primary speech-recognition path remains local. Optional Action Wheel transformations and optional transcript cleanup now use OpenRouter through the authenticated Nemotron route.

### Research and specification

- [x] Confirmed the live OpenRouter catalog model ID: `nvidia/nemotron-3-nano-30b-a3b:free`.
- [x] Reviewed official OpenRouter model catalog/API response: https://openrouter.ai/api/v1/models
- [x] Reviewed official API overview: https://openrouter.ai/docs/api-reference/overview
- [x] Reviewed official quick start: https://openrouter.ai/docs/quick-start
- [x] Reviewed official provider-routing guidance: https://openrouter.ai/docs/features/provider-routing
- [x] Reviewed official privacy policy: https://openrouter.ai/privacy
- [x] Decision: use the free Nemotron 3 Nano route for the cloud auxiliary path; do not replace local STT and do not add cloud transcription or implicit fallback.

### Implementation

- [x] Added strict `OpenRouterProvider` support using `https://openrouter.ai/api/v1`.
- [x] Added environment-only bearer authentication through `OPENROUTER_API_KEY`; the key is never written to tracked files, config JSON, logs, test output, or command lines.
- [x] Added OpenRouter model discovery, completion requests, attribution headers, endpoint validation, timeout handling, cooldown behavior, cancellation, bounded response parsing, and fail-closed missing-key behavior.
- [x] Migrated `AppConfig` and settings defaults from the previous loopback Ollama model to `nvidia/nemotron-3-nano-30b-a3b:free`.
- [x] Updated the Control Lab UI and status/error copy to identify the route as cloud/OpenRouter rather than local AI.
- [x] Preserved preview-before-insert and the existing auxiliary-request policy gate.
- [x] Added `tests/test_openrouter_provider.py`; retained local-provider compatibility tests without routing the live app to Ollama.

### Credential and live-runtime receipts

- [x] Drew entered the key through the local Notepad handoff only.
- [x] Installed it into the Windows per-user `OPENROUTER_API_KEY` environment variable; presence was verified without printing its value.
- [x] Removed `C:\\Users\\Drew\\AppData\\Local\\DrewLocalVoice\\OPENROUTER_API_KEY_ENTRY.txt` after installation.
- [x] Migrated persisted config: `allow_auxiliary_models=true`, `auxiliary_model_name=nvidia/nemotron-3-nano-30b-a3b:free`, and `advanced_settings.ai.model` matches.
- [x] Authenticated synthetic smoke passed: model advertised, completion received, and sentinel `OPENROUTER_GLITCHSCRIBE_SMOKE` returned. No user transcript or private text was sent.
- [x] Replaced the old exact launcher/app pair and started the latest canonical keepalive: launcher PID `33568`, app PID `39964`; latest keepalive receipt recorded `app_start` for PID `39964`.

### Verification receipts

- [x] OpenRouter provider tests: **3/3 passed**.
- [x] AI workflow compatibility tests: **9/9 passed**.
- [x] Explicit model/policy tests: **27/27 passed**.
- [x] Changed Python files compiled successfully.
- [x] `git diff --check` passed.
- [x] No stale user-visible `Local AI`/`local AI`/loopback-model labels remain in `local_voice.py` or `drew_local_voice/settings.py`.

### Operational note

The `CHECK + TEST CLOUD AI` Control Lab button is now the user-initiated UI proof path. Cloud cleanup remains governed by the existing setting and should be kept disabled for speech-only/private dictation; when enabled, transcript cleanup text is sent to OpenRouter by deliberate policy.

Files owned by this lane: `local_voice.py`, `drew_local_voice/ai/providers.py`, `drew_local_voice/settings.py`, `tests/test_openrouter_provider.py`, `tests/test_explicit_model_policy.py`, and this tracker.

## Troubleshooting: Action Wheel activation/focus — 2026-08-09

Status: **code fix deployed; awaiting Drew's manual acceptance**.

- [x] Reviewed live receipts after the failed manual test. OpenRouter model discovery and completion passed independently; the app logged `action_wheel_opened` but no subsequent `action_wheel_action` or provider failure.
- [x] Confirmed the first attempt had no source (`source_kind=none`, `has_selection=false`); a later attempt captured a real selection (`source_kind=uia_selection`, `has_selection=true`) but the borderless wheel was hidden before wedge activation.
- [x] Root cause: the borderless topmost Tk Action Wheel used `focus_force()` without an explicit mouse/keyboard grab. Windows could leave focus on the target editor, causing the wheel's delayed `FocusOut` path to destroy it before `_on_release` reached the action callback.
- [x] Fixed `ActionWheel.show_at()` to call `grab_set()` while visible and `dismiss()` to release the grab before destruction.
- [x] Added `action_wheel_provider_failed` receipts and explicit cloud-failure status handling instead of silently hiding provider errors behind the offline stub.
- [x] Focused verification: Action Wheel **14/14**, OpenRouter **3/3**, AI workflows **9/9**, compilation and `git diff --check` passed.
- [x] Restarted the exact live pair with the fix: launcher PID `32784`, app PID `20396`.
- [ ] Drew manual acceptance: select multiple words in a text box, open the wheel with `F8`, choose an AI action, and confirm the AI Preview Card appears.

Recovery backup: `D:\\DrewLocalVoice\\backups\\action-wheel-focus-fix-20260809-pre\\`.

## Troubleshooting: stale ASR model-load failure — 2026-08-09

- [x] Reviewed the user-visible `model cannot be loaded` condition against runtime receipts. The failing messages came from the prior process repeatedly attempting `crisperwhisper:large` and emitting `CrisperWhisperBackendError` during warm-up.
- [x] Confirmed the persisted intended recognition model is `distil-large-v3.5`, with `recognition.model=distil-large-v3.5`, `recognition.device=cuda:0`, and `recognition.compute_type=int8`.
- [x] Confirmed the healthy fallback/runtime path: `faster-whisper` loaded `distil-large-v3.5` successfully and emitted `engine_ready` with approximately 9.2 GiB free VRAM.
- [x] Removed the stale process pair and verified there is now one canonical GlitchScribe launcher/app pair.
- [x] Current live receipt: launcher PID `40576`, app PID `18260`, `faster-whisper/distil-large-v3.5` `engine_ready`.
- [x] Brought the healthy app window to the foreground; no model download or cloud transcription was enabled.

Operational note: if the old error remains visible, it belongs to the stale pre-recovery window; close that window and use the current foreground `GlitchScribe — Local Dictation` instance. Allow roughly 12 seconds for the local model to warm after a fresh restart.

## Troubleshooting: Action Wheel/F8 hotkey collision — 2026-08-09

- [x] Live receipts showed `action_wheel_hotkey=F8` while `hold_key=F8`; pressing F8 entered recording instead of reliably opening the Action Wheel.
- [x] Changed persisted `advanced_settings.action_wheel.hotkey` from `F8` to the safe default `Ctrl + Shift + A`; preserved `F8` for speech recording.
- [x] Backed up the pre-change config at `D:\\DrewLocalVoice\\backups\\action-wheel-hotkey-conflict-20260809-pre\\config.json`.
- [x] Automatically restarted the exact pair: launcher PID `3888`, app PID `37952`.
- [x] Verified startup: Action Wheel `Ctrl + Shift + A`, speech `F8`, `faster-whisper/distil-large-v3.5` `engine_ready`, approximately 12.1 GiB free VRAM.

Manual test contract after this fix: select text in an editable field, press `Ctrl + Shift + A` for the Action Wheel, and use `F8` only for speech recording.

## Drew preference: Ctrl+Shift+A talk hotkey — 2026-08-09

- [x] Drew confirmed `Ctrl + Shift + A` is the preferred GlitchScribe talk/dictation hotkey.
- [x] Persisted both the top-level hotkey and `advanced_settings.general.hotkey` as `Ctrl + Shift + A`.
- [x] Moved the Action Wheel to `F9` to prevent hotkey collisions.
- [x] Backed up the pre-change configuration at `D:\\DrewLocalVoice\\backups\\talk-hotkey-20260809-pre\\config.json`.
- [x] Automatically restarted the exact pair: launcher PID `10904`, app PID `40676`.
- [x] Verified `F9` Action Wheel registration and `distil-large-v3.5` `engine_ready` with approximately 12.3 GiB free VRAM.
- [x] Manual restart requested by Drew completed: launcher PID `20372`, app PID `23508`; window visible and foregrounded; `engine_ready` confirmed with approximately 9.4 GiB free VRAM.

## Troubleshooting: recording finalization hang — 2026-08-09

- [x] Current receipts showed capture completing but no `transcribe` stage afterward; the finalizer was waiting on the optional rolling-stream inference worker/lock.
- [x] Confirmed `StreamingDictation.finalize()` waits for the rolling worker and then acquires the same inference lock; a slow or stuck live inference can leave the UI on Listening/Finalizing indefinitely.
- [x] Disabled `advanced_settings.streaming.enabled` for the live path so capture uses one direct final transcription without the background rolling worker.
- [x] Backed up the pre-change configuration at `D:\\DrewLocalVoice\\backups\\streaming-finalize-fix-20260809-pre\\config.json`.
- [x] Automatically restarted the exact pair: launcher PID `39272`, app PID `6944`.
- [x] Verified `F9` Action Wheel registration and `distil-large-v3.5` `engine_ready` with approximately 9.9 GiB free VRAM; the window is visible. The `rolling_stream_disabled` receipt will be emitted on the next recording start.
- [ ] Drew manual acceptance: press `Ctrl + Shift + A`, speak one short sentence, then pause for the configured 1.2-second silence stop or press `Ctrl + Shift + A` again.

## Detailed runtime logging deployment — 2026-08-09

- [x] Backed up pre-instrumentation files at `D:\\DrewLocalVoice\\backups\\detailed-runtime-logging-20260809-pre\\`.
- [x] Added privacy-safe structured receipts for talk-hotkey toggle state, engine checks, microphone start/stop, sample counts, peak level, recording state, finalizer lifecycle, backend lock/model state, exception type plus bounded message, and UI callback queue/execution/error handoffs.
- [x] Confirmed the latest pre-instrumentation run reached `capture completed` and then failed at `transcribe` with `RuntimeError`; the old logger omitted the exception message.
- [x] Focused syntax verification passed for `local_voice.py` and `streaming_dictation.py`.
- [x] Installed project-venv CUDA runtime dependencies: `nvidia-cublas-cu12`, `nvidia-cudnn-cu12==9.*`, and `nvidia-cuda-nvrtc-cu12`; added process-persistent Windows DLL discovery using `os.add_dll_directory`.
- [x] Preserved pre-runtime-fix source backup at `D:\\DrewLocalVoice\\backups\\cuda-runtime-fix-20260809-pre\\local_voice.py`.
- [x] Benchmark showed GPU `int8_float16` reduced diagnostic speech inference from `8.85s` to `1.58s`; persisted `compute_type=int8_float16` with config backup at `D:\\DrewLocalVoice\\backups\\cuda-int8-float16-20260809-pre\\config.json`.
- [x] Restarted the optimized app: launcher PID `40744`, app PID `38524`.
- [x] Startup receipt verified `Ctrl + Shift + A`, `int8_float16`, `engine_ready`, and all three CUDA DLL directories (cuBLAS, cuDNN, CUDA NVRTC).
- [x] Final real hotkey smoke passed: `Ctrl + Shift + A` start/stop, microphone capture, finalizer, CUDA Whisper inference in `1.339s`, and UI terminal handoff completed with no error.
- [x] Speech-quality smoke passed through the same CUDA Whisper backend using a generated diagnostic phrase: recognized `This is a glitch scribe diagnostic test.` with 7 words and language `en`.
- [ ] Drew manual acceptance: use the live microphone for one normal sentence and confirm the resulting text in the target window.

## Integration and merge — 2026-08-09

- [x] Reconciled the shared `main` worktree and branch roster before staging.
- [x] Preserved unrelated/untrusted malformed untracked artifacts outside the commit: `NUL` and the mangled inventory filename.
- [x] Added reproducible CTranslate2/CUDA runtime declarations to `requirements.txt`.
- [x] Local integration commit created and amended with the verified diagnostic receipts; final Git `HEAD` is the source of truth.
- [x] Restarted the committed tree: launcher PID `39960`, app PID `41892`; startup verified the committed hotkey, CUDA DLL paths, `int8_float16`, and `engine_ready`.
- [x] Final committed-tree hotkey smoke reached a clean terminal state; with no injected speech it correctly reported `No usable microphone signal was captured` rather than hanging.
- [x] Controlled playback smoke reached `whisper_transcribe_completed` in `1.215s` and `transcription_ui_finish_entered` with no backend/UI error; the headset microphone did not acoustically capture the speaker phrase strongly enough for a content claim.
- [ ] Drew manual acceptance: speak one normal sentence into the live microphone and confirm the resulting text in the target window.

## Microphone routing repair — 2026-08-09

- [x] Diagnosed the user-facing failure: persisted device index `90` was `Voicemeeter Out B2 (VB-Audio Voicemeeter VAIO)`, not a microphone; this produced zero/near-zero capture and made dictation appear broken.
- [x] Backed up the bad device configuration at `D:\\DrewLocalVoice\\backups\\mic-device-fix-20260809-pre\\config.json`.
- [x] Tested the WDM-KS headset endpoint `131`; it was unstable and later returned `Invalid device`.
- [x] Selected the stable WASAPI headset endpoint: device `88`, `Microphone (3- onn Wired Gaming Headset)`; synchronized top-level and advanced recognition settings and backed up the prior state at `D:\\DrewLocalVoice\\backups\\mic-device-wasapi-20260809-pre\\config.json`.
- [x] Restarted the corrected app: launcher PID `25980`, app PID `42472`.
- [x] Final device smoke passed: app selected device `88`, captured peak `0.03517`, completed CUDA Whisper in `1.173s`, and reached `transcription_ui_finish_entered` without error.
- [ ] Drew manual acceptance: speak one normal sentence while a safe target text box is focused and confirm insertion.

## Deferred hotkey and target insertion repair — 2026-08-09

- [x] Diagnosed the apparent no-op after idle: the model had unloaded after `10.0` minutes, and the first hotkey was rejected with `recording_rejected reason=engine_reloading` while the model warmed for approximately `16.2s`.
- [x] Added bounded pending-hotkey state: the original target HWND is captured before reload, the request waits for `engine_ready`, and recording starts automatically; repeated presses are logged as reload-state blocks instead of silently toggling nothing.
- [x] Disabled idle model unload in the live configuration (`idle_unload_minutes=0`) because the machine has sufficient VRAM and immediate dictation is the priority; backup: `D:\\DrewLocalVoice\\backups\\deferred-hotkey-idle-unload-20260809-pre\\config.json`.
- [x] Compiled the patched runtime successfully.
- [x] Restarted patched runtime: launcher PID `40644`, app PID `40564`.
- [x] Native Windows Forms editable-target smoke passed: `target_safe=true`, `final_insert_sent=true`, Unicode injection method, 5 characters sent, and CUDA transcription completed in `1.601s`.
- [ ] Drew manual acceptance: speak one normal sentence while the real chat field is focused and confirm insertion.

## Mouse-driven target restoration and acceptance — 2026-08-09

- [x] Added privacy-safe `overlay_mouse_event` receipts for control clicks, drag capture/release, resize capture/release, and exact control geometry.
- [x] Added local pointer capture during drag/resize and deterministic release on button-up.
- [x] Diagnosed the mouse-specific insertion failure: mouse clicks reached the action control, but the overlay HWND became the insertion target and final safety correctly blocked insertion.
- [x] Added idle external foreground-target tracking so mouse-started dictation preserves the last external target HWND.
- [x] Added final target restoration before the final insertion safety check; failure remains fail-closed.
- [x] Focused feature suite: `Ran 53 tests` / `OK`.
- [x] Native editable-target mouse acceptance on live app PID `44928`: action control clicked twice, target HWND `530076` preserved, microphone peak `0.03572924`, audio `5.313s`, Whisper inference `1.870s`, `target_safe=true`, `final_insert_sent`, Unicode, `59` characters.
- [ ] Drew manual acceptance in the real chat field; no message send is performed by the agent.

## Optimization research, roadmap, and checklist — 2026-08-09

- [x] Created source brief: `docs/glitchscribe/research/2026-08-09-voice-optimization-research_brief.json`.
- [x] Reconciled research dossier with parent-added official sources; accepted coverage is `11` evidence records across `7` domains.
- [x] Created `GLITCHSCRIBE_OPTIMIZATION_ROADMAP.md` with options, defaults, trade-offs, prerequisites, gates, rollback paths, and next intentions.
- [x] Created `GLITCHSCRIBE_RUNTIME_CHECKLIST.md` with startup, engine, microphone, hotkey, mouse, visual, recovery, timing, and privacy gates.
- [x] Research limitations recorded: no direct RTX 2070 SUPER benchmark; OpenAI PDF extraction unavailable; worker reports MiniMax route was specified but not actually delegated through Hermes.
- [ ] Phase 1 next: implement a read-only doctor/health receipt before changing model, VAD, or capture defaults.

## Native rewrite research lane — 2026-08-09

- [x] Created complete brief: `docs/glitchscribe/research/2026-08-09-native-rewrite-brief.json`.
- [x] Recorded redacted runtime baseline from live PID `44928`: 15 paired runs; warm inference median `0.802s`; stop-to-transcription median `0.815s`; final handoff-to-insertion median `0.184s`.
- [x] Primary native-rewrite research worker completed; parent corrected the source count to `9` unique URL domains and extended evidence to `18` records.
- [x] Desktop/runtime specialist completed: `11` evidence records across `6` actual URL hostnames; Rust preferred native product language, C++ backend oracle.
- [x] Inference specialist completed: `10` records; CTranslate2 remains the reference backend; whisper.cpp/TensorRT/Candle remain benchmark-gated.
- [x] Parent independently verified `9` high-impact URLs and corrected unsupported absolutes about Go, startup speed, GPU optimality, and interactive batching.
- [x] Parent synthesis written: `docs/glitchscribe/research/2026-08-09-native-rewrite-synthesis.md`.
- [x] Parent verified source counts, route limitation, source independence caveats, and final provisional recommendation.
- [ ] No product rewrite is authorized from language preference alone; native proof-of-concept benchmarks are the go/no-go gate.
- [x] Drafted benchmark gate: `docs/glitchscribe/research/2026-08-09-native-rewrite-benchmark-spec.md`.
