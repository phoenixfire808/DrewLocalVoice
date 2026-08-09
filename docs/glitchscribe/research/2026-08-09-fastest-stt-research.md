# Fastest STT Options Research — 2026-08-09

## Scope

Find the fastest practical local speech-to-text path for GlitchScribe on Windows, without accepting a model-card label as proof. Separate interactive single-stream latency from offline batch throughput, and separate raw decode speed from a usable production transcript.

## Discovery and source boundary

The preferred local SearXNG service was checked at `http://127.0.0.1:8888` and refused the connection. No cloud search engine was substituted. Evidence was collected directly from the primary upstream model cards and GitHub repositories:

- [SYSTRAN faster-whisper](https://github.com/SYSTRAN/faster-whisper) — published GPU/CPU comparison and runtime notes.
- [Nyra CrisperWhisper 2.0 Large](https://huggingface.co/nyralabs/CrisperWhisper2.0_large) — quality, timing, backend, and model-family claims.
- [NVIDIA Nemotron 3.5 ASR Streaming 0.6B](https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b) — streaming architecture, chunk sizes, and FLEURS results.
- [NVIDIA Parakeet TDT 0.6B v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) — high-throughput model, word timestamps, GGUF/native runtime path, and WER.
- [Qwen3-ASR 1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) — offline/streaming WER and runtime options.
- [OpenAI Whisper Large v3 Turbo](https://huggingface.co/openai/whisper-large-v3-turbo) and [Dropbox-Dash CTranslate2 conversion](https://huggingface.co/dropbox-dash/faster-whisper-large-v3-turbo) — mature Turbo candidate and exact CT2 artifact provenance.
- [NVIDIA NeMo-Speech.cpp](https://github.com/NVIDIA/NeMo-Speech.cpp) — native local runtime path for NVIDIA speech models.

Published numbers are not directly comparable: they use different hardware, audio sets, decoding options, batch sizes, and quality targets. Local measurements below are the decision evidence for GlitchScribe.

## Local measurement protocol

- Fixture: `artifacts/jfk.wav`, 11.0 seconds, 16 kHz, mono, int16.
- GPU: RTX 5060 Ti, 16,311 MB total; production GlitchScribe remained resident during the measurements.
- Decoder settings: English, beam size 1, no VAD filter, `condition_on_previous_text=False`, word timestamps enabled where supported.
- Three repeated decodes after the first decode.
- Current app and model configuration were not changed.

## Measured local results

| Candidate/path | Backend | Compute | Load | First decode | Repeated decodes | Mean repeat | Approx. realtime | Notes |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Current `distil-large-v3.5` | faster-whisper/CTranslate2 Python | `int8` | 13.75 s | 4.14 s | 0.999 / 0.878 / 1.240 s | **1.039 s** | **10.59x** | Correct clean transcript; current production-compatible path |
| Current `distil-large-v3.5` | faster-whisper/CTranslate2 Python | `int8_float16` | 6.92 s | 1.66 s | 1.057 / 1.516 / 1.146 s | 1.240 s | 8.87x | Same model; live contention and GPU context affect cold numbers |
| Current `distil-large-v3.5` | Native C++ CTranslate2 spike | `int8_float16` | 21.19 s | 1.46 s | 0.783 / 0.733 / 1.016 s | **0.844 s** | **13.03x** | Fastest raw decode, but output exposes timestamp tokens and lacks production post-processing |
| OpenAI Whisper Large v3 Turbo CT2 conversion | faster-whisper/CTranslate2 Python | `int8_float16` | 19.83 s | 3.93 s | 1.275 / 1.128 / 1.212 s | 1.205 s | 9.13x | Does not beat the current Distil path on this fixture |
| CrisperWhisper 2.0 Turbo | Transformers on Windows | `float16` | 45.87 s | included in first run | 17.495 / 10.170 / 10.086 s | **12.584 s** | **0.87x** | Correct output; not a speed winner on the supported Windows backend |

The native C++ load time is not a fair production result because the existing app and repeated isolated model loads compete for the same GPU/context resources. An earlier non-contended spike receipt measured approximately 7.02 s load and 0.81 s first decode, but the current live rerun is the authoritative coexistence result.

## Published current figures

### faster-whisper / CTranslate2

The upstream README reports, on an RTX 3070 Ti 8 GB using a 13-minute audio sample:

- FP16 single-stream: 63 seconds, about 12.38x realtime, 4,525 MB VRAM.
- INT8 single-stream: 59 seconds, about 13.22x realtime, 2,926 MB VRAM.
- INT8 batch size 8: 16 seconds, about 48.75x realtime, 4,500 MB VRAM.

The batch figures are offline throughput, not live dictation latency. The current local single-stream result is the more relevant comparison for GlitchScribe.

### Nemotron 3.5 ASR Streaming 0.6B

NVIDIA reports a cache-aware FastConformer-RNNT architecture with configurable chunks of 80, 160, 320, 560, and 1,120 ms. The 1,120 ms English FLEURS result is self-reported WER 7.91. This is the strongest architecture-level candidate for low-latency streaming partials because it reuses encoder state instead of repeatedly reprocessing overlapping buffers. The published throughput/concurrency figures are server-class measurements and were not treated as RTX 5060 Ti latency.

### Qwen3-ASR 1.7B

Qwen reports average WER 2.69 offline and 3.33 streaming across its listed LibriSpeech/FLEURS benchmarks. The model supports unified streaming/offline inference, but the official card does not provide a directly comparable single-stream consumer-GPU latency number. The isolated Python 3.12 benchmark environment could not be completed: the CUDA Torch install stalled after downloading 2.6 GiB, `qwen-asr` never installed, the temporary environment was stopped and removed, and the production venv was left untouched.

### Parakeet TDT 0.6B v3

NVIDIA describes Parakeet as a 600M-parameter high-throughput FastConformer-TDT model with automatic punctuation, capitalization, word timestamps, 25 European languages, and a permissive CC-BY-4.0 license. NVIDIA provides a Q8 GGUF plus the native NeMo-Speech.cpp route. No trustworthy single-stream RTX 5060 Ti timing was found in the official card, so it remains a promising clean-transcription candidate rather than a measured speed winner.

### CrisperWhisper 2.0

Nyra documents Turbo as its fastest model-family variant and CTranslate2 with speculative decoding as the fastest backend, but the CTranslate2 path is documented for Linux x86_64 while Windows uses the pure PyTorch Transformers backend. The local Windows result above shows that Turbo is not fast enough for GlitchScribe in its currently supported backend. Crisper remains valuable for verbatimness and word timing, not raw Windows throughput.

## Decision

1. **Fastest production-compatible path currently measured:** keep the existing faster-whisper/CTranslate2 Distil path. Its current configured `int8` run averaged **1.039 s** for 11 seconds of audio, or **10.59x realtime**, and preserves the existing application contract.
2. **Fastest raw inference path:** the native C++ CTranslate2 spike at **0.844 s mean repeat decode**, but it is not deployable as GlitchScribe replacement until timestamp-token suppression, tokenizer cleanup, word alignment, VAD, microphone/streaming, hotkeys, UI, and focused-text insertion are implemented.
3. **Fastest architecture for partial streaming:** Nemotron 3.5 ASR Streaming 0.6B is the leading candidate, but it needs a proper isolated runtime benchmark on this machine before promotion.
4. **Best clean-quality challenger:** Qwen3-ASR-1.7B, but its speed remains unmeasured locally and its runtime setup is heavier.
5. **Best verbatim-quality candidate:** CrisperWhisper 2.0 Large, but not its Windows Transformers Turbo path for speed.
6. **Do not switch to OpenAI Whisper Large v3 Turbo CT2 solely for speed:** it was slightly slower than the current Distil path in this live fixture.

## Next bounded work

- Benchmark Nemotron 3.5 with the project’s existing backend or a native Windows-compatible runtime in a separate process, recording first-partial latency and steady chunk latency.
- If needed, benchmark Parakeet Q8 through NeMo-Speech.cpp as a clean-transcription control.
- Do not modify the production configuration until one candidate beats the current path on both latency and the required GlitchScribe output contract.
