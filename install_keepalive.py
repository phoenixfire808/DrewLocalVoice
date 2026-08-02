from __future__ import annotations

import getpass
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import win32com.client
import win32api

TASK_NAME = "Drew Local Voice Always Running"
PROJECT_DIR = Path(__file__).resolve().parent
LAUNCHER = PROJECT_DIR / "keepalive_launcher.py"
PYTHONW = Path(os.environ["LOCALAPPDATA"]) / "hermes" / "hermes-agent" / "venv" / "Scripts" / "pythonw.exe"

TASK_TRIGGER_DAILY = 2
TASK_TRIGGER_LOGON = 9
TASK_ACTION_EXEC = 0
TASK_CREATE_OR_UPDATE = 6
TASK_LOGON_INTERACTIVE_TOKEN = 3
TASK_INSTANCES_IGNORE_NEW = 2


def install() -> dict[str, object]:
    if not PYTHONW.exists():
        raise FileNotFoundError(f"Stable Python runtime not found: {PYTHONW}")
    if not LAUNCHER.exists():
        raise FileNotFoundError(f"Keepalive launcher not found: {LAUNCHER}")

    service = win32com.client.Dispatch("Schedule.Service")
    service.Connect()
    root = service.GetFolder("\\")
    definition = service.NewTask(0)
    definition.RegistrationInfo.Description = (
        "Keeps Drew Local Voice running invisibly, starts it at sign-in, and checks every minute."
    )
    definition.RegistrationInfo.Author = getpass.getuser()

    principal = definition.Principal
    principal.UserId = win32api.GetUserNameEx(2)
    principal.LogonType = TASK_LOGON_INTERACTIVE_TOKEN

    settings = definition.Settings
    settings.Enabled = True
    settings.Hidden = True
    settings.StartWhenAvailable = True
    settings.DisallowStartIfOnBatteries = False
    settings.StopIfGoingOnBatteries = False
    settings.AllowDemandStart = True
    settings.AllowHardTerminate = True
    settings.ExecutionTimeLimit = "PT0S"
    settings.MultipleInstances = TASK_INSTANCES_IGNORE_NEW

    logon = definition.Triggers.Create(TASK_TRIGGER_LOGON)
    logon.Enabled = True
    logon.UserId = principal.UserId

    daily = definition.Triggers.Create(TASK_TRIGGER_DAILY)
    daily.Enabled = True
    daily.StartBoundary = (datetime.now() + timedelta(seconds=15)).strftime("%Y-%m-%dT%H:%M:%S")
    daily.DaysInterval = 1
    daily.Repetition.Interval = "PT1M"
    daily.Repetition.Duration = "P1D"
    daily.Repetition.StopAtDurationEnd = False

    action = definition.Actions.Create(TASK_ACTION_EXEC)
    action.Path = str(PYTHONW)
    action.Arguments = f'"{LAUNCHER}"'
    action.WorkingDirectory = str(PROJECT_DIR)

    registered = root.RegisterTaskDefinition(
        TASK_NAME,
        definition,
        TASK_CREATE_OR_UPDATE,
        None,
        None,
        TASK_LOGON_INTERACTIVE_TOKEN,
    )
    registered.Run("")
    return {
        "task": TASK_NAME,
        "pythonw": str(PYTHONW),
        "launcher": str(LAUNCHER),
        "enabled": bool(registered.Enabled),
    }


if __name__ == "__main__":
    print(json.dumps(install(), indent=2))
