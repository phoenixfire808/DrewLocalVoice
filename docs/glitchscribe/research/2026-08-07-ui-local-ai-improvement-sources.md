# GlitchScribe UI + Local-AI Improvement Research

**Collected:** 2026-08-07 22:38 CDT<br>
**Workspace:** `C:\Users\Drew\Documents\Jarvis_Context\Projects\DrewLocalVoice`<br>
**Discovery:** local SearXNG at `http://127.0.0.1:8888` for thematic/domain leads, followed by direct retrieval of the selected source pages.<br>
**Scope:** native Tk UI, Action Wheel, review/apply safety, local model transformation, status feedback, and editor seams.

## Source matrix

### 1. Microsoft Learn — UI Automation TextPattern Overview

- **URL:** https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/ui-automation-textpattern-overview
- **Retrieved:** HTTP 200; page title `UI Automation TextPattern Overview - .NET Framework | Microsoft Learn`.
- **Evidence:** The page describes exposing textual content, formatting, and style attributes from supported text controls, including .NET and Win32 text boxes.
- **GlitchScribe implication:** Keep the selected-text capture path UI Automation-first, bounded, and fail-closed. Do not replace safe selection capture with clipboard scraping merely because the Action Wheel is visually convenient.
- **Applied status:** Existing `SelectedTextLens`/selection identity gate retained; this pass does not weaken target verification.

### 2. Python documentation — `tkinter`

- **URL:** https://docs.python.org/3/library/tkinter.html
- **Retrieved:** HTTP 200; page title `tkinter — Python interface to Tcl/Tk`.
- **Evidence:** The documentation identifies Tk as the widget toolkit underneath Tkinter and explicitly documents `python -m tkinter` as an installation/runtime demonstration.
- **GlitchScribe implication:** Keep Tk mutations on the UI thread, use bounded `after()` dispatch for worker results, and retain a lightweight Tk smoke path for the final batch.
- **Applied status:** Local-AI test results return through `_post_to_ui`; no worker directly mutates Tk widgets.

### 3. Visual Studio Code Extension API

- **URL:** https://code.visualstudio.com/api/references/vscode-api
- **Retrieved:** HTTP 200; page title `VS Code API | Visual Studio Code Extension API`.
- **Evidence:** The API reference describes the `commands` namespace and the command model: a command has a unique identifier and a handler.
- **GlitchScribe implication:** Keep editor integration explicit, command-addressable, and independently switchable. Never make editor metadata sharing a hidden prerequisite for native Control Lab or local transformation.
- **Applied status:** Existing Project Ear command/inventory boundary remains separate from the native UI and local-AI request path.

### 4. Cursor — Extension API reference

- **URL:** https://cursor.com/docs/extension-api
- **Retrieved:** HTTP 200; page title `Extension API reference | Cursor Docs`.
- **Retrieval limitation:** The current page is client-rendered and returned only a short text shell to the direct extractor. No undocumented Cursor behavior was inferred from the sparse response.
- **GlitchScribe implication:** Treat Cursor integration as an optional compatibility target, not as a reason to couple the native Action Wheel to editor-specific APIs. Use the same explicit command/selection contract as VS Code where supported.
- **Applied status:** No new Cursor dependency added; existing Project Ear remains opt-in and local-only.

### 5. W3C Web Accessibility Initiative — WCAG 2 Overview

- **URL:** https://www.w3.org/WAI/standards-guidelines/wcag/
- **Retrieved:** HTTP 200; page title `WCAG 2 Overview`.
- **Evidence:** The overview links the WCAG 2.2 standard and quick reference and frames WCAG as standards/resources for making interfaces accessible to people with disabilities.
- **GlitchScribe implication:** Accessibility is a product contract: status must be visible, actions must have a keyboard path, and destructive/applying actions must be distinguishable from preview-only actions.
- **Applied status:** Preview card keeps `Stage`, `Replace`, `Copy`, `Retry`, and `Cancel` distinct; Action Wheel now exposes keyboard navigation and Enter/Space activation.

### 6. Material Design 3 — Progress indicators

- **URL:** https://m3.material.io/components/progress-indicators/overview
- **Retrieved:** HTTP 200; page title `Progress indicators – Material Design 3`.
- **Retrieval limitation:** The page is largely client-rendered and returned a short text shell; it was used as a comparative design-system reference, not as the sole evidence for behavior.
- **GlitchScribe implication:** Keep indeterminate work states visually separate from ready/error states, and avoid a silent spinner when the user needs to know whether a local model request is blocked, running, or ready for review.
- **Applied status:** Control Lab now exposes a concrete local-AI test status line (`not run`, `requesting`, `failed`, `preview ready`, or `cancelled`) beside the action button.

### 7. Electron — Accessibility

- **URL:** https://www.electronjs.org/docs/latest/tutorial/accessibility
- **Retrieved:** HTTP 200; page title `Accessibility | Electron`.
- **Evidence:** Electron documents automatic accessibility support when assistive technology is present and the explicit `app.setAccessibilitySupportEnabled(enabled)` API for exposing the accessibility tree.
- **GlitchScribe implication:** Cross-editor/desktop surfaces must not assume that visual focus equals accessible focus. Preserve explicit focus status, keyboard equivalents, and opt-in metadata sharing.
- **Applied status:** Action Wheel keyboard focus/activation was added; Project Ear remains metadata-only and approval-gated.

### 8. Apple Human Interface Guidelines — Progress indicators

- **URL:** https://developer.apple.com/design/human-interface-guidelines/progress-indicators
- **Retrieved:** HTTP 200; page title `Progress indicators | Apple Developer Documentation`.
- **Retrieval limitation:** The current page is client-rendered and returned a short text shell. It is retained as a comparative product-design source; no Apple-specific implementation requirement is claimed.
- **GlitchScribe implication:** Use progress feedback sparingly and make the user’s next decision obvious: wait, cancel, retry, or review. The local model path should not create an ambiguous “busy forever” state.
- **Applied status:** The synthetic test is cancellable through the existing Escape/cancellation signal and ends in the same review card as Action Wheel transformations.

### 9. Nielsen Norman Group — Progress Indicators Make a Slow System Less Insufferable

- **URL:** https://www.nngroup.com/articles/progress-indicators/
- **Retrieved:** HTTP 200; page title `Progress Indicators Make a Slow System Less Insufferable - NN/G`.
- **Evidence:** The article states that dynamic progress feedback improves satisfaction and willingness to wait and connects the pattern to visibility of system status.
- **GlitchScribe implication:** Surface model state and progress at the point of action. “Local AI enabled” is not enough; the user needs to know when a request is actually running and when a preview is ready.
- **Applied status:** Resource panel status is updated around the user-initiated local transformation and the result is explicitly labeled as a staged preview.

### 10. MDN — Keyboard-navigable JavaScript widgets

- **URL:** https://developer.mozilla.org/en-US/docs/Web/Accessibility/Guides/Keyboard-navigable_JavaScript_widgets
- **Retrieved:** HTTP 200; canonical redirect to the current Accessibility Guide page.
- **Evidence:** MDN documents `tabindex=0`/`-1`, arrow-key navigation for grouped widgets, focus retention, visible focus rings, and sharing behavior between mouse and keyboard handlers.
- **GlitchScribe implication:** A radial menu cannot be mouse-only. It needs deterministic keyboard movement, activation, cancellation, and page navigation without changing the captured target.
- **Applied status:** Action Wheel now supports Left/Up/Right/Down, Home/End, Enter/Space, PageUp/PageDown, and Escape while preserving the captured session.

## Consolidated product decisions

1. **Local-first routing:** GlitchScribe’s optional transformation provider now defaults to the installed Ollama service on `127.0.0.1:11434` and the installed LFM 2.5 Q4 model. The separate llama.cpp coder server is not used for this UI lane.
2. **Review before mutation:** Every model result continues through `PreviewGate`; the synthetic Control Lab proof path uses the same review card but has no external target identity, so it cannot replace a selection.
3. **Observable state:** The primary resource panel shows whether auxiliary requests are off, enabled, running, failed, or ready for preview. No automatic request is made at startup.
4. **Keyboard parity:** The Action Wheel supports keyboard navigation and activation in addition to pointer interaction. Page changes do not discard the captured target/session.
5. **Monitor correctness:** Wheel and preview-card placement use virtual desktop bounds so secondary-monitor workflows do not unexpectedly jump to the primary display.
6. **Editor boundaries:** VS Code/Cursor/Project Ear remain optional integration surfaces. Native Control Lab and local transformation do not depend on editor metadata or source-body transfer.

## Caveats carried into acceptance

- The Apple, Material, and Cursor pages are dynamic shells to the direct text extractor; their URLs and titles were verified, but no unsupported page-specific claim is being treated as a hard requirement.
- A real local model request, Tk widget smoke, Action Wheel keyboard smoke, and editor protocol checks belong in the final consolidated verification batch, not in intermediate planning.
- Native microphone capture, target-focus insertion, and visible desktop acceptance remain separate from synthetic/local checks and must not be claimed unless explicitly exercised.
