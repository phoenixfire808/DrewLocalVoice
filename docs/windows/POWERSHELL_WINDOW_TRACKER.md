# PowerShell / Console Window Closure Tracker

## Scope
Determine why the Windows shell remains open during the GlitchScribe launch workflow and make the launcher exit cleanly without terminating the tray application.

## Current phase
**GlitchScribe launcher verified → external Buzz shell leak identified**

## Active investigation: spontaneous shell/session spawning

### User report
The workstation is still experiencing intermittent bursts of terminal windows,
PowerShell, cmd/conhost, and related sessions. The immediate goal is to identify
the process tree and launch trigger, then apply the smallest reversible containment
step. This investigation starts read-only; no process will be killed or restarted
just to collect evidence.

### Baseline carried forward
- The GlitchScribe manual launcher already detaches through `pythonw.exe` and the
  existing keepalive path; it is not the current leading cause of shell churn.
- The prior bounded snapshot attributed active shell accumulation to the
  `buzz-desktop.exe -> buzz-acp.exe -> cmd.exe/conhost.exe` execution tree, with
  no `python*` parent for the PowerShell population.
- `Window Shield` is a reversible visual suppression tool only. It cannot stop a
  launcher or reap a leaked process, so it is not being used as remediation.
- The worktree contains unrelated in-progress GlitchScribe changes. Do not reset,
  clean, or rewrite them while investigating host process behavior.

### Current plan and acceptance gate
1. Capture a fresh bounded process/parent snapshot and a watermark.
2. Audit Hermes/Buzz/ACP launch surfaces, GlitchScribe launchers, scheduled tasks,
   startup entries, and recent local logs without exposing secrets or shell input.
3. Install only a safe provenance observer if the source is still ambiguous; it
   must record bounded metadata (timestamp, PID, parent PID, executable/category),
   not command lines, transcript text, clipboard contents, or credentials.
4. Ask for approval before terminating existing shells or changing startup/task
   configuration. Prefer closing the owning desktop/ACP application normally.
5. Verify with one post-watermark snapshot and record whether new shell children
   stopped, continued, or moved to a different parent.

### Active worker fleet
Route preflight verified in the active personal profile: `openai-codex /
gpt-5.6-luna`. Five bounded workers are being used: one Windows evidence
coordinator with two nested read-only leaves, one Hermes/Buzz runtime audit leaf,
and one GlitchScribe launcher/scheduler audit leaf. Workers must not edit this
tracker, source files, startup configuration, or process state.

## Evidence gathered
- `START_LOCAL_VOICE.cmd:4` runs `python local_voice.py` in the foreground. `local_voice.py` is a long-running tray application, so the command host is expected to remain attached until the app exits.
- `START_LOCAL_VOICE.cmd:5-10` intentionally calls `pause` after a startup error. If startup fails, that branch deliberately keeps the console open.
- The existing keepalive path already uses a no-console runtime: `install_keepalive.py:15,89-92` points the scheduled task at `.venv\\Scripts\\pythonw.exe`, and `launch_glitchscribe.py:55` uses `CREATE_NO_WINDOW` for its task trigger.
- A read-only live process snapshot at 2026-08-05 21:57 CDT showed 2 visible Windows PowerShell windows, 1 Windows Terminal window, and a much larger set of hidden/orphaned shell-host processes. This is evidence of a separate shell/process cleanup problem in the surrounding desktop/tooling; no processes were terminated.
- Read-only worker review found no project `.ps1` entry point using `-NoExit`; the only project launcher is this `.cmd` file, and the scheduled keepalive already uses `pythonw.exe`.
- A later bounded process snapshot verified that the remaining churn is outside GlitchScribe: 9 `buzz-acp.exe` processes are children of one `buzz-desktop.exe`; their direct children include 40 `cmd.exe`, 9 `conhost.exe`, and a `codex-acp.exe` process. The PowerShell population had 651 processes, with no `python*` parent. Most PowerShell parents were already exited, consistent with orphaned tool-execution shells.
- Fresh post-watermark snapshot at `2026-08-06T11:45:21-05:00` enumerated 456 processes: 2 `powershell.exe`, 41 `conhost.exe`, 2 `openconsole.exe`, 1 `windowsterminal.exe`, and 4 `wsl.exe`. Fourteen shell/console processes were direct children of `buzz-acp.exe`; 19 shell/console processes had a Buzz/Codex/Hermes ancestor. Six shell/console processes had a `python.exe` parent, including one current PowerShell chain under `Hermes.exe`; no command lines were printed.
- A selective follow-up queried the watermark's notable PIDs using executable basenames and redacted command shape only. The PowerShell PID and several intermediate Hermes Python parents had exited by query time, while the Hermes Python `serve` worker and Buzz ACP processes remained. This confirms short-lived spawn churn and makes a single point-in-time tree insufficient.
- Windows process-history evidence is unavailable to the current account: `auditpol.exe /get /subcategory:Process Creation` returned error `0x00000522` (required privilege not held), and bounded Security 4688/Sysmon event queries returned no readable events. No policy or logging setting was changed.
- Recovery snapshot comparison at `17:03:54Z` → `17:04:11Z` (17.276 seconds apart) recorded new `bash.exe`/`conhost.exe` children under `buzz-desktop.exe`, a new PowerShell whose parent was already gone, and a PowerShell that disappeared from a Codex-ACP ancestry. The comparator's timing gate was outside its requested interval, but both raw snapshots and cleanup succeeded; no causality beyond the observed parent chains is claimed.
- Buzz managed-agent inspection found `38` registry records (`37` active), including `32` active Codex records, `2` Hermes records, and `3` Hermes-Buzz-MCP records; `15` records had `start_on_app_launch=true`. At `17:11:08Z`, `buzz-desktop.exe` owned `19` ACP children and their descendants included `110 cmd.exe` and `131 conhost.exe`. Eleven Codex ACPs each had roughly ten `cmd.exe` and eleven `conhost.exe` descendants; Hermes rows did not show that pattern. Two custom Hermes rows showed historical respawn/error noise, but a fresh 12-second log watermark had no new classified lines.
- Independent registry read confirmed the on-disk JSON shape and counts: `38` records total (`32` `codex`, `2` `hermes`, `4` `hermes-buzz-mcp`), with `15` `start_on_app_launch=true`. The file does not expose a simple top-level active/enabled boolean; live PID-to-record mapping, not a guessed field, is the authority for current activity.
- Active personal Hermes config metadata remains unchanged: `model.default=gpt-5.6-luna`, `model.provider=openai-codex`, `terminal.backend=local`, `terminal.persistent_shell=true`, `terminal.timeout=180`, and delegation cap/depth `3/2`. These explain shell reuse and worker topology but do not explain the ACP fan-out by themselves.
- The delayed Hermes/Buzz handoff confirms the active custom `hermes-buzz-mcp` runtime identity and matching custom harness are deliberate. Do not switch that record to `hermes` or `codex` as a blanket fix; runtime-routing repair is separate from the immediate Codex ACP shell-storm containment.
- Read-only persistence sweep covered `226` scheduled tasks, `23` HKCU/HKLM Run/RunOnce values (including WOW6432Node), `23` Startup-folder files, and `324` services. `Drew Local Voice Always Running` is the known running `pythonw.exe` logon/daily task and is distinct from the live Buzz ACP fan-out. Additional candidates requiring later attribution include `Hermes Worker Phone Event Trigger` (`pythonw.exe`, Ready/logon), `cua-driver-serve` (`powershell.exe`), and disabled `BTC15M_Keeper` (`cmd.exe`). No task, registry value, startup item, or service was changed.
- The persistence audit also identified an active HKCU Run value `CodexOAuthWarpBridge` resolving through `cmd.exe` to a Codex/Warp bridge, plus one-shot RunOnce updater entries. Independent registry verification found the active Startup folder contains `Hermes_Gateway_personal.vbs`, `Hermes_Qwen3Coder_Server.vbs`, `start-openai-oauth-proxy.vbs`, `Hermes Volume Hotkeys.lnk`, and related gateway items; several similarly named entries carry explicit `.disabled` suffixes. These are secondary reseeding candidates, not yet proven as the direct parent of the live ACP children. No persistence entry was changed.
- Delegated-diagnostic cleanup verified: removed `C:\Users\Drew\AppData\Local\Temp\hermes_proc_enum.ps1` and `C:\Users\Drew\AppData\Local\Temp\persistence_source_audit_20260806.ps1`; no matching helper remained. The worker-reported snapshot JSON files were already absent. No repository, profile, registry, task, or runtime artifact was created by cleanup.
- Parent-owned live snapshot at `2026-08-06T12:14:13-05:00` enumerated `2,288` processes: `powershell.exe` 412, `cmd.exe` 112, `conhost.exe` 562, `openconsole.exe` 406, `wsl.exe` 4, `wslhost.exe` 4. It found `18` `buzz-acp.exe`, one `buzz-acp-hermes-fixed.exe`, `110` `codex.exe`, `129` direct shell/console children under ACPs, and `258` shell/console processes with a Buzz/Codex/Hermes ancestor. Eleven ACP parents each had 11 direct shell/console children. This is the strongest current attribution: the active shell storm is being created by Buzz's Codex-managed ACP fan-out, not GlitchScribe.

## Decisions
- Preserve the existing app and keepalive implementation; do not add a second window-hiding implementation.
- Change the manual `.cmd` entry point to launch the existing hidden keepalive launcher with `pythonw.exe` and return immediately.
- Keep diagnostics in the existing local keepalive health log rather than opening a persistent console.
- Do not kill current PowerShell/cmd processes automatically; a live shell may contain user work.
- Treat Buzz/Codex shell accumulation as a separate external-runtime issue; do not modify GlitchScribe or Window Shield to hide it.

## Work log
- [x] Read project guidance and relevant launcher/window-management files.
- [x] Capture a read-only Windows process snapshot.
- [x] Create this canonical tracker.
- [x] Update `START_LOCAL_VOICE.cmd` to detach cleanly.
- [x] Add focused launcher documentation; existing launcher tests remain unchanged because the batch file is not a Python API surface.
- [x] Run end-of-task focused verification and one no-UI real smoke.
- [x] Attribute the remaining shell churn to the Buzz desktop/Codex process tree with bounded process metadata.

## Verification receipts
- `git diff --check -- START_LOCAL_VOICE.cmd README.md POWERSHELL_WINDOW_TRACKER.md` — passed with no whitespace errors.
- Launcher prerequisite check — `.venv/Scripts/pythonw.exe` and `keepalive_launcher.py` present.
- Detached `cmd.exe`/`start "" /b` smoke using a harmless `cmd /c exit 0` child — passed; parent returned in 0.157 seconds. The real GlitchScribe GUI/model was not launched.
- `python -m unittest discover -s tests -p 'test_launcher.py' -v` — passed, 2 tests.
- Current batch text check — no foreground `python local_voice.py`; detached `start "" /b` targets `keepalive_launcher.py`.
- Buzz attribution check — 9 `buzz-acp.exe` children under `buzz-desktop.exe`; direct children include 40 `cmd.exe` and 9 `conhost.exe`; no `python*` parent for the PowerShell population.

## Open items
- Confirm whether Drew's stuck window is the GlitchScribe launch console or an unrelated PowerShell/tooling window. The launcher fix addresses the former without killing any existing shell.
- If hidden/orphaned PowerShell processes continue increasing after the launcher change, investigate the Hermes/desktop shell backend separately rather than masking it with Window Shield.
- The fix does not close an already-running PowerShell window. For the currently stuck window, stop the foreground command with `Ctrl+C` first, then run `exit`; future launches through `START_LOCAL_VOICE.cmd` should return immediately.
- The active shell leak is now attributed to Buzz's Codex tool-execution tree, not the GlitchScribe repository. The safe next step is to close Buzz when that coding session is no longer needed; do not individually terminate shells that may contain active work.
- Immediate containment is approval-gated because a normal Buzz close may end active agent work. If approved, close Buzz through its normal UI/taskbar path; do not use `taskkill`, `Stop-Process`, or a blanket PowerShell cleanup. Then take one post-close metadata snapshot to verify that new ACP/shell children stop, while reporting any pre-existing orphaned shells separately.
