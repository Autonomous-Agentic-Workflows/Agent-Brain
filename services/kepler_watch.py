"""kepler_watch.py — tail Kepler logs + gk hooks port, surface state to shared context map.

Writes notable Kepler events (auth, provider, org fan-out, hook registrations, errors)
into Agent-Brain's shared-context.json under projects.kepler.

Read-only against Kepler itself — never calls gk.exe, never mutates Kepler config.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

os_name = os.name
if os_name == "nt":
    KEPLER_LOG = Path(r"C:\Users\jayla\AppData\Roaming\Kepler\logs\kepler.log")
else:
    KEPLER_LOG = Path("/mnt/c/Users/jayla/AppData/Roaming/Kepler/logs/kepler.log")

CONTEXTMAP = (
    Path(r"C:\Users\jayla\Agent-Brain\context\contextmap.py")
    if os_name == "nt"
    else Path("/mnt/c/Users/jayla/Agent-Brain/context/contextmap.py")
)

INTERESTING = re.compile(
    r"\[(auth|provider|hooks|gk-mcp-install|cli-updater|updater)\].*?"
    r"(complete|complete\s|listening|persisted|orgs latency|update complete|error|fail|registered)",
    re.IGNORECASE,
)


def emit(event: str, detail: dict) -> None:
    payload = json.dumps({"event": event, **detail, "ts": time.time()})
    try:
        subprocess.run(
            [sys.executable, str(CONTEXTMAP), "append", "projects.kepler.completed", f"[kepler] {event}: {json.dumps({k: v for k, v in detail.items() if k != 'raw'})[:200]}"],
            check=False, timeout=10,
        )
    except Exception:
        pass
    print(payload, flush=True)


def tail_log() -> None:
    KEPLER_LOG.parent.mkdir(parents=True, exist_ok=True)
    KEPLER_LOG.touch(exist_ok=True)
    with open(KEPLER_LOG, "r", encoding="utf-8", errors="replace") as fh:
        fh.seek(0, 2)
        emit("watcher_started", {"log": str(KEPLER_LOG)})
        while True:
            line = fh.readline()
            if not line:
                time.sleep(2)
                continue
            m = INTERESTING.search(line)
            if m:
                emit("log_line", {"matched": m.group(0)[:160]})


if __name__ == "__main__":
    tail_log()
