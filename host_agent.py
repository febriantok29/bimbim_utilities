"""Runs the tools that need this Mac (Build & Deploy, Homebrew Update, Flutter Cleanup) for the web container.

The container forwards their requests here (see _forward_host_tools in app.py). Listens on loopback only and
answers nothing without the per-start token that start.sh generates (_host_agent_guard in app.py), so another
page in the browser cannot trigger a build or a brew command.
"""
from __future__ import annotations

import os


def main() -> None:
    os.environ.pop("HOST_AGENT_URL", None)  # never forward to itself
    from app import app

    app.config["HOST_AGENT"] = True
    # debug stays off: the Werkzeug debugger is a remote shell for whoever reaches it.
    app.run(host="127.0.0.1", port=int(os.environ.get("AGENT_PORT", 5051)), debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()
