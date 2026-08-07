# GlitchScribe Innovation Catalog

**Date:** 2026-08-02  
**Purpose:** Source-grounded feature research and implementation handoff for turning GlitchScribe into a private voice operating layer for coding, AI, creator workflows, and everyday text work.

## Decision

GlitchScribe should not compete as a generic “hold a hotkey and paste a Whisper transcript” utility. Its defensible product shape is a **local-first voice workflow operating layer** with five cooperating systems:

1. a reliable dictation core;
2. explicit context lenses;
3. deterministic command and coding grammars;
4. approval-gated AI transformations;
5. private projections and physical controls for creator workflows.

The goal is to integrate every high-value feature that fits those systems, while rejecting silent context capture, unconstrained automation, and features that weaken final-word reliability.

## What current products prove

Wispr Flow demonstrates that a separate command hotkey can transform selected text, cancel with Escape, preserve undo, propose settings changes for explicit approval, and avoid replacing text when the result is unchanged.[1] Its snippet system demonstrates phrase-triggered blocks, search, import previews, collision concerns, and deterministic saved casing.[2]

Superwhisper demonstrates user-authored modes with separately configurable application, selected-text, and clipboard context.[3] Its troubleshooting documentation also exposes an important failure mode: context captured at the wrong time can come from the wrong window, so GlitchScribe must freeze and display context identity at activation rather than resolving it later.[4]

Cursorless demonstrates the power of an action-plus-target grammar, visual token marks, previous-target references, syntactic scopes, paired-delimiter operations, and editor-native definition/reference/quick-fix actions.[5] GlitchScribe should adopt the bounded interaction concepts, not attempt immediate feature parity.

VS Code Speech demonstrates local editor dictation, hold-to-talk, voice chat, TTS read-back, and integration with editor, source-control, and review input surfaces.[6] Voibe demonstrates a local IDE bridge that contributes workspace paths and symbols as vocabulary without reading file contents, plus explicit spoken `file` and `folder` anchors.[7]

Handy demonstrates a forkable offline architecture, swappable Whisper/Parakeet backends, separate post-processing activation, cancellation, transcript history, and remote-control flags.[8] VoiceInk demonstrates app-aware modes, personal replacements, local models, optional AI enhancement, and a selected-text library boundary.[9]

Talon demonstrates that voice accessibility can combine speech, nonverbal noise recognition, and optional eye tracking.[10] Stream Deck exposes action events and visual hardware feedback,[11] while OBS Browser Source can render custom HTML layouts directly inside OBS.[12] These are supported integration surfaces for an optional creator/control layer, not reasons to automate arbitrary desktop input.

NVIDIA’s Parakeet TDT 0.6B v3 model card describes automatic punctuation/capitalization, timestamps, 25-language support, and high-throughput ASR, but its stated hardware compatibility list does not include Turing; RTX 2070 support therefore remains an experiment rather than an assumption.[13]

## Ranked original feature system

### Tier A — Build into the core

#### 1. Context Lenses

A row of explicit, inspectable context chips for:

- Selected Text
- Clipboard
- Active Application
- Active Window Title
- Workspace Names
- Active File
- Git Diff
- Terminal Diagnostics
- Recent Dictation
- Creator/Stream State

Each lens shows **off / available / included / truncated / blocked**. Context identity is frozen when the special mode begins. Clipboard, selection, file contents, and history are never silently included.

**Why it matters:** this turns vague “context awareness” into a privacy boundary the user can understand.

**Acceptance gates:**

- Context is captured once from the original target.
- A preview names every included source and character/token limit.
- Password and unsupported controls fail closed.
- Clipboard content and formats are restored.
- Provider calls contain only approved lenses.

#### 2. Project Ear

A local workspace vocabulary service supplied by a VS Code-family extension. It indexes only:

- file and folder names;
- language IDs;
- symbols exposed by the editor/language service;
- package/dependency names;
- test names and task labels;
- git branch name when enabled.

It does not read file bodies for vocabulary matching unless a separate Context Lens is approved. Spoken anchors such as `file`, `folder`, `function`, `class`, and `test` narrow candidate resolution.

**Unique extension:** show the top matched workspace term in the bubble while speaking, with a one-keystroke alternative chooser.

#### 3. Code Lens

A deterministic Code profile that supports:

- snake_case, camelCase, PascalCase, CONSTANT_CASE, and kebab-case;
- paired delimiters and rewrap;
- common operators and language punctuation;
- indent, outdent, newline, comment, save, undo, redo, format;
- literal mode for phrases that resemble commands;
- profile-scoped spoken forms;
- no prose continuation, inferred period, or trailing-space behavior unless explicitly enabled.

Code Lens inserts text or invokes a small allowlist of editor actions. It never executes generated code or shell commands.

#### 4. Confidence Ghosts

Use Faster-Whisper word probabilities and agreement between provisional/final passes to style uncertainty in the bubble:

- high confidence: normal text;
- medium confidence: accent underline or softer color;
- low confidence: visibly “ghosted” token;
- changed provisional token: brief revision indicator;
- final-word risk: tail warning before commit.

A repair hotkey opens alternatives for the uncertain token or phrase instead of forcing a complete re-dictation.

**Privacy:** confidence metadata is transient; no transcript is added to diagnostics.

#### 5. Voice Time Machine

An opt-in, bounded ring buffer that can recover the most recent failed thought without permanent recording.

- Default: disabled.
- User-selectable duration: 15–120 seconds.
- Memory-only by default.
- Visible indicator whenever active.
- `Recover last thought` stages audio for retranscription.
- Auto-zeroes on timeout, lock, app exit, or explicit clear.
- Persistent audio requires a separate storage/retention approval.

#### 6. Dual-Lane Recognition

Allow separate models and settings for:

- provisional live text;
- authoritative final text;
- offline file transcription.

The fast lane optimizes responsiveness. The final lane optimizes technical vocabulary and sentence endings. A candidate model is promoted only after identical fixture and live tests.

### Tier B — Biggest workflow reduction

#### 7. Prompt Compiler

Convert rambling spoken intent into a structured agent brief with:

- goal;
- relevant files/components;
- verified context;
- constraints and non-goals;
- required behavior;
- acceptance tests;
- risky actions requiring approval;
- unresolved questions;
- desired output.

The raw speech remains editable. The compiled brief appears in an AI Preview Card and is inserted or copied only after approval. Sending remains a separate action.

#### 8. AI Preview Cards

A non-activating review surface containing:

- mode and provider;
- original selected text or dictated instruction;
- included Context Lenses;
- proposed result;
- latency and truncation state;
- Apply, Copy, Retry, Cancel;
- a guaranteed undo route.

If output is unchanged, GlitchScribe reports that instead of replacing text. Escape cancels processing.

#### 9. Recipe Deck

A local, editable workflow library. Each recipe declares:

- spoken trigger;
- allowed profiles/apps;
- required context lenses;
- deterministic preprocessing;
- optional AI instruction;
- output destination;
- approval requirements;
- timeout and fallback.

Initial recipes:

- Compile coding-agent prompt
- Explain selected error
- Draft tests for selection
- Draft docstring/comment
- Prepare commit message from approved diff
- Prepare PR description
- Turn voice note into TODOs
- Draft bug report with repro/expected/actual
- Summarize selected log
- Rewrite selected prose
- Translate selection
- Prepare shell command without running it
- Capture stream topic
- Turn discussion into project brief

#### 10. Local Provider Router

A provider-neutral interface with explicit labels:

- deterministic/no-AI;
- configured localhost OpenAI-compatible endpoint;
- optional local Ollama/llama.cpp adapter;
- optional cloud providers only after separate opt-in.

Routing is recipe-based, never silent. Local provider failure does not fall through to cloud automatically.

#### 11. Voice Bookmarks

Temporary editor landmarks:

- `mark alpha` stores current selection/range;
- `go alpha` returns to it;
- `compare alpha beta` stages both ranges as context;
- `clear marks` removes them.

Bookmarks live only for the current workspace/session unless the user explicitly saves them.

#### 12. Error Lens

A VS Code/terminal integration that collects approved diagnostics and lets Drew say:

- `explain this error`;
- `make a debugging checklist`;
- `find likely file`;
- `draft a regression test`;
- `prepare a fix prompt`.

The first version operates on selected text. The editor bridge later supplies structured diagnostics.

### Tier C — Visual and interaction polish

#### 13. Bubble Design Lab

Controls for font family, weight, text color mode, visual preset, corner radius, border width, dimensions, opacity, character capacity, and position. Initial presets:

- Minimal
- Glitch Glass
- Neon Edge
- High Contrast

Later options include wrapped/one-line layout, state-label visibility, reduced motion, audio-reactive edge, saved presets, and per-profile appearance.

#### 14. Semantic Bubble States

Distinct but theme-compatible visuals for:

- READY
- LISTENING
- LIVE
- FINALIZING
- COMMAND
- AI PROCESSING
- REVIEW REQUIRED
- TARGET BLOCKED
- DEGRADED CPU FALLBACK

These make mode boundaries visible without stealing focus.

#### 15. Alternative Wheel

A keyboard-first correction card for:

- model alternatives;
- Project Ear candidates;
- known correction mappings;
- spelled replacement;
- add-to-vocabulary;
- apply-once versus remember.

No mouse should be required, though clicking remains available.

#### 16. Thought Timeline

A local UI showing the current utterance lifecycle only:

`capture → provisional → stable → final → corrected → inserted`

It displays timing and confidence without logging transcript content. An opt-in private history later adds recoverable text.

### Tier D — Creator and physical-control layer

#### 17. Creator Projection

A localhost Browser Source distinct from the private desktop bubble. It receives only explicitly allowlisted fields:

- finalized captions;
- current topic;
- current project;
- public AI status such as `BUILDING` or `TESTING`;
- manually promoted idea cards.

Private context, clipboard, selections, paths, diagnostics, and AI prompts never enter this projection.

#### 18. Stream Topic Catcher

A separate hotkey/recipe captures a spoken idea into a local queue with:

- title;
- one-sentence summary;
- project association;
- possible next action;
- public/private flag.

Nothing is posted externally. Approved items can later feed GlitchFeed’s project network.

#### 19. Stream Deck Plugin

Optional controls:

- Start/Stop Dictation
- Push-to-Talk
- Cancel
- Switch Profile
- Select Recipe
- Recover Last Thought
- Read Back
- Clear Public Caption

Keys display READY/LISTENING/AI/ERROR state using supported hardware feedback.[11]

#### 20. OBS Caption and Status Themes

Dedicated public themes that can differ from private desktop themes. Browser Source is the preferred surface because it supports custom HTML layout without modifying OBS itself.[12]

### Tier E — Personal productivity and accessibility

#### 21. Read-Back Loop

Interruptible local TTS for:

- selected text;
- AI preview result;
- current error explanation;
- git-diff summary;
- test result summary;
- last inserted dictation.

Escape always stops speech. Provider/model selection and voice are locally configurable.

#### 22. Voice Inbox

A local capture mode for thoughts that should not be inserted into the active application. Entries can be reviewed and converted into:

- TODO;
- project idea;
- coding brief;
- note;
- reminder draft;
- stream topic.

External task/calendar creation remains separately approval-gated.

#### 23. Nonverbal Micro-Commands

Optional, individually trained sounds for high-frequency control inspired by Talon’s noise-recognition surface:[10]

- pop: stop/cancel;
- hiss: hold scroll or navigation modifier;
- click: confirm a safe UI selection.

Disabled by default; never used for consequential approval.

#### 24. Fatigue and Flow Metrics

Local-only measurements:

- words dictated;
- time saved estimate;
- correction rate;
- re-dictation rate;
- average stop-to-text latency;
- command success rate;
- model/profile comparison.

Raw transcript content is unnecessary. Metrics must be optional and clearable.

#### 25. Onboarding and Compatibility Lab

A wizard tests:

- microphone and level;
- push-to-talk and toggle hotkeys;
- no-activate bubble behavior;
- harmless insertion into a GlitchScribe-owned test box;
- focused-target safety;
- model/GPU fit;
- application profile matching;
- local provider connectivity;
- OBS/Stream Deck adapters when enabled.

## Integration architecture

```text
Microphone
  → capture/VAD
  → Recognition Router
      → fast provisional backend
      → authoritative final backend
  → Confidence/Correction Layer
  → Mode Router
      → Dictate
      → Deterministic Command / Code Lens
      → Prompt Compiler / Recipe Deck
  → Context Lens Broker
      → selected text
      → clipboard
      → active app
      → VS Code Project Ear
      → git/diagnostics
      → creator state
  → Preview + Approval Boundary
  → Output Adapters
      → Unicode SendInput
      → clipboard-preserving fallback
      → VS Code extension
      → local AI provider
      → private history
      → public OBS projection
      → Stream Deck feedback
      → local TTS
```

### Required internal modules

- `drew_local_voice/context/` — typed context sources, capture identity, truncation, redaction.
- `drew_local_voice/recognition/` — backend protocol, Faster-Whisper adapter, future Parakeet adapter, per-GPU routing.
- `drew_local_voice/coding/` — identifier formatter, deterministic grammar, workspace vocabulary protocol.
- `drew_local_voice/ai/` — provider protocol, prompt compiler, recipes, result contract.
- `drew_local_voice/review/` — preview card state, cancellation, apply/undo.
- `drew_local_voice/snippets.py` — local triggers, expansion, scopes, variables, collisions.
- `drew_local_voice/history/` — opt-in text/audio retention and secure clearing.
- `drew_local_voice/integrations/vscode/` — narrow local bridge; no arbitrary editor command execution.
- `drew_local_voice/integrations/obs/` — public allowlisted projection.
- `drew_local_voice/integrations/streamdeck/` — typed actions and state feedback.
- `drew_local_voice/tts/` — interruptible local read-back.

## Implementation order

### Milestone 1 — Complete current visual foundation

Finish Bubble Design Lab persistence and live application. Add semantic mode style hooks but do not animate yet.

**Gate:** settings persist, apply without restart, hidden-window render smoke passes, no-activate/focus behavior is unchanged.

### Milestone 2 — Resource and recognition router

Replace GPU-0-only logic with a per-device inventory and explicit selection. Extract a speech-backend protocol. Keep `distil-large-v3.5` as control and benchmark `turbo`; spike Parakeet only after RTX 2070 compatibility is proved.

**Gate:** runtime names actual device/model/fallback reason; no live coding-LLM allocation is modified; fixture results and VRAM are recorded.

### Milestone 3 — Code Lens + Project Ear protocol

Implement identifier grammar and Code profile behavior, then a minimal VS Code extension that supplies workspace names over authenticated localhost IPC.

**Gate:** names resolve locally, file contents are not sent, ordinary prose is unchanged, and no arbitrary editor command surface exists.

### Milestone 4 — Snippets + Recipe Deck

Implement local snippet CRUD, collision checks, profile scopes, variables, import preview, and initial deterministic recipes.

**Gate:** expansion is text-only, clipboard-preserving, searchable, exportable, and cannot execute terminal content.

### Milestone 5 — Context Lenses + AI Preview Card

Begin with selected text and explicitly configured localhost AI. Add cancel, unchanged-result handling, Apply/Copy, undo, provider label, and context preview.

**Gate:** no automatic send, no silent cloud fallback, no selection replacement without Apply, and original text is recoverable.

### Milestone 6 — Confidence repair + private recovery

Expose confidence styling and an alternatives card. Add opt-in bounded text history, then a memory-only Voice Time Machine.

**Gate:** diagnostics remain transcript-free; retention is visible, bounded, and clearable.

### Milestone 7 — Creator and control adapters

Add allowlisted OBS Browser Source output, topic capture, and optional Stream Deck actions.

**Gate:** private context cannot cross the public projection; physical actions map only to typed GlitchScribe operations.

### Milestone 8 — TTS and editor structural actions

Add local read-back and a reviewed subset of editor-native diagnostics/navigation/refactor actions.

**Gate:** Escape stops TTS; editor actions are allowlisted and target-bound; generated shell/code is never automatically executed.

## Explicitly rejected or postponed

- Always-on wake-word listening by default.
- Silent application-window, clipboard, selection, or file-content capture.
- Automatically pressing Enter after AI prompts.
- Arbitrary shell, keyboard macro, or desktop automation access from free-form speech.
- Sending messages, commits, PRs, tickets, calendar events, or stream updates without explicit approval.
- Full Cursorless parity before a minimal VS Code bridge proves structural targeting.
- Retaining raw audio or transcripts by default.
- Automatically evicting or rebalancing Drew’s live coding LLM to fit a speech model.
- Treating model popularity, parameter count, or release date as evidence of better live dictation.

## Research limitations

- Official and repository sources were prioritized for feature and architecture claims.
- Publicly indexed Reddit results were used only to identify vocabulary and pain points; Reddit Data API credentials are unavailable in this profile, so comment-level coverage is incomplete.
- A bounded crawler process was terminated during a chat interruption before producing a dossier; no claims in this catalog depend on that incomplete run.
- Product marketing claims, especially accuracy and privacy statements, are treated as candidate behavior to verify rather than guarantees.
- Parakeet performance and RTX 2070 compatibility remain unverified on this workstation.

## Sources

[1] https://docs.wisprflow.ai/articles/4816967992-how-to-use-command-mode
[2] https://docs.wisprflow.ai/articles/5784437944-create-and-use-snippets
[3] https://superwhisper.com/docs/modes/custom
[4] https://superwhisper.com/docs/common-issues/context
[5] https://www.cursorless.org/docs
[6] https://code.visualstudio.com/docs/configure/accessibility/voice
[7] https://www.getvoibe.com/help/developer-mode
[8] https://github.com/cjpais/Handy
[9] https://github.com/Beingpax/VoiceInk
[10] https://talonvoice.com/docs
[11] https://docs.elgato.com/streamdeck/sdk/guides/actions
[12] https://obsproject.com/kb/browser-source
[13] https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3
