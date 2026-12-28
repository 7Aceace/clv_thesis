"""Research fits for every Stage 1 calibration window.

The run records the MBG/NBD trigger, the Gamma-Gamma independence check, every optimizer
attempt, and a NetCDF artifact for each finite MAP result.
"""

from __future__ import annotations

import math
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
import pymc as pm
from pymc_extras.prior import Prior

from clvpipe.core import db, hashing, paths, registry
from clvpipe.core.errors import GateRefused, IntegrityFailure
from clvpipe.stage2 import fit, gate, likelihoods

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig
    from clvpipe.stage2.gate import GatePass

MBG_NBD_THRESHOLD = 0.40
GAMMA_GAMMA_THRESHOLD = 0.3
MAP_GRADIENT_THRESHOLD = 1e-4
# Proposed D2.12 amendment (issue 66): when the optimizer reports success but the gradient is
# non-finite or at least this large, the start is degenerate and cannot set the near-tie window.
MAP_DEGENERATE_GRADIENT = 1e2
MODELS = ("pareto_nbd", "bg_nbd", "mbg_nbd", "gamma_gamma")
PARAMETERS = {
    "pareto_nbd": ("r", "alpha", "s", "beta"),
    "bg_nbd": ("r", "alpha", "a", "b"),
    "mbg_nbd": ("r", "alpha", "a", "b"),
    "gamma_gamma": ("p", "q", "gamma"),
}
DEFAULT_STARTS: dict[str, dict[str, float]] = {
    "pareto_nbd": {"r": 1.0, "alpha": 8.0, "s": 0.8, "beta": 10.0},
    "bg_nbd": {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
    "mbg_nbd": {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
    "gamma_gamma": {"p": 6.0, "q": 4.0, "gamma": 40.0},
}


@dataclass(frozen=True)
class IndependenceResult:
    """One per-split Gamma-Gamma independence result."""

    n_customers: int
    correlation: float | None
    ci_low: float | None
    ci_high: float | None
    status: str
    reason: str | None


def mbgnbd_enabled(share_x0: float) -> bool:
    """Apply the strict D2.3 threshold to the earliest calibration's zero-repeat share.

    Basis: D2.3; Table 3.6.
    """
    if not math.isfinite(share_x0) or not 0.0 <= share_x0 <= 1.0:
        raise ValueError("share_x0 must be a finite value between 0 and 1")
    return share_x0 > MBG_NBD_THRESHOLD


def gamma_gamma_independence(data: pd.DataFrame) -> IndependenceResult:
    """Check correlation on repeat purchasers with positive mean repeat spend.

    Basis: manuscript 3.2.4; D2.4.
    """
    required = {"x", "m_x_amt"}
    if not required.issubset(data.columns):
        raise ValueError("data must contain x and m_x_amt")
    eligible = data.loc[(data["x"] >= 1) & (data["m_x_amt"] > 0), ["x", "m_x_amt"]]
    n = len(eligible)
    if n < 2:
        return IndependenceResult(
            n, None, None, None, "undefined", "fewer than two eligible customers"
        )

    x = eligible["x"].to_numpy(dtype=float)
    spend = eligible["m_x_amt"].to_numpy(dtype=float)
    if np.ptp(x) == 0 or np.ptp(spend) == 0:
        return IndependenceResult(
            n, None, None, None, "undefined", "Pearson correlation is undefined for constant data"
        )

    correlation = float(np.corrcoef(x, spend)[0, 1])
    if not math.isfinite(correlation):
        return IndependenceResult(n, None, None, None, "undefined", "correlation is non-finite")

    ci_low = ci_high = None
    reason = None
    if n > 3:
        bounded = float(np.clip(correlation, -1.0 + 1e-15, 1.0 - 1e-15))
        z = math.atanh(bounded)
        half_width = 1.959963984540054 / math.sqrt(n - 3)
        ci_low, ci_high = math.tanh(z - half_width), math.tanh(z + half_width)
    else:
        reason = "95% Fisher interval requires at least four eligible customers"

    status = "pass" if abs(correlation) < GAMMA_GAMMA_THRESHOLD else "fail"
    return IndependenceResult(n, correlation, ci_low, ci_high, status, reason)


def _starts_for(model: str, rng: np.random.Generator) -> list[dict[str, float]]:
    """Return one default and four deterministic positive log-scale perturbations.

    Basis: D2.12. Defaults and perturbation spread are implementation choices.
    """
    if model not in DEFAULT_STARTS:
        raise ValueError(f"unknown research model: {model}")
    base = DEFAULT_STARTS[model]
    starts = [dict(base)]
    for _ in range(4):
        perturbation = rng.normal(0.0, 0.5, len(base))
        starts.append(
            {
                name: float(value * math.exp(float(noise)))
                for (name, value), noise in zip(base.items(), perturbation, strict=True)
            }
        )
    return starts


def _gamma_frame(data: pd.DataFrame) -> pd.DataFrame:
    return fit._gamma_calibration_data(data)


def _build_model(model: str, data: pd.DataFrame) -> tuple[object, tuple[str, ...]]:
    """Build the research model using flat priors.

    Basis: manuscript 3.2.4; D2.2; H-18.
    """
    names = PARAMETERS[model]
    priors = {name: Prior("HalfFlat") for name in names}
    fitted_model = fit.build(model, data, priors)
    return fitted_model, names


def _loglik(model: str, params: Mapping[str, float], data: pd.DataFrame) -> float:
    """Evaluate the independent likelihood at a model's parameter values.

    Basis: manuscript 3.2.4; D2.12.
    """
    if model == "pareto_nbd":
        return likelihoods.ll_pareto_nbd(
            *(params[name] for name in PARAMETERS[model]),
            data["x"].to_numpy(),
            data["t_x"].to_numpy(),
            data["t_cal"].to_numpy(),
        )
    if model == "bg_nbd":
        return likelihoods.ll_bgnbd(
            *(params[name] for name in PARAMETERS[model]),
            data["x"].to_numpy(),
            data["t_x"].to_numpy(),
            data["t_cal"].to_numpy(),
        )
    if model == "mbg_nbd":
        return likelihoods.ll_mbgnbd(
            *(params[name] for name in PARAMETERS[model]),
            data["x"].to_numpy(),
            data["t_x"].to_numpy(),
            data["t_cal"].to_numpy(),
        )
    eligible = data.loc[(data["x"] >= 1) & (data["m_x_amt"] > 0)]
    return likelihoods.ll_gamma_gamma(
        params["p"],
        params["q"],
        params["gamma"],
        eligible["x"].to_numpy(),
        eligible["m_x_amt"].to_numpy(),
    )


def _max_log_gradient(model: str, params: Mapping[str, float], data: pd.DataFrame) -> float:
    """Find the largest absolute gradient of mean log-likelihood in log parameters.

    Basis: D2.12.
    """
    names = PARAMETERS[model]
    log_params = np.log([params[name] for name in names])
    epsilon = 1e-6
    count = len(data) if model != "gamma_gamma" else len(_gamma_frame(data))
    if count == 0:
        return math.inf
    gradients: list[float] = []
    for index in range(len(names)):
        forward = log_params.copy()
        backward = log_params.copy()
        forward[index] += epsilon
        backward[index] -= epsilon
        try:
            forward_params = dict(zip(names, np.exp(forward), strict=True))
            backward_params = dict(zip(names, np.exp(backward), strict=True))
            delta = _loglik(model, forward_params, data) - _loglik(model, backward_params, data)
        except (FloatingPointError, OverflowError, RuntimeError, ValueError):
            return math.inf
        gradients.append(float(delta / (2 * epsilon * count)))
    result = max(abs(value) for value in gradients)
    return result if math.isfinite(result) else math.inf


def _optimizer_value(idata: object, key: str) -> object:
    value = np.asarray(idata["optimizer_result"][key].values).reshape(-1)[0]
    return value.item() if hasattr(value, "item") else value


def fit_research_map(
    model: str,
    data: pd.DataFrame,
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit one research model, retaining each optimizer outcome and a finite-point artifact.

    Basis: manuscript 3.2.4; D2.2; D2.12.
    """
    if model not in PARAMETERS:
        raise ValueError(f"unknown research model: {model}")
    if len(starts) != 5:
        raise ValueError("research MAP fits require exactly five starts")
    names = PARAMETERS[model]
    for index, start in enumerate(starts):
        if set(start) != set(names) or not np.isfinite(list(start.values())).all():
            raise ValueError(f"start {index} must contain finite values for {', '.join(names)}")
        if any(value <= 0 for value in start.values()):
            raise ValueError(f"start {index} parameters must be positive")

    gamma_data = _gamma_frame(data) if model == "gamma_gamma" else None
    model_data_count = len(gamma_data) if gamma_data is not None else len(data)
    if model_data_count == 0:
        return {
            "params": {},
            "loglik": None,
            "converged": False,
            "n_customers": 0,
            "starts": [
                {
                    "start": dict(start),
                    "params": dict(start),
                    "loglik": None,
                    "success": False,
                    "optimizer_success": False,
                    "status": -1,
                    "message": "no eligible customers for this model",
                    "max_log_gradient": None,
                }
                for start in starts
            ],
            "inference_data": None,
            "fallback": "no eligible customers for this model",
        }

    try:
        model_object, _ = _build_model(model, data)
    except (RuntimeError, ValueError) as exc:
        fallback = f"model build failed: {exc}"
        return {
            "params": {},
            "loglik": None,
            "converged": False,
            "n_customers": model_data_count,
            "starts": [
                {
                    "start": dict(start),
                    "params": dict(start),
                    "loglik": None,
                    "success": False,
                    "optimizer_success": False,
                    "status": -1,
                    "message": fallback,
                    "max_log_gradient": None,
                }
                for start in starts
            ],
            "inference_data": None,
            "fallback": fallback,
        }
    attempts: list[dict[str, object]] = []
    finite: list[tuple[float, dict[str, float], bool, object, bool]] = []
    for start in starts:
        initvals = dict(start)
        if model == "gamma_gamma":
            initvals["v"] = initvals.pop("gamma")
        status = -1
        optimizer_success = False
        message = ""
        try:
            idata = pm.find_MAP(
                model=model_object.model,
                initvals=initvals,
                progressbar=False,
                return_inferencedata=True,
                jitter=False,
            )
            optimizer_success = bool(_optimizer_value(idata, "success"))
            status = int(_optimizer_value(idata, "status"))
            message = str(_optimizer_value(idata, "message"))
            params = {
                name: float(np.asarray(idata["posterior"][name].values).reshape(-1)[0])
                for name in names
                if name != "gamma"
            }
            if model == "gamma_gamma":
                params["gamma"] = float(np.asarray(idata["posterior"]["v"].values).reshape(-1)[0])
            if not np.isfinite(list(params.values())).all() or any(
                value <= 0 for value in params.values()
            ):
                raise ValueError("MAP returned non-finite or non-positive parameters")
            loglik = _loglik(model, params, data)
            gradient = _max_log_gradient(model, params, data)
            finite_params = np.isfinite(list(params.values())).all()
            usable = bool(finite_params and math.isfinite(loglik))
            success = bool(
                optimizer_success and math.isfinite(gradient) and gradient < MAP_GRADIENT_THRESHOLD
            )
            degenerate = optimizer_success and not (
                math.isfinite(gradient) and gradient < MAP_DEGENERATE_GRADIENT
            )
            attempts.append(
                {
                    "start": dict(start),
                    "params": params if usable else dict(start),
                    "loglik": loglik if usable else None,
                    "success": success if usable else False,
                    "optimizer_success": optimizer_success,
                    "status": status,
                    "message": message,
                    "max_log_gradient": gradient if math.isfinite(gradient) else None,
                }
            )
            if usable:
                finite.append((float(loglik), params, success, idata, degenerate))
        except (FloatingPointError, OverflowError, RuntimeError, ValueError) as exc:
            attempts.append(
                {
                    "start": dict(start),
                    "params": dict(start),
                    "loglik": None,
                    "success": False,
                    "optimizer_success": optimizer_success,
                    "status": status,
                    "message": message or str(exc),
                    "max_log_gradient": None,
                }
            )

    if not finite:
        return {
            "params": {},
            "loglik": None,
            "converged": False,
            "n_customers": model_data_count,
            "starts": attempts,
            "inference_data": None,
            "fallback": "all five optimizer starts failed to produce a finite likelihood",
        }

    # Degenerate starts may not set the near-tie window (proposed D2.12 amendment, issue 66).
    # If every finite start is degenerate, all of them stay candidates, as before.
    candidates = [index for index, fit_result in enumerate(finite) if not fit_result[4]] or list(
        range(len(finite))
    )
    chosen, converged = fit._select_best_start(
        [finite[index][0] for index in candidates],
        [finite[index][2] for index in candidates],
    )
    best_loglik, best_params, _, inference_data, _ = finite[candidates[chosen]]
    fallback = (
        None
        if converged
        else "selected start did not pass the optimizer and MAP gradient convergence checks"
    )
    return {
        "params": best_params,
        "loglik": best_loglik,
        "converged": converged,
        "n_customers": model_data_count,
        "starts": attempts,
        "inference_data": inference_data,
        "fitted_model": model_object,
        "fallback": fallback,
    }


def _insert_trigger(
    conn: sqlite3.Connection, dataset_id: str, run_id: str, share_x0: float
) -> bool:
    """Record the MBG/NBD decision before fitting.

    Basis: Stage 2 SPEC 4.3; D2.3.
    """
    enabled = mbgnbd_enabled(share_x0)
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO model_trigger (run_id, dataset_id, model, share_x0, threshold, enabled)"
            " VALUES (?, ?, 'mbg_nbd', ?, ?, ?)",
            (run_id, dataset_id, share_x0, MBG_NBD_THRESHOLD, int(enabled)),
        )
    return enabled


def _record_independence(
    conn: sqlite3.Connection, run_id: str, split_id: str, data: pd.DataFrame
) -> IndependenceResult:
    """Record the per-split Gamma-Gamma independence check.

    Basis: manuscript 3.2.4; Stage 2 SPEC 4.3; D2.4.
    """
    result = gamma_gamma_independence(data)
    passed = {"pass": 1, "fail": 0, "undefined": None}[result.status]
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO independence_check"
            " (run_id, split_id, n_customers, pearson_r, ci_low, ci_high, passed, reason)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                split_id,
                result.n_customers,
                result.correlation,
                result.ci_low,
                result.ci_high,
                passed,
                result.reason,
            ),
        )
    return result


def _save_fit(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    run_id: str,
    gate_run_id: str,
    split_id: str,
    model: str,
    result: Mapping[str, object],
    *,
    label: str = "research",
) -> int:
    """Save a reloadable model and record its fit, parameters and optimizer attempts.

    Basis: Stage 2 SPEC 4.3; D2.12; Table 3.12.
    """
    inference_data = result["inference_data"]
    artifact_id = None
    if inference_data is not None:
        fitted_model = result["fitted_model"]
        fit_data = fitted_model.create_fit_data_group()
        if fit_data is None:
            raise IntegrityFailure("model_fit", "model training data are required for reload")
        inference_data["fit_data"] = fit_data
        fitted_model.set_idata_attrs(inference_data)
        fitted_model.idata = inference_data
        artifact_dir = paths.artifacts_dir(cfg) / (
            "deployment" if label == "deployment_unvalidated" else "research"
        )
        artifact_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = artifact_dir / f"{run_id}_{split_id}_{model}.nc"
        fitted_model.save(str(artifact_path))
        registry.record_artifact(conn, run_id, artifact_path, "model_file", paths.dataset_dir(cfg))
        artifact_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

    starts_json = hashing.canonical_json(
        {"attempts": result["starts"], "fallback": result["fallback"]}
    ).decode("utf-8")
    with db.transaction(conn):
        cursor = conn.execute(
            "INSERT INTO model_fit (split_id, model, method, label, converged, loglik,"
            " n_customers, starts, artifact_id, gate_run_id, run_id)"
            " VALUES (?, ?, 'map', ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                split_id,
                model,
                label,
                int(bool(result["converged"])),
                result["loglik"],
                result["n_customers"],
                starts_json,
                artifact_id,
                gate_run_id,
                run_id,
            ),
        )
        fit_id = int(cursor.lastrowid)
        for name, estimate in result["params"].items():
            conn.execute(
                "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?, ?, ?, ?)",
                (fit_id, name, estimate, run_id),
            )
    return fit_id


def _load_calibration(conn: sqlite3.Connection, split_id: str) -> pd.DataFrame:
    """Read calibration rows in a deterministic order without exposing customer keys.

    Basis: Stage 2 SPEC 4.3; H-17.
    """
    frame = pd.read_sql_query(
        "SELECT x, t_x, t_cal, m_x_amt FROM customer_calib WHERE split_id = ?"
        " ORDER BY customer_key",
        conn,
        params=(split_id,),
    )
    if frame.empty:
        raise IntegrityFailure("calibration_data", f"split {split_id} has no customer_calib rows")
    return frame


def _split_ids(conn: sqlite3.Connection) -> list[str]:
    """Select the unskipped research windows, excluding the sealed adversarial split.

    Basis: manuscript 3.2.5; Stage 2 SPEC 4.3.
    """
    rows = conn.execute(
        "SELECT split_id FROM split WHERE skipped = 0 AND split_id IN ('selection', 'reporting')"
        " ORDER BY calib_start, calib_end, split_id"
    ).fetchall()
    if not rows:
        raise IntegrityFailure("research_splits", "no non-skipped research calibration windows")
    return [str(row[0]) for row in rows]


def _trigger_share(conn: sqlite3.Connection) -> float:
    """Read the zero-repeat share of the earliest research calibration.

    Basis: Stage 2 SPEC 4.3; D2.3.
    """
    row = conn.execute(
        "SELECT share_x0 FROM split WHERE skipped = 0"
        " AND split_id IN ('selection', 'reporting')"
        " ORDER BY calib_start, calib_end, split_id LIMIT 1"
    ).fetchone()
    if row is None or row[0] is None:
        raise IntegrityFailure("mbgnbd_trigger", "earliest calibration has no x = 0 share")
    return float(row[0])


@dataclass(frozen=True)
class ResearchRunResult:
    """Summary of a completed S2.2 run."""

    run_id: str
    gate_run_id: str
    fit_ids: tuple[int, ...]
    fallbacks: tuple[str, ...]


def run_research_fits(
    cfg: DatasetConfig,
    *,
    seed: int = 0,
    config_dir: Path | None = None,
    allow_dirty: bool = False,
) -> ResearchRunResult:
    """Fit every S2.2 model over each non-skipped calibration window.

    The CDNOW pass is checked before the dataset is opened or a run is created. The MBG/NBD
    decision and independence checks are committed before the first optimizer starts.

    Basis: manuscript 3.2.4, 3.2.5; Stage 2 SPEC 4.3; D2.2, D2.3, D2.4, D2.12.
    """
    if cfg.role in ("gate", "benchmark_cut"):
        raise GateRefused("research fits exclude CDNOW and benchmark-cut datasets")
    gate_pass: GatePass = gate.require_gate(config_dir=config_dir)
    with closing(db.open_main(cfg, readonly=True)) as source:
        split_ids = _split_ids(source)
        if not gate.stage1_run_succeeded(source, split_ids):
            raise IntegrityFailure(
                "stage1_run", "the newest Stage 1 run or a split builder did not succeed"
            )
        calibration = {split_id: _load_calibration(source, split_id) for split_id in split_ids}
        share_x0 = _trigger_share(source)

    resolved_config = cfg.model_dump(mode="json")
    resolved_config["mbg_nbd"] = {
        "share_x0": share_x0,
        "threshold": MBG_NBD_THRESHOLD,
        "enabled": mbgnbd_enabled(share_x0),
    }
    fit_ids: list[int] = []
    fallbacks: list[str] = []
    with registry.run_context(
        cfg,
        stage=2,
        step="fit",
        increment="S2.2",
        resolved_config=resolved_config,
        seed=seed,
        allow_dirty=allow_dirty,
    ) as run:
        db.migrate(run.conn, [2])
        run.conn.execute("SELECT 1")
        mbgnbd = _insert_trigger(run.conn, cfg.dataset_id, run.run_id, share_x0)
        for split_id, data in calibration.items():
            _record_independence(run.conn, run.run_id, split_id, data)

        rng = np.random.default_rng(seed)
        for split_id, data in calibration.items():
            models = [model for model in MODELS if model != "mbg_nbd" or mbgnbd]
            for model in models:
                fit_result = fit_research_map(model, data, _starts_for(model, rng))
                fit_id = _save_fit(
                    run.conn, cfg, run.run_id, gate_pass.run_id, split_id, model, fit_result
                )
                fit_ids.append(fit_id)
                if fit_result["fallback"] is not None:
                    fallbacks.append(f"{split_id}/{model}: {fit_result['fallback']}")

        return ResearchRunResult(
            run.run_id,
            gate_pass.run_id,
            tuple(fit_ids),
            tuple(fallbacks),
        )
