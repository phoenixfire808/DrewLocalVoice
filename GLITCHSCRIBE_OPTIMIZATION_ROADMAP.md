# GlitchScribe Optimization Roadmap

**Project:** DrewLocalVoice / GlitchScribe
**Roadmap date:** 2026-08-09
**Owner:** Drew + parent Hermes session
**Status:** Active; Phase 0 acceptance hardening is in progress
**Canonical evidence:** `docs/glitchscribe/research/2026-08-09-voice-optimization-dossier.md`
**Canonical run checklist:** `GLITCHSCRIBE_RUNTIME_CHECKLIST.md`
**Canonical handoff tracker:** `GLITCHSCRIBE_RESTORATION_TRACKER.md`

> This roadmap is deliberately implementation-oriented. Every major capability has a default, alternatives, trade-offs, prerequisites, acceptance gate, and rollback path. The Windows microphone/global-hotkey/text-insertion boundary stays native; Docker is reserved for isolated, non-latency-critical services.

## 1. Product goals

1. Dictation starts reliably from either the configured hotkey or the visible mouse control.
2. The focused editable target is preserved when the overlay appears or is clicked.
3. Audio capture uses a stable, name-matched WASAPI endpoint rather than a volatile numeric index.
4. CUDA inference remains fast on the RTX 2070 SUPER without VRAM-risky batching.
5. Text insertion is fail-closed, privacy-safe, and observable without logging transcript contents.
6. Every normal run can be verified with a short, repeatable checklist and a bounded diagnostic receipt.
7. Optimization changes are benchmarked one variable at a time and remain easy to roll back.

## 2. Current verified baseline

| Area | Current state | Evidence / implication |
|---|---|---|
| Model | `distil-large-v3.5`, CUDA `int8_float16` | Live inference completed in 1.664–1.870 seconds in recent focused runs. |
| CUDA | CTranslate2/faster-whisper CUDA path with pip CUDA DLL discovery | Keep explicit CUDA/ cuDNN pins; do not replace the working runtime casually. |
| GPU | RTX 2070 SUPER class, 8 GB VRAM | Avoid `batch_size=8 fp16` until a measured memory gate proves safe. |
| Microphone | Name-matched WASAPI headset endpoint; runtime numeric index is allowed to drift | Persist name/API, re-enumerate each launch, and log the resolved index. |
| Idle model unload | Disabled (`idle_unload_minutes=0`) | Prevents the first-hotkey `engine_reloading` no-op. Rollback backup exists on D:. |
| Hotkey | Current live config is `Ctrl + Alt + Space` | Drew’s durable preference is `Ctrl + Shift + A`; reconcile deliberately, not during a working-state repair. |
| Mouse action | Verified start/stop through overlay | `control_click` → recording → microphone → stop → final insertion. |
| Mouse target | Fixed with idle external-target watcher and final focus restoration | Final acceptance: `target_safe=true`, `final_insert_sent=true`, Unicode, 59 chars. |
| Logging | Append-only privacy-safe JSONL | Transcript/audio/clipboard contents remain excluded. |
| Focused tests | `tests/test_dictation_features.py` | 53 tests pass through direct unittest invocation. |

## 3. Acceptance contract

A change is accepted only when all applicable gates pass:

- `py_compile` passes for touched Python modules.
- The focused test file passes, or a narrower test is added and passes with a documented reason.
- A real runtime smoke produces fresh events from the new code.
- UI changes receive a visual/manual acceptance step; logs alone are insufficient.
- No transcript, audio, clipboard, prompt, or selected-text content appears in logs.
- A rollback backup exists before live config or process changes.
- The tracker records files changed, verification receipts, blockers, and next intent.
- Unrelated working-tree changes and malformed legacy artifacts remain untouched.

## 4. Phased roadmap

### Phase 0 — Reliability and mouse acceptance (current)

**Status:** Implemented; final commit pending after tracker/research integration.

Completed in this pass:

- Added overlay pointer interaction receipts.
- Added local pointer capture/release during drag and resize.
- Added exact control geometry diagnostics.
- Added idle external foreground-target tracking.
- Mouse-start now uses the last safe external target instead of the overlay HWND.
- Final insertion restores the recorded target before the safety check.
- Verified mouse start/stop against a native editable Windows target.

Acceptance receipt:

```text
control_click:Start or stop dictation
recording_start target_window=530076
microphone_started device_index=91
microphone_stopped peak=0.03572924
whisper_transcribe_completed inference_seconds=1.870
final_insert_decision target_safe=true
final_insert_sent method=unicode sent_chars=59
```

Rollback: restore the pre-mouse-fix source backup/commit and remove only the new runtime config if a regression appears.

### Phase 1 — One-command health gate

**Default:** Add a local, read-only `doctor`/acceptance command that emits structured JSON and a human summary.

Checks:

- Exact launcher/app liveness and parent-child ownership.
- Fresh `engine_ready` event.
- CUDA device, compute type, CTranslate2 version, and free VRAM.
- Resolved microphone name, host API, channels, sample rate, and numeric index.
- 0.5-second bounded capture with privacy-safe peak/RMS only.
- Hotkey listener status.
- Overlay visibility and control rectangles.
- Last external target HWND and process identity.
- Last pipeline outcome and failure category.

Alternatives:

- **Inline-only diagnostics:** fastest, but hard to run without the app.
- **Standalone doctor:** easiest to automate, but must not import the full UI or load Whisper unnecessarily.
- **OpenTelemetry SDK:** useful if metrics need export, but unnecessary dependency weight for the first local-only gate.

Prerequisites: stabilize event names and create a schema version.
Acceptance: one command exits non-zero on a real broken CUDA/mic/hotkey/overlay state and does not expose secrets.
Rollback: keep the existing JSONL logger and remove only the doctor entry point.

### Phase 2 — Audio capture and endpointing

**Default:** Keep WASAPI shared mode and name-based device matching; add measured low-latency stream settings before changing endpoint behavior.

Options:

| Option | Default decision | Trade-off |
|---|---|---|
| WASAPI shared | Keep | Stable and compatible; slightly higher latency than exclusive mode. |
| WASAPI exclusive | Benchmark-only opt-in | Lower latency, but can lock the endpoint and fail when another app owns it. |
| Fixed PortAudio blocksize | Measure 512/1024/2048 | Smaller blocks reduce latency but increase callback pressure/dropout risk. |
| Silero VAD | Phase 2 experiment | Very low CPU cost and stronger endpointing; adds Torch/ONNX dependency and tuning work. |
| Existing silence detector | Keep fallback | Fewer dependencies and proven path; may cut speech or wait too long in edge cases. |

Implementation order:

1. Measure current hotkey-to-first-audio and stop-to-transcription latency.
2. Add 300–400 ms audio preroll if not already covered by the existing 400 ms seed.
3. Add VAD behind a feature flag; compare false-stop/false-continue cases.
4. Only then test blocksize and exclusive mode.

Acceptance: 20 short phrases across silence/noise conditions, no missing first syllables, no callback overrun, and no worse normal-path latency.
Rollback: feature flag to existing detector and current shared-mode stream.

### Phase 3 — Insertion reliability

**Default:** Preserve current Unicode insertion as the working path, then add UI Automation as a capability probe and clipboard fallback as a controlled recovery path.

Preferred chain:

1. Validate target HWND/process/focused control.
2. Try UI Automation text pattern only when the control exposes a compatible editable pattern.
3. Use Unicode `SendInput` for supported equal-integrity targets.
4. Use clipboard/paste only with focus verification, clipboard backup/restore, and explicit failure receipts.
5. Refuse password/secure/unknown fields.

Trade-offs:

- UI Automation is semantically cleaner but unsupported by some Electron/terminal/password controls.
- `SendInput` is fast but subject to UIPI and keyboard-state interference.
- Clipboard fallback is broadly compatible but has visible side effects and restoration risk.

Acceptance: Win32, WinForms, WPF, browser text box, terminal, elevated app, password field, and missing-target cases each produce the expected safe result.
Rollback: retain the current Unicode-only policy behind a configuration flag.

### Phase 4 — Mouse/overlay UX

**Default:** Keep the no-activate overlay, local pointer capture only during active drag/resize, and explicit target restoration.

Required controls:

- Start/stop action click.
- Settings click.
- Hide click.
- Drag with pointer capture.
- Resize with pointer capture.
- Right-click/action wheel behavior.
- Escape/hide behavior.
- Hover and pressed visual states.

Important constraints from Tk documentation:

- `bind` routes button/motion/wheel events through widget bindtags.
- `grab_set` confines pointer events to a widget subtree and must always be paired with `grab_release`.
- A global grab is unsafe; this app should remain local-grab only.
- Overlay mouse interaction must never destroy the saved external target.

Acceptance: visual inspection plus fresh `overlay_mouse_event` receipts for every control and drag/resize transition.
Rollback: disable the new capture path and preserve ordinary bindings.

### Phase 5 — Model and latency benchmarking

**Default:** Keep `int8_float16`, no batching, and benchmark only after the health gate is stable.

Benchmark matrix:

- `distil-large-v3.5` vs the smallest acceptable model.
- `int8_float16` vs `float16`.
- Beam size 1/3/5.
- Word timestamps on/off.
- Final-only vs partial streaming.
- Warm vs cold inference.
- 5 s / 15 s / 60 s audio.

Record only:

- audio seconds
- inference seconds
- model/runtime identifiers
- VRAM before/after
- output character count
- error class

Do not adopt batching on the RTX 2070 SUPER without a measured free-VRAM gate.
Acceptance: latency, memory, and word-error-quality results are stored in a versioned benchmark report.
Rollback: restore the current `int8_float16` profile.

### Phase 6 — Packaging and operational hardening

- Pin the proven CUDA/CTranslate2 combination.
- Keep Windows microphone, global hotkey, overlay, UI Automation, and text insertion native.
- Use Docker for optional research/benchmark/reporting services, not for the latency-critical desktop boundary.
- Add startup migration checks for device name/index drift.
- Add bounded crash recovery and a profile-owned backup directory.
- Add a redacted support bundle generator.

Acceptance: clean-machine installation, restart recovery, config rollback, and no credential/transcript leakage.
Rollback: preserve the current Python launcher and requirements file until the packaged path passes independent acceptance.

## 5. Research evidence used

- **S1 — faster-whisper:** https://github.com/SYSTRAN/faster-whisper
- **S2 — Microsoft SendInput:** https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- **S3 — Python tkinter:** https://docs.python.org/3/library/tkinter.html
- **S4 — Silero VAD:** https://github.com/snakers4/silero-vad
- **S5 — python-sounddevice:** https://python-sounddevice.readthedocs.io/en/0.5.3/
- **S6 — Microsoft UI Automation:** https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nn-uiautomationclient-iuiautomation
- **S7 — CTranslate2:** https://github.com/OpenNMT/CTranslate2
- **S8 — Tcl/Tk bind:** https://www.tcl-lang.org/man/tcl8.6/TkCmd/bind.htm
- **S9 — Tcl/Tk grab:** https://www.tcl-lang.org/man/tcl8.6/TkCmd/grab.htm
- **S10 — OpenTelemetry Python instrumentation:** https://opentelemetry.io/docs/languages/python/instrumentation/
- **S11 — ONNX Runtime Python/GPU packages:** https://onnxruntime.ai/docs/get-started/with-python.html

### Research limitations

- No direct RTX 2070 SUPER faster-whisper benchmark was found; RTX 3070 Ti data is only a same-class proxy.
- The worker’s evidence collection used local SearXNG/direct extraction; the receipt explicitly says the MiniMax route was specified but not actually routed through Hermes delegation. This is recorded transparently rather than overstated.
- OpenAI’s Whisper PDF was attempted as an additional source but local PDF extraction lacked `pypdf`; it is not counted as accepted evidence.
- Tk pointer grabs and Windows no-activate behavior remain integration-sensitive; live acceptance is mandatory.

## 6. Immediate next intentions

1. Commit the verified mouse target-preservation implementation, roadmap, checklist, and corrected research dossier/manifest.
2. Keep the current working hotkey unchanged until Drew explicitly approves reconciling it to `Ctrl + Shift + A`.
3. Build Phase 1’s read-only doctor command next; do not start VAD/model swaps before baseline measurements exist.
4. Re-run the checklist after every restart or configuration change.

## Native rewrite decision lane — 2026-08-09

- [x] Persisted complete brief: `docs/glitchscribe/research/2026-08-09-native-rewrite-brief.json`.
- [x] Captured current redacted runtime baseline: 15 paired runs, warm inference median `0.802s`, stop-to-transcription median `0.815s`, final handoff-to-insertion median `0.184s`.
- [x] Primary native-rewrite research worker completed; parent corrected the source count to 9 unique URL domains and extended evidence to 18 records.
- [x] Desktop/runtime specialist completed: 11 evidence records across 6 actual URL hostnames; Rust preferred native product language, C++ backend oracle.
- [x] Inference specialist completed: 10 records; CTranslate2 remains the reference backend; whisper.cpp/TensorRT/Candle remain benchmark-gated.
- [x] Parent independently verified 9 high-impact URLs and softened unsupported absolutes about Go, startup speed, GPU optimality, and interactive batching.
- [x] Parent synthesis written: `docs/glitchscribe/research/2026-08-09-native-rewrite-synthesis.md`.
- [ ] Benchmark gate: build a native proof of concept before authorizing a full rewrite.
- [x] Drafted `docs/glitchscribe/research/2026-08-09-native-rewrite-benchmark-spec.md` with cold/warm, audio, GPU, quality, safety, packaging, and rollback gates.
- [ ] Go/no-go: choose a full rewrite only if a native POC improves end-to-end p50/p95 or cold-start/memory targets without unacceptable insertion/UI/audio regressions.
