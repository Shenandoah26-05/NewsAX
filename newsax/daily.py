"""The unattended morning run that Windows Task Scheduler starts. Output goes to data/daily.log."""
import subprocess
import sys
import time
import traceback
import urllib.request
from datetime import datetime

from .config import load
from .db import ROOT
from .flow import run

LOG = ROOT / "data" / "daily.log"


def ollama_is_up():
    try:
        with urllib.request.urlopen("http://localhost:11434/api/version", timeout=5):
            return True
    except OSError:
        return False


def start_ollama(wait=60):
    """Starts Ollama if it is not already running."""
    if ollama_is_up():
        return True
    subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(wait):
        time.sleep(1)
        if ollama_is_up():
            return True
    return False


def main():
    """Returns 0 on success. Anything else makes the scheduler try again, from the failed step."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8", buffering=1) as log:
        before = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = log  # there is no window to print to
        try:
            print(f"\n== Started {datetime.now():%Y-%m-%d %H:%M}")
            if not start_ollama():
                print("Ollama did not start.")
                return 1
            result = run(load())
            print(f"Report written: {result['report']}")
            for error in result["errors"]:
                print(f"Problem: {error}")
            return 0
        except Exception:
            traceback.print_exc()
            return 1
        finally:
            print(f"== Finished {datetime.now():%Y-%m-%d %H:%M}")
            sys.stdout, sys.stderr = before


if __name__ == "__main__":
    sys.exit(main())
