"""Apply the unified inspector to the two existing local Windows voice demo processes."""

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil
import requests


ROOT = Path(__file__).resolve().parents[1]
URL = "/local-voice-inspector"
PROFILES = ((8005, 5176, "voice-inspector-live"), (8006, 5177, "voice-consent-live"))


def restart_profile(port, frontend, folder):
    base = f"http://127.0.0.1:{port}"
    http = requests.Session()
    http.trust_env = False
    current = http.get(base + URL, timeout=4, allow_redirects=False)
    if port == 8006 and current.is_redirect and current.headers["Location"] == "http://127.0.0.1:8005" + URL:
        return True
    current.raise_for_status()
    state = http.get(base + URL + "/state", timeout=4)
    state.raise_for_status()
    snapshot = state.json()
    if snapshot.get("automatic"):
        return True
    live = [r for r in snapshot["rows"] if r.get("profile") == f"{frontend} live"]
    lifecycle = {}
    for row in sorted(live, key=lambda r: r["at_unix_ms"]):
        if row["stage"] in ("voice.session.ready", "voice.session.closed"):
            lifecycle[row["call_id"]] = row["stage"]
    if "voice.session.ready" in lifecycle.values() or snapshot.get("capture"):
        print(f"{port}: a call is still open. End that call, then rerun this command.")
        return False

    directory = ROOT / ".venv" / folder
    launcher = directory / "launch.py"
    listener = next(c for c in psutil.net_connections("tcp") if c.status == psutil.CONN_LISTEN
                    and c.laddr.ip == "127.0.0.1" and c.laddr.port == port)
    proc = psutil.Process(listener.pid)
    if proc.username().casefold() != psutil.Process().username().casefold():
        raise RuntimeError(f"Run from the Windows account that started backend {port}.")
    command = proc.cmdline()
    if command[-1] != "backend" or Path(command[-2]).resolve() != launcher:
        raise RuntimeError(f"Unexpected listener on {port}.")
    env = proc.environ()
    cwd = proc.cwd()
    # Migrate only the existing public metrics, using the same format as the timing logger.
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    history = directory / f"inspector-metrics-{stamp}.log"
    with history.open("x", encoding="utf-8") as output:
        for row in live:
            if "details" not in row:
                output.write("GSM_VOICE_TRACE " + json.dumps(row) + "\n")
    env["GSM_INSPECTOR_LIVE_HISTORY"] = str(history)
    log = directory / f"backend-inspector-{stamp}.log"
    # Verify the real launcher, settings, database and inspector before releasing its port.
    probe = ("import runpy,sys,uvicorn; uvicorn.run=lambda *a,**k: None; "
             "sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')")
    subprocess.run([*command[:-2], "-c", probe, *command[-2:]], cwd=cwd, env=env, check=True, timeout=45)
    with log.open("xb") as output:
        proc.terminate()
        proc.wait(timeout=15)
        child = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=output,
                                 stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(60):
        if child.poll() is not None:
            break
        try:
            if http.get(base + "/ready", timeout=1).ok:
                page = http.get(base + URL, timeout=3, allow_redirects=False)
                if (port == 8006 and page.is_redirect) or (
                    port == 8005 and http.get(base + URL + "/state", timeout=4).json().get("automatic")
                ):
                    print(f"{port}: updated; {len(live)} existing public events migrated.")
                    return True
        except requests.RequestException:
            pass
        time.sleep(.5)
    raise RuntimeError(f"Backend {port} did not become ready. See {log}")


if __name__ == "__main__":
    if os.name != "nt":
        sys.exit("This launcher is for the existing Windows voice demo.")
    results = [restart_profile(*profile) for profile in PROFILES]
    print("http://127.0.0.1:8005/local-voice-inspector")
    sys.exit(0 if all(results) else 1)
