# Drew Local Voice — Windows Dictation Parity Specification

**Date:** 2026-08-01  
**Primary target:** Windows 11 Voice Typing (`Win+H`)  
**Expanded text-authoring target:** Windows 11 Voice Access dictation/editing  
**Non-negotiable boundary:** local processing, no Microsoft/Azure transcription, no transcript logging by default, no unstable text sent to a different foreground window.

## 1. Authoritative Windows feature inventory

The following inventory is based on Microsoft's current support pages for Voice Typing, Voice Access dictation, correction, editing, and Fluid dictation.

### A. Windows Voice Typing (`Win+H`) — direct parity target

| Windows feature | Exact behavior | Drew Local Voice target |
|---|---|---|
| Global launcher | `Win+H` from a focused text box; listening begins automatically | Existing `Ctrl+Alt+Space`; add compact no-focus overlay and optional text-field launcher later |
| Live recognition | Shows speech feedback while listening and progressively produces text | Show continuous provisional text in a floating overlay; conservatively commit only stabilized words to the target app |
| Stop controls | Microphone button or spoken stop/pause commands | Hotkey/button plus spoken stop/pause commands |
| Compact flyout | Small listening surface rather than a full editor window | Always-on-top, no-activate overlay near the active app with state, partial text, meter, and Stop |
| Keyboard navigation | `Win+Alt+H` navigates the voice-typing menu | Add overlay keyboard-accessible controls without stealing normal dictation focus |
| Voice typing launcher setting | Makes voice typing quickly available when a text field is focused | Optional focused-editable detector; off by default until UI Automation is proven safe |
| Automatic punctuation | Automatically inserts punctuation inferred from speech | Existing Whisper punctuation; add explicit on/off setting and spoken-punctuation post-processing |
| Spoken punctuation/symbols | Converts names such as “comma,” “question mark,” “open quote,” and “new paragraph” | Implement the documented English punctuation/symbol vocabulary locally |
| Profanity filter | Blocks or allows profane text | Add local on/off filter; default **allow** for Drew, with no cloud moderation |
| Default microphone | User chooses the microphone used by voice typing | Already implemented with stable name/API matching |
| Command wait time | User controls how long recognition waits before acting on a voice command | Add Short/Normal/Patient command debounce setting |
| Echo cancellation | Suppresses speaker/app playback reaching transcription | Preserve driver/headset processing now; add a measured software AEC lane only after loopback reference capture is available |
| Language selection | Uses the Windows input language; supports many languages | English first with current `base.en`; later add multilingual model/profile and language selector |
| Fluid dictation | Copilot+ feature: on-device grammar, spelling, punctuation, and filler-word correction | Add optional local cleanup pipeline; deterministic filler cleanup first, local SLM correction only after latency/privacy benchmarks |
| Revert correction | “Revert,” “Undo that,” or Ctrl+Z restores the earlier version | Implement spoken undo/revert and retain the uncorrected local phrase for a one-step revert |
| Secure-field protection | Fluid dictation disables itself in password/PIN fields | Never live-insert into detected secure fields; retain text only in the private review UI |

### B. Voice Typing English commands

Implement these documented command groups:

1. **Stop/pause:** “pause voice typing,” “pause dictation,” “stop voice typing,” “stop dictation,” “stop listening,” “stop dictating,” “stop voice mode,” “pause voice mode.”
2. **Delete last phrase:** “delete that,” “erase that,” “scratch that.”
3. **Select last phrase:** “select that.”
4. **Keyboard:** “press Enter,” “Backspace,” “press Backspace,” “Tab,” “press Tab,” “insert space,” “press Space.”
5. **Undo:** “undo that,” “revert.”
6. **Literal punctuation and symbols:** apostrophes/quotes, hyphen/dashes, `! # $ % & ( ) * , . ... / : ; ? @ [ ] \\ ^ _ ` { | } ~`, currency, math signs, section/copyright/registered/degree/paragraph marks, newline/new paragraph, and apostrophe-s.

### C. Voice Access text-authoring features — expanded parity target

These go beyond `Win+H` but are useful and local:

| Feature | Windows behavior | Planned local behavior |
|---|---|---|
| Literal-command escape | “Type …” or “Dictate …” inserts command words literally | Implement command escape prefix |
| Capitalization | “Caps …,” “capitalize that,” “uppercase that,” “lowercase that” | Implement for new text and the last locally inserted phrase |
| No-space entry | “No space …” and “no space that” for usernames/email addresses | Implement using locally tracked last phrase |
| Spelling mode | “Spell out”/“spell that,” letters, numbers, NATO alphabet, suggestions | Add local spelling overlay and candidate list |
| Custom vocabulary | Add difficult names/terms to improve recognition | Add private local vocabulary file and prompt/hotword bias where supported |
| Correction window | “Correct that” presents numbered alternatives | Generate local candidate alternatives and a numbered no-focus correction overlay |
| Text selection/navigation | Select/delete previous/next characters, words, lines, paragraphs | Implement guarded keyboard-level operations against the unchanged target window |
| Editing | Cut/copy/paste, undo/redo, delete, bold/italic/underline | Implement explicit commands; clipboard-changing commands only when spoken explicitly |
| Formatting | Capitalize, uppercase, lowercase, remove spaces | Implement against the last locally tracked phrase/selection |
| Emoji/special characters | Voice-controlled touch keyboard and emoji selection | Add named common emoji first; full picker later |
| App/mouse control | Open/switch apps, overlays, mouse grid, window management | **Separate Voice Control project lane**, not silently enabled in dictation |

## 2. Real-time insertion contract

Directly replacing provisional text in arbitrary Windows apps is unsafe because applications have different undo, autocomplete, and rich-text behavior. The safe Microsoft-like implementation will use:

1. Keep the target foreground window captured at dictation start.
2. Display every provisional transcript in the floating overlay.
3. Compare consecutive full-buffer partials and commit only their unchanged common word prefix.
4. Hold back at least three trailing words so commands and unstable endings are not typed prematurely.
5. Never retract already committed text automatically.
6. Before each delta, confirm the original target is still foreground and not identified as secure.
7. On finalization, append only the verified suffix when the final text begins with the committed prefix.
8. If the final text conflicts with committed text, stop automatic insertion and retain the complete final transcript for review instead of guessing.
9. Spoken command phrases remain inside the holdback window and are executed only after stabilization/finalization.
10. GUI-button recordings remain review-only; hotkey recordings may live-insert when enabled.

## 3. Implementation phases

### Phase 1 — Microsoft-style live surface and safe streaming insertion (implement now)

- Floating topmost/no-activate overlay.
- Live provisional transcript and level/state display.
- Stable-prefix commit controller with three-word holdback.
- Per-delta active-window guard.
- Final suffix reconciliation with conflict fail-safe.
- Live-insert setting, default on for hotkey dictation.
- Automatic-punctuation setting.
- Spoken punctuation/symbol renderer.
- Core Voice Typing command parser and command debounce.
- Spoken stop/pause, delete/select last phrase, Enter/Backspace/Tab/Space, undo/revert.
- Local profanity-filter toggle, default off.
- Unit, concurrency, lifecycle, real-device, GUI, and live-target verification.

### Phase 2 — Voice Access authoring tools

- “Type/Dictate,” Caps, No space.
- Capitalize/uppercase/lowercase/no-space last phrase.
- Cut/copy/paste, redo, bold/italic/underline.
- Delete/select/navigation by character/word/line/paragraph.
- Correction alternatives overlay.
- Spelling mode with NATO alphabet and suggestions.
- Private custom vocabulary.

### Phase 3 — Fluid local cleanup and broader language support

- Deterministic optional filler-word removal with reversible before/after state.
- Benchmark a small local grammar model; require sub-200 ms added final latency for default enablement.
- Automatically disable cleanup on secure fields.
- Multilingual Whisper model/profile and language selector.
- Per-language command/punctuation packs.

### Phase 4 — launcher/AEC/advanced integration

- Safe focused-editable detection using Windows UI Automation.
- Optional automatic launcher, never automatic recording.
- Determine whether the headset/Windows audio stack already performs effective echo cancellation.
- Add software AEC only with a synchronized speaker-loopback reference and measured accuracy benefit.
- Named emoji support and expanded correction UI.

## 4. Acceptance criteria for Phase 1

- Provisional text updates at the configured rolling cadence while speech continues.
- Stable words appear in a normal target editor before dictation stops.
- No duplicated text on finalization.
- No target insertion after focus changes.
- Exact command phrases are not accidentally typed as text.
- Final word is preserved.
- Partial and final backend inference never overlap.
- App close cannot interrupt CUDA inference.
- Overlay never steals keyboard focus from the target app.
- Existing clipboard contents remain untouched during ordinary dictation.
- All audio/transcription remains local.
- Full automated suite, fresh ad-hoc verification, real microphone check, and visible GUI inspection pass.

## 5. Official sources

- Microsoft Support — Use voice typing to talk instead of type on your PC: https://support.microsoft.com/en-us/accessibility/windows/use-voice-typing-to-talk-instead-of-type-on-your-pc
- Microsoft Support — Dictate text with voice: https://support.microsoft.com/en-us/accessibility/windows/voice-access/dictate-text-with-voice
- Microsoft Support — Correct text with voice: https://support.microsoft.com/en-us/accessibility/windows/voice-access/correct-text-with-voice
- Microsoft Support — Edit text with voice: https://support.microsoft.com/en-us/accessibility/windows/voice-access/edit-text-with-voice
- Microsoft Support — Fluid dictation: https://support.microsoft.com/en-us/accessibility/windows/voice-access/fluid-dictation
- Microsoft Support — Speech, voice activation, inking, typing, and privacy: https://support.microsoft.com/en-us/windows/privacy/speech-voice-activation-inking-typing-and-privacy
