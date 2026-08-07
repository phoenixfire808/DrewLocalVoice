# GlitchScribe Unified Voice Suite — Call-Response Tracker

> Historical note: the 2026-08-06 standalone-project decision remains the runtime safety boundary. On 2026-08-07 Drew approved a unified repository layout, so this draft-only companion now lives under `apps/call_response/` while remaining independently launched and independently gated.

## Scope transition

- Existing GlitchScribe dictation remains the primary root runtime; this companion is an explicit auxiliary application, not a hidden mode inside the dictation process.
- The earlier standalone-project architecture and safety decisions remain valid; repository unification changes physical organization, not runtime permissions or approval gates.
- New call-response code, dependencies, runtime settings, packet storage, and verification belong under `apps/call_response/` and this tracker.

## User goal

Drew wants a local, low-latency call companion that can listen to a phone call played through the phone speaker, transcribe the other side through the computer microphone, and generate a highly tailored response draft almost immediately. The computer is the reasoning/display surface; the phone remains the call transport.

The response must be grounded in a Drew-provided **local reference packet/document prepared beforehand**, not generic conversation advice. Drew must be able to keep a packet on disk, load it for a call, and track the specific goals, desired outcome, role/relationship, important facts, offers or asks, boundaries, tone, phrases to avoid, and source/reference text inside it. Each suggested reply should be optimized to help Drew sound highly professional while remaining faithful to that packet and the live call context.

## Product boundary

- **First slice:** preloaded local professional call packet/document -> phone on speaker -> computer microphone -> local streaming STT -> local response drafting -> visible response card.
- **Packet source:** a user-authored local Markdown/text packet is the fastest reliable path; the loader must keep source path, section labels, and bounded extracted text so the response can cite which packet section drove it. Additional document formats can be added behind the same adapter without changing the response contract.
- **No call-control automation in this slice:** do not answer, place, record, send, or speak a response on the phone automatically.
- **Local-first:** no cloud transcription, telemetry, or implicit network fallback. Keep raw audio/transcript out of general logs.
- **Approval boundary:** generated text is a draft for Drew to review and use; any insertion, outbound message, or spoken response remains an explicit user action.
- **Consent/legal boundary:** recording/transcribing a live call may require participant consent and local-law compliance; the prototype must make this visible before activation.
- **Audio limitation:** speakerphone capture is workable for a fast prototype but less reliable than a direct supported audio route. Echo, crosstalk, and room noise are expected acceptance risks.

## Acceptance target

A user can prepare or select a local packet/document before a call, start a clearly labeled call-response session, feed a short spoken call segment from the phone speaker into the selected computer microphone, and receive a local response draft with bounded latency. The response card must show the active packet name and intended goal, prioritize professional and concise language, and avoid inventing facts not present in the packet or transcript. No transcript/audio content may enter logs. The first implementation should expose measured stage timings so latency can be improved from real runs rather than guessed.

## Current phase

**Phase 2 — draft-only prototype running; live microphone acceptance pending.**

## 2026-08-06 implementation receipt

- Added `apps/call_response/call_response.py` as an additive session controller on the existing GlitchScribe seams.
- Added `apps/call_response/START_CALL_RESPONSE.cmd` plus the root compatibility wrapper and `tests/test_call_response.py` for pure endpoint, CTC, prompt, and reasoning-wrapper checks.
- The first slice is explicit input endpoint -> in-memory bounded utterance segmentation -> local Parakeet ONNX CTC STT -> loopback-only llama.cpp response draft -> visible Tk response card.
- The UI requires an explicit consent/authorization checkbox before capture. It does not answer, place, record to disk, speak, send, insert, or copy automatically. Copying a draft is a separate button action.
- The response prompt preserves Drew's stated objective of a complete written negotiated separation/economic resolution, keeps return-to-work review optional, avoids invented facts or amounts, distinguishes documented loss/estimate/opening demand/private threshold/accepted term, and never reveals a private threshold.
- Historical readiness receipt: `python -m apps.call_response --check` returned {"stt":"ready","response_model":"nanbeige4.2-3b-local","endpoint":"http://127.0.0.1:8080"}.
- Local loopback model smoke returned in about 0.5 seconds; hidden reasoning wrappers are removed before drafts reach the UI.
- Parakeet bundled-test inference completed locally in about 0.334 seconds on the CPU path and produced text. The existing Faster-Whisper GPU path remains blocked by missing cublas64_12.dll; this prototype does not silently fall back to it.
- The visible window was launched from the project virtual-environment Python path; verified title: GlitchScribe — OSHA Call Response — DRAFT ONLY. It remains idle until the user checks consent and presses Start. After the final payload fix, the refreshed GUI child was PID 105228 and reported responsive.
- No audio, transcript, or call content was written to disk; no external call/email/message action was performed.
- Full deterministic repository verification passed: 503 tests in 39.445 seconds. The focused call-response tests were included and passed 5/5.
- Response-stage smoke initially exposed hidden-reasoning budget exhaustion; the controller now sends chat_template_kwargs.enable_thinking=false. A synthetic draft then returned visible text in 2.338 seconds and preserved the no-invention/no-verbal-acceptance guardrails.

## Live acceptance still required

- Drew must confirm the call may be captured/transcribed under the applicable consent/local-law conditions, select the correct input endpoint, and test with a harmless spoken sentence or authorized call segment.
- Speakerphone capture may include room noise and Drew's own voice. A direct Voicemeeter/WASAPI route should be evaluated only after the explicit microphone test.
- Acceptance remains incomplete until a real microphone segment produces a visible transcript and response draft with measured end-to-end timing.

## Work lanes

| Lane | Owner | Scope | Status |
|---|---|---|---|
| Existing seams | Parent | Inspect audio, streaming STT, model, UI, settings, and launcher contracts | In progress |
| Reference packet | Codex worker | Design the persistent local packet/document format, loader, section bounds, and grounding rules | Dispatched |
| Response engine | Codex worker | Find the fastest reusable local inference path and prompt/context contract | Dispatched |
| Audio/call adapter | Codex worker | Evaluate speakerphone capture and local event/session design | Dispatched |
| UI/session surface | Codex worker | Propose the smallest safe response-card/session control integration | Dispatched |
| Review/reconciliation | Parent | Integrate only after worker handoffs; verify final worktree and acceptance | Pending |

## Decisions to keep visible

1. Prefer an additive session controller over a second voice application.
2. Keep capture, transcription, inference, and presentation separate so each stage can be measured and replaced.
3. Use a persistent local professional call packet (goal, desired outcome, role, facts, constraints, asks, tone, avoid-list, and reference sections) plus bounded recent conversation context, not an unbounded transcript prompt.
4. Make every draft explicitly goal-oriented and faithful to the supplied reference text; no invented commitments, facts, legal positions, or promises.
5. Default to draft-only output; no automatic external action.
6. Defer routine tests until the consolidated final verification phase, except a focused diagnostic if a concrete integration failure requires it.

## Progress receipts

- 2026-08-06: Tracker created from the requested phone-speaker rapid-response workflow.
- 2026-08-06: Existing worktree confirmed on `orchestrator/stt-base` with substantial pre-existing modifications; no reset/rebuild from scratch authorized.
- 2026-08-06: Relevant local voice and phone-agent safety guidance loaded; ordinary call context is distinct from supported live AI call audio.
- 2026-08-06: Drew clarified that the core value is professional, highly tailored responses grounded in specific reference text and explicit goals; generic response generation is insufficient.
- 2026-08-06: Drew clarified that the goals/reference should live in a document or packet prepared and loaded beforehand, with active-packet tracking during the call.
- 2026-08-06: Hermes delegation route preflight passed: provider `openai-codex`, model `gpt-5.6-luna`, ultra reasoning, three direct slots, nested depth two, no child wall-clock timeout, 300-second progress check-in.

## Remaining work

- [ ] Confirm reusable audio/STT/model/UI seams from the actual repository.
- [ ] Define and expose the persistent local professional call packet/document format plus bounded reference-text contract.
- [ ] Dispatch bounded Codex GPT-5.6 Luna worker lanes after route preflight.
- [ ] Implement the smallest working draft-only prototype.
- [ ] Run one consolidated verification batch and one authorized focused real smoke; record measured receipts.
- [ ] Decide whether a direct phone-audio bridge is worth a second phase after speakerphone acceptance.

## Verification receipts

None yet. Static inspection and implementation are not live microphone or native call acceptance.

## Known blockers / risks

- The active delegation route must be checked before claiming the requested Codex GPT-5.6 Luna worker fleet.
- Current repo has many unrelated modified and untracked files; workers must not reset or overwrite them.
- Speakerphone audio will likely include Drew's own voice and room noise unless the session supports channel selection or a later direct audio bridge.
- Local model availability and VRAM guard behavior must be read from existing contracts, not assumed.
