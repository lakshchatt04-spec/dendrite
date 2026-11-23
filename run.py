from __future__ import annotations

import argparse
import os
import threading
import webbrowser

from dendrite.server import main


def start() -> None:
    parser = argparse.ArgumentParser(description="Launch the local Dendrite Analyzer.")
    parser.add_argument("--host", default=os.environ.get("DENDRITE_HOST", "127.0.0.1"))
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("DENDRITE_PORT", "8000")),
    )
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
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    if args.open_browser:
        threading.Timer(0.8, webbrowser.open, args=[url]).start()

    main(host=args.host, port=args.port)


if __name__ == "__main__":
    start()
