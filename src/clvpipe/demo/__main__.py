"""Start the demo viewer on 127.0.0.1 with usage statistics off, or write an extract.

`python -m clvpipe.demo` checks the demo's data and secrets folders, then starts Streamlit with
the server bound to the same laptop, so the page is not reachable from the network and sends
no usage statistics.

`python -m clvpipe.demo extract --dataset <id> --to <demo data folder>` runs in the custodian's
plain terminal, with the real data folder, and writes the hashed extract the viewer shows
(SD-117, UI-10). A local dataset passes the custodian guard first. An unexpected error prints
its class name only, because a library message can quote a cell value (SD-14).

`python -m clvpipe.demo stage2-extract --dataset <id> --to <demo data folder>` copies the
report of the newest succeeded Stage 2 reporting run the same way (UI-18, proposed).

Basis: UI-4; UI-10; UI-18; SD-14; SD-117; `16_Stage4_Specification.pdf` Section 4.7 (127.0.0.1,
gatherUsageStats off); 3.3.3.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from clvpipe.core.errors import ClvError
from clvpipe.demo import local, source, stage2view

FLAGS = (
    "--server.address=127.0.0.1",
    "--server.headless=true",
    "--browser.gatherUsageStats=false",
    "--global.developmentMode=false",
    # Streamlit draws a focused or open field (the dataset dropdown) in the theme's primary
    # colour, red by default; this is `app.BLUE`, the blue of the step bar (14 December 2026).
    "--theme.primaryColor=#1d4ed8",
)


def extract(argv: list[str], *, command: str = "extract") -> int:
    """Write the extract of one dataset; exit 0, or the refusal's exit code (3 for the guard).

    `command` "stage2-extract" copies the recorded Stage 2 report instead (UI-18).

    Basis: UI-10; UI-18; SD-14; SD-117.
    """
    writer = stage2view.write_stage2_extract if command == "stage2-extract" else local.write_extract
    parser = argparse.ArgumentParser(prog=f"python -m clvpipe.demo {command}")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--to", required=True, type=Path, metavar="DEMO_DATA_FOLDER")
    args = parser.parse_args(argv)
    try:
        written = writer(args.dataset, args.to)
    except ClvError as exc:
        print(exc.message, file=sys.stderr)
        return exc.exit_code
    except source.DemoRefused as exc:
        print(exc.message, file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"The extract stopped with {type(exc).__name__}.", file=sys.stderr)
        return 5
    print(f"Wrote {written}")
    return 0


def main() -> int:
    if sys.argv[1:2] == ["extract"]:
        return extract(sys.argv[2:])
    if sys.argv[1:2] == ["stage2-extract"]:
        return extract(sys.argv[2:], command="stage2-extract")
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
