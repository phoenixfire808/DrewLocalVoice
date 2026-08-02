# Instant Streaming Dictation Implementation Plan

> **For Hermes:** Execute this plan test-first, use the verified MiniMax-M3 delegation route for independent review, and visually inspect the live Windows GUI before handoff.

**Goal:** Make Drew Local Voice feel immediate by preloading and warming the local STT model, producing partial transcripts while recording, and reducing normal end-of-speech-to-insertion latency to approximately 0.2–0.6 seconds on Drew's workstation.

**Architecture:** Keep Faster-Whisper because its accuracy is already verified, but replace the stop-then-cold-batch pipeline. An `InstantRuntimeProfile` selects the RTX 5060 only when a safe free-VRAM guard passes; the model loads and performs a throwaway CUDA warm-up during app startup. Dictation passes raw NumPy audio directly to a single locked model, while a background streaming loop periodically transcribes the current buffer and publishes provisional text. Finalization reuses a sufficiently fresh partial when the unprocessed tail is only silence; otherwise it performs one warm full-buffer pass.

**Tech stack:** Python 3.11, Tkinter, sounddevice/PortAudio WASAPI, NumPy, Faster-Whisper/CTranslate2, CUDA INT8-FP16 on GPU 0, unittest.

**Measured baseline (2026-08-01):**

- Existing cold CPU path: 3.55 seconds wall time for 11 seconds of reference speech.
- Warm CPU `base.en`: 1.3–1.6 seconds fixed inference overhead per call; unsuitable for instant partials.
- Warm RTX 5060 `base.en`, `int8_float16`: 158 ms for 1.5 seconds, 244 ms for 2.5 seconds, 624 ms for 11 seconds.
- Current GPU state at planning: RTX 5060 Ti 8,207/16,311 MiB used; RTX 2070 SUPER 7,488/8,192 MiB used. The 2070 is already at its safety ceiling, so guarded remainder placement belongs on GPU 0.

## Acceptance criteria

1. Model loading never occurs after the user stops a normal recording; startup status explicitly shows warming and ready.
2. First CUDA inference overhead is consumed by startup warm-up.
3. No temporary WAV is created for normal dictation; the backend accepts a float32 NumPy array.
4. While recording, provisional text is updated approximately every 0.7 seconds without typing unstable partials into another application.
5. On stop, a fresh stable partial with only a quiet tail finalizes immediately; otherwise one warm full-buffer pass runs.
6. Measured warm inference is under 350 ms for the 2.5-second reference slice and under 800 ms for the full 11-second reference on the selected instant profile.
7. If GPU free memory is below 2,048 MiB or CUDA initialization fails, the app falls back visibly to CPU `tiny.en`; it must not crash or silently use cloud inference.
8. Existing guarded insertion remains: auto-insert only when the original target window is still active.
9. The actual app is relaunched and visually checked for status clarity, partial transcript legibility, model/device display, and clipping.
10. Final live proof remains a harmless user-spoken phrase; automated audio and public-reference tests are not represented as Drew's live microphone dictation.

---

### Task 1: Add deterministic runtime-profile and tail-reuse policies

**Objective:** Isolate the performance/safety decisions as pure tested functions before touching threads or the GUI.

**Files:**
- Modify: `local_voice.py`
- Modify: `tests/test_core.py`

**Steps:**
1. Write failing tests for `choose_runtime_profile(free_vram_mb, cuda_available)`:
   - >=2,048 MiB and CUDA available -> `cuda`, GPU index 0, `int8_float16`, `base.en`.
   - low memory or unavailable CUDA -> `cpu`, `int8`, `tiny.en`.
2. Run the focused tests and confirm failure because the policy does not exist.
3. Add `RuntimeProfile` and the minimal selector.
4. Write failing tests for `tail_is_quiet(samples, processed_samples, max_tail_seconds, rms_threshold)` covering short silence, short speech, and stale/long tails.
5. Implement the minimum NumPy RMS/duration policy.
6. Run all unit tests.

### Task 2: Add raw-audio inference, preload, and warm-up

**Objective:** Remove file I/O and consume CTranslate2/CUDA one-time initialization before dictation.

**Files:**
- Modify: `local_voice.py` (`WhisperBackend`)
- Modify: `tests/test_core.py`

**Steps:**
1. Write a failing fake-model test asserting `transcribe_samples()` forwards a one-dimensional float32 array instead of a path.
2. Add device index to the backend model signature and instantiate `WhisperModel(..., device_index=0)` for the instant profile.
3. Implement `transcribe_samples(samples, profile, fast=True)`:
   - partial/final fast mode: `beam_size=1`, `best_of=1`, no VAD, no timestamps;
   - local model only;
   - normalized text plus load/inference metrics.
4. Implement `preload_and_warm(profile)` that loads once and performs a discarded 1.5-second silence inference to initialize CUDA kernels.
5. Keep the existing file-path method only for the benchmark CLI, implemented through one shared internal transcription path.
6. Verify unit tests and benchmark the second (warm) call.

### Task 3: Make recorded audio snapshot-safe

**Objective:** Allow inference to read a coherent current recording without stopping PortAudio.

**Files:**
- Modify: `local_voice.py` (`AudioRecorder`)
- Modify: `tests/test_core.py`

**Steps:**
1. Write a failing test that feeds two callback chunks and expects `snapshot()` to return an ordered copy without draining the recording.
2. Replace the drain-only queue with a lock-protected chunk list.
3. Implement `snapshot()` and keep `stop()` returning the complete concatenated samples.
4. Ensure callback work remains bounded: copy one mono block, update peak, append under a short lock.
5. Run all tests.

### Task 4: Add the streaming coordinator

**Objective:** Produce useful partial text while recording and avoid redundant final inference when safe.

**Files:**
- Create: `streaming_dictation.py`
- Create: `tests/test_streaming_dictation.py`
- Modify: `local_voice.py`

**Steps:**
1. Write failing tests using a fake recorder/backend for:
   - no inference before minimum audio;
   - partial callback after enough new samples;
   - no overlapping model calls;
   - cached final reuse for a <=350 ms quiet tail;
   - forced final pass for a speech tail or stale partial;
   - clean cancellation on app close.
2. Implement one coordinator worker per recording with a stop event and a 700 ms cadence.
3. Store the latest text, processed sample count, inference time, and completion timestamp under a lock.
4. On finalize, stop capture, wait for any in-flight partial, then either reuse the cached result or issue exactly one final warm pass.
5. Publish provisional callbacks to Tk only through `root.after(0, ...)`.
6. Run coordinator tests followed by all tests.

### Task 5: Integrate Instant mode into the GUI

**Objective:** Make engine readiness and streaming behavior clear without destabilizing guarded insertion.

**Files:**
- Modify: `local_voice.py` (`LocalVoiceApp`)
- Modify: `README.md`

**Steps:**
1. Add `performance_mode: "instant"` to configuration while preserving model selection for the CPU fallback.
2. At startup, probe `nvidia-smi` for GPU 0 free memory with a short timeout and select the profile through the tested policy.
3. Start preload/warm-up in a background thread; show `Warming Instant engine…` then `Instant engine ready — RTX 5060`.
4. Permit recording while warm-up is finishing, but show that the first partial is waiting for engine readiness rather than freezing Tk.
5. During recording, show provisional transcript text and `LIVE PARTIAL` state. Never inject provisional text into the target app.
6. Replace stop-time temporary-WAV worker with coordinator finalization.
7. Display `stop → text` latency separately from audio duration and inference speed.
8. Preserve same-window validation and direct Unicode final insertion.
9. Document Instant GPU mode, fallback behavior, resource usage, and privacy boundary.

### Task 6: Benchmark, stress, review, and visually verify

**Objective:** Prove latency and correctness on the real machine instead of claiming improvement from source inspection.

**Files:**
- Modify: `benchmark_models.py` or create `benchmark_instant.py`
- Create/update: `artifacts/instant-benchmark.json`

**Steps:**
1. Run syntax, unit, dependency, and static-security checks.
2. Run the normal startup preload/warm path and record load/warm time.
3. Benchmark warm 1.5-, 2.5-, 5-, and 11-second NumPy slices; assert the acceptance thresholds.
4. Simulate streaming arrival from the 11-second reference sample and record partial cadence plus finalization latency and final match ratio.
5. Probe real WASAPI capture frames/peak/RMS without retaining audio.
6. Launch the actual app, confirm the running profile says RTX 5060/Instant, and visually inspect all controls at the supported size.
7. Dispatch an independent MiniMax-M3 spec/quality review; fix critical or important findings and rerun focused verification.
8. Create and run a temporary `hermes-verify-*` script for changed behavior, label it ad-hoc verification, and delete it.
9. Leave the app running and report the measured warm latency honestly.

## Rollback

The previous CPU batch path remains recoverable through the tested fallback profile. If CUDA load, VRAM guard, or streaming coordination fails, select CPU `tiny.en`, disable provisional streaming for that session, and keep guarded final insertion working rather than crashing or calling a cloud service.
