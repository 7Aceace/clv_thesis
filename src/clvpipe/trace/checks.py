"""The checks that stop a trace that does not show the recorded run."""

from __future__ import annotations

import hashlib
import json

import pandas as pd

from clvpipe.core.errors import IntegrityFailure
from clvpipe.trace.model import Count
from clvpipe.trace.policy import cells

DIGEST_LENGTH = 12


def frame_digest(frame: pd.DataFrame) -> str:
    """Return a short hash of a frame's column names, values and row order; not of its index.

    Basis: 3.2.11.
    """
    digest = hashlib.sha256()
    for name in frame.columns:
        text = json.dumps([str(name), cells(frame[name])], ensure_ascii=False)
        digest.update(text.encode("utf-8"))
    return digest.hexdigest()[:DIGEST_LENGTH]


def require_same_rows(
    earlier: str, output: pd.DataFrame, later: str, received: pd.DataFrame
) -> None:
    """Refuse when what one step passes on is not what the next one receives.

    Basis: 3.2.11; Table 3.13.
    """
    if frame_digest(output) != frame_digest(received):
        raise IntegrityFailure(
            "trace_chain",
            f"{earlier} passes on {len(output)} rows and {later} receives {len(received)},"
            " or their content differs",
        )


def require_recorded(step: str, count: Count) -> None:
    """Refuse a count that differs from the one the run recorded.

    Basis: Table 3.12 (`cleaning_ledger`); Table 3.13; SD-126.
    """
    if count.match is False:
        raise IntegrityFailure(
            "trace_counts",
            f"{step} {count.name}: {count.before}, {count.removed}, {count.after} now,"
            f" {', '.join(map(str, count.recorded or ()))} in the run",
        )
