# Voice Optimization Research Dossier
**Brief ID:** `glitchscribe-voice-optimization-20260809`
**Parent verification:** 2026-08-09
**Status:** Accepted with limitations; coverage expanded to seven domains and eleven evidence records.

## Brief receipt

| Field | Value |
|---|---|
| Objective | Source-grounded optimization of local Windows STT, audio, insertion, overlay mouse, and observability |
| Query lanes | Primary/official, independent measurements, counterevidence |
| Minimum useful coverage | 5+ useful domains |
| Verified coverage | 7 domains, 11 evidence records |
| Search posture | Local SearXNG/direct extraction; no silent cloud fallback |
| Route note | The worker receipt says MiniMax-M2.7-highspeed was specified but not actually routed through Hermes delegation; evidence gathering used local SearXNG/direct URLs. This is not overstated as a completed MiniMax research-agent run. |

## Domain coverage

| Domain | Sources | Use |
|---|---|---|
| github.com | S1, S4, S7 | faster-whisper, Silero VAD, CTranslate2 |
| learn.microsoft.com | S2, S6 | SendInput, UI Automation |
| docs.python.org | S3 | Tkinter API |
| python-sounddevice.readthedocs.io | S5 | PortAudio/sounddevice capture |
| www.tcl-lang.org | S8, S9 | Native Tk bind/grab behavior |
| opentelemetry.io | S10 | Local instrumentation/tracing design |
| onnxruntime.ai | S11 | ONNX CPU/GPU package split and CUDA packaging |

## Executive findings

1. Keep CUDA `int8_float16` as the current RTX 2070 SUPER profile. The faster-whisper data supports the VRAM/latency trade-off; do not enable large batches without a measured free-VRAM gate.
2. Keep name/API-based microphone matching. Numeric PortAudio indices are runtime identifiers and can drift.
3. Benchmark VAD and smaller capture blocks behind flags. Silero VAD is a promising low-overhead endpointing experiment, not an automatic replacement for the proven detector.
4. Preserve the current Unicode insertion path, then add UI Automation capability probing and a clipboard fallback with explicit focus/clipboard safety.
5. Tk `bind` and `grab` semantics explain why pointer capture must be local, short-lived, and paired with release. The live mouse bug was not capture alone: the overlay click also replaced the target foreground window. Idle target tracking plus final restoration fixed the end-to-end path.
6. Use privacy-safe event spans/timings locally first. OpenTelemetry concepts are useful, but adding the SDK is not a Phase 0 requirement.
7. ONNX Runtime is a candidate for VAD/helper lanes, but adding another GPU runtime can create CUDA package conflicts; isolate and benchmark it before adoption.

## q1 — STT architecture and CUDA

**Sources:** S1 faster-whisper; S7 CTranslate2.

- `int8_float16` is the recommended starting point for an 8 GB RTX-class GPU.
- The cited faster-whisper benchmark uses an RTX 3070 Ti proxy, not Drew’s exact RTX 2070 SUPER.
- Batching can dramatically reduce total batch time but raises VRAM pressure and is not appropriate for interactive single-utterance dictation without measurement.
- Warmup must be excluded from steady-state inference timing.
- CTranslate2 CUDA/cuDNN compatibility must remain pinned; version drift can turn a working runtime into a DLL startup failure.
- Partial results can improve perceived latency but add compute and reconciliation complexity; keep final-only as the stable default until baseline measurements are recorded.

**Recommendation:** Keep the current `distil-large-v3.5` + `int8_float16` path. Add benchmark instrumentation before changing model, beam size, timestamps, or batching.

## q2 — Audio capture, device identity, and endpointing

**Sources:** S4 Silero VAD; S5 python-sounddevice.

- Match the configured microphone by stable name/API and re-enumerate fresh each launch.
- Keep WASAPI shared mode as the compatible default; exclusive mode is an opt-in latency experiment because it can lock the endpoint.
- Smaller PortAudio blocks lower latency but increase callback pressure and dropout risk.
- Silero VAD supports 8/16 kHz and reports speech intervals; its small CPU cost makes it suitable for a bounded endpointing experiment.
- Keep a short preroll to avoid losing the first syllable; the current runtime already logs a 400 ms preroll seed.

**Recommendation:** Measure the current detector first, then test Silero behind a feature flag with false-stop/false-continue cases.

## q3 — Windows insertion safety

**Sources:** S2 Microsoft SendInput; S6 Microsoft UI Automation.

- `SendInput` is subject to UIPI and does not reset held-key state.
- Unicode input must handle non-BMP surrogate pairs correctly.
- UI Automation is the canonical capability probe for focused editable controls, but not every Electron, terminal, password, or custom control exposes the needed pattern.
- Clipboard fallback is broad but has focus and restoration side effects.
- The target must be captured before the overlay appears, revalidated before insertion, and rejected for password/secure controls.

**Recommendation:** Preserve current fail-closed Unicode insertion. Add UIA and clipboard as explicitly observable fallback strategies rather than silently bypassing safety.

## q4 — Tk/Win32 mouse and overlay interaction

**Sources:** S3 Python tkinter; S8 Tcl/Tk bind; S9 Tcl/Tk grab.

- Tk `bind` routes `ButtonPress`, `ButtonRelease`, `Motion`, and `MouseWheel` events through widget bindtags.
- A local `grab_set` restricts pointer events to the widget subtree; `grab_release` is mandatory on release and recovery.
- A global grab is dangerous and should not be used for this app.
- A no-activate overlay and pointer grab have Windows-specific timing sensitivity.
- The live failure was proven with a fresh event receipt: the click reached the action control, but the overlay became the insertion target. The fix tracks the last external foreground HWND while idle and restores it before the final safety check.

**Live acceptance:** `control_click` → external `recording_start` target → capture → transcription → `target_safe=true` → `final_insert_sent`.

## q5 — Observability

**Sources:** S10 OpenTelemetry; existing project runtime event design.

- Instrumentation should represent bounded operations as spans/stages: trigger, capture, transcription, target validation, insertion.
- Local JSONL is sufficient for Phase 0; an SDK/exporter should not be added until there is a real backend or cross-process trace need.
- Keep attributes numeric/categorical and redact all user content.
- A read-only doctor command should combine process, engine, audio, overlay, target, and latest pipeline status.

## q6 — ONNX/runtime alternatives and counterevidence

**Source:** S11 ONNX Runtime.

- ONNX Runtime has separate CPU/GPU packages and CUDA-specific installation paths.
- It is a plausible VAD/helper runtime, but installing another GPU stack can conflict with CTranslate2’s working CUDA dependencies.
- Do not add ONNX Runtime to the production venv until an isolated benchmark proves value and dependency compatibility.

## Parent-verified current acceptance

The latest mouse-driven native editable-target smoke produced:

```text
control_click:Start or stop dictation
recording_start target_window=530076
microphone_started device_index=91 peak=0.03572924
microphone_stopped elapsed_seconds=5.313
whisper_transcribe_completed inference_seconds=1.870
final_insert_decision target_safe=true
final_insert_sent method=unicode sent_chars=59
```

## Limitations

- RTX 2070 SUPER was not directly benchmarked by the collected faster-whisper source; RTX 3070 Ti is only a same-class proxy.
- The worker’s MiniMax route claim is qualified by its own receipt: the route was specified, but the actual evidence collection used local SearXNG/direct extraction rather than a Hermes-routed MiniMax research-agent call.
- OpenAI’s Whisper PDF was attempted but local PDF extraction lacked `pypdf`; it is not counted as accepted evidence.
- Independent third-party RTX 2070 SUPER measurements were not found in this bounded run.
- UI acceptance remains mandatory for overlay behavior; source documentation cannot prove the live Windows event route.

## Sources

- S1: https://github.com/SYSTRAN/faster-whisper
- S2: https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- S3: https://docs.python.org/3/library/tkinter.html
- S4: https://github.com/snakers4/silero-vad
- S5: https://python-sounddevice.readthedocs.io/en/0.5.3/
- S6: https://learn.microsoft.com/en-us/windows/win32/api/uiautomationclient/nn-uiautomationclient-iuiautomation
- S7: https://github.com/OpenNMT/CTranslate2
- S8: https://www.tcl-lang.org/man/tcl8.6/TkCmd/bind.htm
- S9: https://www.tcl-lang.org/man/tcl8.6/TkCmd/grab.htm
- S10: https://opentelemetry.io/docs/languages/python/instrumentation/
- S11: https://onnxruntime.ai/docs/get-started/with-python.html
