"""Open a photo in Photoshop, when Keepers runs on the same computer as the browser."""

import os
import subprocess
import sys
from pathlib import Path

from fastapi import Request

LOCAL = {"127.0.0.1", "::1", "localhost"}


def usable(request: Request | None) -> bool:
    # Behind JupyterHub or for a remote browser, the app would open on the server, not on your screen.
    if request is None or os.environ.get("JUPYTERHUB_SERVICE_PREFIX"):
        return False
    return sys.platform in ("darwin", "win32") and bool(request.client and request.client.host in LOCAL)


def open_in_photoshop(paths: list[Path]) -> bool:
    files = [str(p) for p in paths]
    if sys.platform == "darwin":  # the bundle id works for every Photoshop version
        opened = subprocess.run(["open", "-b", "com.adobe.Photoshop", *files], capture_output=True)
        return opened.returncode == 0
    roots = [Path(os.environ[v]) / "Adobe" for v in ("ProgramFiles", "ProgramW6432") if os.environ.get(v)]
    exes = sorted({e for root in roots for e in root.glob("Adobe Photoshop*/Photoshop.exe")}, reverse=True)
    if not exes:
        return False
    subprocess.Popen([str(exes[0]), *files])  # newest version first
    return True
