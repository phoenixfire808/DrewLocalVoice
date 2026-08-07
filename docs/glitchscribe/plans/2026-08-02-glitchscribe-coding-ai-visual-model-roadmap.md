# GlitchScribe Coding, AI, Visual, and Model Roadmap

**Date:** 2026-08-02

**Goal:** Turn GlitchScribe into a polished, private Windows voice workstation that accelerates coding, AI prompting, writing, and repetitive computer workflows while remaining safe enough to run continuously.

**Architecture:** Keep deterministic local dictation as the trusted core. Add application-aware modes, bounded command grammars, and editable snippets around that core. Put generative AI behind a separate explicit action lane with selected/context boundaries, preview, cancel, undo, and approval gates. Keep speech backends modular so alternatives can be benchmarked without destabilizing the proven Faster-Whisper path.

**Current stack:** Python 3.11, Tk/ttk, Win32 APIs, Faster-Whisper/CTranslate2, local JSON configuration, per-application profiles, plugin registries, Windows Scheduled Task watchdog, RTX 5060 Ti 16 GB + RTX 2070 SUPER 8 GB.

---

## Product principles

1. **Hybrid beats voice-only.** Use voice for intent-heavy work and editable macros; keep keyboard/mouse for precise high-frequency actions.
2. **Deterministic before generative.** Symbols, identifiers, snippets, navigation, and key actions should not require an LLM.
3. **AI is an explicit mode.** Normal dictation must never silently become an AI command.
4. **Preview destructive changes.** Selection replacement, command execution, settings mutations, and external actions require visible scope and undo/confirmation.
5. **Local by default.** Dictation, corrections, snippets, profiles, and history stay local. Any cloud lane must be separately labeled and opt-in.
6. **Never execute dictated code automatically.** GlitchScribe may insert code or prompts; execution remains a separate confirmed user action.
7. **Application awareness is foundational.** VS Code, terminals, browsers, chat, documents, and AI prompt surfaces need different formatting and command policies.
8. **Benchmarks decide model changes.** Newer, larger, or more popular is not automatically better for short-form rapid dictation.
9. **Coexist with Drew's workstation.** Respect the live coding LLM, OBS, desktop responsiveness, and per-GPU headroom.
10. **Every visible setting needs a runtime consumer and test.** Schema-only controls do not count as features.

## Highest-leverage workflow ideas

| Rank | Capability | Workflow reduction | Initial scope | Risk |
|---:|---|---|---|---|
| 1 | Voice-to-AI prompt mode | Narrate detailed coding goals, bug reports, and design constraints much faster than typing | Insert or stage prompts for Hermes/Claude Code/Codex/Cursor; no automatic send | Low |
| 2 | Editable snippet library | Replace repeated boilerplate, paths, signatures, prompts, and templates with one phrase | Local triggers, per-profile scope, preview, variables | Low |
| 3 | Explicit Coding Mode | Prevent prose formatting from damaging identifiers and make common identifier/symbol phrases deterministic | App detection plus snake/camel/Pascal/constant/kebab forms | Low |
| 4 | Selection-aware command mode | Transform existing text instead of retyping it | Capture exact selection, preview replacement, Ctrl+Z recovery | Medium |
| 5 | AI coding transformations | Explain errors, draft tests/docstrings, refactor selected code, summarize diffs, and create commit/PR text | Local provider first; bounded selection/context; no shell execution | Medium |
| 6 | Correction and vocabulary learning | Stop recurring names, libraries, commands, and identifiers from being misrecognized | Already started; add alternatives and usage counts | Low |
| 7 | Private history/recovery | Recover accidental losses and reuse recent prompts or dictations | Opt-in local store, retention, search, reinsert, clear-all | Medium |
| 8 | Per-app profile editor | Tune formatting and command availability once per tool | Executable/title rules, profile overrides, test-target preview | Low |
| 9 | Context packs | Attach selected text, clipboard, active file path, diagnostics, or git diff to an AI prompt | Explicit toggles and redacted preview | Medium |
| 10 | Voice workflow recipes | One phrase stages a repeatable multi-step workflow without executing risky actions | "draft bug report", "explain selected error", "prepare commit message" | Medium |
| 11 | File transcription/export | Turn meetings, videos, and voice notes into Markdown/subtitles/tasks | Local queue, timestamps, TXT/MD/SRT/VTT | Low |
| 12 | Read-back/TTS | Hear AI answers, selected text, and verification summaries without looking away from code | Local voice, interruptible playback | Medium |
| 13 | Spoken spelling/alternatives | Correct one ambiguous token without repeating a full dictation | NATO/spelling mode and candidate chooser | Medium |
| 14 | Diagnostics/onboarding wizard | Eliminate setup and model/GPU confusion | Mic test, hotkey test, model fit, target insertion test | Low |
| 15 | Editor extension bridge | Structural code selection/refactors comparable to a bounded Cursorless lane | VS Code first, explicit protocol, no generic desktop automation | High |

## What voice should do for coding

### Strong immediate uses

- Narrate long AI-agent prompts with constraints and acceptance criteria.
- Draft comments, docstrings, READMEs, issue reports, release notes, and commit/PR descriptions.
- Explain a bug aloud while the active file/error selection is attached explicitly.
- Insert identifiers in a requested case.
- Insert common paired delimiters, operators, newlines, indentation, and snippets.
- Trigger safe editor actions such as undo, redo, save, format document, show command palette, or open search.
- Populate reusable prompt templates with dictated variables.
- Turn a rough spoken outline into a staged implementation brief.

### Do later, with an editor bridge

- Select syntax-tree scopes by name.
- Rename symbols through language-server APIs.
- Navigate definitions/references and apply quick fixes structurally.
- Move, wrap, delete, or extract AST nodes.
- Read diagnostics and test failures directly from the editor.

### Do not make an early promise

- Full keyboard-free structural coding parity with Talon/Cursorless.
- Reliable arbitrary desktop control from unconstrained speech.
- Automatically running generated shell commands.
- Automatically sending prompts, messages, commits, PRs, or external actions.

## AI action lane

### Required modes

1. **Dictate:** existing local speech-to-text behavior; no AI transformation.
2. **Command:** deterministic local grammar for snippets, formatting, and approved key actions.
3. **Transform selection:** selected text + spoken instruction; preview before replacement.
4. **Prompt AI:** compose a rich prompt from speech and explicitly selected context; stage it without automatic send.
5. **Ask locally:** send bounded text to a configured localhost model provider and insert/show the result only after preview.

### High-value built-in AI recipes

- Explain the selected error in plain language.
- Turn selected stack trace into a debugging checklist.
- Draft tests for the selected function.
- Draft a docstring or code comment.
- Suggest clearer names for the selected symbol/code.
- Refactor selected code for readability while preserving behavior.
- Turn narrated requirements into an implementation brief.
- Summarize the current git diff for a commit message.
- Draft a PR description from diff + dictated intent.
- Convert a rambling prompt into a concise coding-agent instruction.
- Extract TODOs and acceptance criteria from a spoken design discussion.
- Generate regex/SQL/CLI examples from a natural-language description.
- Explain terminal output or a selected log block.
- Prepare—but never execute—a shell command.

### AI safety gates

- Separate hotkey/mode indicator from normal dictation.
- Show exactly which context sources are included.
- Limit selection/context length and display truncation.
- Redact configured secret patterns before provider calls.
- Never include clipboard or application text silently.
- Cancel with Escape.
- Keep original text for one-click/Ctrl+Z recovery.
- Require confirmation for settings changes, key execution, shell commands, messages, or external actions.
- Label local versus cloud provider on every action surface.
- Record transcript-free timing/status diagnostics only.

## Floating transcript Design Lab

### First implementation slice

- `ui.bubble_font_family`: curated installed-font choice; default Segoe UI.
- `ui.bubble_font_weight`: Regular, Semibold, Bold.
- `ui.bubble_style`: Minimal, Glitch Glass, Neon Edge, High Contrast.
- `ui.bubble_text_color_mode`: Theme, Accent, Bright.
- `ui.bubble_corner_radius`: 4–32 pixels.
- `ui.bubble_border_width`: 0–4 pixels.
- Existing width, height, text size, character capacity, opacity, and position controls remain live.
- Style presets alter presentation only; they do not change recognition or insertion.

### Later visual ideas

- Optional state-label visibility.
- Compact single-line versus wrapped multi-line layouts.
- Listening/finalizing color animations with a reduced-motion option.
- Audio-reactive accent edge without transcript logging.
- Custom background/text/accent color pickers with contrast validation.
- Per-profile styles: restrained terminal/code bubble, richer creator/stream style.
- Saved user visual presets and import/export.
- OBS-safe projection theme distinct from the private desktop bubble.

### Visual acceptance gates

- Bubble remains no-activate and never steals editor focus.
- Dragging and caret anchoring remain stable.
- Font fallback never crashes startup.
- Text remains readable at minimum size/opacity.
- Every preset passes contrast checks in dark and light themes.
- Style updates apply without restarting recognition.

## Speech model and GPU lab

### Verified current state

- Active speech model: `distil-large-v3.5`, CTranslate2/Faster-Whisper, `int8_float16`.
- Current runtime selection probes only CUDA GPU 0 and hardcodes `device_index=0` when GPU mode is selected.
- GPU 0: RTX 5060 Ti 16 GB.
- GPU 1: RTX 2070 SUPER 8 GB.
- The localhost `qwen3-coder-local` llama.cpp server currently splits across both GPUs (`CUDA0,CUDA1`, tensor split `52,48`) and holds about 7.5 GB on the 2070. The 2070 can be idle in utilization while still unavailable in VRAM.

### Candidate lanes

| Candidate | Why evaluate | Integration cost | Initial judgment |
|---|---|---:|---|
| `distil-large-v3.5` | Current short-form English baseline | Existing | Keep as control; official card reports 7.08 short-form OOD WER and ~1.46 relative throughput |
| `large-v3-turbo` / Faster-Whisper `turbo` | Better long-form OOD behavior and multilingual baseline | Low | Benchmark for files/long dictation; not an assumed short-dictation upgrade |
| `large-v3` | Accuracy control and potential speculative decoding pairing | Low/medium | Likely too costly for always-on coexistence; benchmark only with headroom |
| NVIDIA Parakeet TDT 0.6B v3 | Very high throughput, punctuation/capitalization, timestamps, 25 languages | Medium/high—new sherpa-onnx adapter | Hardware-compatible candidate: NVIDIA lists Turing T4 test hardware, and sherpa publishes a 640 MB INT8 v3 conversion plus Windows CUDA 12 binaries. Runtime integration and simulated-streaming behavior still require measurement. |
| Smaller Whisper models | CPU/low-impact fallback | Existing | Keep for fallback, not quality upgrade |

### GPU operating profiles

1. **Coexistence:** preserve the live coding LLM allocation; choose the speech GPU from measured free VRAM and fall back safely.
2. **Primary-GPU speech:** keep speech on the 5060 with an explicit reserve and avoid contention during active local-LLM inference.
3. **Dictation-priority experiment:** only with explicit approval, stop or rebalance the local coding model, then test speech on GPU 1.
4. **CPU fallback:** tiny/base model with visible degraded-mode status; never silently claim the selected model is active.

### Model/GPU implementation tasks

- Add `recognition.gpu_index` with choices Automatic, RTX 5060 Ti (0), RTX 2070 SUPER (1), CPU.
- Replace GPU-0-only probing with per-device inventory and headroom checks.
- Show model, compute type, GPU name/index, estimated requirement, free VRAM, and fallback reason in Diagnostics.
- Keep the selected model installed and rollback-ready during evaluation.
- Build a frozen rapid-speech fixture set covering coding terms, names, punctuation, noisy speech, short pauses, and sentence endings.
- Measure warm latency, stop-to-text latency, WER/similarity, final-word retention, hallucinations, and per-GPU VRAM.
- Add a backend interface before introducing Parakeet; do not overload the Faster-Whisper class with backend-specific branches.
- Reject any candidate that breaks word timestamps required by stable live insertion.
- Do not modify the live llama.cpp tensor split during ordinary GlitchScribe work.

### 2026-08-03 guarded RTX 2070 evaluation

- `evaluate_speech_backends.py` now emits an atomic, no-model-load compatibility/headroom report at `artifacts/rtx2070-speech-backend-evaluation.json`.
- CTranslate2 4.8.1 exposes CUDA 1 with `int8_float16`, `float16`, and `int8`; Faster-Whisper base and distil candidates are runtime-compatible.
- The installed ONNX Runtime is CPU-only and sherpa-onnx is absent, so Parakeet is a supported native-Windows candidate but not runtime-ready in the current environment.
- GPU 1 had 460 MiB free while the existing `llama-server.exe` owned it. All candidates failed their 2,560–5,120 MiB guarded free-VRAM thresholds, so the evaluator returned `no_go_preserve_existing_workloads`. It downloaded nothing, loaded no model, and evicted nothing.

## Detailed implementation backlog

### Phase 1 — Presentation and resource foundations

- [ ] **1.1 Bubble visual settings contract**
  - Modify: `drew_local_voice/settings.py`, `local_voice.py`.
  - Test: schema keys, defaults, validation, persistence.
  - Accept: settings survive restart and are visible in the Speech Bubble section.
- [ ] **1.2 StreamingBubble style renderer**
  - Modify: `dictation_overlay.py`.
  - Test: font/style normalization and live `configure()` application.
  - Accept: hidden Tk smoke proves each preset renders and remains no-activate.
- [ ] **1.3 Bubble Design Lab presets**
  - Modify: `drew_local_voice/settings.py`, `drew_local_voice/settings_ui.py` if a preview/editor is needed.
  - Accept: Minimal, Glitch Glass, Neon Edge, and High Contrast produce distinct deterministic recipes.
- [ ] **1.4 Per-GPU runtime inventory**
  - Modify: `local_voice.py`; preferably extract reusable inventory into `drew_local_voice/gpu.py`.
  - Test: parse multi-GPU `nvidia-smi` output and choose only devices with adequate headroom.
  - Accept: UI/runtime events name the actual selected GPU and fallback reason.
- [ ] **1.5 Explicit GPU selection setting**
  - Modify: `drew_local_voice/settings.py`, `local_voice.py`.
  - Accept: Automatic/0/1/CPU choices reach `RuntimeProfile.device_index`; invalid/unavailable choices fail visibly and safely.

### Phase 2 — Coding foundation

- [ ] **2.1 Real Code profile policy**
  - Modify: `drew_local_voice/profiles.py`, `local_voice.py`, `dictation_features.py`.
  - Accept: Code profile disables prose continuation/trailing-space behavior and enables coding phrases only in code mode.
- [ ] **2.2 Identifier phrase formatter**
  - Modify: `dictation_features.py`.
  - Test: snake/camel/Pascal/constant/kebab phrases, digits, acronym edge cases, and ordinary-prose isolation.
- [ ] **2.3 Core coding symbol vocabulary**
  - Extend editable spoken replacements for delimiters, operators, indentation, and common language symbols.
  - Accept: literal insertion never executes code or keys.
- [ ] **2.4 Safe coding key commands**
  - Add mode-scoped commands for newline, indent/outdent, undo/redo, save, command palette, format document, and comment line.
  - Accept: exact-utterance only, code-profile only where appropriate, target safety preserved.
- [ ] **2.5 Visible mode indicator and command cheat sheet**
  - Accept: bubble/control visibly identifies Dictate/Code/Command/AI mode and offers discoverable phrases.

### Phase 3 — Snippets and deterministic automation

- [ ] **3.1 Local snippet model and serializer**
  - Create: `drew_local_voice/snippets.py`.
  - Fields: name, spoken trigger, body, profile scopes, enabled, variables, source.
- [ ] **3.2 Snippet Lab UI**
  - Add/edit/remove/duplicate/search/import/export; multiline body; trigger-collision validation.
- [ ] **3.3 Safe snippet expansion**
  - Expand text only; preserve clipboard; never send Enter or execute terminal content.
- [ ] **3.4 Snippet variables**
  - Start with date/time, clipboard only when explicitly enabled, and prompted slots; preview before insertion.
- [ ] **3.5 Built-in coding/AI prompt pack**
  - Include bug report, implementation brief, test request, code review request, commit message, and PR description templates.

### Phase 4 — Selection and AI transformations

- [x] **4.1 Selection capture without clipboard mutation**
  - Bounded UI Automation selection capture rejects password/unavailable controls and freezes target identity before/after capture.
  - Accept: the clipboard is never read or modified; results carry provenance, sensitivity, truncation, timestamp, and blocked reason.
- [x] **4.2 Transformation preview/undo surface**
  - Trusted-code card shows original scope, proposed result, provider, context sources, fingerprint, Stage in Review, Copy, Retry, and Cancel; nothing replaces selection automatically.
- [x] **4.3 Provider-neutral local AI interface**
  - Typed contracts live in `drew_local_voice/ai/providers.py`.
  - First adapter accepts only explicit HTTP loopback origins, refuses redirects/cloud fallback, and is verified against local llama.cpp.
- [ ] **4.4 Prompt/context composer**
  - Selected text, dictated instruction, optional clipboard/application/file/git context with explicit toggles and redaction preview.
- [x] **4.5 Voice Edit Mode and built-in transformation foundation**
  - `edit selection <instruction>` performs a fresh bounded UI Automation capture, sends only to the strict loopback provider, and stages the result in the existing immutable Preview Card. Nothing types or replaces automatically; explicit replacement retains the one-time fingerprint/target/control/expiry checks.
  - The provider contract now accepts a bounded trusted system prompt and validated untrusted-data label while preserving the previous explanation defaults.
  - Explain error is live; arbitrary bounded selection instructions now cover simplify, bullet conversion, tone changes, translation, and other reviewable transformations. Named test/docstring/rename/diff/commit/PR recipes remain future discoverability shortcuts over the same safe primitive.
- [x] **4.6 Cancellation, timeout, and unchanged-result behavior**
  - Escape closes the exact active local response and suppresses preview creation; shutdown cancels before joining. Provider timeouts are classified distinctly and shown as a safe no-change outcome. CRLF/trailing-whitespace-only results are fingerprinted as unchanged, labeled `ALREADY GOOD`, and blocked in both UI and trusted staging code.
- [>] **4.7 Approval-gated action proposals**
  - The first mutation path is live: `Replace Selection` binds the result, original text, target HWND, hashed UIA control identity, and five-minute expiry into a one-time fingerprint. Apply recaptures the full selection, rejects stale/truncated/changed/password/inaccessible targets, and rechecks foreground state before direct Unicode replacement. Broader AI-proposed settings/commands still require separate typed transactions.

### FreeFlow reference integration — 2026-08-03

- Audited `zachlatta/freeflow` at commit `e63a232d088528bf86a8b28ea18ab7916ef84895`; the complete feature/code decision matrix is in `docs/glitchscribe/research/2026-08-03-freeflow-integration-audit.md`.
- The upstream MIT notice is preserved in `THIRD_PARTY_NOTICES.md`.
- Adopted now: FreeFlow-style voice Edit Mode through GlitchScribe's stricter local Preview Card and approval-gated replacement architecture.
- Highest-value follow-ons: instruction-execution/meaning-drift guard, hold-to-talk→latched-toggle transitions, optional context-aware local cleanup with raw fallback, bounded local-provider cooldowns, and reasoning-wrapper/output sanitation.
- Explicitly excluded: AppKit/macOS Accessibility code, automatic screenshots, cloud-first defaults, automatic selection mutation, and raw transcript/prompt/screenshot history.

### Phase 5 — Recovery and personalization

- [ ] **5.1 Opt-in encrypted/local transcript history** with retention limits, search, reinsert, export, and clear-all.
- [ ] **5.2 Correction usage tracking and alternatives** without storing raw audio by default.
- [ ] **5.3 Spelling mode and candidate chooser** for one-token repairs.
- [ ] **5.4 Per-app profile editor** with executable/title match test and override diff.
- [ ] **5.5 Profile-scoped vocabulary, corrections, snippets, and visual presets.**
- [ ] **5.6 Manual encrypted backup/import/export** for settings and personal data.

### Phase 6 — Additional major workflow reducers

- [ ] **6.1 File transcription queue** with TXT/MD/SRT/VTT exports.
- [ ] **6.2 Local TTS/read-back module** with stop/pause and selected-text support.
- [ ] **6.3 Voice-note-to-task/brief pipeline** producing reviewed local drafts.
- [>] **6.4 VS Code companion extension spike** — Project Ear v2 retains authenticated memory-only workspace inventory and adds independently approved, default-off active-file/language and diagnostic metadata. All paths stay workspace-relative; diagnostics contain only bounded code, severity, source, and ranges—never messages or source bodies. Selection, symbols, and structural commands remain.
- [ ] **6.5 Onboarding/diagnostics wizard** for microphone, hotkey, model fit, GPU selection, and harmless insertion test.
- [ ] **6.6 Compatibility matrix** across VS Code, terminals, browsers, Office, Discord, OBS, and elevated applications.
- [ ] **6.7 Signed installer/updater/rollback and release channels** after feature behavior stabilizes.

## Current five-milestone execution queue

1. Ship and verify FreeFlow-inspired voice Edit Mode through the existing local Preview Card and exact-selection replacement gate.
2. Add an instruction-execution and meaning-drift guard that preserves raw deterministic text on every rejection.
3. Add hold-to-talk→latched-toggle shortcut transitions without restarting capture or losing the original target.
4. Add optional, off-by-default context-aware local transcript cleanup outside the Tk thread, with distinct timeout and raw fallback.
5. Add bounded local-provider cooldown and output sanitation without any automatic cloud fallback.

## Evidence and limitations

- Official/primary sources reviewed: Visual Studio Code Extension API/manifest documentation, Talon documentation, Cursorless documentation, Wispr Flow Command Mode documentation, Superwhisper Custom Mode documentation, FreeFlow source and MIT license, Faster-Whisper repository, Distil-Large-v3.5 model card, OpenAI Whisper Large-v3-Turbo model card, and NVIDIA Parakeet TDT 0.6B v3 model card.
- Limited Reddit search-index scan only: the active profile lacks Reddit Data API credentials, so comments were not comprehensively sampled. Indexed discussions indicate interest in hybrid voice/AI coding and recurring VS Code dictation integration issues, but they are not treated as product-performance evidence.
- No alternative speech model has been downloaded or benchmarked yet.
- The current Qwen coding server owns substantial VRAM on both GPUs; its allocation was inspected but not changed.
- Comparative ASR quality remains unproven until GlitchScribe’s own rapid-speech, technical-vocabulary, noisy-microphone, and final-word fixtures run under identical decoding settings.

## Primary sources

- Talon: https://talonvoice.com/docs/
- Cursorless: https://www.cursorless.org/docs/
- Wispr Flow Command Mode: https://docs.wisprflow.ai/articles/4816967992-how-to-use-command-mode
- Superwhisper Custom Mode: https://superwhisper.com/docs/modes/custom
- Faster-Whisper: https://github.com/SYSTRAN/faster-whisper
- Distil-Large-v3.5: https://huggingface.co/distil-whisper/distil-large-v3.5
- Whisper Large-v3-Turbo: https://huggingface.co/openai/whisper-large-v3-turbo
- NVIDIA Parakeet TDT 0.6B v3: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3
- Visual Studio Code Extension API: https://code.visualstudio.com/api/references/vscode-api
- Visual Studio Code Extension Manifest: https://code.visualstudio.com/api/references/extension-manifest
- FreeFlow source: https://github.com/zachlatta/freeflow
