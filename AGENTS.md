# GlitchScribe repository guide

GlitchScribe is a private, local-first Windows voice suite. `START_LOCAL_VOICE.cmd` launches the current application through `local_voice.py`; reusable implementation lives under `drew_local_voice/` and the focused top-level modules.

## Product boundaries

- Keep STT, settings, previews, transformations, and diagnostics local. Never add cloud transcription, telemetry, or implicit network fallback.
- Never log transcript text, selected text, captured audio, clipboard contents, credentials, or target-field contents. Log only bounded metadata, action IDs, modes, timing, and failure classes.
- Preserve fail-closed insertion: capture the target before popups take focus, then revalidate focus, editability, password/IME state, and target identity before insertion or replacement.
- The Action Wheel must open from a focused text box, preserve its captured session across paging, and stage AI transformations through Preview before external replacement.
- Keep transcription/bubble adjustment controls and contextual live preview on the primary Control Lab settings surface, not a separate appearance lab.
- Synthetic Tk/preview tests are not microphone, device, focus, or native-window acceptance. Do not move focus, open visible UI, query/change audio devices, load a large model, or contend with OBS unless explicitly authorized.

## Implementation

- Extend the existing modules instead of forking parallel implementations: `dictation_features.py`, `dictation_overlay.py`, `streaming_dictation.py`, and `drew_local_voice/` are the primary seams.
- Use the existing `SettingsRegistry`, `SchemaSettingsDialog`, `BubblePreviewModel`, and `PreviewWidget` contracts for settings and preview work.
- Preserve clipboard restoration, UI-thread dispatch, single-flight callbacks, local-files-only model loading, and the compatible-GPU/VRAM guard.
- Read large files by symbol or line range; do not paste or reload all of `local_voice.py` when a focused section is enough.
- Update `requirements.txt` and `THIRD_PARTY_NOTICES.md` when adding a runtime dependency.

## Verification

Run focused tests for changed behavior first, then one real smoke appropriate to the change:

```bash
python -m unittest discover -s tests -v
python -m py_compile local_voice.py streaming_dictation.py dictation_features.py dictation_overlay.py benchmark_instant.py
```

`python benchmark_instant.py` loads/uses the local inference path and is a separate, explicitly authorized GPU acceptance step—not a routine unit-test command.
