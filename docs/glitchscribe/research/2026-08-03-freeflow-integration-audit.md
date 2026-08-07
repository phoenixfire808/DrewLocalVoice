# FreeFlow → GlitchScribe Integration Audit

**Audited source:** [`zachlatta/freeflow`](https://github.com/zachlatta/freeflow) at commit `e63a232d088528bf86a8b28ea18ab7916ef84895`  
**Audit date:** 2026-08-03  
**License:** MIT, Copyright © 2026 Zach Latta  
**Integration rule:** Keep GlitchScribe’s Windows-native, local-first, private-by-default architecture. Reuse portable behavior and small algorithms with attribution; do not transplant AppKit, macOS Accessibility, cloud-first defaults, or automatic mutation behavior.

## Executive decision

FreeFlow is a useful reference implementation rather than a replacement architecture. Its strongest portable ideas are:

1. voice-directed transformation of selected text;
2. literal cleanup contracts that treat context only as spelling/tone evidence;
3. a heuristic guard against an LLM executing dictated instructions instead of cleaning them;
4. hold-to-talk → latched toggle transitions without interrupting recording;
5. per-model cooldown/circuit-breaker behavior for provider failures;
6. bounded context extraction and explicit pipeline-state visibility;
7. separate transcription, post-processing, and context timeouts.

GlitchScribe already has stronger controls for local inference, target verification, selection provenance, immutable previews, one-time replacement approval, correction learning, GPU placement, streaming finalization, and transcript-free diagnostics. Those controls remain authoritative.

## Source modules reviewed

| FreeFlow source | Behavior examined | GlitchScribe decision |
|---|---|---|
| `Sources/PostProcessingService.swift` | Cleanup/edit prompts, model fallback, sanitization, instruction-execution heuristic | Port behavior selectively; do not copy cloud transport |
| `Sources/AppContextService.swift` | Accessibility text, selected text, browser metadata, screenshots, bounded summaries | Keep GlitchScribe UIA/Project Ear architecture; reject automatic screenshots |
| `Sources/ShortcutCore/DictationShortcutSessionController.swift` | Hold and toggle session transitions | Ported into GlitchScribe’s tested Windows hotkey state machine |
| `Sources/ShortcutCore/ShortcutMatcher.swift` and `GlobalShortcutBackend.swift` | Modifier matching, extended-chord latching, and conditional Escape consumption | Adapted for Windows low-level hooks with focused tests |
| `Sources/LLMCooldownManager.swift` | Rate-limit parsing, daily cooldown persistence, model availability | Adapt for local-provider overload/retry backoff; do not persist cloud quota assumptions |
| `Sources/PipelineHistoryItem.swift` and `PipelineHistoryStore.swift` | Detailed pipeline observability and transcript/prompt snapshots | Reuse status taxonomy only; do not enable raw transcript/prompt persistence |
| `Tests/AppContextServiceTests.swift` and related tests | Privacy bounds and context classification | Mirror fail-closed testing patterns where applicable |

## Adopted now: local voice Edit Mode

GlitchScribe now recognizes:

```text
edit selection <spoken transformation instruction>
```

Example:

```text
edit selection make this shorter and turn it into bullets
```

The implementation deliberately differs from FreeFlow’s direct replacement flow:

1. The active target must pass GlitchScribe’s existing target-safety gate.
2. The selected text is recaptured through Windows UI Automation without using the clipboard.
3. Password fields, focus races, empty selections, and inaccessible controls fail closed.
4. Only `127.0.0.1:8080` and the configured local model are permitted; redirects and cloud fallback remain forbidden.
5. The selected text is wrapped as untrusted data under a trusted transformation system contract.
6. The generated result enters an immutable Preview Card.
7. Nothing is typed or replaced automatically.
8. `Replace Selection` remains an explicit approval action.
9. Replacement revalidates the foreground target, exact selection text, control identity, fingerprint, expiry, and one-time claim.
10. Whitespace-only/no-op results are marked **Already Good** and cannot be staged or applied.

This gives GlitchScribe FreeFlow’s highest-value Edit Mode while retaining materially stronger mutation safety.

## Adopted now: collision-safe shortcuts and Escape cancellation

GlitchScribe now carries the portable behavior of FreeFlow's shortcut session
controller in its existing Windows-native hook:

1. Hold-to-talk starts once when the configured hold chord becomes active.
2. Adding the latch modifier transitions the same live recording into latched
   mode without restarting the microphone or changing the frozen target.
3. A latched session cannot stop from the activation press that started it.
   The latch chord must be released and freshly pressed before it emits stop.
4. Repeated and injected key events do not create duplicate transitions.
5. Escape discards active recording audio without starting final inference.
6. Escape marks in-flight final transcription for discard, so its result is
   never inserted when native inference returns.
7. Escape cancels active local-AI requests and pending final insertion retries.
8. Escape passes through to the foreground application when GlitchScribe has
   no active operation to cancel.
9. Escape monitoring remains available when hold-to-talk itself is disabled.

The implementation is an independent Python/Win32 adaptation. It preserves
GlitchScribe's existing target freeze, injected-input filtering, transcript-free
runtime events, and local-only processing policy.

## Existing GlitchScribe capabilities that already meet or exceed FreeFlow

| Capability | Current GlitchScribe position |
|---|---|
| Local transcription | Faster-Whisper/CTranslate2 with CPU/CUDA placement and guarded GPU headroom |
| Local LLM | Strict loopback OpenAI-compatible adapter; no redirects or cloud fallback |
| Custom vocabulary | Recognition hotwords plus personal replacement/correction learning |
| Selected-text context | Bounded UI Automation capture with privacy, provenance, truncation, and focus-race metadata |
| Editor context | Project Ear v2 sends only separately approved bounded metadata, never source bodies |
| Safe editing | Immutable Preview Card plus one-time, exact-selection, approval-gated replacement |
| Streaming dictation | Warm partials, full-buffer finalization, tail protection, conflict detection |
| Cross-app insertion | Verified Windows target with focus and secure-field safety checks |
| Privacy | Transcript-free diagnostics by default; raw history and audio retention remain opt-in/unimplemented |
| Reliability | Native tray lifecycle, sign-in startup, watchdog/restart protections, duplicate prevention |

## Next ports, prioritized

### P1 — Instruction-execution and meaning-drift guard

Translate FreeFlow’s `appearsToHaveExecutedInstruction` concept into a tested Python policy for optional transcript cleanup. Improve it beyond token overlap by producing an explicit result classification:

- `accepted_cleanup`;
- `assistant_preamble_detected`;
- `instruction_marker_lost`;
- `meaning_drift_suspected`;
- `empty_output`.

On any rejected classification, retain the raw deterministic transcript. Do not silently discard speech.

### Completed — Hold-to-talk → latched toggle transition

The shortcut-session idea is now adapted so a configured extended chord can
latch an existing hold-to-talk recording without stopping/restarting the
microphone. Implemented requirements:

- preserve the same recorder and target window;
- distinguish physical key-up from synthetic events;
- never double-trigger the toggle;
- provide a visible latched state;
- keep the current toggle shortcut available;
- test modifier ordering and partial-chord release.

### P1 — Optional context-aware local cleanup

Add an off-by-default final-transcript cleanup lane that:

- runs in the existing finalizer worker, never the Tk thread;
- is disabled for voice commands, exact snippets, terminal profile, and live insertion unless reconciliation is designed;
- uses custom vocabulary only to correct a term that was actually spoken;
- optionally consumes approved Project Ear metadata but never source bodies;
- uses separate transcription and cleanup timeout settings;
- falls back to the raw deterministic transcript on timeout, cancellation, malformed output, or guard rejection;
- reports transcript-free outcome metadata.

### P2 — Local-provider cooldown and overload handling

Adapt FreeFlow’s circuit-breaker behavior to local inference:

- classify connection refusal, timeout, HTTP 429, HTTP 503, cancellation, and malformed responses;
- honor bounded `Retry-After` values when present;
- avoid repeatedly hitting a known-busy local model;
- expose cooldown state in the Control Lab;
- never switch to a cloud provider automatically.

### P2 — Output sanitation

Add provider-neutral sanitation for model-specific reasoning wrappers such as `<think>…</think>`, outer response quotes, empty sentinels, and accidental assistant labels. Sanitization must run before the preview fingerprint is created and must never remove legitimate selected content silently.

### P2 — Translation modes

FreeFlow’s separation between cleanup translation and literal translation is worth preserving. Add explicit reviewable modes rather than inferring translation from ordinary dictation.

### P3 — Privacy-safe pipeline observability

Adopt FreeFlow’s stage timing/status model without its raw transcript, prompt, screenshot, or audio persistence. Store only:

- stage name;
- durations;
- character counts;
- model/provider labels;
- fallback and guard reason codes;
- target-safe booleans;
- error classes.

## Explicit non-ports

| FreeFlow behavior/code | Reason not to port |
|---|---|
| AppKit/SwiftUI application structure | macOS-specific and incompatible with the existing Windows Python application |
| macOS Accessibility APIs and paste simulation | GlitchScribe already has Windows UIA and safer exact-target insertion |
| Automatic screenshots for context | Excessive privacy exposure; selected text and approved metadata are sufficient |
| Groq/cloud-first provider defaults | Conflicts with GlitchScribe’s strict local-only AI contract |
| Immediate automatic selection mutation | We retain Preview Card approval and one-time replacement verification |
| Raw transcript/prompt/screenshot pipeline history | Conflicts with private-by-default transcript-free diagnostics |
| macOS `defaults` configuration | GlitchScribe has its own validated settings registry and persisted config |
| Direct Swift source transplant | Wrong runtime/platform; portable behavior is reimplemented and tested in Python |

## Attribution and licensing

FreeFlow is licensed under the MIT License. The Edit Mode product pattern and portions of this audit’s behavior mapping were derived from the FreeFlow repository listed above. GlitchScribe’s implementation is an independent Windows/Python implementation integrated with its existing safety architecture.

If a future change translates a substantial FreeFlow algorithm or prompt closely enough to constitute copied source, preserve the FreeFlow MIT copyright and permission notice alongside that code or in a repository-level third-party notices file. Do not remove upstream attribution.
