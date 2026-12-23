"""Shared setup of the demo viewer tests.

The Pipeline run page holds each step for `progress.MIN_STEP_SECONDS` and each cleaning rule for
`progress.MIN_RULE_SECONDS` (UI-14). The tests set both
to 0, so a build in a test takes as long as the pipeline; `test_ui_14_step_hold.py` checks the
hold itself with a made-up clock.

Basis: UI-14.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from clvpipe.demo import progress


@pytest.fixture(scope="session", autouse=True)
def _no_step_hold() -> Iterator[None]:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(progress, "MIN_STEP_SECONDS", 0.0)
        patch.setattr(progress, "MIN_RULE_SECONDS", 0.0)
        yield
