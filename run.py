from __future__ import annotations

import argparse
import os
import threading
import webbrowser

from dendrite.server import main


def _env_port() -> int:
    raw = os.environ.get("DENDRITE_PORT", "8000")
    try:
        port = int(raw)
    except ValueError as exc:
        raise SystemExit(f"DENDRITE_PORT must be an integer, got {raw!r}") from exc
    if not 0 < port <= 65535:
        raise SystemExit("DENDRITE_PORT must be between 1 and 65535")
    return port


def start() -> None:
    parser = argparse.ArgumentParser(description="Launch the local Dendrite Analyzer.")
    parser.add_argument("--host", default=os.environ.get("DENDRITE_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=_env_port())
    parser.add_argument(
        "--open",
        dest="open_browser",
        action="store_true",
        default=os.environ.get("DENDRITE_NO_BROWSER") != "1",
        help="Open the app in a browser after starting (default).",
    )
    parser.add_argument(
        "--no-open",
        dest="open_browser",
        action="store_false",
        help="Do not open a browser automatically.",
    )
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        default=os.environ.get("DENDRITE_ALLOW_REMOTE") == "1",
        help="Allow non-loopback binding. The API has no authentication; use only on a trusted network.",
    )
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if args.open_browser:
        threading.Timer(0.8, webbrowser.open, args=[url]).start()

    main(host=args.host, port=args.port, allow_remote=args.allow_remote)


if __name__ == "__main__":
    start()
