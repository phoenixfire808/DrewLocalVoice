# GlitchScribe

A private, local Windows voice suite. The primary dictation path uses the one
speech-recognition model explicitly selected in the UI; the default is NVIDIA
Nemotron 3.5 ASR Streaming 0.6B. No cloud speech service or hidden model
fallback is used.

## Unified voice suite layout

The repository is organized as one local voice suite with explicit runtime
boundaries:

- The root `local_voice.py`, `drew_local_voice/`, and `START_LOCAL_VOICE.cmd`
  are the primary GlitchScribe dictation runtime.
- `apps/call_response/` contains the independently launched, draft-only phone
  call companion. It can listen, transcribe, and prepare a local response draft
  only after its explicit consent gate; it never answers, sends, speaks,
  records to disk, inserts, or settles on Drew's behalf.
- `tools/window_management/` contains the standalone Window Shield utility;
  `drew_local_voice/window_shield.py` remains the reusable implementation seam.
- `docs/glitchscribe/plans/` and `docs/glitchscribe/research/` contain the
  GlitchScribe roadmap and research; `docs/call-response/` and `docs/windows/`
  contain auxiliary operational trackers.
- Root `call_response.py`, `window_shield.py`, and `START_CALL_RESPONSE.cmd`
  remain compatibility shims for existing commands while new code uses the
  explicit package paths.

The repository layout is unified, but the applications remain separately
started and separately approval-gated. GlitchScribe's local-first privacy and
fail-closed insertion rules apply to every suite component.

## Dictation workflow

1. Run `START_LOCAL_VOICE.cmd`. The launcher starts the existing single-instance
   tray runner through `pythonw.exe`, so the command/PowerShell window returns
   immediately instead of staying attached to the long-running app. Startup
   failures are recorded in `%LOCALAPPDATA%\DrewLocalVoice\keepalive.jsonl`.
2. Leave the app open or minimized; wait for the flyout to show `READY`.
3. Choose a trigger in the app's **GLOBAL HOTKEY** selector. The default is **Ctrl+Alt+Space**.
4. In any normal editable text field, press the selected trigger and speak.
5. The bubble gives local recording/status feedback. The dependable default performs one complete final transcription instead of typing provisional words into the target field.
6. After recognized speech, the app automatically stops and finalizes after the selected silence period. Press the trigger again to stop manually at any time.
7. Every insertion is blocked if focus changes, the focused field is inaccessible/non-editable/password-like, or an IME composition is active.

The final transcript remains visible in the app for review. Direct Unicode insertion does not overwrite the clipboard; long or incompatible targets use a clipboard-preserving fallback. Progressive preview and live typing remain opt-in advanced paths.

## Action Wheel

The local Action Wheel opens from **Ctrl+Shift+A** by default or by
right-clicking inside Control Lab. Its shortcut can be changed in the
`action_wheel.hotkey` setting; changes take effect after restart. The wheel
captures the focused target, caret, and bounded selection before its popup
takes focus, then keeps that session for the selected action.

- **SELECTION** mode exposes local prompt/edit actions for a captured external
  selection.
- **REVIEW** mode exposes the same local actions over the Control Lab review
  buffer without treating it as an external editor selection.
- **UTILITY** mode hides selection-only actions when no source is available.
- Six content actions fit on each page; choose **More…**/**Back** or use
  PageDown/PageUp to navigate without losing the captured target.
- Selection transforms include rewrite clearly, expand detail, summarize,
  formal/casual tone, improve flow, key points, checklist, action items,
  email draft, Markdown formatting, simple explanation, title generation,
  code comments, test generation, and commit-message drafting, alongside the
  existing prompt, grammar, bullets, Cursor-task, explanation, and TODO tools.
- AI transformations stage through Preview before any external replacement.
  Paste-last revalidates the captured target and fails closed when the target
  is unavailable or unsafe.

Optional Action Wheel/cleanup requests to the loopback language model are OFF
by default. The main **AUTHORITATIVE MODEL & RESOURCE USE (LIVE)** panel names
that model and endpoint and provides the explicit enable switch. With the
switch off, GlitchScribe never asks the external server to load or run it;
no-model utility/stub actions remain available where supported.

The wheel is local-only. Runtime diagnostics record target metadata, action
IDs, modes, and failure types, never selected text or transcript content.

## Razer Synapse trigger

Create one non-repeating macro named **GlitchScribe** that emits the same trigger selected in the app. For the default trigger, record exactly:

1. Ctrl down
2. Alt down
3. Space down, then Space up
4. Alt up
5. Ctrl up

Set playback to **Play once** with no loop or repeat, then assign that macro to the desired Razer button or pad. One press starts dictation; another press remains the manual stop override. Sign-in and device assignment are performed by the user in Synapse.

## Control Lab (settings + live bubble preview)

Control Lab is the schema-generated settings editor. It opens as a persistent
two-pane window: a tabbed, scrollable settings notebook on the left, and a
live Speech Bubble preview on the right. The preview mirrors the same
font, palette, opacity, dimensions, style, and transcript compaction as the
production overlay, but it is embedded in the settings window — it is **not**
the running bubble.

- Open Control Lab from the tray, dashboard, or other documented entry
  point. The dialog is built by `drew_local_voice/settings_ui.py`
  (`SchemaSettingsDialog`, non-embedded form) and reuses the canonical
  `SettingsRegistry` so every visible control has one source of truth.
- The right pane hosts an embedded `PreviewWidget` driven by a pure
  `BubblePreviewModel`. The model is Tk-free and holds only the Speech
  Bubble (and palette) settings, never microphone, audio, or network
  values.
- **Tune with synthetic samples, no microphone required.** The preview
  controls include a sample selector (`short`, `long`, `punctuation`,
  `rapid`, `custom`), a `custom sample` text box bounded to
  `BubblePreviewModel.MAX_SAMPLE_CHARACTERS` (2,000) characters, and a
  state selector (`READY`, `LISTENING • LIVE`, `FINALIZING`, `ERROR`).
  These samples are static fixtures — they never touch a transcript or
  recording buffer.
- **Staging is immediate; persistence is explicit.** Adjusting any Speech
  Bubble control stages the new value into the preview model and refreshes
  the right-pane preview on the same trace. `Save Settings` is the only
  path that calls `on_save`, mutates the persisted configuration, and
  pushes the values to the live overlay. `Revert Staged` and
  `Reset Preview` both restore the last-saved baseline; neither invokes
  `on_save` and neither touches the live overlay.
- **Fail-closed input.** Malformed intermediate input on a control (for
  example, a half-typed numeric slider value) is swallowed by the trace
  bridge: it never mutates the staged model or the preview, and the
  next valid keystroke stages normally.
- **Local-only privacy boundary.** Control Lab is local-first: it does not
  run cloud transcription, it does not contact any network service, and
  the production overlay is only mutated when `Save Settings` is
  accepted. The live preview is an *embedded* render of staged values,
  not a microphone feed; manual end-to-end microphone-to-overlay
  acceptance remains a separate boundary that this editor does not
  perform.
- **Embedded mode stays single-pane.** When `SchemaSettingsDialog` is
  instantiated with `embedded=True` (for example, from a plugin settings
  panel or tray panel), it keeps the historical single-pane form: no
  right preview pane, no notebook, no Toplevel window. The two-pane
  shape is a property of the non-embedded Control Lab only.

### Test/double boundaries accepted by this implementation

- `tests/test_settings_ui_preview.py` covers the persistent two-pane
  layout and the embedded-mode regression: it instantiates the dialog
  against a withdrawn Tk root, asserts that the non-embedded dialog
  exposes the discoverable `preview_model` / `preview_widget` /
  `preview_pane` / `settings_pane` / `control_lab_body` attributes, that
  the notebook lives only under the left pane, and that the embedded
  dialog keeps the single-pane form with no Toplevel.
- `tests/test_preview_model.py` covers the Tk-free model: it only sees
  Speech Bubble and palette keys, fails closed to registry defaults on
  missing or invalid values, and never retains the caller's mapping.
- `tests/test_preview_widget.py` covers the embedded widget: it
  exercises the pure `build_preview_render_spec` function and the
  `PreviewWidget` against a hidden Tk root and a fake Canvas adapter.
- The preview is not a microphone capture and not a windowing
  primitive: it does not create a Toplevel, does not apply `-topmost`
  or `-alpha`, does not touch focus, and does not query audio or
  network state. The model never sees runtime-only settings such as
  `audio.microphone` or `runtime.target_hwnd`; they are filtered out
  by `extract_bubble_settings`.

## Privacy and runtime

- Audio is captured locally to memory.
- Normal dictation stays in memory as a float32 audio buffer; no temporary WAV is created.
- `local_files_only=True` prevents model downloads during normal transcription.
- No Microsoft speech service, cloud transcription API, telemetry, account, or API key is used.
- The deployed primary model is `nemotron-3.5-asr-streaming-0.6b`, backed by the explicitly supplied local weights file. Its required config/processor/tokenizer files are pinned locally before startup; the runtime cannot fetch missing files.
- Automatic placement keeps the selected model unchanged and chooses only a compatible GPU with sufficient measured headroom. If it cannot do that, startup shows **MODEL BLOCKED**; it never substitutes Tiny, Base, Distil, CPU, or another model.
- The RTX 2070 SUPER is never paired with the quarantined `distil-large-v3.5` CTranslate2 tuple.
- Startup loads the selected local model and reports WARMING/READY diagnostics; it does not need synthetic speech to prove readiness.
- The dependable path records in memory and performs one complete final transcription. Progressive recognition, AI cleanup/context, reconciliation, and live insertion are advanced opt-in features.
- When live preview is explicitly enabled, callbacks remain single-flight and are dispatched to the Tk UI thread; preview text is not automatically inserted unless live typing is separately enabled.
- Optional loopback AI and all plugins/entry-point plugins default OFF. They can run only after their exact resource row and setting are explicitly enabled.

### Live resource ledger

The primary Control Lab surface continuously reports:

- primary ASR name, backend, load state, source path, runtime directory, and artifact size;
- selected CUDA card/index and effective precision;
- GlitchScribe process VRAM, whole-card used/free/total VRAM (explicitly labeled as including other processes and Windows), process RAM, PID, Python thread count, and microphone/pre-roll state;
- the optional loopback model name, purpose, endpoint, and allow/block policy;
- exact loaded plugin names or the fact that both plugin mechanisms are blocked;
- the local-files-only/no-cloud network policy.

The Nemotron weights at
`C:\Users\Drew\Downloads\nemotron-3.5-asr-streaming-0.6b .safetensors`
are verified against NVIDIA's published size and SHA-256, then hard-linked as
`model.safetensors` into the local runtime directory (no duplicate 2.55 GB
copy). To recreate or audit that directory without any network access:

```bash
python prepare_nemotron_model.py --offline
```

## Measured Instant latency

Local timestamped benchmark on 2026-08-01 after startup warm-up:

| Audio available | Warm inference |
|---:|---:|
| 1.5 seconds | 381 ms |
| 2.5 seconds | 262 ms |
| 5 seconds | 247 ms |
| 11 seconds | 598 ms |

When the most recent partial already covers the speech and only a short quiet tail remains, stop-to-text finalization is effectively immediate. A forced final pass with speech in the unprocessed tail measured 719 ms. Reference-text similarity measured 97.25%.

## Visible/selectable local ASR models

- `nemotron-3.5-asr-streaming-0.6b` — default; Transformers RNNT backend, local staged artifact only
- `tiny.en` — optional Faster-Whisper model; loaded only when explicitly selected
- `base.en` — optional Faster-Whisper model; loaded only when explicitly selected
- `small.en` — optional Faster-Whisper model; loaded only when explicitly selected
- `distil-large-v3.5` — optional Faster-Whisper model; loaded only when explicitly selected and not paired with the quarantined RTX 2070 SUPER tuple

Changing the picker never loads a second ASR alongside the current model. A
successful switch unloads the prior backend; a failure is shown and no other
model is loaded as a rollback or fallback.

## Verification

```bash
cd /c/Users/Drew/Documents/Jarvis_Context/Projects/DrewLocalVoice
python -m unittest discover -s tests -v
python -m py_compile local_voice.py streaming_dictation.py dictation_features.py dictation_overlay.py prepare_nemotron_model.py
python prepare_nemotron_model.py --offline
```

Real Nemotron inference loads the explicitly selected local model onto the
configured CPU/GPU and is therefore a separate, explicit acceptance step—not a
routine synthetic unit-test action.

## Planned modules

The same app will later gain local text-to-speech/voice cloning and real-time/offline voice conversion. Those engines will be selected only after local benchmarks for quality, latency, VRAM, and coexistence with Hermes.
