# OSS dictation / voice-typing landscape (2026-08-04)

**Audience:** GlitchScribe (DrewLocalVoice) STT agents  
**Scope:** Open-source and open-core dictation tools useful as *pattern* references for local-first Windows system-wide voice typing.  
**Policy:** Local-only STT in normal operation. Reuse ideas and small algorithms with attribution; do not transplant cloud-first defaults, GPL bulk source into a different license without counsel, or unsafe auto-mutation of selections.  
**Method:** Public GitHub READMEs, awesome-voice-typing, and prior GlitchScribe research (`2026-08-02-glitchscribe-competitor-gap.md`, `2026-08-03-freeflow-integration-audit.md`). No competitor binaries installed; accuracy not benchmarked.

---

## Executive summary

OSS dictation clusters into:

1. **Cross-platform local "press hotkey → type anywhere"** — Handy, WhisperWriter lineage, OpenWhispr, VOXD, whisper-local, Whisper4Windows, Murmur, voxtap.
2. **Windows-native productized peers** — TypeWhisper Win (GPL), WinWhisp, Local Dictator, Chirp, SpeechREC.
3. **macOS Superwhisper cousins** — VoiceInk (GPL), OpenSuperWhisper (MIT), FluidVoice / Ghost Pepper / Pindrop.
4. **Linux hackable stacks** — nerd-dictation + Vosk, dictee, open-voicetyping, hyprwhspr, SpeechNote.
5. **Engine libraries** — faster-whisper, whisper.cpp, Vosk, Parakeet/sherpa-onnx, Silero VAD.
6. **Full voice OS / Dragon-class** — Talon (not pure OSS product).

**Highest-value ports for GlitchScribe** are behavioral:

- Hybrid hold/toggle + Escape cancel (FreeFlow partially done).
- Dual insert: Unicode SendInput + clipboard paste threshold with restore.
- Overlay that never steals focus (Handy Linux lesson).
- Pre-roll audio buffer (~400 ms).
- Fast secondary engine for partials; large model for finals.
- CLI single-instance IPC (`--toggle-transcription`).
- Doctor/selftest for mic + model + hotkey.
- Hallucination blocklist; idle VRAM unload for Hermes coexistence.
- Per-app insertion policy; snippets/dictionary productization.

**Do not copy:** cloud-default STT, automatic selection rewrite without Preview Card, focus-stealing overlays, GPL entire app merges, Talon-scale grammars as default UX.

**GlitchScribe already leads** on target safety, Preview Card edit, local loopback LLM constraints, tunable streaming finals — protect those while stealing UX speed.

---

## Executive ranking (Windows relevance + idea quality)

| Rank | Project | License | Platform | Engine | Why it matters |
|-----:|---------|---------|----------|--------|----------------|
| 1 | [cjpais/Handy](https://github.com/cjpais/Handy) | MIT | Win/macOS/Linux Tauri | whisper.cpp, Parakeet | Best forkable cross-platform; CLI IPC; overlay focus footgun documented |
| 2 | [OpenWhispr/openwhispr](https://github.com/OpenWhispr/openwhispr) | MIT (verify) | Cross | whisper.cpp, Parakeet | Productized WisprFlow-class OSS; history/dictionary |
| 3 | [TypeWhisper/typewhisper-win](https://github.com/TypeWhisper/typewhisper-win) | GPL-3.0 | Windows .NET | Parakeet, whisper.cpp, Sherpa, plugins | Closest Windows peer: hybrid hotkeys, streaming overlay, workflows |
| 4 | [drajb/whisper-local](https://github.com/drajb/whisper-local) | MIT | Win/macOS | faster-whisper | Pre-roll, doctor, per-app rules, overlay streaming claim |
| 5 | FreeFlow [zachlatta/freeflow](https://github.com/zachlatta/freeflow) | MIT | macOS | Hybrid STT+LLM | Audited: edit-selection, hold→latch, cleanup guards |
| 6 | [Starmel/OpenSuperWhisper](https://github.com/Starmel/OpenSuperWhisper) | MIT | macOS AS | whisper.cpp, Parakeet | Single-modifier + mouse-button triggers |
| 7 | [Beingpax/VoiceInk](https://github.com/Beingpax/VoiceInk) | GPL-3.0 | macOS | whisper.cpp, FluidAudio | Superwhisper-class modes/dictionary (ideas only) |
| 8 | [savbell/whisper-writer](https://github.com/savbell/whisper-writer) + forks | GPL-3.0 | Win/Linux PyQt | faster-whisper, API, Vosk forks | Canonical recording-mode enum; clipboard threshold forks |
| 9 | [BaderJabri/Whisper4Windows](https://github.com/BaderJabri/Whisper4Windows) | MIT | Win Tauri+Py | faster-whisper | Hotkey worker, clipboard restore, GPU auto |
| 10 | [ideasman42/nerd-dictation](https://github.com/ideasman42/nerd-dictation) | GPL-3.0 | Linux | Vosk | Defer-output, numbers-as-digits, begin/end IPC |
| 11 | [jakovius/voxd](https://github.com/jakovius/voxd) | MIT | Linux | whisper.cpp | External DE hotkey; AIPP; ydotool+clipboard |
| 12 | [Sayrrexe/WinWhisp](https://github.com/Sayrrexe/WinWhisp) | check | Windows | faster-whisper | VAD chunk mid-hold, release_tail, idle unload, hallucination list |
| 13 | [24R0qu3/Murmur](https://github.com/24R0qu3/Murmur) | MIT | Daemon | faster-whisper | inject_delay_ms, IPC/MCP, max record |
| 14 | [rcspam/dictee](https://github.com/rcspam/dictee) | GPL-3.0+ | Linux | Parakeet ONNX / Vosk / FW | Warm multi-backend daemon sockets |
| 15 | [b1r3k/open-voicetyping](https://github.com/b1r3k/open-voicetyping) | GPL-3.0 | GNOME | Whisper/cloud | Privilege-separated capture vs inject |
| 16 | [semihsmg/local-dictator](https://github.com/semihsmg/local-dictator) | GPL-3.0 | Win | faster-whisper | Single-instance + tray color state |
| 17 | [Whamp/chirp](https://github.com/Whamp/chirp) | check | Windows | Parakeet TDT | CPU-only corporate path |
| 18 | [k2-fsa/sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | Apache-2.0 | Lib | Parakeet/Zipformer | Next STT backend candidate |
| 19 | Vosk API | Apache-2.0 | Lib | Kaldi | True streaming partials |
| 20 | Talon | Proprietary core | Multi | Multiple | Bounded command-mode inspiration only |

Commercial benchmarks only: Wispr Flow, Superwhisper, Dragon, Windows Voice Typing/Access, MacWhisper.  
**WiseType / Monologue:** no authoritative top-tier OSS repo confirmed this pass — do not block architecture on them.

---

## Comparison matrix (core fields)

| Project | License | Platform | STT | Hotkey model | Insertion | Streaming? | Steal | Avoid |
|---|---|---|---|---|---|---|---|---|
| Handy | MIT | Win/mac/Lin | whisper.cpp, Parakeet | Toggle/PTT; CLI IPC | Paste/type | VAD-gated | CLI IPC, dual engines, no-focus overlay | Overlay steals focus |
| VoiceInk | GPL-3 | macOS | whisper.cpp, Parakeet | Global, PTT | AX paste | Near-instant | Modes, dictionary IA | GPL bulk; cloud modes |
| OpenSuperWhisper | MIT | macOS | whisper.cpp, Parakeet | Combo/modifier/mouse/hold | Paste | Record RT; stream TODO | Exotic triggers | Swift transplant |
| WhisperWriter | GPL-3 | Win/Lin | FW / API / Vosk | continuous/VAD/toggle/hold | pynput type | Fork-dependent | Mode enum; status UI | Unmaintained; weak safety |
| TypeWhisper Win | GPL-3 | Windows | Multi local+cloud plugins | Hybrid/toggle/hold | Paste | Overlay partials | Hybrid UX, workflows | Cloud plugins default |
| nerd-dictation | GPL-3 | Linux | Vosk | begin/end external | xdotool/etc | Continuous optional | Defer-output; numbers | Live mid-hypothesis type |
| Vosk | Apache-2 | Lib | Kaldi | N/A | N/A | True partials | Fast partial backend | Sole quality engine |
| VOXD | MIT | Linux | whisper.cpp | DE → CLI trigger | ydotool+clip | Flux VAD beta | External hotkey; doctor-ish | Linux-only |
| whisper-local | MIT | Win/mac | faster-whisper | PTT chords | Auto-paste + fallback win | Overlay claim | Pre-roll; doctor; pause-all | Unverified maturity |
| OpenWhispr | MIT-ish | Cross | Whisper family | Global | Paste | Hybrid | History UI | Cloud default |
| dictee | GPL-3+ | Linux | Multi daemon | PTT dual | dotool | Warm daemon | Multi-backend protocol | GPL; Linux |
| open-voicetyping | GPL-3 | GNOME | Whisper | Extension | uinput service | Batch-ish | Privilege separation idea | Dual-service complexity |
| FreeFlow | MIT | macOS | Cloud-leaning | Hold→latch | Selection edit | N/A | Edit+latch (done) | Auto mutate; screenshots |
| WinWhisp | check | Win | FW | Hold + VAD chunks | Type | Mid-hold chunks | Idle unload; hallu list | Unaudited license |
| Whisper4Windows | MIT | Win | FW | F9-style toggle | Clip restore | App-dependent | Architecture split | Clipboard-primary |
| Talon | Mixed | Multi | Multi | Always-on grammar | Deep OS | Continuous | Bounded commands later | Full alternate OS |
| SpeechNote | GPL typ. | Linux | Vosk/Whisper | App-centric | Desktop | Varies | Offline packaging UX | Not Win system-wide |
| Chirp | check | Win | Parakeet | Dictation | Type | CPU path | No-GPU preset | Drop GPU path |

---

## Project dossiers

### Handy — github.com/cjpais/Handy
- MIT; Tauri Rust+React; whisper-rs + Parakeet + Silero VAD + cpal.
- CLI: `--toggle-transcription`, `--toggle-post-process`, `--cancel`, `--start-hidden`, `--no-tray`; Linux signals.
- Linux insert needs xdotool/wtype/dotool; **overlay disabled by default on Linux because it steals focus** and breaks paste target.
- **Steal:** single-instance IPC; dual-model family; overlay-focus lesson; debug chord.
- **Don't:** focus-stealing overlay; fragile enigo-only insert.

### VoiceInk — Beingpax/VoiceInk
- GPL-3; macOS Superwhisper alt; whisper.cpp + FluidAudio; modes, dictionary, app/URL detection, AI assistant.
- **Steal:** product IA only (reimplement).
- **Don't:** GPL merge; assistant-as-default; screen-context overreach.

### OpenSuperWhisper — Starmel/OpenSuperWhisper
- MIT; hold, single modifier, mouse side button; file drop queue; Parakeet+Whisper.
- **Steal:** optional exotic Win32 triggers in `shortcut_hook.py`.
- **Don't:** AppKit code.

### WhisperWriter — savbell/whisper-writer (+ verbumeng, SeriousM, TomFrankly PR ideas)
- GPL-3; PyQt; modes: continuous, VAD, press-to-toggle, hold-to-record.
- Fork lessons: load model before Qt/CUDA clash; thread leak fixes; clipboard threshold; LLM cleanup; find-replace JSON.
- **Steal:** mode matrix; clipboard-threshold paste; long-session hygiene.
- **Don't:** API continuous default; type without target_safe.

### TypeWhisper Win — TypeWhisper/typewhisper-win
- GPL-3; Fluent UI; Hybrid hotkeys; Silero partials; workflows; dictionary packs; HTTP API; Velopack channels; media pause/ducking.
- **Steal:** hybrid semantics; workflow IA; non-blocking record queue; term packs.
- **Don't:** marketplace cloud gravity; GPL body.

### nerd-dictation — ideasman42/nerd-dictation
- GPL-3; Vosk; begin/end/cancel; `--defer-output` vs continuous type; numbers-as-digits; suspend/resume; Python config hook.
- **Steal:** defer-output ↔ GS review-then-commit; number norms; warm suspend.
- **Don't:** unbounded live hypothesis typing as default.

### Vosk (library)
- Apache-2.0 API; true partials on CPU.
- **Steal:** optional partials engine + command grammars.
- **Don't:** sole free-speech engine.

### SpeechNote
- Linux GNOME offline notes/dictation.
- **Steal:** non-dev model onboarding UX.
- **Don't:** app-bound-only design for GS.

### VOXD — jakovius/voxd
- MIT; whisper.cpp; `voxd --trigger-record` from DE; ydotool + clipboard; local AIPP; flux VAD.
- **Steal:** external hotkey ownership; clipboard always backup; model manager.
- **Don't:** ydotool-on-Windows assumptions.

### OpenWhispr / Epicenter Whispering
- Cross-platform hybrid; dictionary; history.
- **Steal:** multi-surface activation; opt-in history browser.
- **Don't:** web extension as privacy story.

### whisper-local (drajb lineage)
- MIT claimed; pre-roll 500 ms; floating level+transcript; profiles; per-app rules; `--doctor`/`--selftest`; pause-all; local OpenAI-compatible STT server; Ollama rephrase.
- **Steal:** pre-roll; doctor; pause-all; loopback STT for IDE; fallback window.
- **Don't:** auto-send Enter in wrong apps; unverified claims as facts.

### WinWhisp / Murmur / Whisper4Windows / Local Dictator / Chirp
- **WinWhisp:** mid-hold VAD chunks, release_tail_ms, idle VRAM unload, hallucination blocklist.
- **Murmur:** inject_delay_ms, max record, daemon IPC.
- **Whisper4Windows:** clean hotkey worker + clipboard restore (MIT).
- **Local Dictator:** single-instance + tray color state (GPL ideas only).
- **Chirp:** Parakeet CPU locked-down path → GS "works without GPU" recipe.

### dictee / open-voicetyping
- **dictee:** warm multi-backend systemd daemons + Unix socket protocol.
- **open-voicetyping:** user audio service ≠ uinput keyboard service (threat model).
- **Steal:** multi-backend same protocol; least-privilege narrative.
- **Don't:** Linux dual-service complexity on Win unless needed.

### FreeFlow
- See `docs/glitchscribe/research/2026-08-03-freeflow-integration-audit.md`. Continue P1 cleanup guards only.

### Talon / Dragon category
- Talon = deep hands-free control; Dragon = professional correction depth.
- **Steal:** bounded voice commands ("scratch that", "new line") later.
- **Don't:** promise Dragon/Talon parity.

### Windows Voice Typing / Voice Access
- Win+H baseline UX expectations.
- **Don't:** depend on OS STT as GlitchScribe engine.

### WiseType / Monologue / Flow naming
- WiseType: no clear canonical OSS hit this pass.
- Monologue: overloaded brand; prefer concrete repos.
- Flow/FreeFlow/Wispr Flow: FreeFlow audited; Wispr = commercial polish north star.

### Engine layer

| Engine | License | GS note |
|---|---|---|
| faster-whisper / CTranslate2 | MIT | **Current core** |
| whisper.cpp | MIT | Crash-isolation sidecar candidate |
| Vosk | Apache-2.0 | Fast partials |
| Silero VAD | MIT | Endpoint + segments |
| Parakeet via sherpa-onnx | Apache-2.0 + model terms | Fast multi-lang path |
| OpenAI Whisper weights | MIT model card | Quality baseline |

---

## Pattern catalog (cross-cutting)

### Hotkeys
1. Hold-to-talk (PTT)  
2. Press-to-toggle  
3. Hybrid (tap toggle / hold PTT) + FreeFlow latch  
4. Continuous + silence end  
5. External OS hotkey → IPC (Handy, VOXD)  
6. Pause-all kill switch  
7. Escape cancel without insert  
8. Paste-last secondary hotkey  
9. Suppress activation keys from leaking into target  

### Insertion
1. Unicode SendInput / chunked (GS strength)  
2. Clipboard paste + restore (long text / stubborn controls)  
3. Fallback review window if no editable target  
4. inject_delay_ms for slow apps  
5. Selection replace only with Preview Card revalidation  
6. Electron/Cursor allowlist hardening  

### Streaming
1. Whole-utterance offline (reliable)  
2. Rolling window partials + full-buffer final (GS)  
3. Vosk true streaming  
4. Dual-engine fast partial + slow final  
5. Overlay-only provisional words (never commit until final)  
6. Mid-hold silence chunking (WinWhisp)  

### Reliability
- Target freeze at record start; injected-key ignore  
- Secure-field / IME / elevated reject  
- Pre-roll buffer; release tail grace  
- Model warm + idle unload (Hermes VRAM)  
- Recording queue; doctor/selftest  
- Hallucination blocklist  
- Optional media pause/ducking  

### What NOT to copy (global)
- Cloud-first STT defaults  
- GPL-3 body transplants without legal review  
- Automatic screenshots for context  
- Clipboard-only as primary (steals user clipboard)  
- Immediate selection mutation without approval  
- Heavy Electron shell unless packaging forces it  
- Focus-activating overlays  

---

## Ranked checklist: best patterns to port into GlitchScribe

### P0 — current parallel agents (fix path)

| # | Pattern | Source | GlitchScribe files | Notes |
|---|---|---|---|---|
| 1 | Tray import lifecycle | Local Dictator / GS diagnose | `local_voice.py` ~SystemTrayIcon | **In progress** (parallel agents) — NameError crash |
| 2 | Overlay never activates / steals focus | Handy | bubble UI in `local_voice.py`; `feature_flags.py` | **In progress** — WS_EX_NOACTIVATE; Cursor/Monaco |
| 3 | Live insert + Electron target_safe | Whisper4Windows restore patterns + GS | `insertion.py`, `local_voice.py` safety | **In progress** — cursor.exe often fails today |
| 4 | Lean streaming partial speed | TypeWhisper partials; GS perf | `streaming_dictation.py`, `performance.py` | **In progress** — shorter windows / faster partial model |
| 5 | Latch/hybrid + Escape discard | FreeFlow, TypeWhisper | `shortcut_hook.py`, `shortcut_sessions.py` | **In progress** — visible latched state |
| 6 | Action Wheel scaffold (local only) | TypeWhisper workflows + pie research | `ai/action_wheel.py`, `ai/preview.py` | Scaffold present; **deepen via** `2026-08-04-pie-menu-and-action-wheel.md` (not done) |

### P1 — high leverage after stability

Status key: blank = not started · **In progress** = other agents / next wave · do **not** mark done until merged+verified.

| # | Pattern | Source | Files | Notes |
|---|---|---|---|---|
| 7 | Audio pre-roll 300–500 ms | whisper-local | `audio.py` | **In progress (planned)** — first phoneme clip fix |
| 8 | Fast partial engine (Vosk/Parakeet small) + Whisper final | Handy, Chirp, sherpa-onnx | `recognition.py`, `model_lab.py`, `streaming_dictation.py` | **In progress (planned)** — partials non-commit in review mode |
| 9 | CLI single-instance IPC | Handy | `api.py`, `__main__.py` | StreamDeck/AHK |
| 10 | `--doctor` / selftest | whisper-local, VOXD | new diagnostics / Control Lab | Catch Voicemeeter Out-as-mic |
| 11 | Clipboard threshold fallback + restore | WhisperWriter forks, Whisper4Windows | `insertion.py` | **In progress (with insert agents)** — long text / UIPI |
| 12 | Hallucination blocklist | WinWhisp | `dictation_features.py` or `text/hallucinations.py` | "Thanks for watching" etc. |
| 13 | Idle model unload + VRAM reserve | WinWhisp + GS | recognition warm path | **In progress (planned)** — coexist Hermes |
| 14 | Recording queue | TypeWhisper | finalizer worker | Rapid toggles |
| 15 | Pause-all hotkey | whisper-local | shortcut registry | Safety |
| 16 | inject_delay_ms optional | Murmur | `insertion.py` | Slow apps |
| 17 | Fallback review window | whisper-local | UI | Better than silent drop |
| 18 | Cleanup instruction-execution guard | FreeFlow audit | `ai/cleanup.py` | Fail to raw transcript |
| 19 | Per-app insert policy | TypeWhisper, whisper-local | profiles + `insertion.py` | Suppress password managers |
| 20 | Defer-output naming polish | nerd-dictation | streaming commit policy | Map to review-then-commit |
| 20b | Action Wheel slice UX + JSON actions | MightyPie, ray-menu, frosted-radial (MIT) | `ai/action_wheel.py` | See pie research doc — angle hit-test, Cursor pack |

### P2 — productization (local)

| # | Pattern | Source | Files |
|---|---|---|---|
| 21 | Dictionary packs + snippets | TypeWhisper, VoiceInk | `dictation_features.py` |
| 22 | Correction learning | Competitor gap doc | vocabulary + opt-in history |
| 23 | File transcription + SRT/VTT | TypeWhisper, OSW | new module |
| 24 | Workflows/modes | VoiceInk, TypeWhisper | `workflows.py`, profiles |
| 25 | Media pause/ducking off-by-default | TypeWhisper | audio session |
| 26 | Opt-in local history search | OpenWhispr | encrypted store |
| 27 | Waveform in bubble | TypeWhisper, Dictly | bubble UI |
| 28 | Paste-last secondary hotkey | OpenFlow | shortcuts |
| 29 | Mouse / single-modifier triggers | OpenSuperWhisper | `shortcut_hook.py` |
| 30 | Warm multi-backend protocol | dictee | recognition service boundary |
| 31 | Parakeet/sherpa-onnx adapter | OpenWhispr, TypeWhisper | behind backend interface |
| 32 | Local loopback STT API for extensions | whisper-local `--serve` | `api.py` (opt-in) |

### P3 — research / careful

| # | Pattern | Notes |
|---|---|---|
| 33 | Privilege-separated inject process | open-voicetyping — likely overkill on Win |
| 34 | Full Talon grammar | Out of scope |
| 35 | GPL app body ports | VoiceInk, TypeWhisper, WhisperWriter, nerd-dictation, dictee |
| 36 | Cloud BYOK | Labeled non-local product later only |
| 37 | WiseType/Monologue | Re-research when repo appears |

---

## File-level recommendation map

| Area | Primary paths | Port themes |
|---|---|---|
| Insertion & safety | `drew_local_voice/insertion.py`, safety in `local_voice.py` | Clipboard threshold, chunked SendInput, suppress list, fallback window, Electron allowlist |
| Shortcuts | `shortcut_hook.py`, `shortcut_sessions.py` | Hybrid/latch, pause-all, paste-last, mouse button, IPC toggle, key suppression |
| Streaming | `streaming_dictation.py`, `performance.py` | Faster partials, overlay-only provisional, mid-hold chunk option |
| Recognition | `recognition.py`, `model_lab.py`, `benchmark_models.py` | Secondary engine, idle unload, hallu filter hook, doctor benchmarks |
| Audio | `audio.py` | Pre-roll ring buffer; device labeling (not Voicemeeter Out B2 as mic) |
| AI cleanup / edit | `ai/cleanup.py`, `ai/preview.py`, `workflows.py` | FreeFlow guards; approval-gated selection edit |
| Features | `dictation_features.py`, `context.py` | Snippets, dictionary, UIA bounds |
| Shell / UX | `local_voice.py`, tray, Control Lab | Doctor tab; Action Wheel; non-activating bubble + optional waveform |
| API | `api.py`, `__main__.py`, `launch_glitchscribe.py` | CLI single-instance; optional loopback STT |
| Flags | `feature_flags.py` | chunked_insertion, streaming skip flags |
| Tests | `tests/test_streaming_dictation.py`, `test_dictation_features.py`, insert/shortcut tests | Mode matrix, focus steal, clipboard restore |
| Docs | `WORKING_STT.md`, FreeFlow audit, this file | Agent ownership |

### "Best code" adoption map (reimplement; don't paste GPL)

| Feature | Best references | GS target |
|---|---|---|
| Tray + single instance | Local Dictator, Whisper4Windows, Handy | tray path, `launch_glitchscribe.py` |
| Hold/toggle/latch | FreeFlow, TypeWhisper | `shortcut_hook.py`, `shortcut_sessions.py` |
| Streaming partials | TypeWhisper VAD, GS timestamps | `streaming_dictation.py` |
| Safe insert | GS UIA + Whisper4Windows clip restore | `insertion.py` |
| AI rewrite wheel | TypeWhisper workflows, FreeFlow edit | Action Wheel + `ai/preview.py` |
| Pre-roll / release tail | whisper-local, WinWhisp | `audio.py` |
| Hallucination kill-list | WinWhisp | `dictation_features.py` |
| Fast engine | Parakeet sherpa-onnx, distil | `recognition.py` |
| GPU coexist | WinWhisp idle unload + GS VRAM reserve | warm/unload path |
| CLI IPC | Handy | `api.py` |

---

## Recommended default product posture

1. **Instant path:** small/distil or Parakeet for first partials (sub-second target).  
2. **Accurate path:** distil-large / large-v3-turbo when VRAM allows.  
3. **UX:** always-on non-activating bubble with level + provisional words; silence auto-stop; hotkey toggle.  
4. **Power:** Action Wheel → local LLM transforms with Preview Card approval.  
5. **Never:** cloud STT default; silent wrong-device capture; focus-stealing chrome.

---

## License guide

- **Study + reimplement freely (typical):** MIT/Apache — Handy, OpenSuperWhisper, VOXD, FreeFlow, faster-whisper, whisper.cpp, sherpa-onnx, Vosk API.  
- **GPL (ideas only unless license alignment):** VoiceInk, WhisperWriter, TypeWhisper, nerd-dictation, dictee, Local Dictator, open-voicetyping.  
- **Models:** check each model card (Parakeet, Vosk models, Whisper).

---

## Top 10 takeaways

1. **Handy** is the best cross-platform OSS architecture reference (MIT, CLI IPC, dual Whisper/Parakeet, documented overlay focus footgun).  
2. **TypeWhisper Win** is the best Windows *product surface* reference (hybrid hotkeys, workflows, dictionary, streaming overlay) but **GPL** — port ideas only.  
3. **WhisperWriter** defined the recording-mode enum; forks show clipboard-threshold and long-session leak fixes.  
4. **VoiceInk / OpenSuperWhisper** set Superwhisper-class bar on macOS; OSW is MIT for trigger creativity; VoiceInk is GPL.  
5. **nerd-dictation + Vosk** remain the purest streaming/hackable Linux stack; steal defer-output and number normalization, not live mid-hypothesis typing as default.  
6. **Pre-roll + doctor/selftest + pause-all + hallucination blocklist + idle VRAM unload** are cheap reliability wins from newer apps.  
7. **Dual-engine partials** (fast small / final large) beat forcing distil-large for every partial on a loaded GPU.  
8. **GlitchScribe already leads** on target safety, Preview Card edit, local loopback LLM constraints, tunable streaming finals — protect those while stealing UX speed.  
9. **Talon/Dragon** are command-depth north stars, not merge targets; ship bounded voice commands later.  
10. **WiseType / Monologue** lack a clear canonical OSS repo in this pass — do not block architecture on them; use FreeFlow + Wispr Flow as UX north stars instead.

---

## Sources (sampled 2026-08-04)

- https://github.com/primaprashant/awesome-voice-typing  
- https://github.com/cjpais/Handy  
- https://github.com/Beingpax/VoiceInk  
- https://github.com/Starmel/OpenSuperWhisper  
- https://github.com/savbell/whisper-writer  
- https://github.com/TypeWhisper/typewhisper-win  
- https://github.com/ideasman42/nerd-dictation  
- https://github.com/OpenWhispr/openwhispr  
- https://github.com/jakovius/voxd  
- https://github.com/drajb/whisper-local  
- https://github.com/BaderJabri/Whisper4Windows  
- https://github.com/24R0qu3/Murmur  
- https://github.com/Sayrrexe/WinWhisp  
- https://github.com/rcspam/dictee  
- https://github.com/b1r3k/open-voicetyping  
- https://github.com/zachlatta/freeflow  
- https://github.com/k2-fsa/sherpa-onnx  
- https://alphacephei.com/vosk/  
- https://talonvoice.com/  
- Internal: `docs/glitchscribe/research/2026-08-02-glitchscribe-competitor-gap.md`  
- Internal: `docs/glitchscribe/research/2026-08-03-freeflow-integration-audit.md`

## Research limitations

- Licenses/stars drift; re-check before vendoring.  
- WiseType/Monologue inconclusive.  
- No runtime benchmarks.  
- Some READMEs advertise streaming — verify source before claiming parity.  
- Prior shorter draft in this path was expanded into this full landscape.

## Pie / Action Wheel research (companion)

Deep dive (MIT/Apache pie menus, tkinter slice math, JSON action schema, Cursor workflow pack):

→ **`docs/glitchscribe/research/2026-08-04-pie-menu-and-action-wheel.md`**

Highlights for implementers:

- **MightyPie-Revamped** (MIT): whole-slice hit area, 8/page, pause mode, JSON config.
- **ray-menu** (MIT): angle-not-distance selection, dead zone, edge flip, pure math core.
- **frosted-radial-menu** (MIT): glass UI, directed submenus, user JSON.
- **react-wheel-menu** (ISC): segment from/to API vocabulary.
- **rcm-tauri**: list context menus only — not pie geometry; optional action-script ideas.
- GS scaffold already: fan labels + edge clamp in `ai/action_wheel.py`; next = `hit_test` + config.

No new dictation engine repos displaced Handy/TypeWhisper/whisper-local ranking this pass; pie work is **UX adjacent** to P0#6 / P1 workflows.

---

## Next orchestration step

Merge agent branches for P0 tray/insert/stream/UI, then implement **P1** ordered by user pain: stay open → type live → fast bubble → wheel (pie doc) → pre-roll/doctor/dual-engine.

---

*Research for GlitchScribe STT orchestration — 2026-08-04 (pie companion linked). Co-Authored-By: Oz <oz-agent@warp.dev>*
