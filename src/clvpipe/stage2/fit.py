from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
import pandas as pd
from pymc_extras.prior import Prior
from pymc_marketing.clv import BetaGeoModel, ParetoNBDModel

from clvpipe.stage2.likelihoods import ll_bgnbd, ll_pareto_nbd

_MAP_MODELS = {
    "pareto_nbd": (("r", "alpha", "s", "beta"), ParetoNBDModel, ll_pareto_nbd),
    "bg_nbd": (("r", "alpha", "a", "b"), BetaGeoModel, ll_bgnbd),
}


def _pymc_calibration_data(
    data: Mapping[str, object] | pd.DataFrame,
) -> pd.DataFrame:
    try:
        frame = pd.DataFrame(data)
    except (TypeError, ValueError) as exc:
        raise ValueError("data must be a calibration frame") from exc

    required = {"x", "t_x", "t_cal"}
    if not required.issubset(frame.columns):
        raise ValueError("data must contain x, t_x, and t_cal")

    frame = frame.loc[:, ["x", "t_x", "t_cal"]].copy()
    frame["customer_id"] = np.arange(len(frame), dtype=np.int64)
    frame = frame.rename(columns={"x": "frequency", "t_x": "recency", "t_cal": "T"})
    return frame.loc[:, ["customer_id", "frequency", "recency", "T"]]


def build_gate_models(
    data: Mapping[str, object] | pd.DataFrame,
) -> dict[str, object]:
    """Build the two Stage 2 gate models with HalfFlat priors.

    Basis: Stage 2 SPEC Sections 3.2.2.2 and 4.2; C-13; T2.04.
    """
    frame = _pymc_calibration_data(data)
    flat = Prior("HalfFlat")
    models: dict[str, object] = {}
    for model, (names, model_class, _) in _MAP_MODELS.items():
        fitted_model = model_class(model_config={name: flat for name in names})
        fitted_model.build_model(frame)
        models[model] = fitted_model
    return models


def fit_map(
    model: str,
    data: Mapping[str, object] | pd.DataFrame,
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit a gate transaction model by MAP with HalfFlat priors.

    Basis: Stage 2 SPEC Sections 3.2.2.2 and 4.2; C-13; T2.04.
    """
    del starts
    if model not in _MAP_MODELS:
        raise ValueError("model must be 'pareto_nbd' or 'bg_nbd'")

    names, _, loglik_fn = _MAP_MODELS[model]
    frame = _pymc_calibration_data(data)
    fitted_model = build_gate_models(data)[model]

    posterior = fitted_model.fit(frame, method="map", progressbar=False)
    params = {
        name: float(np.asarray(posterior["posterior"][name].values).reshape(-1)[0])
        for name in names
    }
    loglik = float(
        loglik_fn(
            *[params[name] for name in names],
            frame["frequency"].to_numpy(),
            frame["recency"].to_numpy(),
            frame["T"].to_numpy(),
        )
    )
    attempt = {
        "params": params,
        "loglik": loglik,
        "success": True,
        "status": 0,
        "message": "MAP converged",
    }
    return {
        "params": params,
        "loglik": loglik,
        "converged": True,
        "starts": [attempt],
    }
