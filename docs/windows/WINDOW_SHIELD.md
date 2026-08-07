# Window Shield

`window_shield.py` is a separate Windows manager for keeping terminal windows
from taking over the desktop while coding.

## Run it

From the repository root:

```bash
python window_shield.py
```

The manager polls visible top-level windows and hides terminal-like windows
using the Windows `ShowWindow(SW_HIDE)` API. It shows each blocked window in a
visible event table with the local time, process, title, PID, and HWND.

For a read-only platform smoke test:

```bash
python window_shield.py --self-test
```

## Controls

- **Shield enabled** pauses/resumes monitoring.
- **Unblock selected window** shows one selected window and exempts that HWND
  for the current manager session.
- **Allow selected process** shows the selected process and persists it in the
  allowlist.
- **Restore all hidden windows** brings back windows hidden by this session.
- **Clear event log** clears the visible history only.
- Title matching can be disabled if process-name matching is sufficient.
- Polling is bounded between 0.15 and 10 seconds.

Configuration is stored at `%LOCALAPPDATA%\DrewWindowShield\config.json`.

## Safety boundary

This tool deliberately does **not** terminate processes, suspend processes,
intercept process launches, modify firewall policy, or alter Windows startup.
Closing the manager restores windows it hid. It is therefore reversible and
appropriate for a coding desktop where a terminal may still be needed later.

The default process rules include Windows Terminal, `wt.exe`, Command Prompt,
PowerShell, PowerShell 7, `conhost.exe`, mintty, bash, and WSL. Optional title
matching catches terminal/shell windows whose executable cannot be identified.
Use the allowlist for a terminal you want visible.
