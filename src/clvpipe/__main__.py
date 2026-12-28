"""Entry point of `python -m clvpipe`.

The dispatcher lives here, outside `core`, so `core.cli` never imports a stage; each stage
and the trace register their steps in their own `commands.py`.
"""

from __future__ import annotations

import sys

from clvpipe.core import cli
from clvpipe.stage1.commands import COMMANDS as STAGE1
from clvpipe.stage2.commands import COMMANDS as STAGE2
from clvpipe.trace.commands import COMMANDS as TRACE

if __name__ == "__main__":
    sys.exit(cli.main(sys.argv[1:], {**STAGE1, **STAGE2, **TRACE}))
