# GlitchScribe Runtime Acceptance Checklist

**Purpose:** A short, repeatable checklist for deciding whether DrewLocalVoice/GlitchScribe is good to use after startup, restart, or troubleshooting.
**Rule:** Do not rely on one symptom. Confirm the full path: process → engine → microphone → input trigger → target → transcription → insertion.

## 0. Run metadata

- Date/time:
- App PID:
- Launcher PID:
- Git commit/source version:
- Config backup used:
- Operator:
- Trigger tested: `[ ] hotkey` `[ ] mouse` `[ ] both`
- Target application:
- Result: `[ ] PASS` `[ ] PASS WITH LIMITATION` `[ ] FAIL`

## 1. Preflight — no mutation

- [ ] Exactly one GlitchScribe launcher/app tree is running.
- [ ] The launcher is the parent of the app process.
- [ ] The runtime log is writable and receiving fresh events.
- [ ] No unexpected duplicate app process is present.
- [ ] The app window/tray is responsive.
- [ ] The current source/config backup is known before changing anything.
- [ ] No credentials, transcript text, clipboard text, or audio bytes are copied into the report.

Useful read-only checks from the project root:

```bash
MSYS_NO_PATHCONV=1 env -u PYTHONPATH -u PYTHONHOME ./.venv/Scripts/python.exe -m py_compile local_voice.py dictation_overlay.py
MSYS_NO_PATHCONV=1 env -u PYTHONHOME PYTHONPATH=. ./.venv/Scripts/python.exe tests/test_dictation_features.py
```

Expected focused-test receipt:

```text
Ran 53 tests
OK
```

## 2. Engine and GPU

- [ ] Status reaches `engine_ready`.
- [ ] Model is the intended configured model.
- [ ] CUDA backend is active.
- [ ] Compute type is the intended profile (`int8_float16` currently).
- [ ] No CUDA DLL, cuBLAS, cuDNN, or CTranslate2 error appears.
- [ ] Model is not unexpectedly reloading when the first trigger occurs.
- [ ] Idle model unload remains disabled unless a deliberate VRAM experiment is underway.

Expected current baseline:

```text
model: distil-large-v3.5
compute: int8_float16
idle_unload_minutes: 0
```

## 3. Microphone

- [ ] The resolved device name is the headset microphone, not Voicemeeter output.
- [ ] Host API is WASAPI.
- [ ] The numeric index is treated as runtime data, not the identity.
- [ ] Start produces `microphone_started`.
- [ ] Audio peak/RMS is non-zero while speaking.
- [ ] Stop produces `microphone_stopped`.
- [ ] No `No usable microphone signal was captured` event occurs during normal speech.

Privacy-safe fields to record:

```text
resolved device name
host API
runtime index
peak/RMS
sample count
elapsed seconds
```

Never record microphone samples or speech text.

## 4. Hotkey path

- [ ] Confirm the current configured hotkey from the UI/log; do not assume it.
- [ ] Current live configuration observed during the research pass: `Ctrl + Alt + Space`.
- [ ] Drew’s preferred hotkey is `Ctrl + Shift + A`; reconcile only as a deliberate configuration change with backup and restart.
- [ ] Focus a safe editable text field.
- [ ] Press the start hotkey once.
- [ ] `recording_toggle_requested` appears.
- [ ] `recording_start` appears.
- [ ] The target window is not the GlitchScribe overlay.
- [ ] Speak a short sentence.
- [ ] Press the hotkey again.
- [ ] `whisper_transcribe_completed` appears.
- [ ] `final_insert_decision target_safe=true` appears.
- [ ] `final_insert_sent` appears.
- [ ] The sentence is visible in the target field.

## 5. Mouse path — required after overlay changes

### Start/stop control

- [ ] Focus a real editable target before touching the overlay.
- [ ] Wait until the overlay is visible and the engine is ready.
- [ ] Confirm the overlay is not the intended text target.
- [ ] Click the action control once.
- [ ] Verify:

```text
overlay_mouse_event event_name=control_click:Start or stop dictation
recording_start target_window=<external target HWND>
microphone_started
```

- [ ] Speak a short sentence.
- [ ] Click the same action control a second time.
- [ ] Verify:

```text
microphone_stopped
whisper_transcribe_completed
final_target_restore_attempted       # only if focus moved to overlay
final_insert_decision target_safe=true
final_insert_sent
```

### Drag and resize

- [ ] Press and hold the overlay drag area.
- [ ] Move the pointer at least 50 pixels.
- [ ] Release.
- [ ] Verify:

```text
drag_started
drag_capture_started
drag_ended
```

- [ ] Resize from the resize handle.
- [ ] Verify:

```text
resize_started
resize_capture_started
resize_ended
```

- [ ] Confirm the overlay remains responsive after release.
- [ ] Confirm the target text field did not receive accidental characters.
- [ ] Confirm the target window is restored before final insertion.

### Other controls

- [ ] Settings click produces `control_click:Settings` or the configured accessible name.
- [ ] Hide click produces `control_click:Hide indicator` or the configured accessible name.
- [ ] Right-click/action wheel is tested separately if enabled.
- [ ] Escape hides/cancels without leaving a stuck pointer grab.

## 6. Visual acceptance

Logs are not enough for UI behavior.

- [ ] Overlay is visible at the expected location.
- [ ] Start/listening state is visually distinct.
- [ ] Stopping/finalizing state is visually distinct.
- [ ] Hover and pressed states are visible.
- [ ] Drag movement is visually correct.
- [ ] Resize movement is visually correct.
- [ ] Overlay does not obscure the text target more than intended.
- [ ] A screenshot was taken when investigating a visual/UI failure.

## 7. Timing receipt

Record the numeric timings from fresh events:

- Hotkey/mouse trigger → `recording_start`:
- Trigger → `microphone_started`:
- Audio duration:
- Stop → transcription complete:
- Whisper inference:
- Transcription complete → final insertion:
- Total end-to-end:

Current observed reference values:

```text
CUDA inference: approximately 1.6–1.9 seconds for recent short smoke runs
Mouse acceptance audio: 5.313 seconds
Mouse acceptance inference: 1.870 seconds
```

Do not call a change an optimization until it is compared with the same audio/test conditions.

## 8. Failure classification

| Symptom | First evidence to inspect | Likely class | Safe first action |
|---|---|---|---|
| First hotkey does nothing after idle | `recording_rejected`, `engine_reloading` | Model unload/reload | Confirm idle unload is `0`; use deferred-start events. |
| No audio | `microphone_started`, peak/RMS, resolved name/API | Wrong endpoint or permission | Re-enumerate by name; do not trust numeric index. |
| Transcription completes but no text | `final_insert_decision`, `target_safe`, `final_insert_sent` | Target focus/UIPI/control safety | Preserve/restore target; do not bypass safety gates. |
| Mouse drag works but button does not | `overlay_mouse_event` + control geometry | Wrong widget bounds/bind propagation | Inspect exact control rectangles and visual state. |
| Mouse starts but text is blocked | target HWND equals overlay or `target_safe=false` | Overlay stole foreground | Verify idle target watcher and final target restoration. |
| CUDA startup error | engine/runtime events, installed package versions | DLL/version mismatch | Restore known requirements/backup; do not randomly upgrade CUDA. |
| Overlay disappears | `overlay_shown`, `overlay_hidden`, engine status | Startup timing/config | Confirm engine ready and `show_overlay`; restart exact app pair only. |

## 9. Recovery procedure

1. Stop only the exact GlitchScribe launcher/app tree.
2. Preserve the newest runtime log and tracker entry.
3. Restore the last known-good config backup if configuration changed.
4. Compile touched Python files.
5. Run the focused dictation test file.
6. Restart the exact launcher path.
7. Wait for `engine_ready`.
8. Repeat sections 2–5.
9. Record the failure and recovery in `GLITCHSCRIBE_RESTORATION_TRACKER.md`.
10. Do not push to GitHub or send external messages without Drew’s explicit approval.

## 10. Privacy rules for receipts

Allowed:

- Event names
- PIDs/HWNDs
- Process names when needed for target diagnostics
- Device name/API/index
- Timing, peak/RMS, sample counts
- Model/runtime/version identifiers
- Target-safe boolean and failure category
- Sent character count and insertion method

Forbidden:

- Transcript text
- Audio samples
- Clipboard contents
- Prompt/context/result text
- Selected text
- Credentials/tokens/API keys

## 11. Current acceptance receipt

The latest mouse-driven native editable-target smoke passed:

```text
control_click:Start or stop dictation
recording_start target_window=530076
microphone_started device_index=91 peak=0.03572924
microphone_stopped elapsed_seconds=5.313
whisper_transcribe_completed inference_seconds=1.870
final_insert_decision target_safe=true
final_insert_sent method=unicode sent_chars=59
```

This is the minimum expected receipt for claiming that mouse-driven dictation is working.
