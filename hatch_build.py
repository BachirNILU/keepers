"""Build the web interface into the package, so `pip install` gives a ready app (no Node needed)."""

import os
import shutil
import subprocess
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class WebBuild(BuildHookInterface):
    def initialize(self, version, build_data):
        root = Path(self.root)
        web, static = root / "web", root / "src" / "keepers" / "static"
        if os.environ.get("KEEPERS_SKIP_WEB") or not (web / "package.json").exists():
            return
        if (static / "index.html").exists() and not os.environ.get("KEEPERS_REBUILD_WEB"):
            return
        if npm := shutil.which("npm"):
            def run(*args: str) -> None:
                subprocess.run([npm, *args], cwd=web, check=True)
        else:
            from nodejs_wheel import executable  # Node.js from PyPI: no system install needed

            def run(*args: str) -> None:
                if executable.npm(list(args), cwd=web) != 0:
                    raise RuntimeError(f"npm {args[0]} failed")
        run("ci", "--no-audit", "--no-fund")
        run("run", "build")
