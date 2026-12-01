from __future__ import annotations

from collections.abc import Mapping, Sequence

import pandas as pd

from clvpipe.stage2.likelihoods import fit_mle


def fit_map(
    model: str,
    data: Mapping[str, object] | pd.DataFrame,
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit a Stage 2 transaction model by MAP with explicit flat priors.

    ``data`` uses the Stage 1 calibration-frame keys ``x``, ``t_x`` and
    ``t_cal``. Flat priors make the posterior maximum equal the MLE result,
    so this routine delegates to the shared multi-start MLE implementation.

    Basis: Stage 2 SPEC Sections 3.2.2.2 and 4.1; D2.12.
    """
    return fit_mle(model, data, starts)
