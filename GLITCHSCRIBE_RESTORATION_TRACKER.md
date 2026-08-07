# GlitchScribe Restoration Tracker

## Objective
Restore GlitchScribe to the earlier working behavior without losing the current code or configuration until the failure mode is confirmed.

## Status
- Phase: GlitchScribe-only project consolidation
- State: GlitchScribe/Nemotron tree and unified voice-suite layout are committed and running; public push remains paused until an approved remote is configured
- Canonical project: `C:\\Users\\Drew\\Documents\\Jarvis_Context\\Projects\\DrewLocalVoice`
- Last updated: 2026-08-07 11:31 CDT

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
