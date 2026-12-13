from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml
from pymc_extras.prior import Prior

from clvpipe.core import paths
from clvpipe.core.config import load_dataset_config
from clvpipe.core.errors import ConfigError
from clvpipe.stage1.features import rfm_t
from clvpipe.stage1.loaders.cdnow import load as load_cdnow
from clvpipe.stage2 import fit as fit_module
from clvpipe.stage2.fit import build, build_gate_models, fit_map
from clvpipe.stage2.likelihoods import fit_mle


def test_t2_04_every_gate_model_variable_is_halfflat() -> None:
    data = pd.DataFrame(
        {
            "x": [0, 1, 3],
            "t_x": [0.0, 2.0, 12.0],
            "t_cal": [26.0, 26.0, 26.0],
        }
    )

    for model in build_gate_models(data).values():
        names = {type(rv.owner.op).__name__ for rv in model.model.free_RVs}
        assert names == {"HalfFlatRV"}


def test_s2_1b_build_accepts_model_data_and_parameter_priors() -> None:
    data = pd.DataFrame(
        {
            "x": [0, 1, 3],
            "t_x": [0.0, 2.0, 12.0],
            "t_cal": [26.0, 26.0, 26.0],
        }
    )
    priors = {
        "r": Prior("HalfFlat"),
        "alpha": Prior("HalfFlat"),
        "s": Prior("HalfFlat"),
        "beta": Prior("HalfFlat"),
    }

    model = build("pareto_nbd", data, priors)

    assert {type(rv.owner.op).__name__ for rv in model.model.free_RVs} == {"HalfFlatRV"}


def test_t2_04_map_selects_lower_converged_start_within_near_tie(monkeypatch) -> None:
    starts = [
        {"r": 2.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
        {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
    ]
    frame = pd.DataFrame({"frequency": [0.0, 1.0], "recency": [0.0, 2.0], "T": [10.0, 10.0]})

    class FakeModel:
        def fit(self, data, **kwargs):
            params = kwargs["map_kwargs"]["initvals"]
            return {
                "posterior": {
                    name: SimpleNamespace(values=np.asarray([[value]]))
                    for name, value in params.items()
                }
            }

    monkeypatch.setattr(fit_module, "_gate_model", lambda *args: (FakeModel(), frame))
    monkeypatch.setitem(
        fit_module._MAP_MODELS,
        "bg_nbd",
        (
            ("r", "alpha", "a", "b"),
            object,
            lambda r, alpha, a, b, x, t_x, t_cal: -100.0 if r == 2.0 else -100.00005,
        ),
    )
    monkeypatch.setattr(
        fit_module,
        "_mean_loglik_gradient",
        lambda loglik_fn, params, names, data: 0.0 if params["r"] == 1.0 else 1.0,
    )

    result = fit_map("bg_nbd", frame, starts)

    assert result["params"] == starts[1]
    assert result["loglik"] == pytest.approx(-100.00005)
    assert result["converged"] is True


def _cdnow_calibration_frame() -> pd.DataFrame:
    cfg = load_dataset_config("cdnow")
    batch = load_cdnow(cfg)
    return rfm_t(
        batch.occasions,
        pd.Timestamp("1997-09-30"),
        minor_unit_exp=cfg.minor_unit_exp,
    )


def _five_starts(model: str) -> list[dict[str, float]]:
    if model == "pareto_nbd":
        return [
            {"r": 1.0, "alpha": 8.0, "s": 0.8, "beta": 10.0},
            {"r": 0.5, "alpha": 12.0, "s": 0.4, "beta": 6.0},
            {"r": 1.5, "alpha": 5.0, "s": 1.2, "beta": 15.0},
            {"r": 2.0, "alpha": 10.0, "s": 0.6, "beta": 8.0},
            {"r": 0.8, "alpha": 6.0, "s": 1.0, "beta": 12.0},
        ]
    return [
        {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
        {"r": 0.5, "alpha": 12.0, "a": 0.5, "b": 2.0},
        {"r": 1.5, "alpha": 5.0, "a": 1.5, "b": 4.0},
        {"r": 2.0, "alpha": 10.0, "a": 2.0, "b": 5.0},
        {"r": 0.8, "alpha": 6.0, "a": 0.8, "b": 2.5},
    ]


@pytest.mark.public_data
def test_s2_1b_cdnow_map_and_mle_match_published_values() -> None:
    cfg = load_dataset_config("cdnow")
    try:
        sources = paths.raw_paths(cfg)
    except ConfigError as exc:
        pytest.skip(f"CDNOW public data folder is unavailable: {exc}")
    if len(sources) != 1 or not sources[0].is_file():
        pytest.skip("CDNOW public data is unavailable")
    data = _cdnow_calibration_frame()

    published_path = Path(__file__).parents[2]
    published = yaml.safe_load(
        (published_path / "config" / "constants" / "published.yaml").read_text(encoding="utf-8")
    )["cdnow"]
    assert len(data) == published["sample"]["customers"]
    assert int((data["x"] == 0).sum()) == published["sample"]["zero_repeat_calibration"]

    for model in ("pareto_nbd", "bg_nbd"):
        published_model = published[model]
        map_result = fit_map(model, data, _five_starts(model))
        mle_result = fit_mle(model, data, _five_starts(model))

        assert map_result["converged"] is True
        assert mle_result["converged"] is True
        for name in _five_starts(model)[0]:
            assert map_result["params"][name] == pytest.approx(
                published_model[name],
                rel=published["parameter_tolerance_relative"],
            )
            assert mle_result["params"][name] == pytest.approx(
                published_model[name],
                rel=published["parameter_tolerance_relative"],
            )
        assert (
            abs(map_result["loglik"] - published_model["log_lik"]) <= published["log_lik_tolerance"]
        )
        assert (
            abs(mle_result["loglik"] - published_model["log_lik"]) <= published["log_lik_tolerance"]
        )
