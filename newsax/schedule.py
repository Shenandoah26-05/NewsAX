"""Adds or removes the Windows task that writes the report every morning."""
import re
import subprocess
import sys
from pathlib import Path

from .db import ROOT

NAME = "NewsAX morning report"


class ScheduleError(Exception):
    pass


def _quote(text):
    return "'" + str(text).replace("'", "''") + "'"


def install_script(at, python=None, folder=ROOT):
    """The PowerShell that registers the task. `at` is a 24-hour time such as 07:00."""
    if not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", at):
        raise ScheduleError(f"Not a time: {at}. Use 24-hour hours and minutes, such as 07:00.")
    python = python or Path(sys.executable).with_name("pythonw.exe")  # pythonw opens no window
    return "; ".join([
        "$ErrorActionPreference = 'Stop'",
        f"$action = New-ScheduledTaskAction -Execute {_quote(python)} -Argument '-X utf8 -m newsax.daily' "
        f"-WorkingDirectory {_quote(folder)}",
        f"$trigger = New-ScheduledTaskTrigger -Daily -At {_quote(at)}",
        # runs late if the PC was off, works on battery, never runs twice at once, retries a failed run
        "$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries "
        "-DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 2) "
        "-RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 15)",
        f"Register-ScheduledTask -TaskName {_quote(NAME)} -Action $action -Trigger $trigger -Settings $settings "
        "-Description 'Writes the NewsAX report' -Force | Out-Null",
    ])


def _powershell(script):
    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                          capture_output=True, text=True)
    if done.returncode:
        raise ScheduleError(done.stderr.strip()[:400] or "PowerShell failed.")


def install(at):
    _powershell(install_script(at))


def remove():
    _powershell(f"$ErrorActionPreference = 'Stop'; Unregister-ScheduledTask -TaskName {_quote(NAME)} -Confirm:$false")
