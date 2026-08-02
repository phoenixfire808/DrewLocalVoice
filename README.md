# Drew Local Voice

A private, local Windows voice suite. The first working module replaces Microsoft cloud voice typing with Faster-Whisper dictation.

## Dictation workflow

1. Run `START_LOCAL_VOICE.cmd`.
2. Leave the app open or minimized.
3. Choose a trigger in the app's **GLOBAL HOTKEY** selector. The default is **Ctrl+Alt+Space**.
4. In any normal editable text field, press the selected trigger and speak.
5. Timestamp-stable words stream into the original text field. The newest four words remain provisional until they stabilize.
6. After recognized speech, the app automatically stops and finalizes after the selected silence period (Normal is 2.0 seconds). Press the trigger again to stop manually at any time.
7. Every insertion is blocked if focus changes, the focused field is inaccessible/non-editable/password-like, or an IME composition is active.

The full provisional and final transcript remains visible in the app for review. Direct Unicode insertion does not overwrite the clipboard.

## Razer Synapse trigger

Create one non-repeating macro named **Drew Local Voice** that emits the same trigger selected in the app. For the default trigger, record exactly:

1. Ctrl down
2. Alt down
3. Space down, then Space up
4. Alt up
5. Ctrl up

Set playback to **Play once** with no loop or repeat, then assign that macro to the desired Razer button or pad. One press starts dictation; another press remains the manual stop override. Sign-in and device assignment are performed by the user in Synapse.

## Privacy and runtime

- Audio is captured locally to memory.
- Normal dictation stays in memory as a float32 audio buffer; no temporary WAV is created.
- `local_files_only=True` prevents model downloads during normal transcription.
- No Microsoft speech service, cloud transcription API, telemetry, account, or API key is used.
- Instant mode uses `faster-whisper base.en`, CUDA `int8_float16`, on GPU 0 (RTX 5060) only when at least 2,048 MiB is free. The RTX 2070 is left at its existing safety ceiling.
- The model loads and performs a discarded warm-up inference at startup. While you speak, a single-flight worker updates provisional text about every 700 ms.
- Word timestamps are converted to the complete recording timeline. Text is eligible for live insertion only after two timestamp-consistent passes, a one-second stability lag, and a four-word command/revision holdback.
- If CUDA is unavailable or the VRAM guard fails, the app visibly falls back to CPU `tiny.en`; there is no cloud fallback.

## Measured Instant latency

Local timestamped benchmark on 2026-08-01 after startup warm-up:

| Audio available | Warm inference |
|---:|---:|
| 1.5 seconds | 381 ms |
| 2.5 seconds | 262 ms |
| 5 seconds | 247 ms |
| 11 seconds | 598 ms |

When the most recent partial already covers the speech and only a short quiet tail remains, stop-to-text finalization is effectively immediate. A forced final pass with speech in the unprocessed tail measured 719 ms. Reference-text similarity measured 97.25%.

## Available cached models

- `base.en` — Instant GPU model; measured best speed/accuracy balance
- `tiny.en` — automatic CPU fallback
- `small.en` — cached for future accuracy-oriented modes

## Verification

```bash
cd /c/Users/Drew/Documents/Jarvis_Context/Projects/DrewLocalVoice
python -m unittest discover -s tests -v
python -m py_compile local_voice.py streaming_dictation.py dictation_features.py dictation_overlay.py benchmark_instant.py
python benchmark_instant.py
```

## Planned modules

The same app will later gain local text-to-speech/voice cloning and real-time/offline voice conversion. Those engines will be selected only after local benchmarks for quality, latency, VRAM, and coexistence with Hermes.
