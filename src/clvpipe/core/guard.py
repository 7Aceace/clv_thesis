"""The custodian guard: local datasets open only from the custodian's plain terminal.

Four conditions are checked in a fixed order, and a refusal names the first that fails. A
passing check is remembered for the rest of the process, so a run asks once. Public,
benchmark, comparison, gate and synthetic datasets skip the guard.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, TextIO

from clvpipe.core.errors import CustodianRefused

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

CONFIRM_LINE = "Type the dataset id to confirm: "
DEFAULT_BLOCKED_ENV_FILE = "~/.config/clvpipe/blocked_env"

_confirmed: set[str] = set()


def _blocked_names(path: Path) -> list[str] | None:
    """Return the names in the blocked-variables file, or None when the file is missing.

    One name per line; blank lines and lines starting with `#` are ignored. A path that
    exists but cannot be read as UTF-8 text (a folder, no permission, other bytes) refuses.

    Basis: 3.3.3; SD-14; SD-26; SD-39.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise CustodianRefused("the blocked-variables file cannot be read") from exc
    names = []
    for line in text.splitlines():
        name = line.strip()
        if name and not name.startswith("#"):
            names.append(name)
    return names


def _interactive(stream: object) -> bool:
    isatty = getattr(stream, "isatty", None)
    if not callable(isatty):
        return False
    try:
        return bool(isatty())
    except (ValueError, OSError):
        return False


def require_custodian(
    cfg: DatasetConfig,
    *,
    environ: Mapping[str, str] | None = None,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    read_line: Callable[[str], str] | None = None,
    blocked_env_file: Path | None = None,
) -> None:
    """Refuse unless all four custodian conditions hold, naming the first that fails.

    1. `CLV_CUSTODIAN` equals `1`.
    2. The blocked-variables file exists, holds at least one name, and none of its names is
       set in the environment.
    3. Standard input and standard output are interactive terminals.
    4. The text typed after the confirmation line, trimmed, equals the dataset ID.

    Basis: 3.3.3; stage SPEC 4.1; REAL_DATA_PROTOCOL; SD-14; SD-26.
    """
    env = os.environ if environ is None else environ
    if env.get("CLV_CUSTODIAN") != "1":
        raise CustodianRefused("CLV_CUSTODIAN is not set to 1")

    if blocked_env_file is None:
        blocked_env_file = Path(
            env.get("CLV_BLOCKED_ENV_FILE") or DEFAULT_BLOCKED_ENV_FILE
        ).expanduser()
    names = _blocked_names(Path(blocked_env_file))
    if names is None:
        raise CustodianRefused("the blocked-variables file is missing")
    if not names:
        raise CustodianRefused("the blocked-variables file is empty")
    for name in names:
        if name in env:
            raise CustodianRefused(f"a blocked environment variable is set ({name})")

    terminal_in = sys.stdin if stdin is None else stdin
    terminal_out = sys.stdout if stdout is None else stdout
    if not (_interactive(terminal_in) and _interactive(terminal_out)):
        raise CustodianRefused("standard input or output is not an interactive terminal")

    if read_line is None:

        def read_line(prompt: str) -> str:
            terminal_out.write(prompt)
            terminal_out.flush()
            return terminal_in.readline()

    typed = read_line(CONFIRM_LINE) or ""
    if typed.strip() != cfg.dataset_id:
        raise CustodianRefused("the typed dataset id does not match")


def is_confirmed(dataset_id: str) -> bool:
    """Return True when the dataset passed the guard earlier in this process.

    `db.connect` asks this before it opens a file in a local dataset's folder.

    Basis: 3.3.3; SD-14; SD-41.
    """
    return dataset_id in _confirmed


def ensure_custodian(cfg: DatasetConfig) -> None:
    """Run the guard once per process and dataset for a local dataset; others pass.

    Every core function that opens a local dataset's file or key calls this first.

    Basis: 3.3.3; SD-14.
    """
    if cfg.role != "local" or cfg.dataset_id in _confirmed:
        return
    require_custodian(cfg)
    _confirmed.add(cfg.dataset_id)
