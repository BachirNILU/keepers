"""Build the web interface into the wheel, so `pip install` gives a ready app (no Node needed)."""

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
        env = dict(os.environ)
        if npm := shutil.which("npm"):

            def run(args: list[str]) -> int:
                return subprocess.run([npm, *args], cwd=web, env=env).returncode
        else:  # Node.js from PyPI, so no system install is needed
            from nodejs_wheel import executable

            node_bin = executable.ROOT_DIR if os.name == "nt" else os.path.join(executable.ROOT_DIR, "bin")
            env["PATH"] = node_bin + os.pathsep + env.get("PATH", "")  # for scripts that call `node`

            def run(args: list[str]) -> int:
                return executable.npm(args, cwd=web, env=env)  # type: ignore[return-value]

        for args in (["ci", "--no-audit", "--no-fund"], ["run", "build"]):
            if run(args):
                raise RuntimeError(f"npm {' '.join(args)} failed in {web}")
        if not (static / "index.html").exists():
            raise RuntimeError("the web build finished without src/keepers/static/index.html")
