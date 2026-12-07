"""Start the demo viewer on 127.0.0.1 with usage statistics off.

`python -m clvpipe.demo` checks the demo's data and secrets folders, then starts Streamlit with
the server bound to the same laptop, so the page is not reachable from the network and sends
no usage statistics.

Basis: UI-4; `16_Stage4_Specification.pdf` Section 4.7 (127.0.0.1, gatherUsageStats off); 3.3.3.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from clvpipe.demo import source

FLAGS = (
    "--server.address=127.0.0.1",
    "--server.headless=true",
    "--browser.gatherUsageStats=false",
    "--global.developmentMode=false",
)


def main() -> int:
    try:
        source.demo_folders()
    except source.DemoRefused as exc:
        print(exc.message, file=sys.stderr)
        return 2
    extra = sys.argv[1:]
    if any(not arg.startswith("--server.port=") for arg in extra):
        print("python -m clvpipe.demo accepts --server.port=<n> only.", file=sys.stderr)
        return 2
    app = Path(__file__).with_name("app.py")
    command = [sys.executable, "-m", "streamlit", "run", str(app), *FLAGS, *extra]
    return subprocess.call(command)  # noqa: S603  (fixed arguments, no user input)


if __name__ == "__main__":
    raise SystemExit(main())
