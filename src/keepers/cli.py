import argparse
import json
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

from keepers import __version__


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="keepers", description="From memory card to the shots worth keeping.")
    ap.add_argument("--version", action="version", version=f"keepers {__version__}")
    sub = ap.add_subparsers(dest="command")
    run = sub.add_parser("open", help="start the app and open it in the browser (default)")
    run.add_argument("folder", nargs="?", help="import this folder right away")
    run.add_argument("--host", help="127.0.0.1 by default; 0.0.0.0 to let clients on your network in")
    run.add_argument("--port", type=int)
    run.add_argument("--no-browser", action="store_true")
    scan = sub.add_parser("scan", help="import a folder from the terminal")
    scan.add_argument("folder")
    sub.add_parser("demo", help="draw a demo shoot and import it")
    sub.add_parser("mcp", help="run the read-only MCP server on stdio")
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in (*sub.choices, "-h", "--help", "--version"):
        argv = ["open", *argv]  # `keepers`, `keepers ~/shoot` and `keepers --port 8790` all mean open
    args = ap.parse_args(argv)

    if args.command == "scan":
        report(Path(args.folder))
    elif args.command == "demo":
        from keepers.config import settings
        from keepers.demo import make_shoot

        folder = settings().home / "demo-shoot"
        make_shoot(folder)
        report(folder)
    elif args.command == "mcp":
        from keepers.mcp_server import main as mcp_main

        mcp_main()
    else:
        serve(args.folder, args.host, args.port, args.no_browser)


def report(folder: Path) -> None:
    from keepers.config import settings
    from keepers.ingest import scan
    from keepers.library import Library

    s = settings()

    def progress(stage: str, done: int, total: int) -> None:
        print(f"\r{stage}: {done}/{total}   ", end="", flush=True)

    result = scan(folder, Library(s.db), s, progress)
    print("\n" + json.dumps(result, indent=1))


def serve(folder: str | None, host: str | None, port: int | None, no_browser: bool) -> None:
    import uvicorn

    from keepers import api
    from keepers.config import settings

    s = settings()
    host, port = host or s.host, port or s.port
    api.lib()
    url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"
    link = f"{url}/api/login?token={api.state.token}"
    print(f"\n  Keepers {__version__} is running.\n\n  Open: {link}\n")
    if hub := os.environ.get("JUPYTERHUB_SERVICE_PREFIX"):
        path = f"{hub}proxy/{port}/api/login?token={api.state.token}"
        print(f"  On JupyterHub, open your hub's address followed by:\n  {path}\n")
    print(f"  Library: {s.home}\n  Stop with Ctrl+C.\n")
    if folder:
        from keepers import ingest

        api.start_job("import", lambda p: ingest.scan(Path(folder), api.lib(), api.config(), p))
    if not no_browser:
        threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(link)), daemon=True).start()
    uvicorn.run(api.app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
