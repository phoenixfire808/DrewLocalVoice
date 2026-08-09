# C++ CTranslate2 speed spike

This is a side-by-side feasibility spike. It does not replace GlitchScribe's Python application.

## Question

Can a native C++ caller using the same CTranslate2 CUDA engine reduce model-load or decode latency enough to justify a rewrite?

## Approach

- Build the official CTranslate2 C++ library with MSVC 19.44 and CUDA 12.8.
- Load the same converted Whisper model family used by GlitchScribe.
- Feed it the same 16 kHz audio after generating the same mel features used by `faster-whisper`.
- Measure model load, first decode, repeated decode, and output text.
- Compare against the existing Python backend using identical model, device, compute type, and feature input.

## Build

The native CTranslate2 source is intentionally kept outside the repo at `C:\\ct2`; only this harness belongs in the project tree.

```text
cmake -S . -B build -G "Visual Studio 17 2022" -A x64
cmake --build build --config Release
```

## Run

```text
build\\Release\\glitchscribe_native_benchmark.exe --help
build\\Release\\glitchscribe_native_benchmark.exe \
  --model C:\\path\\to\\distil-large-v3.5-ct2 \
  --features C:\\path\\to\\features.bin \
  --compute int8_float16 \
  --runs 3
```

## Current result

The native C++ executable now builds and runs with the same CTranslate2 CUDA model family.

Measured on `artifacts/jfk.wav`, CUDA device 0, `int8_float16`:

| Path | Model load | First decode | Repeat decode |
|---|---:|---:|---:|
| Direct C++ CTranslate2 | 7.02 s | 0.81 s | 0.46–0.97 s |
| Python faster-whisper/CTranslate2 | 7.01 s | 1.26 s | 0.70–0.87 s |

This indicates a possible raw decode improvement of roughly 35% on this one fixture. Model loading is effectively identical, confirming that changing languages does not solve model startup.

The C++ output is not yet feature-equivalent: it still exposes timestamp/token markers and produces an extra repeated segment. It does not yet implement GlitchScribe's tokenizer cleanup, timestamp segmentation, word alignment, VAD/audio capture, hotkeys, UI, or focused-text insertion.

## Decision

**Do not replace the production Python app yet.** The experiment supports a targeted native inference service only after the C++ path matches Python output quality and behavior across multiple fixtures. The current working Python application remains the safe testable application.
