# GlitchScribe Setup Performance Optimization Roadmap — 2026-08-09

## Executive finding

The largest speed opportunities are in the streaming architecture, not replacing the current Whisper checkpoint with another “Turbo” model.

The current machine has enough headroom for a two-lane design:

- **RTX 5060 Ti 16 GB, compute capability 12.0:** final-quality recognition and/or the current Distil model.
- **RTX 2070 SUPER 8 GB, compute capability 7.5:** a small cache-aware streaming model for partials, if the native benchmark proves its latency is acceptable.

The best immediate software optimization is to stop asking the full Whisper path to produce timestamped word alignment over a 28-second rolling window on every partial pass.

## Verified current state

- Windows 10/11 host; CUDA toolkit 12.8; driver 591.44.
- RTX 5060 Ti: approximately 12.3 GB free while GlitchScribe is warm.
- RTX 2070 SUPER: approximately 7.96 GB free and almost idle.
- PyTorch: 2.13.0+cu130; CUDA available.
- CTranslate2: 4.8.1.
- CTranslate2 reports support for `int8`, `int8_float16`, `float16`, `bfloat16`, and related types on CUDA.
- Production config selects `cuda:0`, `int8`, Distil-Large-v3.5, two-pass recognition, and a 28-second maximum partial window.
- Production config currently has `streaming.interval_seconds=0.08` but `streaming.minimum_new_audio_seconds=0.93`. The worker polls frequently but cannot submit a new partial until nearly one second of audio has arrived.
- GlitchScribe was not changed during this study.

## Local measurements

Fixture: the repository's 11-second, 16 kHz mono JFK WAV. All measurements used the already-installed local runtime and the RTX 5060 Ti.

### Partial window size

Timestamp-free, greedy, no-VAD partial decoding:

| Window | Mean decode | Relative to 28 s |
|---:|---:|---:|
| 4 s | 0.291 s | 59% faster |
| 8 s | 0.333 s | 53% faster |
| 12 s | 0.401 s | 43% faster |
| 20 s | 0.621 s | 12% faster |
| 28 s | 0.709 s | baseline |

The model still needs enough overlap/context to avoid boundary errors. The practical first target is **12 seconds**, followed by an 8-second experiment for bubble-only previews.

### Timestamp cost at the 28-second window

| Decode mode | Mean decode |
|---|---:|
| Word timestamps and timestamp-token decoding | 0.589 s |
| Word timestamps disabled, timestamp tokens retained | 0.578 s |
| Word timestamps disabled and timestamp tokens disabled | 0.503 s |

A text-only timestamp-free partial is approximately **14.7% faster** than the current timestamped partial. Combining timestamp-free partials with a 12-second window measured approximately **32% faster** than the current 28-second timestamped mode; an 8-second target measured approximately **44% faster**. These are fixture measurements, not guaranteed end-to-end product gains.

### Precision comparison

Controlled same-process warm benchmark with the current model and timestamped decoding:

| Compute type | Mean decode |
|---|---:|
| `int8` | 0.539 s |
| `int8_float16` | 0.557 s |
| `float16` | 0.521 s |
| `bfloat16` | 0.508 s |

BF16 was approximately 5.8% faster than INT8 in this run. This is a small optimization and needs a broader transcription-quality comparison before changing the default. The earlier benchmark showing a slower `int8_float16` result was affected by live GPU contention; precision decisions must use same-process runs.

### FlashAttention status

CTranslate2 exposes `flash_attention=True`, but both INT8 and floating-point tests failed with:

```text
RuntimeError: Flash attention 2 is not supported
```

The source checkout confirms the reason: the existing CTranslate2 build was configured with `WITH_FLASH_ATTN=OFF`, so the `CT2_WITH_FLASH_ATTN` compile-time path is absent. This is a build limitation, not proof that the RTX 5060 Ti cannot run FlashAttention.

### Native runtime baseline

The existing C++ CTranslate2 spike produced approximately 0.844 s mean decode versus approximately 1.039 s in an earlier live-contended Python benchmark. This is an approximately 18.8% raw decode improvement, but the C++ path remains non-production because it lacks tokenizer cleanup, correct text post-processing, VAD, word alignment, and GlitchScribe streaming/insertion integration.

## Ranked improvement options

### P0 — Rolling partial window: 12 seconds first

**Expected impact:** approximately 43% lower partial inference time than the measured 28-second timestamp-free window; potentially larger when combined with text-only decoding.

**Implementation:** retain the complete recording for finalization, but send only the newest 12 seconds to partial recognition. Preserve the existing processed-sample offset and committed-text state. Do not change finalization audio.

**Trade-off:** a shorter window can produce boundary substitutions, especially at the beginning of the rolling window. The bubble can tolerate provisional text; live insertion requires a stability test.

**Prerequisites:** add a partial-window setting and make the partial reconciler explicitly aware that the input is windowed.

**Verification:** compare first-partial latency, stable-text churn, missing leading words, and final transcript equality on short speech, pauses, and 30+ second dictation.

**Rollback:** restore `streaming.maximum_partial_audio_seconds=28.0`.

### P0 — Text-only timestamp-free partials

**Expected impact:** approximately 14.7% faster at the current 28-second window; approximately 32–44% faster when combined with 12–8 second windows in the fixture.

**Implementation:** add a partial-specific backend mode using:

```text
beam_size=1
best_of=1
vad_filter=false
condition_on_previous_text=false
without_timestamps=true
word_timestamps=false
```

The final pass keeps timestamps and the existing full-buffer contract. The bubble should use a text-prefix/suffix stability reconciler instead of depending on word timestamps. Live insertion should remain disabled for this first implementation until the reconciler proves safe.

**Trade-off:** partials may omit punctuation and cannot use the current timestamp committer directly. The final pass remains authoritative.

**Rollback:** use the existing timestamped partial path.

### P0 — Correct the streaming polling cadence

**Expected impact:** lower worker wakeups and Python scheduling overhead; no expected recognition-quality change.

The current effective values are approximately:

```text
interval_seconds = 0.08
minimum_new_audio_seconds = 0.93
```

The interval can be raised to **0.15–0.18 seconds** without delaying a partial that is gated on 0.93 seconds of new audio. This does not make the model faster; it removes unnecessary polling.

**Rollback:** restore 0.08 seconds if a live microphone test shows unacceptable stop/cancel responsiveness.

### P0 — Keep the ASR model resident when VRAM is available

**Expected impact:** removes the cold reload penalty after idle. Previous local runs measured model loading from several seconds to more than 13 seconds depending on contention.

The machine currently has over 12 GB free on the 5060 Ti while the app is warm. For a dedicated voice-dictation profile, set `model.idle_unload_minutes=0` and retain the existing VRAM guard.

**Trade-off:** other local GPU applications lose the memory that the resident model occupies. Keep the current 10-minute policy for a shared-GPU profile.

**Rollback:** restore 10 minutes.

### P1 — Nemotron native partials on the RTX 2070 SUPER

**Expected impact:** potentially the largest architectural improvement for perceived streaming latency.

NVIDIA's Nemotron 3.5 ASR uses a cache-aware FastConformer-RNNT architecture that processes only new audio chunks instead of repeatedly recomputing overlapping buffered windows. NVIDIA publishes configurable 80, 160, 320, 560, and 1120 ms chunks. NVIDIA's English-only streaming model is explicitly recommended for English use cases.

NVIDIA's NeMo-Speech.cpp now provides:

- native C++ inference;
- CUDA and Windows build paths;
- Q8 GGUF model support;
- realtime WebSocket transcription;
- an HTTP server and C/C++ SDK;
- a benchmark-capable CLI.

**Recommended topology:**

- GPU 1 / RTX 2070 SUPER: Nemotron Q8 streaming partials.
- GPU 0 / RTX 5060 Ti: Distil final-buffer recognition.
- CPU/UI: capture, reconciliation, insertion, and overlay.

**Prerequisites:** download the official English streaming Q8 GGUF to D:, build or obtain the Windows CUDA NeMo-Speech.cpp runtime, measure first-partial and sustained realtime latency, and ensure the two lanes do not share the current global inference lock.

**Trade-off:** two resident runtimes and more lifecycle complexity. The 2070 is older and may be slower than the 5060 Ti for a single model; the value comes from cache-aware incremental processing and GPU separation, not from assuming the 2070 is faster.

**Acceptance gate:** first partial under 250 ms at a 320–560 ms chunk target, sustained processing below 0.5x real-time, no dropped chunks, and final transcript quality preserved by the existing Distil final pass.

**Rollback:** disable the partial lane and return to the current Distil rolling-window path.

### P1 — Productionize the native C++ hybrid only after output parity

The existing C++ spike already demonstrates raw decode headroom. The correct scope is not a full UI rewrite. Keep Python for capture, focus safety, settings, insertion, and overlay; use native code only for feature preparation and/or model decode.

Required before adoption:

- exact tokenizer and detokenization parity;
- timestamp-token suppression and cleanup;
- VAD and silence handling;
- word timings or a replacement stability contract;
- cancellation and single-flight behavior;
- structured timing logs with no transcript/audio logging;
- one live focused-field smoke test.

**Rollback:** keep the current Python backend selectable and resident.

### P2 — Build an isolated CTranslate2 FlashAttention runtime

**Expected impact:** unknown; potentially useful for FP16/BF16 attention-heavy paths, but not expected to beat the architectural streaming gain.

The CTranslate2 source contains FlashAttention 2 kernels and the CMake option:

```text
-DWITH_FLASH_ATTN=ON
```

The existing source/build lane used `WITH_FLASH_ATTN=OFF`. Build a separate tree such as `C:\ct2-build-flash` and never replace the production wheel in place. The output must be benchmarked with FP16/BF16 first; the current build rejects all FlashAttention requests because the compile-time path is absent.

**Risks:** CUDA 12.8/SM 12.0 kernel compatibility, long native build time, Python binding integration, and possible output/runtime regressions. Preserve the current wheel and C++ DLL as rollback artifacts.

**Acceptance gate:** successful `flash_attention=True` construction, no fallback warning, lower warm decode than the controlled FP16/BF16 baseline, identical text on the focused corpus, and a bounded startup/cleanup smoke.

### P2 — Add BF16/FP16 as measured precision choices

The installed runtime supports BF16 and the RTX 5060 Ti benchmark made BF16 the fastest measured precision by a small margin. Add it only as an explicit experimental choice after a real-audio quality comparison. Do not assume INT8 is always fastest on this Blackwell GPU.

**Rollback:** keep INT8 as the production default.

## Options explicitly deprioritized

- **OpenAI Whisper Large v3 Turbo CT2:** measured warm mean 1.205 s; did not beat current Distil.
- **CrisperWhisper Turbo on Windows Transformers:** measured warm mean 12.584 s; useful for verbatim/word timing, not speed on this Windows backend.
- **Qwen3-ASR-1.7B:** strong quality challenger, but no local speed figure yet; its isolated CUDA environment setup stalled and was removed. Do not use it as a speed claim.
- **Multiple CTranslate2 workers or tensor parallelism:** intended for concurrent batches or oversized models, not one interactive dictation stream. They can add contention and latency.
- **Moving the existing Distil model to the RTX 2070:** likely slower for the single final path. Use the 2070 for the small streaming lane only if measured end-to-end.
- **Torch `torch.compile` for faster-whisper:** faster-whisper uses CTranslate2, not a PyTorch model execution path. Torch compile should be considered only for the Crisper/Nemotron Transformers backend after profiling, not as a generic faster-whisper switch.

## Recommended implementation sequence

1. Add benchmark/instrumentation fields for partial window, decode mode, queue wait, and first-partial latency. Never log transcript/audio content.
2. Implement timestamp-free text-only partials behind an experimental setting.
3. Set the partial window to 12 seconds and compare against 28 seconds.
4. Change polling cadence to 0.15–0.18 seconds while preserving the new-audio gate.
5. Test resident-model mode with `idle_unload_minutes=0` on a dedicated voice profile.
6. Acquire/build Nemotron English Q8 through NeMo-Speech.cpp and benchmark it on GPU 1.
7. Integrate dual-lane partial/final processing only if the measured streaming gate passes.
8. Build CTranslate2 FlashAttention separately and benchmark it only after the lower-risk changes are measured.

## Sources

Official and primary sources reviewed:

- CTranslate2 4.8.1 quantization: https://opennmt.net/CTranslate2/quantization.html
- CTranslate2 4.8.1 Whisper API: https://opennmt.net/CTranslate2/python/ctranslate2.models.Whisper.html
- CTranslate2 parallelism: https://opennmt.net/CTranslate2/parallel.html
- faster-whisper benchmarks and options: https://github.com/SYSTRAN/faster-whisper
- NVIDIA Nemotron 3.5 ASR model card: https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b
- NVIDIA NeMo-Speech.cpp: https://github.com/NVIDIA/NeMo-Speech.cpp
- whisper.cpp Windows/CUDA/VAD reference: https://github.com/ggml-org/whisper.cpp
- PyTorch inference mode: https://docs.pytorch.org/docs/2.8/generated/torch.autograd.grad_mode.inference_mode.html
- PyTorch compile/CUDA graph modes: https://docs.pytorch.org/docs/2.8/generated/torch.compile.html
- NVIDIA CUDA Programming Guide: https://docs.nvidia.com/cuda/cuda-programming-guide/index.html

SearXNG was used for corroboration at `127.0.0.1:8888`; several broad queries returned irrelevant results, so conclusions rely on the direct official sources above and local measurements rather than search snippets.
