# Windows Spam-Window Manager Research

_Date: 2026-08-05_

## Executive conclusion

A useful personal manager should control **windows**, not blindly kill processes or
try to intercept every process launch.

The supported, reversible Windows path is:

1. enumerate visible top-level windows;
2. identify each window by HWND, process ID, executable, title, and (optionally)
   window class/parent process;
3. hide matching windows with `ShowWindow(SW_HIDE)`;
4. observe new windows with a WinEvent hook and periodically reconcile with an
   enumeration pass;
5. show a visible event log, rule editor, pause switch, allowlist, and emergency
   restore action.

Preventing the underlying executable from launching is a different layer. Windows
AppLocker and App Control for Business can deny applications/scripts, but those
are security-policy systems with broader consequences and administrative/deployment
requirements. They are not the default mechanism for a personal “keep spam windows
off my desktop” manager.

## What “spam windows” can mean

These are different problems and should not be conflated:

| Category | Best control layer | Window Shield scope |
|---|---|---|
| Repeated terminal/console windows | Window enumeration + hide/restore | **Primary target** |
| GUI popups from a known app | Per-process/title/class window rules | Supported with explicit rules |
| Browser tabs, ad popups, web notifications | Browser settings/extensions/site permissions | Not reliably controllable as generic HWNDs |
| Windows toast notifications | Windows Notifications / Do not disturb | Separate feature |
| An unwanted program repeatedly relaunching | AppLocker/App Control, startup/task/service audit | Optional advanced policy, not default |
| Malware or persistence | Defender/security tooling and incident response | Hiding the window is not remediation |

A window manager can suppress the visual symptom. It cannot prove that the source
program stopped running or that a process cannot relaunch itself.

## Verified Windows capabilities

### 1. Enumerating top-level windows

Microsoft documents `EnumWindows` as enumerating all top-level windows on the screen
and passing each HWND to an application callback. Microsoft also notes that this is
more reliable than walking windows with repeated `GetWindow` calls, which can loop or
reference destroyed handles.

Implication: use `EnumWindows`, then filter `IsWindowVisible`, ignore the manager's
own HWND, and re-check the HWND immediately before acting because windows can vanish
between enumeration and the action.

Source: [EnumWindows function](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumwindows)

### 2. Reversible hiding and restore

Microsoft documents `ShowWindow` with `SW_HIDE` (0) to hide a window and activate
another window. `SW_SHOWNA` (8) displays a window without activating it; `SW_RESTORE`
(9) restores a minimized/maximized window and activates it.

Implication: the default action should be **hide**, with a tracked restore path. The
manager must not interpret a `FALSE` return from `ShowWindow` as a hard failure by
itself: Microsoft documents that the return value reports whether the window was
previously visible, not whether the desired state is now correct.

Source: [ShowWindow function](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-showwindow)

### 3. Event-driven observation

`SetWinEventHook` can register an out-of-context callback for a range of system/UI
events. Microsoft documents that a hook with process/thread IDs of zero receives
events from all processes/threads on the current desktop. The registering thread
must have a message loop. Out-of-context events are queued and delivered in order;
callbacks can be re-entered if handling an event causes more events.

The relevant event is `EVENT_OBJECT_SHOW` (`0x8002`), which Microsoft defines as a
hidden object becoming shown and includes window objects. `EVENT_OBJECT_CREATE`
(`0x8000`) is also available but is noisier because many UI objects are created.

Implication: use a **hybrid** design:

- WinEvent hook for low-latency reaction to newly shown windows;
- a bounded periodic enumeration (for missed events, reconnects, and state repair);
- a callback queue/debounce so the hook never performs slow process inspection or
  UI work directly;
- `UnhookWinEvent` and callback lifetime management on shutdown.

Sources:

- [SetWinEventHook](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwineventhook)
- [Event constants](https://learn.microsoft.com/en-us/windows/win32/winauto/event-constants)
- [WinEventProc callback](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nc-winuser-wineventproc)
- [UnhookWinEvent](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-unhookwinevent)

### 4. Application launch denial is a separate layer

Microsoft describes AppLocker as a way to create allow/deny rules for apps based on
file information and users/groups. It covers executables, scripts, installers,
DLLs/OCX, and packaged apps; it supports exceptions and audit-only deployment.
Microsoft presents App Control for Business and AppLocker as separate application
control technologies for different organizational scenarios.

Implication: launch prevention is possible, but it should be an explicit advanced
mode with audit-first behavior, rule export/rollback, administrator awareness, and a
clear warning that it blocks execution rather than merely hiding a window. It should
not be silently generated from a title match such as “terminal”.

Sources:

- [What is AppLocker?](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/applocker/what-is-applocker)
- [Application Control for Windows](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/)

## Candidate architectures

### A. Polling-only window manager

**How it works:** enumerate visible windows every 250–1000 ms, classify, hide,
record, and reconcile.

**Advantages:** simple, testable, robust after missed events, easy to pause and
inspect. It can be implemented with `ctypes` and `user32` without injecting code
into other processes.

**Weaknesses:** a new window can flash briefly before the next scan; frequent scans
need careful bounds; process metadata calls can be expensive or fail for protected
processes.

**Use:** baseline/fallback even if an event hook is added.

### B. WinEvent hook plus reconciliation polling (recommended)

**How it works:** register an out-of-context hook for shown-window events, enqueue
candidate HWNDs, classify outside the callback, and run a slower full enumeration to
repair state.

**Advantages:** low visual latency with a reliable recovery path; no code injection;
works for windows that appear after the manager starts.

**Weaknesses:** requires a real message loop; callback reentrancy and lifetime must
be handled; console/elevated/other-desktop cases still need testing; event volume
must be bounded.

**Use:** production architecture for the manager.

### C. Process watcher / WMI / ETW

**How it works:** detect process creation, then wait for its windows.

**Advantages:** useful for audit, parent-process lineage, and “what launched this?”
views.

**Weaknesses:** process creation does not equal window creation; applications may
create windows later, reuse a process, or create child/owned windows. It does not
replace HWND observation.

**Use:** optional enrichment for the event log, not the primary blocker.

### D. AppLocker/App Control policy

**How it works:** deny the executable/script at execution time.

**Advantages:** prevents the application from running rather than only hiding its
UI; supports audit/enforcement concepts.

**Weaknesses:** broader blast radius; policy/admin complexity; can block legitimate
commands, updates, shells, scripts, or child processes; not a window-level action.

**Use:** explicit advanced “prevent launch” workflow only after an audit period and
with rollback/export.

### E. Virtual desktops / off-screen movement / minimization

These are organization or concealment techniques, not reliable blocking. A
minimized window can still appear in task switching and a moved window can be lost.
A virtual desktop can separate workspaces but does not prevent a popup from taking
focus or appearing on the active desktop. Use hide/restore as the primary semantic;
consider a quarantine workspace only as an optional later feature.

## Existing-tool comparison

| Tool/feature | What it actually provides | Fit |
|---|---|---|
| PowerToys FancyZones | Arranges/resizes windows into custom zones and keyboard-driven layouts | Useful companion for organization, not a spam-window blocker |
| AutoHotkey `WinHide` / `WinShow` | Scriptable hide/show by title, text, HWND, or matching criteria | Good proof that reversible per-window control is practical; requires building/maintaining scripts and a visible audit UI is not its core |
| AppLocker | Allow/deny rules for applications/scripts and user/group scope | Stronger launch control, but policy-oriented and potentially disruptive |
| App Control for Business | Broader Windows application-control policy family | Appropriate for managed/security scenarios, not a default personal window manager |
| Custom Window Shield | Process/title/class/parent-aware rules, live audit, pause, allow-once, restore-all | Best fit for Drew's requirement |

Sources:

- [PowerToys FancyZones](https://learn.microsoft.com/en-us/windows/powertoys/fancyzones)
- [AutoHotkey WinHide](https://www.autohotkey.com/docs/v2/lib/WinHide.htm)
- [AutoHotkey WinShow](https://www.autohotkey.com/docs/v2/lib/WinShow.htm)

## Recommended product design

### Rule matching, from strongest to weakest

1. exact executable path or normalized executable name;
2. publisher/signature identity for rules that must survive updates;
3. parent-process lineage (useful for shells launched by an agent/runner);
4. window class;
5. exact title or user-reviewed title pattern;
6. broad title words only as an opt-in rule.

For terminals, start with explicit process names such as Windows Terminal, `wt.exe`,
`cmd.exe`, PowerShell, `pwsh.exe`, `conhost.exe`, mintty, bash, and WSL. Treat
`conhost.exe` as a high-impact rule because it can represent legitimate console
windows. Let the user review the first few matches before enabling an aggressive
rule.

### Actions

- **Hide**: default reversible action.
- **Minimize**: optional, but less effective because the window remains discoverable.
- **Allow once**: show a specific HWND and exempt it until it closes or the user
  re-blocks it.
- **Allow process/rule**: persistent allowlist entry.
- **Restore all**: emergency action that shows every window tracked by this manager.
- **Pause**: immediate fail-open for observation/control; it should not terminate or
  suspend anything.
- **Prevent launch**: separate, opt-in, audit-first feature that opens the Windows
  policy boundary explicitly; not generated automatically.

### Visible manager UI

The user specifically wants to see what is being blocked. The manager should have:

- monitoring status and a large pause switch;
- live “blocked now” list;
- event history with time, HWND, PID, executable, title, rule, action, and result;
- filter/search by process and rule;
- allow once / allow process / restore / re-block actions;
- rule editor with dry-run preview against currently visible windows;
- startup behavior and polling/event-hook health;
- an emergency `restore-all` command/shortcut that works even if the main panel is
  minimized;
- exportable, privacy-safe audit records (avoid command lines and window titles by
  default if they may contain secrets).

### Safety and recovery requirements

- Never terminate processes in the window-control mode.
- Never hide the manager itself, the shell/taskbar, or critical security UI by
  default.
- Track HWND **and** PID plus process-start identity where possible; HWNDs can be
  destroyed and reused.
- Treat process metadata failure as “do not block” unless the user explicitly
  enables an aggressive rule.
- Restore windows on normal shutdown and provide a separate recovery command for a
  crash/restart path.
- Run at the user's interactive logon, not as a Session-0 service that cannot
  directly manage the interactive desktop.
- Document that elevated windows, other user sessions, secure desktop prompts, and
  protected/system UI may require an elevated manager or may be intentionally
  inaccessible.
- Use a signed/packaged GUI executable or `pythonw` launcher so the manager itself
  does not create a console window.
- Keep the default rule set narrow, then add reviewed rules from observed events.

## Live desktop observation

A read-only `EnumWindows` snapshot on this workstation reported:

- 41 visible top-level windows;
- one `windowsterminal.exe` window;
- one `pwsh.exe` window;
- other visible owners included Explorer, Python GUI processes, Opera, Hermes,
  Warp, OBS, Voicemeeter, and other desktop applications.

The snapshot intentionally did not print window titles. It is a point-in-time
observation, not a claim about all future spam windows.

## Recommended build sequence

1. Build/test a pure rule engine with fake HWNDs and platform adapters.
2. Add safe `EnumWindows` + process/title/class metadata collection.
3. Add hide/restore, event log, pause, allow-once, allowlist, and emergency restore.
4. Add WinEvent hook with polling fallback and explicit hook health status.
5. Exercise terminal rules with a disposable test window and verify that the
   process remains alive after hiding.
6. Add persistence, single-instance behavior, crash recovery, and a no-console
   packaged build.
7. Only after the window manager is stable, consider a separate audit-only
   application-control integration. Do not silently enable AppLocker/WDAC.

## Research limitations

- Hermes web search and the deep-research crawler were unavailable in this session:
  the profile has no Firecrawl configuration and the crawler runtime lacks `ddgs`.
- The cited Microsoft and AutoHotkey pages were retrieved directly and inspected.
- No claim here depends on search ranking or forum anecdotes.
- Elevated-window, multi-session, secure-desktop, and packaged-runtime behavior still
  require a controlled local acceptance test before release.
