# GlitchScribe Native Rewrite — Parent Decision Synthesis

**Date:** 2026-08-09
**Project:** DrewLocalVoice / GlitchScribe
**Decision status:** Provisional architecture decision complete; benchmark gate still open
**Live product:** Untouched during research

## Executive decision

Do **not** perform a full rewrite yet.

The best next architecture is a **phase-gated Rust native boundary around the existing Python/CTranslate2 product**, not a replacement of the entire application:

```text
Rust: WASAPI/audio boundary, ring buffer, optional endpointing, hotkey/Win32 helpers
Python: existing orchestration, safety policy, Tk overlay during the POC
CTranslate2/CUDA: existing faster-whisper inference path
```

Rust should replace only measured bottlenecks. The native STT backend should remain unchanged until a same-machine benchmark proves that whisper.cpp or another backend is faster and equally reliable.

## Evidence acceptance

### Canonical primary lane

- 18 evidence records after parent supplementation.
- 9 unique URL domains calculated from actual evidence URLs.
- 9 high-impact URLs directly verified by the parent.
- Required threshold of 8 domains is met.
- Effective evidence route: local SearXNG discovery plus bounded direct extraction. SearXNG was reachable but technically noisy; the MiniMax route was not independently verified for the worker runs and is disclosed as a limitation.

### Desktop/runtime specialist

- 11 records in the specialist JSONL.
- 6 unique URL hostnames in the actual JSONL; the worker’s logical-domain count was 7 because GitHub sub-organizations were counted separately.
- Useful coverage: cpal/WASAPI, winit, Tauri/WebView2, Windows APIs, Rust, C++, C#/.NET, Go, Zig, ONNX Runtime.
- Main conclusion: Rust has the strongest product balance; C++ has the most direct CUDA path; C# has the strongest UIA path.

### Inference specialist

- 10 records, including one inferred/cross-reference record that is not independent primary evidence.
- 5 URL hostnames plus the inferred record.
- Useful coverage: whisper.cpp/GGML, faster-whisper/CTranslate2, GGML, TensorRT, TensorRT-RTX, Candle, ONNX-related paths.
- Main conclusion: CTranslate2’s native kernels, quantization, and scheduling remain the strongest evidenced current backend for this application.

## Current local baseline

From 15 paired redacted runtime events:

| Stage | Measured reference |
|---|---:|
| Warm Whisper inference median | 802 ms |
| Stop → transcription median | 815 ms |
| Final handoff → insertion median | 184 ms |
| Short warm inference range | 688–767 ms |
| Longer example inference range | 1.468–1.870 s |

Python is not executing Whisper kernels. `faster-whisper` calls the native CTranslate2/CUDA runtime and releases the GIL around the expensive operation. A language rewrite alone should therefore not be expected to produce a dramatic inference improvement.

## Language decision matrix

| Option | Raw runtime potential | Windows audio/UI | GPU/STT integration | Product risk | Decision |
|---|---|---|---|---|---|
| **Rust** | Excellent | cpal/WASAPI, windows-rs, winit/Tauri | C ABI/FFI; strong shell, moderate backend work | Medium | **Preferred native product language** |
| **C++** | Best direct path | Direct WASAPI/Win32 | Native CUDA/CTranslate2/whisper.cpp | High memory-safety risk | **Benchmark oracle/backend option** |
| **C#/.NET** | Very good | Strongest UIA/WPF/WinUI story | P/Invoke/C++ bridge needed | Medium-low | Windows UI alternative, not speed default |
| **Go** | Very good startup/build | Weaker WASAPI/UI ecosystem; CGO likely | Native bridge possible; no mature direct path found | Medium | Lower priority |
| **Zig** | Excellent low-level control | C interop possible, thinner desktop ecosystem | C ABI possible | High ecosystem/maintenance risk | Experimental only |
| **Current Python** | Good enough when warm | Already working and tested | Best proven path: faster-whisper/CTranslate2/CUDA | Lowest immediate risk | **Keep as reference and rollback** |

### Why Rust wins the product decision

Rust provides the best combination of:

- memory-safe native concurrency;
- direct Windows bindings through `windows`/`windows-sys`;
- WASAPI-capable audio through `cpal`;
- C ABI access to whisper.cpp or other native libraries;
- small self-contained deployment options;
- safer long-term systems maintenance than C++;
- less Windows UI/backend friction than Go or Zig.

This is a product-engineering decision, not evidence that Rust kernels are faster than C++ or CTranslate2.

## Backend decision

### Keep: faster-whisper/CTranslate2/CUDA

CTranslate2 is already a C++/CUDA runtime with layer fusion, quantization, batch reordering, in-place operations, caching allocators, and Whisper support. Rewriting the outer orchestration in Rust does not remove these advantages.

### Evaluate: whisper.cpp/GGML

whisper.cpp is the strongest native fallback:

- C/C++ implementation;
- clean C API suitable for Rust FFI;
- GGML CUDA support;
- Windows MSVC/MinGW support;
- quantized models;
- built-in VAD/examples.

The public repository benchmark puts whisper.cpp and faster-whisper close for long single-stream fp16 throughput on an RTX 3070 Ti, but that is not an RTX 2070 SUPER dictation benchmark. It must be tested locally.

### Experimental: TensorRT/TensorRT-RTX

TensorRT is technically attractive because NVIDIA documents kernel fusion, quantization, and RTX support including Turing-class GPUs. TensorRT-RTX also documents AOT/JIT engine generation and a compact runtime.

However, the evidence does **not** establish a Whisper-specific TensorRT-RTX result. ONNX export, encoder-decoder conversion, engine building, WER validation, CUDA compatibility, and first-run behavior are all open risks. This belongs after the Rust boundary and whisper.cpp benchmark, not before them.

### Defer: Candle/Burn/ONNX replacement

Candle has a Rust Whisper example and CUDA support, but the parent-verified evidence showed Windows CUDA/DLL integration friction and no useful Whisper latency/WER benchmark for this product. Burn has even less direct evidence. ONNX Runtime is a useful execution platform but adds model export/conversion and a second GPU runtime without proof of improvement.

## Critical correction: batched inference

The faster-whisper repository’s `batch_size=8` result demonstrates **throughput improvement on a long batchable workload**. It does not prove that one interactive dictation utterance becomes four times faster.

Before using `BatchedInferencePipeline` for GlitchScribe, measure:

1. one utterance, one request;
2. multiple independent utterances queued together;
3. chunked live audio with acceptable finalization delay;
4. VRAM and first-result latency;
5. transcript quality and ordering.

Treat batching as a throughput experiment, not an automatic interactive-latency optimization.

## Prioritized implementation roadmap

### Phase 0 — Measure the current hot path

Create a bounded benchmark harness using the existing runtime event schema. Record p50/p95/max for:

- target capture;
- hotkey/mouse to recording;
- audio callback jitter and overruns;
- stop to inference entry;
- CTranslate2 inference;
- segment/word extraction;
- final safety validation;
- Unicode insertion.

Also compare `word_timestamps=True` versus `False` if product behavior permits. The current code explicitly requests word timestamps, which may be useful but should not be assumed free.

### Phase 1 — Optimize without changing language

Keep the current app and test:

- persistent warm model;
- preallocated/reused audio buffers;
- unnecessary NumPy copy reduction;
- endpointing/VAD thresholds;
- word-timestamp cost;
- single-request versus batch throughput;
- model profile and CUDA library loading;
- UI handoff timing.

This phase has the lowest risk and may beat a shell rewrite.

### Phase 2 — Rust native-boundary POC

Build an isolated Rust component, not a replacement app:

- `cpal`/WASAPI capture;
- fixed-size shared-memory or lock-free ring buffer;
- explicit event protocol to Python;
- optional direct `SendInput`/target helper;
- no JSON serialization for every audio block;
- no subprocess spawn per callback;
- existing Python STT and safety policy remain authoritative.

Go/no-go: continue only if the native boundary improves measured end-to-end p50/p95 or callback reliability enough to matter. If Python overhead is below roughly 50 ms outside inference, do not expand the bridge merely for aesthetics.

### Phase 3 — Native backend POC

Benchmark whisper.cpp/GGML CUDA against the current CTranslate2 path using:

- identical local audio;
- identical model family/quality target;
- same warm/cold conditions;
- same RTX 2070 SUPER;
- same target safety and insertion path;
- WER/semantic review on a fixed local sentence set.

No backend swap without a verified receipt.

### Phase 4 — Full Rust shell, only if justified

Only after Phases 0–3 prove that the shell or backend is the actual bottleneck. Preserve the Python launcher/profile as a rollback path until native acceptance is complete.

## Go/no-go gates

A native implementation must satisfy all of these:

- at least 20% end-to-end p50 improvement, or a clearly meaningful p95/jitter improvement;
- no unsafe target insertion;
- no audio callback dropout in the bounded acceptance batch;
- no material quality regression;
- no silent CPU/GPU fallback;
- no credential/transcript/audio leakage in logs;
- reproducible Windows build and rollback;
- memory/VRAM within the documented budget.

## Final recommendation

For the fastest practical GlitchScribe:

1. **Do not rewrite the whole application now.**
2. **Keep faster-whisper/CTranslate2/CUDA as the reference backend.**
3. **Measure current Python stage costs more precisely.**
4. **Build a small Rust audio/Win32 boundary POC only where measurements justify it.**
5. **Benchmark whisper.cpp directly on the RTX 2070 SUPER before changing STT backends.**
6. **Treat TensorRT-RTX as a later experimental track.**
7. **Do not assume throughput batching improves one interactive utterance.**

This gives the best speed-to-risk ratio and preserves the currently working product while still pursuing a genuinely native high-performance path.

## Source artifacts

- `2026-08-09-native-rewrite-dossier.md`
- `2026-08-09-native-rewrite-manifest.json`
- `2026-08-09-native-rewrite-evidence.jsonl`
- `2026-08-09-native-desktop-ecosystem-specialist.md`
- `2026-08-09-native-desktop-ecosystem-specialist-evidence.jsonl`
- `2026-08-09-native-inference-backend-specialist.md`
- `2026-08-09-native-inference-backend-specialist-evidence.jsonl`
- `2026-08-09-native-rewrite-benchmark-spec.md`

## Research limitations

- Local SearXNG was reachable but returned poor technical relevance for several specialized queries.
- The worker lanes used direct extraction of vetted official sources rather than an independently verified MiniMax research-agent route.
- Public performance figures are mostly vendor/repository benchmarks on RTX 3070 Ti, A10G, or other systems—not Drew’s RTX 2070 SUPER.
- No live whisper.cpp, TensorRT, Candle, Rust audio, or batch-interactive benchmark has been run yet.
