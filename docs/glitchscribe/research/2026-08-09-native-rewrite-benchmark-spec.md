# GlitchScribe Native Rewrite Benchmark Specification

**Status:** Draft gate for the native-rewrite research lane
**Date:** 2026-08-09
**Current reference:** Python 3.11 + Tkinter/Win32 + sounddevice/WASAPI + faster-whisper/CTranslate2 CUDA
**Hardware:** RTX 2070 SUPER class, 8 GB VRAM, Windows 10

## Rule

No full rewrite is authorized because a language is native. A candidate must beat the current product on the relevant end-to-end path while preserving audio, target safety, insertion, and transcription quality.

## Reference baseline

Measured from redacted runtime events on live app PID `44928`:

| Metric | Reference |
|---|---:|
| Paired runs | 15 |
| Warm Whisper inference median | 802 ms |
| Stop → transcription median | 815 ms |
| Transcription finish → insertion median | 184 ms |
| Recent short warm inference range | 688–767 ms |
| Long example inference range | 1.468–1.870 s |
| Model | distil-large-v3.5 |
| Compute | CUDA int8_float16 |
| Audio | 16 kHz WASAPI headset microphone |
| Idle unload | Disabled |

The user’s speaking duration is not a language-runtime bottleneck and must be reported separately.

## Candidate proof-of-concepts

### POC A — Native boundary, existing STT

Rust or C++ owns WASAPI/cpal audio, hotkey, target capture, overlay, and insertion. Existing Python STT remains behind a local IPC boundary.

**Purpose:** Measure how much latency is outside Whisper and reduce Python/UI/audio jitter with the smallest migration risk.

### POC B — Rust shell + C ABI Whisper backend

Rust owns the desktop application; `whisper.cpp`/ggml or another C ABI backend owns inference.

**Purpose:** Measure a true native shell and model-runtime path without binding Rust to Python.

### POC C — C++ direct application

Win32/WASAPI/whisper.cpp/SendInput in one native process.

**Purpose:** Establish the raw-speed ceiling and packaging baseline, not necessarily the preferred long-term product language.

### POC D — C#/.NET Windows application + native STT

WinUI/WPF/Win32 interop with whisper.cpp or ONNX Runtime.

**Purpose:** Compare Windows UI/productivity velocity against Rust/C++ while retaining native API access.

### POC E — Hybrid Python + Rust extension

Rust extension only for audio ring buffer, VAD/endpointing, and target/input helpers; Python keeps orchestration and existing CTranslate2.

**Purpose:** Lowest-risk optimization if the measurements show Python callbacks/UI handoff are material.

Go and Zig are research candidates but should not receive a full POC unless their source evidence reveals a concrete advantage for this Windows/GPU workload.

## Required measurements

Every candidate must report cold and warm values using the same model, audio files, microphone profile, and target fixture:

1. Process launch → UI ready.
2. Process launch → model ready.
3. First hotkey/mouse click → recording active.
4. Audio callback jitter and dropped/overrun blocks.
5. Stop → transcription start.
6. Stop → transcription complete.
7. Whisper inference time.
8. Transcription complete → safe target validation.
9. Target validation → text inserted.
10. Full stop → insertion latency.
11. Peak private working set.
12. Peak and steady VRAM.
13. CPU utilization during capture and inference.
14. Package size and clean-machine install time.
15. Crash/restart behavior after 100 short dictation runs.

Report p50, p95, maximum, sample count, and failures. Never report only the fastest run.

## Quality and safety gates

A candidate fails regardless of speed if it has any of these:

- Transcript quality materially worse than the reference on the fixed sentence set.
- Any password/secure-target insertion bypass.
- Any insertion into the overlay or the wrong target HWND.
- Audio callback overruns or dropped first syllables.
- GPU/CPU fallback silently replacing the selected backend.
- Missing Unicode handling for non-ASCII and surrogate-pair text.
- Unbounded process/thread growth.
- Credential, transcript, audio, or clipboard leakage in logs.

## Proposed go/no-go thresholds

These are decision gates, not assumed results:

- **Warm end-to-end:** at least 20% p50 improvement, or clearly better p95/jitter with no p50 regression.
- **Cold startup:** at least 50% process-to-model-ready improvement if the candidate claims startup as its main benefit.
- **Memory:** no worse than the reference unless the speed improvement is at least 2x and the user explicitly accepts the trade-off.
- **Quality:** no material regression on the fixed local sentence set.
- **Reliability:** zero unsafe insertions and zero audio-dropout failures in the bounded acceptance batch.
- **Maintainability:** build/reproducible install documented for Windows and rollback remains one launcher/config switch away.

## Test corpus

- 20 short phrases: 2–8 seconds.
- 10 punctuation/number phrases.
- 10 non-ASCII phrases.
- 5 long phrases: 30–60 seconds.
- 5 quiet/no-speech cases.
- 5 noisy/background cases.
- Win32 editable target.
- WinForms/WPF editable target.
- Browser/editor target.
- Password/secure target rejection.

Audio corpus should be local and content-safe; logs contain only case IDs and metrics.

## Interpretation rules

- If POC A wins, keep Python STT and move only the measured boundary native.
- If POC B wins decisively without quality or packaging regressions, prefer Rust shell + C ABI backend for the next product generation.
- If POC C is fastest but Rust/C# has materially better maintainability, use C++ as a benchmark oracle rather than automatically choosing it.
- If C# matches native speed and has lower Windows integration cost, it is a valid product candidate.
- If all native POCs remain within noise of the current warm path, do not rewrite; optimize model/backend/endpointing instead.

## Rollback

Keep the current Python launcher, model files, config schema, runtime log format, and insertion safety policy until a native candidate passes every gate. A failed POC must be removable without changing the working app’s live profile or deleting model/cache data.
