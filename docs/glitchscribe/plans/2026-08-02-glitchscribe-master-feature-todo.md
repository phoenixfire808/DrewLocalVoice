# GlitchScribe Master Feature To-Do

**Date:** 2026-08-02  
**Goal:** Build the most capable private Windows dictation, voice-coding, AI-prompting, accessibility, and creator-workflow application possible without sacrificing reliable insertion, local privacy, or user control.

**Research basis:** `docs/glitchscribe/research/2026-08-02-glitchscribe-innovation/innovation-catalog.md`  
**Architecture roadmap:** `docs/glitchscribe/plans/2026-08-02-glitchscribe-coding-ai-visual-model-roadmap.md`

## Status legend

- `[x]` Working baseline already present.
- `[>]` Current implementation slice.
- `[ ]` Planned.
- `[R]` Requires a bounded compatibility/research spike before production implementation.
- **P0:** foundational/reliability; **P1:** highest workflow impact; **P2:** major expansion; **P3:** optional/advanced.

## Product rules for every task

- Normal dictation never silently becomes a command or AI action.
- Audio, transcripts, selections, clipboard data, files, and application context remain local unless an explicitly labeled provider action is approved.
- Generated code, shell commands, messages, prompts, commits, tickets, calendar events, or stream updates are never automatically executed or sent.
- Every contextual action shows exactly which sources it includes.
- Every replacement or mutation has Cancel and a reliable undo/recovery path.
- App-owned overlays remain no-activate and preserve the original insertion target.
- Runtime diagnostics remain transcript-free by default.
- Model changes must beat the current control on GlitchScribe-specific fixtures and live use.
- Features may be disabled by profile; sensitive capabilities are opt-in.

---

# A. Existing foundation to preserve

- [x] **A01 — Local Faster-Whisper recognition.** Offline transcription with local CTranslate2 models.
- [x] **A02 — High-quality current model.** `distil-large-v3.5` is active with `base.en` retained for rollback.
- [x] **A03 — Global dictation hotkey.** Tested default `Ctrl + Alt + Space`.
- [x] **A04 — Toggle and hold-oriented capture foundations.** Hotkey-managed capture, endpointing, and cancellation lifecycle.
- [x] **A05 — Progressive transcript preview.** Streaming partials followed by a complete final pass.
- [x] **A06 — Sentence-ending protection.** Full-buffer finalization, capture drain, and final-word-focused tests.
- [x] **A07 — Direct Unicode insertion.** Win32 `SendInput` path with correct x64/x86 ABI.
- [x] **A08 — Clipboard preservation.** Existing insertion and fallback behavior does not destroy the user’s clipboard.
- [x] **A09 — Target safety.** Password/unsupported/focus-changed controls fail closed.
- [x] **A10 — Smart prose continuation.** Cross-session capitalization and spacing support.
- [x] **A11 — Spoken punctuation and exact replacements.** Deterministic local text transformations.
- [x] **A12 — Correction Lab.** Wrong phrase → intended phrase mappings, local persistence, and vocabulary promotion.
- [x] **A13 — Personal vocabulary.** Local recognition guidance for names, products, and terms.
- [x] **A14 — Application profiles.** General, chat, document, terminal, code, and search profile framework.
- [x] **A15 — Plugin registries.** Extensible settings, profiles, commands, and plugin loading.
- [x] **A16 — Performance Lab.** Reliable, balanced, instant, and explicitly experimental presets.
- [x] **A17 — Branded floating control.** Glitch Factor READY/LISTENING UI.
- [x] **A18 — Separate transcript bubble.** Adjustable width, height, text size, visible capacity, opacity, anchoring, and drag offset.
- [x] **A19 — System/Dark/Light themes and accent choices.** Native caption bars follow the selected theme.
- [x] **A20 — Always-running Windows lifecycle.** Sign-in startup, watchdog recovery, hidden startup, system tray, and duplicate prevention.
- [x] **A21 — Transcript-free runtime events.** Timing/status metadata without recognized text.

---

# B. Active five-milestone queue

Only these milestones are active at once. The detailed backlog below feeds this queue.

1. [x] **B01 — Popular-feature and innovation research.** Official docs, repositories, community leads, limitations, and source catalog.
2. [>] **B02 — Master feature backlog.** This checklist, priorities, dependencies, and acceptance gates.
3. [x] **B03 — Bubble Design Lab.** Font/style settings, persistence, live application, hidden visual smoke, and managed restart are verified.
4. [>] **B04 — Model/GPU Lab.** Per-GPU inventory, explicit selection, coexistence rules, model fixtures, and RTX 2070-safe evaluation.
5. [>] **B05 — Coding + AI foundation.** Code policy and identifier grammar are live; first context lens and previewed AI workflow remain.

---

# C. Bubble Design Lab and visual customization

## C1. Popular appearance controls — P0/P1

- [x] **C01 — Font family selector.** Curated installed choices: Segoe UI, Cascadia Code, Consolas, Bahnschrift, and Arial; safe fallback if unavailable.
- [x] **C02 — Font weight selector.** Regular, Semibold, and Bold.
- [x] **C03 — Visual style selector.** Minimal, Glitch Glass, Neon Edge, and High Contrast.
- [x] **C04 — Text color mode.** Theme text, accent text, or maximum-contrast bright text.
- [x] **C05 — Corner-radius slider.** Rounded to compact/square bubble shapes.
- [x] **C06 — Border-width slider.** Borderless through strong accent edge.
- [x] **C07 — Live apply.** Changes affect the existing bubble without restarting recognition.
- [x] **C08 — Persist and validate.** Invalid fonts/styles fall back safely on load.
- [ ] **C09 — Style recipes.** One-click recipes combine size, opacity, font, border, and color.
- [ ] **C10 — Restore defaults.** Per-section reset without resetting recognition settings.

## C2. Advanced presentation — P2

- [ ] **C11 — One-line / wrapped layouts.** Compact one-line, two-line, and expanded transcript layouts.
- [ ] **C12 — State-label toggle.** Show/hide LISTENING/FINALIZING label.
- [ ] **C13 — Text alignment.** Left, centered, or code-friendly left alignment.
- [ ] **C14 — Padding controls.** Compact, comfortable, and spacious presets.
- [ ] **C15 — Semantic mode colors.** Distinct Dictate, Code, Command, AI, Review, Blocked, and Degraded states.
- [ ] **C16 — Confidence styling.** Theme-compatible high/medium/low-confidence token display.
- [ ] **C17 — Reduced motion.** Disable visual animation while retaining state changes.
- [ ] **C18 — Optional subtle transitions.** Listening/finalizing edge animation that never delays transcription.
- [ ] **C19 — Audio-reactive edge.** Local mic-energy visualization without storing audio.
- [ ] **C20 — Per-profile bubble styles.** Code, terminal, chat, document, and creator themes.
- [ ] **C21 — Saved custom presets.** Name, duplicate, export, and import visual recipes.
- [ ] **C22 — Contrast checker.** Prevent unreadable text/background combinations.
- [ ] **C23 — Multi-monitor style/position profiles.** Stable location and size per monitor/DPI.
- [ ] **C24 — Bubble preview sandbox.** Settings-owned fake transcript; never uses private live text.

**Definition of done:** no focus theft, no insertion-target change, readable minimum contrast, settings survive restart, and hidden/native-window verification passes.

---

# D. Recognition models, language, and GPU management

## D1. Popular model controls — P0/P1

- [>] **D01 — GPU inventory module.** Name, index, UUID, total/free/used VRAM, utilization, parsing, and safe selection are implemented; product diagnostics still need active compute owners.
- [x] **D02 — Explicit compute placement.** Automatic, CPU, RTX 5060 Ti, and RTX 2070 SUPER are persisted and resolved to the real CTranslate2 device index.
- [x] **D03 — Honest fallback status.** Runtime profiles preserve requested/effective placement and include the exact headroom failure in fallback labels.
- [ ] **D04 — Configurable VRAM reserve.** Protect desktop/OBS/display headroom.
- [ ] **D05 — Model-fit estimator.** Estimated requirement versus actual current headroom.
- [ ] **D06 — Model download/cache manager.** Progress, disk size, checksum/revision metadata, cancel, and remove unused candidate.
- [ ] **D07 — Rollback pin.** Keep the last known-good model installed until the new candidate passes.
- [ ] **D08 — Built-in benchmark button.** Warm latency, stop-to-text latency, RTF, VRAM, and fixture quality.
- [ ] **D09 — Model comparison report.** Same audio, same decode settings, side-by-side output and metrics.
- [ ] **D10 — Runtime diagnostics card.** Model, precision, GPU, load time, transcribe time, and error state.

## D2. Candidate backends and routing — P1/P2

- [ ] **D11 — Recognition backend protocol.** Extract Faster-Whisper behind a stable backend/result interface.
- [ ] **D12 — Faster-Whisper control adapter.** Preserve current behavior and word timestamps.
- [ ] **D13 — `large-v3-turbo` benchmark.** Compare long-form and multilingual value against current short-form control.
- [R] **D14 — Parakeet TDT 0.6B v3 compatibility spike.** Prove Windows runtime, Turing/RTX 2070 support, memory, timestamps, and cancellation before product wiring.
- [ ] **D15 — Parakeet adapter.** Add only if the spike passes; no backend-specific leakage into app logic.
- [ ] **D16 — Dual-lane models.** Independent fast provisional and authoritative final model selection.
- [ ] **D17 — File-transcription model.** Separate model/profile for long recordings.
- [x] **D18 — CPU low-impact profile.** Explicit CPU preserves the requested model; unsafe automatic/explicit GPU placement falls back to tiny English on CPU.
- [x] **D19 — GPU coexistence profile.** Live inventory and headroom selection preserve the shared llama-server; managed verification placed GlitchScribe on CUDA 0 without changing CUDA 1.
- [ ] **D20 — Dictation-priority experiment.** Rebalance/release other GPU workloads only after explicit approval.
- [ ] **D21 — Adaptive model unloading.** Optional idle unload with visible cold-start trade-off.
- [ ] **D22 — Inference contention guard.** Avoid simultaneous local-LLM and speech spikes that cause lag/OOM.

## D3. Popular language features — P2

- [ ] **D23 — Language selector.** Fixed language or automatic detection.
- [ ] **D24 — Downloadable language packs/backends.** Clear installed/available state.
- [ ] **D25 — Multilingual dictation profiles.** Language-specific punctuation and typography.
- [ ] **D26 — Translation mode.** Dictate in one language and stage a translated result with preview.
- [ ] **D27 — Per-language vocabulary/corrections.** Avoid cross-language replacement collisions.
- [ ] **D28 — Technical-term fixture packs.** Python, JavaScript/TypeScript, Windows, Git, AI/model, and Glitch Factor terms.

**Definition of done:** no silent model substitution, no unapproved GPU eviction, actual per-device placement verified, current model remains rollback-ready, and word-timestamp/live-insertion requirements are preserved.

---

# E. Core dictation features popular across leading tools

## E1. Capture and activation — P1

- [ ] **E01 — Separate push-to-talk and toggle shortcuts.** Each independently configurable.
- [ ] **E02 — Multiple shortcut bindings.** Up to four safe key/mouse bindings per mode, matching popular command-mode flexibility.
- [ ] **E03 — Mouse-button activation.** Middle and extra mouse buttons; no loop/turbo/repeat behavior.
- [ ] **E04 — Escape cancel everywhere.** Capture, model processing, AI, preview, and TTS.
- [ ] **E05 — Hold-to-talk release semantics.** Release stops and finalizes; no accidental second toggle.
- [ ] **E06 — Configurable audio cues.** Start, stop, cancel, ready, and error.
- [ ] **E07 — Media pause/resume option.** Pause local playback during dictation and restore exactly afterward.
- [ ] **E08 — Microphone device quick switch.** Tray and settings control with reconnect status.
- [ ] **E09 — Noise calibration wizard.** Measure room/mic floor and recommend endpoint thresholds.
- [ ] **E10 — Optional wake phrase.** Disabled by default, local-only, visible always-listening status, independent kill switch.

## E2. Text cleanup and formatting — P1

- [ ] **E11 — Filler-word removal.** Configurable for “um,” “uh,” false starts, and repeated fragments.
- [ ] **E12 — Self-correction handling.** “Tuesday—no, Wednesday” resolves to intended text in an explicit polish mode.
- [ ] **E13 — Repetition cleanup.** Remove accidental duplicate phrase starts without damaging intentional repetition.
- [ ] **E14 — Grammar cleanup modes.** Off, conservative, and polished.
- [ ] **E15 — Tone/style modes.** Verbatim, casual, concise, professional, document, code prompt, creator voice.
- [ ] **E16 — Paragraph and list detection.** Spoken intent can structure bullets/numbered lists.
- [ ] **E17 — Spoken formatting commands.** New paragraph, new line, bullet, heading, quote, code block.
- [ ] **E18 — Smart punctuation controls.** Automatic, spoken-only, mixed, and profile-specific.
- [ ] **E19 — Profanity behavior.** Preserve by default with optional local filtering and custom terms.
- [ ] **E20 — Custom polish rules.** User-authored instructions and before/after examples.
- [ ] **E21 — Voice-proposed setting rules.** “Never use exclamation marks” produces a review card; Apply required.
- [ ] **E22 — Unchanged-result behavior.** Do not replace text when polish output is identical.

## E3. Target/app behavior — P1

- [ ] **E23 — Per-app formatting.** Chat, terminal, editor, browser search, documents, email, and forms.
- [ ] **E24 — URL/domain-aware profiles.** Optional browser integration for specific sites without screen scraping.
- [ ] **E25 — Plain-text versus rich-text awareness.** Choose correct snippet/output form.
- [ ] **E26 — Insertion fallback notice.** If direct insertion fails, copy safely and explain the manual paste path.
- [ ] **E27 — Replace-selection option.** Explicit behavior with original text preserved for undo.
- [ ] **E28 — Optional “press Enter” command.** Disabled by default, exact end-of-utterance match, per-app allowlist, first-use confirmation, and never enabled for shell/editor execution surfaces.
- [ ] **E29 — Elevated-app compatibility guidance.** Detect integrity mismatch and explain rather than failing silently.
- [ ] **E30 — Compatibility profiles.** VS Code/Cursor, terminals, Opera/Edge, Discord, Office, Obsidian, Linear, GitHub, and common Electron apps.

---

# F. Corrections, vocabulary, alternatives, and personalization

## F1. Popular dictionary features — P1

- [x] **F01 — Local correction mappings.** Wrong phrase → intended output.
- [x] **F02 — Personal vocabulary promotion.** Intended correction joins vocabulary.
- [ ] **F03 — Searchable correction table.** Filter, sort, edit, duplicate, remove.
- [ ] **F04 — Import/export.** JSON/CSV preview, duplicate detection, and safe merge.
- [ ] **F05 — Profile/language scopes.** One correction can apply globally, per app, per project, or per language.
- [ ] **F06 — Usage and success counts.** Metadata only; no raw transcript history required.
- [ ] **F07 — Suggested correction capture.** “Remember that X means Y” creates a review card.
- [ ] **F08 — Pronunciation aliases.** Multiple spoken forms for one technical term.
- [ ] **F09 — Acronym policy.** Always uppercase configured acronyms.
- [ ] **F10 — Conflict detection.** Warn when vocabulary, command, snippet, and correction triggers overlap.

## F2. Distinctive correction experience — P1/P2

- [ ] **F11 — Confidence Ghosts.** Visually distinguish uncertain words while speaking.
- [ ] **F12 — Alternative Wheel.** Keyboard-first candidate chooser for uncertain phrase.
- [ ] **F13 — Apply once / remember.** Separate temporary repair from durable mapping.
- [ ] **F14 — Spell mode.** NATO alphabet and literal character entry.
- [ ] **F15 — “Correct last phrase” command.** Target only the most recent bounded insertion.
- [ ] **F16 — Project Ear candidates.** Blend recognition alternatives with known workspace terms.
- [ ] **F17 — Correction regression fixtures.** Saved opt-in audio/text examples with redaction and clear retention state.
- [ ] **F18 — Local adaptation report.** Show which mappings improve repeated terms without claiming model fine-tuning.

---

# G. Snippets, templates, and reusable content

## G1. Popular snippet features — P1

- [>] **G01 — Snippet data model.** Versioned local JSON, immutable name/body/description records, atomic persistence, and upsert are live; enabled/scope/source/timestamps remain.
- [ ] **G02 — Snippet Lab UI.** Add, edit, duplicate, remove, search, filter, sort.
- [ ] **G03 — Mid-sentence trigger expansion.** Whole-phrase matching with saved casing.
- [x] **G04 — Exact-utterance expansion.** `snippet <name>` resolves case-insensitively and tolerates model-added final punctuation.
- [ ] **G05 — Trigger collision checker.** Snippets, dictionary, corrections, and commands.
- [ ] **G06 — Profile/app/project scopes.** Personal trigger priority over imported/shared packs.
- [ ] **G07 — JSON/CSV bulk import preview.** Invalid/duplicate counts before Apply.
- [ ] **G08 — Export and backup.** Human-readable and machine-readable formats.
- [ ] **G09 — Plain/rich text variants.** Plain fallback for terminals and code editors.
- [x] **G10 — Safe limits.** Names and bodies are bounded; snippet expansion is exact text insertion with no executable behavior.

## G2. Improvements beyond common competitors — P1/P2

- [ ] **G11 — Dynamic variables.** Date, time, active profile, prompted slots; clipboard only when explicitly enabled.
- [ ] **G12 — Cursor placement marker.** Insert snippet and place caret at a declared safe location through editor bridge.
- [ ] **G13 — Multi-slot prompted snippets.** Ask short follow-up questions and preview the assembled result.
- [>] **G14 — Coding snippet pack.** Python entry point, TODO, and Markdown fence starters are live; broader language packs remain.
- [>] **G15 — AI prompt pack.** The implementation-brief template is live; bug/test/review/commit/PR templates remain.
- [ ] **G16 — Creator pack.** Stream title ideas, topic card, sponsor read, clip note, project update.
- [ ] **G17 — Shared/importable packs.** Signed/local packages rather than mandatory cloud teams.
- [ ] **G18 — Snippet analytics.** Local trigger frequency and estimated time saved.

---

# H. Profiles, modes, and context awareness

## H1. Popular mode features — P1

- [ ] **H01 — Distinct Dictate mode.** No AI and no side-effect commands.
- [ ] **H02 — Command mode.** Separate hotkey and unmistakable visual state.
- [ ] **H03 — Code mode.** Deterministic code formatting/allowlisted editor actions.
- [ ] **H04 — Polish mode.** Conservative AI cleanup with preview policy.
- [ ] **H05 — Prompt mode.** Compile/stage prompts without automatic send.
- [ ] **H06 — Assistant mode.** Ask local AI and review result before insertion.
- [ ] **H07 — Translation mode.** Source/target language and preview.
- [ ] **H08 — Verbatim mode.** Minimal normalization for quotes, code, and exact wording.
- [ ] **H09 — Custom modes.** User instructions, provider/model, examples, context toggles, and output target.
- [ ] **H10 — Mode shortcut assignment.** Keyboard/mouse bindings and collision validation.
- [ ] **H11 — Automatic app-mode rules.** Executable/title/domain matching with visible resolved mode.
- [ ] **H12 — Manual override lock.** Temporarily pin one mode regardless of app.

## H2. Context Lenses — P1

- [x] **H13 — Context broker and typed source contract.** Captures now carry lens identity, target HWND, capture time, private sensitivity, limits, truncation state, source provenance, and blocked reason.
- [x] **H14 — Selected Text Lens.** Exact `capture selection` uses bounded UI Automation selection reads, rejects password/unavailable controls, and never touches the clipboard.
- [ ] **H15 — Clipboard Lens.** Off by default; visible age/type/size and explicit inclusion.
- [ ] **H16 — Active App Lens.** Executable and title metadata, not arbitrary screen content.
- [ ] **H17 — Browser URL Lens.** Extension-provided domain/page metadata; no hidden page scrape.
- [ ] **H18 — Workspace Names Lens.** Files/folders/symbol vocabulary only.
- [ ] **H19 — Active File Lens.** Path/language first; body only with separate approval.
- [ ] **H20 — Git Diff Lens.** Read-only bounded diff with secret redaction and preview.
- [ ] **H21 — Diagnostics Lens.** Structured editor diagnostics or explicitly selected terminal output.
- [ ] **H22 — Recent Dictation Lens.** Only when private history is enabled and selected.
- [ ] **H23 — Creator State Lens.** Current project/topic/stream metadata from allowlisted local source.
- [ ] **H24 — Context chips UI.** Off, available, included, truncated, blocked.
- [x] **H25 — Freeze context at activation.** Foreground identity is checked before and after UIA capture; a focus change blocks and discards the result.
- [ ] **H26 — Redaction preview.** Secrets/patterns removed before any provider request.
- [ ] **H27 — Per-mode defaults.** Built-ins remain conservative; custom modes explicitly choose lenses.

---

# I. Coding and editor integration

## I1. Coding dictation — P1

- [x] **I01 — Code profile policy.** Code mode disables prose continuation, inferred final periods, and trailing prose spacing without changing prose profiles.
- [x] **I02 — Identifier formatter.** Exact spoken commands now deterministically insert snake, camel, Pascal, constant, or kebab identifiers.
- [ ] **I03 — Acronym/digit rules.** HTTP, GPU, SHA256, Python3, Win32, etc.
- [ ] **I04 — Delimiters.** Parentheses, brackets, braces, quotes, backticks, angle brackets.
- [ ] **I05 — Operators.** Assignment, comparison, arrows, logical operators, pipes, path separators.
- [ ] **I06 — Indentation/newline commands.** Editor-scoped and exact-match only.
- [ ] **I07 — Undo/redo/save/comment/format.** Small per-editor allowlist.
- [ ] **I08 — Literal command escape.** Dictate command-like words without activation.
- [ ] **I09 — Code-mode cheat sheet.** Searchable and voice-openable.
- [ ] **I10 — Per-language spoken forms.** Python, JS/TS, HTML/CSS, JSON/YAML, SQL, shell.

## I2. Project Ear / Developer Mode — P1

- [ ] **I11 — VS Code-family extension skeleton.** VS Code, Cursor, and Windsurf-compatible API surface.
- [ ] **I12 — Authenticated localhost IPC.** Session token, origin binding, version handshake, and revocation.
- [ ] **I13 — Workspace path inventory.** Memory-only file/folder names.
- [ ] **I14 — Symbol inventory.** Language-service symbols, not source bodies.
- [ ] **I15 — Phonetic matcher.** Rank ASR phrase against project names.
- [ ] **I16 — Spoken anchors.** `file`, `folder`, `function`, `class`, `test`, `branch`.
- [ ] **I17 — Candidate display.** Bubble shows resolved workspace term and alternatives.
- [ ] **I18 — Branch/workspace refresh.** Reconcile after branch switch, rename, or folder change.
- [ ] **I19 — AI-chat attachment adapter.** Explicitly stage supported file/folder mentions; no auto-send.
- [ ] **I20 — Integrated terminal continuity.** Workspace names remain available while terminal has focus.

## I3. Structural voice coding — P2/P3

- [R] **I21 — Structural target spike.** Test a minimal action + target protocol using VS Code ranges.
- [ ] **I22 — Voice bookmarks.** Mark/go/compare/clear named editor ranges.
- [ ] **I23 — Target `this`, `that`, line, selection.** Current/previous bounded targets.
- [ ] **I24 — Scope targets.** Function, class, argument, call, string, comment, statement where language service supports them.
- [ ] **I25 — Wrap/rewrap target.** Paired delimiter operations.
- [ ] **I26 — Definition/reference/hover/quick fix.** Editor-native read/navigation actions.
- [ ] **I27 — Fold/unfold and select scope.** Allowlisted structural actions.
- [ ] **I28 — Rename/extract preview.** Language-server refactor shown before Apply.
- [ ] **I29 — Optional visual token marks.** Accessibility overlay inspired by Cursorless; customizable colors/shapes/spoken names.
- [ ] **I30 — Structural action log.** Local metadata and undo route, no source-content diagnostics.

---

# J. AI transformation and agent-prompt workflows

## J1. Safe AI foundation — P1

- [>] **J01 — Provider-neutral interface.** Typed request/response/provider contracts and a strict loopback OpenAI-compatible llama.cpp adapter are live; additional adapters remain.
- [x] **J02 — Provider labels.** Preview shows `Local • qwen3-coder-local` before any result action.
- [x] **J03 — No silent fallback.** The adapter rejects every non-loopback origin and redirects; local failure fails closed with no cloud path.
- [ ] **J04 — Request cancellation.** Escape propagates through provider adapter.
- [>] **J05 — Timeouts and retry policy.** Bounded 45-second requests and immutable one-time retry drafts are live; request cancellation remains.
- [x] **J06 — Bounded context and output.** Input, output, and transport bounds are enforced with typed truncation metadata.
- [x] **J07 — AI Preview Card.** Trusted-code card shows original, instruction, lenses, result, provider, fingerprint, Stage in Review, Copy, Retry, and Cancel.
- [ ] **J08 — Selection replacement approval.** Result does not replace selection until Apply.
- [ ] **J09 — Unchanged-result detection.** Report “already good” rather than touch text.
- [ ] **J10 — Undo/recovery.** Original text retained until transaction completes.

## J2. Popular transformations — P1

- [ ] **J11 — Rewrite concise.** Selected text or dictated draft.
- [ ] **J12 — Rewrite tone.** Casual, professional, assertive, friendly, creator voice.
- [ ] **J13 — Grammar/polish.** Conservative and strong variants.
- [ ] **J14 — Summarize.** Selection, approved notes, or diff.
- [ ] **J15 — Expand outline.** Bullets to prose with preview.
- [ ] **J16 — Translate.** Explicit source/target and provider.
- [ ] **J17 — Ask question inline.** Result staged, not silently inserted/sent.
- [ ] **J18 — Custom instruction modes.** User-authored prompts with examples.
- [ ] **J19 — Voice-proposed preference.** Produce an Apply card for settings/custom rules.
- [ ] **J20 — Recall private history.** Search only when history is enabled and lens approved.

## J3. Coding-agent workflows — P1/P2

- [>] **J21 — Prompt Compiler.** `compile prompt <intent>` now produces and safely inserts a bounded deterministic implementation brief; context lenses, editable templates, and Preview Card remain.
- [x] **J22 — Explain selected error.** Exact `explain selection` sends only the staged bounded selection to verified localhost Qwen and opens the approval-gated card.
- [ ] **J23 — Draft regression tests.** From selected function/error/context.
- [ ] **J24 — Draft docstring/comment.** Preserve language/style.
- [ ] **J25 — Refactor proposal.** Selected code, behavior-preserving instruction, preview only.
- [ ] **J26 — Naming suggestions.** Workspace-aware alternatives.
- [ ] **J27 — Git diff summary.** Approved read-only diff → summary.
- [ ] **J28 — Commit message draft.** Never commits automatically.
- [ ] **J29 — PR description draft.** Never pushes/posts automatically.
- [ ] **J30 — Issue/bug report draft.** Repro, expected, actual, logs, acceptance.
- [ ] **J31 — Shell command preparation.** Syntax/explanation only; never execute.
- [ ] **J32 — Agent handoff targets.** Stage prompts for Hermes/Codex/Claude Code/Cursor without auto-send.
- [ ] **J33 — Agent response read-back.** Local TTS of approved summaries/results.
- [ ] **J34 — Test-result narrator.** Summarize real command output, clearly separate pass/fail/unknown.

---

# K. Recipe Deck and workflow automation

- [ ] **K01 — Recipe schema.** Trigger, scopes, required lenses, deterministic steps, AI step, destination, approval, timeout.
- [ ] **K02 — Recipe editor.** Add, duplicate, enable/disable, test with sample input, import/export.
- [ ] **K03 — Dry-run preview.** Show planned steps without running them.
- [ ] **K04 — Capability restrictions.** Recipes can only use registered typed operations.
- [x] **K05 — Compile coding prompt recipe.** Exact voice command → local deterministic compiler → active-target safety gate → structured brief insertion.
- [x] **K06 — Explain selection recipe.** Selected Text Lens → strict localhost provider → immutable one-time Preview Card transaction.
- [ ] **K07 — Draft bug report recipe.** Guided slots plus approved diagnostics.
- [ ] **K08 — Prepare commit recipe.** Diff lens + intent + draft.
- [ ] **K09 — Meeting-to-actions recipe.** Transcript → reviewed task suggestions.
- [ ] **K10 — Voice note to project brief.** Goal, context, constraints, next action.
- [ ] **K11 — Stream topic recipe.** Private idea card and optional public promotion.
- [ ] **K12 — Settings proposal recipe.** AI can propose; user must Apply.
- [ ] **K13 — Failure isolation.** Partial step failure never silently runs remaining side effects.
- [ ] **K14 — Recipe audit view.** Last run status/timing without sensitive payload by default.

---

# L. Private history, notes, and recovery

## L1. Popular history features — P2

- [ ] **L01 — Opt-in local transcript history.** Disabled by default.
- [ ] **L02 — Retention limits.** Count, age, and storage cap.
- [ ] **L03 — Search/filter.** Date, app/profile, model, status, and user tags.
- [ ] **L04 — Reinsert/copy.** Explicit target and clipboard-safe behavior.
- [ ] **L05 — Favorite/pin.** Protect selected items from ordinary expiry.
- [ ] **L06 — Export.** TXT/Markdown/JSON with privacy warning.
- [ ] **L07 — Clear one/range/all.** Secure and visible.
- [ ] **L08 — History recall lens.** AI search only after explicit activation.
- [ ] **L09 — Notes/voice inbox.** Capture without typing into current app.
- [ ] **L10 — Local statistics.** Words, speed, streak, corrections, latency, usage—content-free where possible.

## L2. Distinctive recovery — P2

- [ ] **L11 — Voice Time Machine.** Memory-only recent-audio ring buffer, disabled by default.
- [ ] **L12 — Visible retention state.** Bubble/tray indicates ring buffer active.
- [ ] **L13 — Recover last thought.** Stage retranscription and preview.
- [ ] **L14 — Automatic zeroing.** Timeout, lock, exit, and Clear.
- [ ] **L15 — Optional encrypted persistent audio.** Separate explicit approval and cleanup policy.
- [ ] **L16 — Thought Timeline.** Capture → provisional → stable → final → corrected → inserted metadata.
- [ ] **L17 — Crash recovery checkpoint.** Preserve only approved pending text/action state.

---

# M. File, meeting, and long-form transcription

- [ ] **M01 — Local file queue.** WAV/MP3/M4A/MP4 and supported decoded inputs.
- [ ] **M02 — Drag/drop and file picker.** No automatic directory scanning.
- [ ] **M03 — Long-form model/profile.** Independent from live dictation.
- [ ] **M04 — Timestamped transcript.** Segment and word timestamps where backend supports them.
- [ ] **M05 — Export formats.** TXT, Markdown, SRT, VTT, JSON.
- [ ] **M06 — Speaker diarization spike.** Local model, hardware fit, and consent constraints.
- [ ] **M07 — Mic + system audio meeting capture.** Explicit recording indicator and device selection.
- [ ] **M08 — Echo/duplicate-speech handling.** Validate before calling meeting capture reliable.
- [ ] **M09 — Meeting notes template.** Summary, decisions, questions, action items; preview required.
- [ ] **M10 — Chapter/topic segmentation.** Reviewable markers.
- [ ] **M11 — Translation/subtitle pipeline.** Original and translated tracks.
- [ ] **M12 — Queue pause/resume/cancel.** Durable non-duplicating jobs.
- [ ] **M13 — File privacy panel.** Source, outputs, retention, provider, and deletion controls.

---

# N. TTS, accessibility, and hands-free control

## N1. Popular accessibility controls — P2

- [ ] **N01 — Local TTS backend.** Configurable voice/rate/volume.
- [ ] **N02 — Read selected text.** Explicit selection capture.
- [ ] **N03 — Read AI preview/result.** Never read hidden private context unless requested.
- [ ] **N04 — Read last insertion.** Bounded current-session content.
- [ ] **N05 — Escape interrupts speech.** Immediate and universal.
- [ ] **N06 — Walkie-talkie interaction.** Hold-to-talk and release-to-submit only on approved AI chat surface.
- [ ] **N07 — Mouse grid spike.** Optional Windows accessibility navigation, separate from ordinary dictation.
- [ ] **N08 — Keyboard command allowlist.** Tab, arrows, escape, undo, save, etc.; exact mode only.
- [ ] **N09 — Nonverbal noise commands.** Optional trained pop/hiss controls; never consequential approval.
- [R] **N10 — Eye-tracking adapter.** Optional future Talon/Tobii integration; no core dependency.
- [ ] **N11 — Large-text/high-contrast accessibility preset.** Bubble/control/settings.
- [ ] **N12 — Screen-reader labels and keyboard navigation.** Full settings and preview-card usability.
- [ ] **N13 — Reduced-motion and sound-only modes.** User-selectable feedback channels.
- [ ] **N14 — Fatigue metrics.** Optional local correction/repetition/time data, no transcript required.

---

# O. Creator, OBS, and Stream Deck features

## O1. OBS/public projection — P2

- [ ] **O01 — Separate localhost Browser Source.** Public projection distinct from private bubble.
- [ ] **O02 — Allowlisted projection schema.** Final caption, topic, project, public status, promoted idea only.
- [ ] **O03 — Private-field denial tests.** Clipboard, selections, paths, diagnostics, prompts, and history can never project.
- [ ] **O04 — Caption themes.** Minimal, Glitch Factor, high contrast, subtitles, and code-talk layouts.
- [ ] **O05 — Caption timing/fade controls.** Duration, permanent-until-cleared, line limits.
- [ ] **O06 — Optional translated captions.** Explicit provider and language labels.
- [ ] **O07 — Manual clear/freeze.** Immediate local control.
- [ ] **O08 — Public AI work status.** BUILDING/TESTING/REVIEWING only; no private details.
- [ ] **O09 — Topic/idea cards.** Explicit promotion from private queue.
- [ ] **O10 — OBS WebSocket health.** Read-only state and bounded source controls when configured.

## O2. Stream Deck/control surfaces — P2

- [ ] **O11 — Stream Deck plugin skeleton.** Supported SDK manifest/actions/property inspector.
- [ ] **O12 — Start/Stop/Push-to-Talk actions.** Typed local commands.
- [ ] **O13 — Cancel and Recover Last Thought.** Clear visible state.
- [ ] **O14 — Profile/mode/recipe selection.** Dynamic key title/icon.
- [ ] **O15 — READY/LISTENING/AI/ERROR feedback.** Hardware state mirrors effective state.
- [ ] **O16 — Clear Public Caption action.** Public surface only.
- [ ] **O17 — Stream Topic Catcher.** Private capture and optional reviewed promotion.
- [ ] **O18 — Razer/other trigger adapter.** Single-event only; no turbo/repeat/macro loops.

---

# P. Settings, onboarding, diagnostics, and UX parity

- [ ] **P01 — Search all settings.** Label, description, guidance, key, and effect.
- [ ] **P02 — Basic/Advanced filters.** Preserve all controls while reducing clutter.
- [ ] **P03 — Per-setting reset.** Reset one value, section, profile, or all.
- [ ] **P04 — Import/export settings.** Preview changes and exclude secrets/private history by default.
- [ ] **P05 — Settings diff.** Show current versus proposed values before Apply.
- [ ] **P06 — Voice settings proposals.** Apply confirmation required.
- [ ] **P07 — First-run wizard.** Mic, hotkey, local model, GPU fit, insertion sandbox, tray/startup.
- [ ] **P08 — Compatibility test box.** App-owned safe text field for insertion behavior.
- [ ] **P09 — Diagnostics dashboard.** Effective model/device/profile/mode/hotkey/mic/target/plugin/watchdog.
- [ ] **P10 — Health export.** Transcript-free support bundle.
- [ ] **P11 — Update notification.** No forced update; release notes and rollback.
- [ ] **P12 — Feature discovery.** Searchable cheat sheets, example phrases, and contextual tips.
- [ ] **P13 — Keyboard-first UI.** Every dialog operable without mouse.
- [ ] **P14 — Native title/theme consistency.** All decorated windows match theme.
- [ ] **P15 — Error recovery cards.** Blocker, verified state, and one best next step.

---

# Q. Privacy, security, and approval boundaries

- [ ] **Q01 — Privacy dashboard.** Audio, transcript, history, context, provider, projection, and retention state.
- [ ] **Q02 — Local/cloud provider separation.** Distinct labels and settings.
- [ ] **Q03 — Secret redaction rules.** Configurable patterns plus common token/key forms.
- [ ] **Q04 — Context provenance.** Every AI request records source types/timing without payload by default.
- [ ] **Q05 — Approval transaction model.** Exact target, payload hash, provider/action, expiry, and one-time Apply.
- [ ] **Q06 — Replay/duplicate prevention.** AI/actions cannot complete twice after timeout/retry.
- [ ] **Q07 — Password and sensitive-control blocking.** Preserve fail-closed behavior across new modes.
- [ ] **Q08 — Plugin trust display.** Origin, capabilities, enabled state, load error.
- [ ] **Q09 — Narrow integration APIs.** No generic shell, arbitrary key sequence, or arbitrary editor command endpoint.
- [ ] **Q10 — Public projection isolation.** Separate process/schema tests.
- [ ] **Q11 — Clear data controls.** Vocabulary, corrections, snippets, history, audio, caches, benchmark fixtures.
- [ ] **Q12 — Backup encryption.** Optional user-controlled encrypted personal-data export.
- [ ] **Q13 — Privacy-safe crash reports.** No transcript/audio/context payload.
- [ ] **Q14 — Network-off mode.** Enforce no provider/network access while retaining local features.

---

# R. Open-source, plugin, CLI, and integration platform

- [ ] **R01 — Stable plugin API version.** Settings, profiles, deterministic commands, recognition backends, recipes, output adapters.
- [ ] **R02 — Capability manifest.** Plugins declare audio/context/network/filesystem/action needs.
- [ ] **R03 — Plugin enable/disable and failure isolation.** One plugin cannot stop dictation startup.
- [ ] **R04 — Plugin development template.** Example and tests.
- [ ] **R05 — CLI remote control.** Status, toggle, start, stop, cancel, profile/mode, health—localhost/user-only.
- [ ] **R06 — Single-instance IPC.** Commands reach the existing watched process without duplicate app instances.
- [ ] **R07 — Deep-link protocol.** Narrow typed actions with confirmation where needed.
- [ ] **R08 — Local API documentation.** Authentication, schemas, examples, and no arbitrary execution.
- [ ] **R09 — Importable community packs.** Profiles, vocabularies, snippets, recipes, and visual themes.
- [ ] **R10 — Pack signatures/provenance.** Show source and exact capabilities/content before import.
- [ ] **R11 — Windows packaging.** Signed installer, per-user startup, uninstaller, data-preservation choices.
- [ ] **R12 — Update/rollback channels.** Stable and experimental with explicit opt-in.

---

# S. Reliability, testing, and release gates

- [ ] **S01 — Frozen rapid-speech fixture set.** Technical terms, short pauses, profanity, punctuation, final words.
- [ ] **S02 — Model/backend comparison harness.** Identical audio/settings and report.
- [ ] **S03 — Final-word regression suite.** Never trade ending reliability for marginal preview speed silently.
- [ ] **S04 — Insertion compatibility suite.** Win32 ABI, focus, clipboard, selection, elevated-app rejection.
- [ ] **S05 — No-activate window suite.** Main control, bubble, preview cards, alternatives.
- [ ] **S06 — Context identity tests.** Window changes cannot swap captured source.
- [ ] **S07 — Approval/replay tests.** Cancel, timeout, retry, duplicate, stale Apply.
- [ ] **S08 — Privacy projection tests.** Private fields cannot reach OBS/Stream Deck/logs.
- [ ] **S09 — GPU OOM/fallback tests.** No crash loop; honest degraded status.
- [ ] **S10 — Watchdog/single-instance tests.** Crash, restart, sign-in, duplicate prevention.
- [ ] **S11 — Long-session soak.** Dictation, model residency, memory growth, GPU coexistence, OBS coexistence.
- [ ] **S12 — Accessibility acceptance.** Keyboard-only, screen reader, high contrast, reduced motion.
- [ ] **S13 — Real-user coding acceptance script.** VS Code, terminal, agent prompt, correction, undo.
- [ ] **S14 — Release checklist.** Build, focused tests, smoke, startup, tray, health, rollback, artifacts.
- [ ] **S15 — Drew live acceptance.** Real microphone and real target apps are the final gate.

---

# T. Competitor/popular-feature coverage map

| Popular capability | Seen in / inspired by | GlitchScribe tasks |
|---|---|---|
| Cross-app local dictation | Handy, VoiceInk, VS Code Speech | A01–A09, E23–E30 |
| Push-to-talk / walkie-talkie | Handy, VS Code Speech | E01–E05, N06 |
| Auto punctuation/capitalization | Windows Voice Access, modern dictation apps | E18, profile policies |
| Filler/repetition cleanup | Wispr Flow, Aqua-like AI dictation | E11–E15 |
| Personal dictionary/replacements | Wispr Flow, VoiceInk | F01–F10 |
| Snippets/templates/import | Wispr Flow | G01–G18 |
| App-aware modes | VoiceInk, Superwhisper | H01–H12 |
| Selected-text transformation | Wispr Flow, Superwhisper | H14, J07–J18 |
| Application/clipboard context | Superwhisper | H13–H27 |
| Custom AI instructions/examples | Superwhisper, VoiceInk | H09, J18 |
| Voice-proposed settings | Wispr Flow | E21, J19, P06 |
| Cancel/undo/unchanged handling | Wispr Flow | E04, J04, J08–J10 |
| Private history and recall | Wispr Flow, Handy | L01–L10, J20 |
| Multiple local models | Handy, VoiceInk | D01–D22 |
| Parakeet alternative | Handy, VoiceInk | D14–D15 |
| Multilingual/translation | VS Code Speech, Parakeet, AI dictation tools | D23–D28, H07, J16 |
| IDE workspace filenames/symbols | Voibe Developer Mode | I11–I20 |
| Structural code targeting | Cursorless, Serenade | I21–I30 |
| Voice chat and TTS | VS Code Speech, VoiceInk assistant | J17, N01–N05 |
| Wake phrase | VS Code Speech | E10 |
| Noise/eye accessibility | Talon | N09–N10 |
| File/meeting transcription | Handy ecosystem, modern transcription apps | M01–M13 |
| Stats/time saved | Wispr Flow and productivity dictation tools | L10, F18, G18, N14 |
| CLI/remote control | Handy | R05–R08 |
| OBS captions/public overlay | OBS ecosystem | O01–O10 |
| Stream Deck controls/feedback | Stream Deck SDK ecosystem | O11–O18 |
| Visual customization | GlitchScribe differentiator | C01–C24 |
| Explicit context/privacy controls | GlitchScribe differentiator | H13–H27, Q01–Q14 |
| Prompt Compiler/Recipe Deck | GlitchScribe differentiator | J21, K01–K14 |
| Confidence Ghosts/Alternative Wheel | GlitchScribe differentiator | F11–F17, C16 |
| Voice Time Machine | GlitchScribe differentiator | L11–L17 |
| Creator project/topic capture | GlitchScribe + Glitch Factor ecosystem | O08–O09, O17, K11 |

---

# U. Immediate implementation sequence

1. [ ] Finish Bubble Design Lab schema/config/runtime wiring from the already-green renderer contract.
2. [ ] Run focused unit tests and hidden no-activate visual smoke.
3. [ ] Restart the managed GlitchScribe instance and verify tray/watchdog/runtime health.
4. [ ] Extract per-GPU inventory and explicit device selection without changing the live Qwen allocation.
5. [x] Add the real Code profile and identifier formatter. Identifier grammar and Code-profile spacing/continuation policy are live.
6. [x] Add local snippet storage and the first Prompt Compiler template.
7. [x] Add Selected Text as the first Context Lens.
8. [x] Add a localhost-only AI provider and Preview Card for `Explain selection`.
9. [x] Build the minimal VS Code Project Ear extension. Authenticated loopback IPC, atomic per-process rendezvous, memory-only bounded workspace-name/relative-path inventory, debounced metadata sync, status commands, VSIX packaging, and VS Code/Cursor installs are verified; source bodies and editor mutations remain excluded.
10. [ ] Continue pulling the next highest-impact slice into the five-item active queue.
