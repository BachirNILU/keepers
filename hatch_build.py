"""Build the web interface into the wheel, so `pip install` gives a ready app.

It always uses Node.js from PyPI (a build dependency), so an old or missing system Node can't break it.
"""

import os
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
        from nodejs_wheel import executable

        node_bin = executable.ROOT_DIR if os.name == "nt" else os.path.join(executable.ROOT_DIR, "bin")
        env = {**os.environ, "PATH": node_bin + os.pathsep + os.environ.get("PATH", "")}  # for `node`
        for args in (["ci", "--no-audit", "--no-fund"], ["run", "build"]):
            if executable.npm(args, cwd=web, env=env):
                raise RuntimeError(f"npm {' '.join(args)} failed in {web}")
        if not (static / "index.html").exists():
            raise RuntimeError("the web build finished without src/keepers/static/index.html")
