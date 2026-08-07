# GlitchScribe editor integration research

Date: 2026-08-05
Scope: Windows local dictation, Action Wheel execution, Cursor/VS Code/VSCodium/Windsurf compatibility.

## Finding in one sentence

Use a native editor extension whenever the host exposes one; use Windows UI Automation for discovery and safety checks; use guarded keyboard/clipboard insertion only as the compatibility fallback; reserve Text Services Framework for a later native text-service project.

## Current failure boundary

The existing Action Wheel opens a Tk popup that can take focus, then its handlers inspect the current foreground/focused control. The popup therefore invalidates the very editor context the action needs. Selection and target must be captured before popup creation and retained as an immutable action session.

A wheel action should not be modeled as `action -> inspect whatever is focused now`. It should be modeled as:

```text
explicit invocation
  -> capture TargetSnapshot
  -> open WheelSession
  -> choose Action
  -> produce Preview/Result
  -> revalidate TargetSnapshot
  -> explicit Apply through the best host adapter
```

## Integration tiers

### 1. VS Code-compatible extension

VS Code's official API exposes:

- `window.activeTextEditor`;
- the active editor's `document` and `selection`;
- `registerCommand` and `registerTextEditorCommand`;
- editor edit operations through `TextEditor.edit`.

This is the best path for Cursor, VS Code, VSCodium, and likely Windsurf because the editor can preserve exact selection ranges and apply replacements through its normal edit/undo machinery. The extension should be optional and local-only.

Recommended commands:

- `glitchscribe.openActionWheel`
- `glitchscribe.transformSelection`
- `glitchscribe.insertLastTranscript`
- `glitchscribe.copySelectionAsContext`

Invocation contract:

1. Extension reads the selection only after an explicit command/keybinding/context-menu invocation.
2. Extension sends a bounded request to GlitchScribe containing request ID, action ID (when known), selected text, language ID, selection range, and a host/version marker.
3. GlitchScribe returns a preview/result, not an automatic send.
4. Extension applies only an explicitly approved replacement through `TextEditor.edit`.
5. No continuous document mirroring, telemetry, cloud fallback, or automatic Cursor agent submission.

### 2. UI Automation compatibility adapter

Microsoft's UI Automation TextPattern documentation states that text providers supporting selection/caret placement must support `GetSelection`/`Select`, but TextPattern itself does not provide general text insertion/modification. This makes UIA appropriate for:

- discovering the focused element;
- checking password/read-only/editability properties;
- reading a bounded selection;
- computing a caret anchor;
- recording a control identity and revalidating it before apply.

It is not a universal write path for Monaco/Electron or every custom control.

### 3. Keyboard/clipboard fallback

`SendInput` is subject to Windows UIPI and can inject only into an equal-or-lower integrity target. A higher-integrity editor or secure control cannot be made reliable by retrying. The fallback must:

- restore the captured foreground target;
- verify target safety and control identity;
- preserve/restore clipboard formats;
- report failure without guessing;
- route to Review when the target is uncertain.

### 4. Text Services Framework

Microsoft describes TSF as a framework for language services and context-aware text input/text stores. It is the correct long-term direction for composition-aware insertion and deep IME integration, but it implies a native Windows component and a different lifecycle/registration problem. It should not delay the Action Wheel repair or editor extension.

## IPC recommendation

### Preferred: Windows named pipe

- No fixed TCP port and no accidental LAN exposure.
- Node extensions can connect to Windows named pipes.
- Python can host a bounded local pipe server through a small adapter.
- The server can enforce the client process/session and a per-run handshake.
- Requests can be request-ID based and one-shot; no document stream is needed.

### Acceptable fallback: loopback HTTP

- Bind only to `127.0.0.1`.
- Use an ephemeral port and an in-memory per-run token/nonce.
- Require bounded JSON, explicit action IDs, and request expiry.
- Never expose a public listener or put source text in logs.

### Avoid as the main path

- Fixed unauthenticated TCP ports.
- Shared files containing raw selections as a persistent bridge.
- Spawning a new Python runtime for every wheel action.
- Undocumented Cursor internal command IDs.

## Host-specific strategy

| Host | First choice | Fallback | Verification requirement |
|---|---|---|---|
| Cursor | VS Code-compatible extension + local IPC | UIA/keyboard fallback | Real selection transform and paste-last smoke; no automatic agent send |
| VS Code | VS Code extension API | UIA/keyboard fallback | Extension command, selection replacement, undo behavior |
| VSCodium | Same extension package installed locally | UIA/keyboard fallback | One local smoke; do not assume Cursor-only APIs |
| Windsurf | Try VS Code-compatible extension | UIA/keyboard fallback | Separate smoke because fork compatibility can differ |
| Browser/chat/Notepad/terminal | Standalone global hotkey + UIA snapshot | Clipboard-preserving insertion | Password/IME/focus-change refusal |

## Action capability model

Every action should declare capabilities instead of only a `kind` string:

- `read_selection`
- `transform_selection`
- `insert_text`
- `copy_to_clipboard`
- `open_local_ui`
- `external_side_effect` (not enabled by default)

The runtime can then compute availability from the captured session. For example:

- `make_shorter`: requires `read_selection`, produces preview, then `transform_selection`.
- `paste_last_transcript`: requires `insert_text` and a safe frozen target.
- `copy_last_transcript`: requires only local clipboard permission.
- `cursor_agent_task`: transforms into a prompt; it must not submit/send automatically.

Unknown capability/kind values should fail closed instead of being interpreted as AI actions.

## UX recommendations

1. Keep each wheel page to 6–8 readable actions.
2. Use categories/pages rather than shrinking 12+ labels into one ring:
   - Speech
   - Edit
   - Cursor/Code
   - Utilities
3. Show a target status badge without exposing source content:
   - `Cursor · selection captured`
   - `VS Code · no selection`
   - `Password field · blocked`
   - `Target changed · review only`
4. Disable unavailable actions with the reason visible in the hub/status text.
5. Support mouse, Escape/right-click cancel, keyboard navigation, and deterministic number keys.
6. Use monitor work areas and DPI-aware placement.
7. Separate `Preview`, `Apply`, `Copy`, and `Open Review`; do not make every transform destructive.

## Security/privacy boundaries

- All ordinary runtime inference remains local.
- Selected text is captured only on explicit action invocation.
- Source text is bounded in memory and excluded from runtime logs.
- No automatic external message sends, commits, purchases, or cloud requests.
- A plugin/action provider must declare capabilities and cannot silently broaden them.
- Elevated/UIPI-blocked/secure/password/IME-active/uncertain controls fail closed.

## Secondary open-source patterns

These are pattern observations from project READMEs, not a substitute for the official Windows/editor sources above.

- [VoiceFlow](https://github.com/infiniV/VoiceFlow) emphasizes a tray resident app, hold-to-talk, a small live amplitude popup, configurable hotkeys, model choices, and a separate long-form/system-audio mode. The useful lesson is to keep the basic dictation loop extremely short and make heavier recording/summarization an explicit mode.
- [WritHer](https://github.com/benmaster82/writher) documents clipboard format preservation, single-instance cleanup, visible first-launch/model feedback, live-customizable hotkeys, microphone refresh, hold/toggle modes, local OpenAI-compatible providers, and a doctor command. These map directly to GlitchScribe’s startup/ownership/clipboard diagnostics backlog.
- [Yap](https://github.com/AkuchiS/Yap) documents local-by-default transcription, app profiles, configurable hotkey modes, a doctor/hardware command, and a local control socket. The useful lesson is to make profile selection and diagnostics first-class without turning the runtime into a cloud service.
- [Vox](https://github.com/app-vox/vox) clearly separates local Whisper transcription from optional AI correction and keeps the local path usable offline. GlitchScribe should keep that separation and make any non-local provider an explicit opt-in rather than a hidden fallback.
- [Amical](https://github.com/amicalhq/amical) highlights floating start/stop feedback, hotkeys, voice macros, custom workflows, and local models. The useful lesson is to expose workflows as an extension surface after the core target/session safety is correct.

### Features worth importing into GlitchScribe

1. Startup truthfulness: show `WARMING`, model/device, progress, and `READY`; never make a silent multi-minute load look hung.
2. Hotkey setup: capture/validate chords, detect conflicts, apply changes without restart where safe, and show the current mode next to the hotkey.
3. Target diagnostics: provide a transcript-free `doctor` view for microphone, hotkey, target safety, clipboard, model, and single-owner state.
4. App profiles: use the existing profile registry for code/chat/document/terminal behavior and let the future editor adapter provide stronger host metadata.
5. Clipboard safety: preserve text and non-text formats, let a fresh user copy win during restore, and expose the fallback method in diagnostics.
6. Mode separation: keep fast dictation, long-form recording, AI cleanup, and editor transforms as explicit lanes rather than one overloaded action.

## Official sources

- Microsoft, UI Automation TextPattern Overview: https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/ui-automation-textpattern-overview
- Microsoft, TextPattern.GetSelection: https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.textpattern.getselection?view=windowsdesktop-9.0
- Microsoft, SendInput: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- Microsoft, RegisterHotKey: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-registerhotkey
- Microsoft, Text Services Framework: https://learn.microsoft.com/en-us/windows/win32/tsf/text-services-framework
- VS Code API reference: https://code.visualstudio.com/api/references/vscode-api
- VS Code Commands guide: https://code.visualstudio.com/api/extension-guides/command
- Cursor Extension API reference: https://cursor.com/docs/extension-api

## Research limitations

Hosted Hermes web search was unavailable because Firecrawl configuration is absent. The local deep-research crawler could not discover pages because `ddgs` is not installed in the active Python runtime. The source claims in this note are based on direct retrieval of the official URLs above and direct inspection of the current repository.
