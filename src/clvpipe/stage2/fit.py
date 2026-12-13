from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from pymc_extras.prior import Prior
from pymc_marketing.clv import BetaGeoModel, GammaGammaModel, ModifiedBetaGeoModel, ParetoNBDModel

from clvpipe.stage2.likelihoods import ll_bgnbd, ll_pareto_nbd

_MAP_MODELS = {
    "pareto_nbd": (("r", "alpha", "s", "beta"), ParetoNBDModel, ll_pareto_nbd),
    "bg_nbd": (("r", "alpha", "a", "b"), BetaGeoModel, ll_bgnbd),
}


@dataclass(frozen=True)
class _MapAttempt:
    """One MAP start: its parameters, log-likelihood and gradient-check outcome.

    Basis: D2.12; T2.04.
    """

    params: dict[str, float]
    loglik: float
    success: bool
    status: int
    message: str
    max_log_gradient: float


def _gate_model(
    model: str, data: Mapping[str, object] | pd.DataFrame
) -> tuple[object, pd.DataFrame]:
    """Build the gate model selected for both MAP validation and fitting.

    Basis: C-13; H-18; T2.04.
    """
    if model not in _MAP_MODELS:
        raise ValueError("model must be 'pareto_nbd' or 'bg_nbd'")
    frame = _pymc_calibration_data(data)
    names = _MAP_MODELS[model][0]
    fitted_model = build(
        model,
        data,
        priors={name: Prior("HalfFlat") for name in names},
    )
    return fitted_model, frame


def build(
    model: str,
    data: Mapping[str, object] | pd.DataFrame,
    priors: Mapping[str, Prior],
) -> object:
    """Build a CLV model from its ID, calibration data and parameter priors.

    Basis: manuscript §3.2.1.3, §3.2.4; Stage 2 SPEC §4.2, §4.3; H-18.
    """
    if model in _MAP_MODELS:
        names, model_class, _ = _MAP_MODELS[model]
    elif model == "mbg_nbd":
        names, model_class = ("r", "alpha", "a", "b"), ModifiedBetaGeoModel
    elif model == "gamma_gamma":
        names, model_class = ("p", "q", "gamma"), GammaGammaModel
    else:
        raise ValueError(f"unknown CLV model: {model}")
    if set(priors) != set(names):
        raise ValueError(
            f"priors for {model} must contain exactly these parameters: {', '.join(names)}"
        )
    if model == "gamma_gamma":
        frame = _gamma_calibration_data(data)
        model_priors = {"p": priors["p"], "q": priors["q"], "v": priors["gamma"]}
    else:
        frame = _pymc_calibration_data(data)
        model_priors = dict(priors)
    fitted_model = model_class(model_config=model_priors)
    fitted_model.build_model(frame)
    return fitted_model


def _gamma_calibration_data(data: Mapping[str, object] | pd.DataFrame) -> pd.DataFrame:
    """Prepare eligible repeat purchasers for Gamma-Gamma.

    Basis: manuscript 3.2.4; Stage 2 SPEC 4.3; D2.4.
    """
    frame = pd.DataFrame(data)
    if not {"x", "m_x_amt"}.issubset(frame.columns):
        raise ValueError("data must contain x and m_x_amt")
    eligible = frame.loc[(frame["x"] >= 1) & (frame["m_x_amt"] > 0), ["x", "m_x_amt"]]
    return pd.DataFrame(
        {
            "customer_id": np.arange(len(eligible), dtype=np.int64),
            "frequency": eligible["x"].to_numpy(dtype=np.int64),
            "monetary_value": eligible["m_x_amt"].to_numpy(dtype=float),
        }
    )


def _pymc_calibration_data(
    data: Mapping[str, object] | pd.DataFrame,
) -> pd.DataFrame:
    """Convert Stage 1 calibration names to the PyMC-Marketing input columns.

    Basis: H-17; Stage 2 SPEC §4.2.
    """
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

    Basis: manuscript §3.2.1.3 and Stage 2 SPEC §4.2; C-13; T2.04.
    """
    models: dict[str, object] = {}
    for model in _MAP_MODELS:
        models[model], _ = _gate_model(model, data)
    return models


def _mean_loglik_gradient(
    loglik_fn,
    params: dict[str, float],
    names: tuple[str, ...],
    frame: pd.DataFrame,
) -> float:
    """Return the max finite-difference gradient of mean log-likelihood in log parameters.

    Basis: D2.12.
    """
    x = frame["frequency"].to_numpy(dtype=float)
    t_x = frame["recency"].to_numpy(dtype=float)
    t_cal = frame["T"].to_numpy(dtype=float)
    log_params = np.log([params[name] for name in names])
    epsilon = 1e-6
    gradient: list[float] = []
    for index in range(len(names)):
        forward = log_params.copy()
        backward = log_params.copy()
        forward[index] += epsilon
        backward[index] -= epsilon
        try:
            forward_ll = float(loglik_fn(*np.exp(forward), x, t_x, t_cal)) / len(x)
            backward_ll = float(loglik_fn(*np.exp(backward), x, t_x, t_cal)) / len(x)
        except (FloatingPointError, OverflowError, RuntimeError, ValueError):
            return np.inf
        gradient.append((forward_ll - backward_ll) / (2 * epsilon))
    max_gradient = float(np.max(np.abs(gradient)))
    return max_gradient if np.isfinite(max_gradient) else np.inf


def _select_best_start(logliks: Sequence[float | None], passes: Sequence[bool]) -> tuple[int, bool]:
    """Apply D2.12 near-tie selection while leaving convergence checks to the caller."""
    if len(logliks) != len(passes):
        raise ValueError("log-likelihood and convergence results must have matching lengths")
    finite = [
        (index, float(loglik))
        for index, loglik in enumerate(logliks)
        if loglik is not None and np.isfinite(loglik)
    ]
    if not finite:
        raise ValueError("at least one finite log-likelihood is required")

    best_index, best_loglik = max(finite, key=lambda item: item[1])
    tolerance = 1e-6 * abs(best_loglik)
    near_converged = [
        (index, loglik)
        for index, loglik in finite
        if passes[index] and best_loglik - loglik <= tolerance
    ]
    if not near_converged:
        return best_index, False
    return max(near_converged, key=lambda item: item[1])[0], True


def fit_map(
    model: str,
    data: Mapping[str, object] | pd.DataFrame,
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit a gate transaction model by MAP with HalfFlat priors.

    Basis: manuscript §3.2.1.3 and Stage 2 SPEC 4.2; C-13; D2.12; T2.04.
    """
    if model not in _MAP_MODELS:
        raise ValueError("model must be 'pareto_nbd' or 'bg_nbd'")
    if len(starts) < 2:
        raise ValueError("at least two starting points are required")
    names, _, loglik_fn = _MAP_MODELS[model]
    attempts: list[_MapAttempt] = []
    for index, start in enumerate(starts):
        if set(start) != set(names):
            raise ValueError(
                f"start {index} must contain exactly these parameters: {', '.join(names)}"
            )
        fitted_model, frame = _gate_model(model, data)
        try:
            posterior = fitted_model.fit(
                frame,
                method="map",
                progressbar=False,
                map_kwargs={"initvals": dict(start)},
            )
            params = {
                name: float(np.asarray(posterior["posterior"][name].values).reshape(-1)[0])
                for name in names
            }
            if not np.isfinite(list(params.values())).all():
                raise ValueError("MAP returned non-finite parameters")
            loglik = float(
                loglik_fn(
                    *[params[name] for name in names],
                    frame["frequency"].to_numpy(),
                    frame["recency"].to_numpy(),
                    frame["T"].to_numpy(),
                )
            )
            if not np.isfinite(loglik):
                raise ValueError("MAP returned a non-finite log-likelihood")
        except (FloatingPointError, OverflowError, RuntimeError, ValueError) as exc:
            attempts.append(
                _MapAttempt(
                    dict(start),
                    float("-inf"),
                    False,
                    -1,
                    str(exc),
                    np.inf,
                )
            )
            continue
        max_gradient = _mean_loglik_gradient(loglik_fn, params, names, frame)
        success = bool(np.isfinite(max_gradient) and max_gradient < 1e-4)
        attempts.append(
            _MapAttempt(
                params,
                loglik,
                success,
                0 if success else 1,
                "MAP gradient check passed" if success else "MAP gradient check failed",
                max_gradient,
            )
        )

    usable = [attempt for attempt in attempts if np.isfinite(attempt.loglik)]
    if not usable:
        raise RuntimeError("all fit_map starts returned non-finite log-likelihoods")
    best_index, converged = _select_best_start(
        [attempt.loglik for attempt in usable],
        [attempt.success for attempt in usable],
    )
    best = usable[best_index]
    return {
        "params": best.params,
        "loglik": best.loglik,
        "converged": converged,
        "starts": [
            {
                "params": attempt.params,
                "loglik": None if attempt.loglik == float("-inf") else attempt.loglik,
                "success": attempt.success,
                "status": attempt.status,
                "message": attempt.message,
                "max_log_gradient": None
                if not np.isfinite(attempt.max_log_gradient)
                else attempt.max_log_gradient,
            }
            for attempt in attempts
        ],
    }
