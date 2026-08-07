# GlitchScribe / STT — running work list
Updated: 2026-08-05 (Update Requests UI, native startup smoke, and green regression)

## User goals
- App stays open reliably (tray not crashing)
- Captures one complete local transcript and inserts/reviews it safely
- Bubble appears immediately for state feedback without becoming the target
- Action Wheel reliably operates on the editor selection that existed before it opened
- Cursor/VS Code/VSCodium/Windsurf integrations use native editor APIs where available
- Local engines first; AI wheel uses local endpoint only
- Hotkey toggle + silence auto-stop
- Implement in bulk, then run one consolidated verification phase
- Load only the explicitly selected ASR model; never silently fall back to Tiny/Base/CPU/another backend
- Show every model, device, artifact, process, VRAM/RAM allocation, plugin, and network policy in the primary Control Lab
- Keep auxiliary language-model requests, cleanup, context processing, reconciliation, live insertion, and plugins off unless visibly enabled
- No cloud transcription, public endpoints, credentials, or unapproved external sends

## Status (orchestrator/stt-base; dirty worktree — inspect git status before edits)
- [x] Tray crash fixed (cbdc26c)
- [x] Live typing fixed (966baa0)
- [x] Bubble speed improved (b339c03)
- [x] UI / wheel scaffold (c856f7a)
- [x] OSS research v1 + pie-menu research
- [x] Doctor CLI + idle VRAM unload
- [x] Pre-roll + hallucination blocklist
- [x] Clipboard insert fallback + paste-last hotkey
- [x] Explicit Nemotron 3.5 ASR Streaming 0.6B backend, default model, and selectable model policy
- [x] Primary Control Lab live resource ledger and auxiliary-model deny policy
- [x] Focused fake-driven Nemotron backend, resource-ledger, policy, and Update Requests tests (118 checks green)
- [x] Primary Control Lab Update Requests box with local durable queue and non-executable Markdown review handoff
- [x] Consolidated regression verification after model/resource and Update Requests changes (475 tests green)
- [x] Action Wheel radial surface and local/configurable action model scaffold
- [x] Control Lab two-pane bubble preview and staged settings model
- [>] Action Wheel target/session reliability repair
- [ ] Action Wheel paging, availability states, keyboard access, and configurable hotkey
- [ ] Native VS Code-compatible adapter for Cursor / VS Code / VSCodium / Windsurf
- [ ] Trusted local action-provider/plugin contract
- [ ] Consolidated regression and real Cursor/microphone/bubble acceptance

## Merged prior waves
| Branch | What |
|--------|------|
| orchestrator/stt-research2 | pie-menu OSS doc + landscape P1 notes |
| orchestrator/stt-doctor | `python -m drew_local_voice doctor` / idle unload |
| orchestrator/stt-preroll | ambient pre-roll + hallu filter |
| orchestrator/stt-clip | clipboard restore insert + paste-last |
| orchestrator/stt-wheel2 (finished on base) | true pie slices, config load, Cursor agent task, non-AI kinds |

## How to use current bits
- Action Wheel: `Ctrl+Shift+A`, right-click Control Lab, or the Action Wheel button. Reliability repair is in progress; external selection must be frozen before popup focus changes.
- Paste last: Ctrl+Shift+V (config `general.paste_last_hotkey`)
- Doctor: `python -m drew_local_voice doctor` or `python local_voice.py --doctor`
- Idle unload: `model.idle_unload_minutes` (default 10)
- Pre-roll: `audio.preroll_ms` (default 400; 0 off)
- Hallucinations: `cleanup.hallucination_filter_enabled`

## Mic / model follow-ups
- Verify the selected Voicemeeter endpoint is the intended microphone path during real acceptance.
- Default artifact: `C:\Users\Drew\Downloads\nemotron-3.5-asr-streaming-0.6b .safetensors`, staged under `%LOCALAPPDATA%\DrewLocalVoice\models\nemotron-3.5-asr-streaming-0.6b` with the pinned companion files.
- The current raw `config.json` still explicitly selects `distil-large-v3.5` on `cuda:0` with a 4096 MiB reserve and `int8_float16`; the new Nemotron default applies to fresh/default configuration and does not silently overwrite that existing user choice. The intended Nemotron source/staging path remains local-only, and no real Nemotron load has been accepted.
- Current read-only GPU inventory: RTX 5060 Ti (16,311 MiB total, 11,665 MiB free) and RTX 2070 SUPER (8,192 MiB total, 7,989 MiB free). These are inventory values only, not model runtime allocation.
- The project `.venv` full suite now passes 475 tests in 48.809 seconds. The native UI was restarted successfully for the current source; no microphone or real Nemotron inference acceptance has run.
- Update requests persist only under `%LOCALAPPDATA%\\DrewLocalVoice\\update-requests.json`; Markdown review handoffs are written under the app-local `review` directory and are explicitly non-executable, unsent, and uncommitted.
- Do not load Nemotron on the RTX 2070 SUPER while its available VRAM is below the selected model budget; no alternate model is substituted.

## Research / roadmap
- `.hermes/plans/20260805-glitchscribe-integration-roadmap.md` — current implementation roadmap and official integration evidence
- Microsoft UI Automation TextPattern / TSF / SendInput / RegisterHotKey documentation
- VS Code command/editor API and Cursor Extension API references are linked in the roadmap

## Next
1. Finish the frozen Action Wheel target/session contract and focused tests
2. Add readable pages/categories, disabled-state explanations, keyboard access, and a configurable wheel hotkey
3. Build the optional local VS Code-compatible editor adapter
4. Add the trusted local action-provider contract
5. Run consolidated tests and real Cursor/microphone/bubble acceptance
