"""The CDNOW gate: prove the model code on published numbers before any other fit.

The gate fits two models to CDNOW in three ways (MAP, our own maximum likelihood, and a saved
R result), compares 30 numbers with the published ones and saves a pass only when every one is
inside its limit. `require_gate` refuses every other fit unless the newest gate run passed and
everything it used is still the same.

Each gate run saves an attempt before its fits start. The attempt holds seven values that can
change the result. `require_gate` works them out again from the current files, data and
libraries, and never compares one saved value with another.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import shutil
import sqlite3
import subprocess
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd
import yaml

from clvpipe.core import config, db, hashing, paths, registry
from clvpipe.core.errors import ConfigError, GateFailed, GateRefused, IntegrityFailure
from clvpipe.stage2 import fit, likelihoods

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig
    from clvpipe.core.registry import RunHandle

DATASET = "cdnow"
SPLIT = "gate"
INCREMENT = "S2.1c"
COMMAND = "python -m clvpipe stage2 gate --dataset cdnow"
BTYDPLUS_FILE = Path("constants") / "btydplus_cdnow.txt"
PUBLISHED_FILE = Path("constants") / "published.yaml"
MODEL_FILES = ("fit.py", "likelihoods.py")
STAGE2_FILES = ("__init__.py", "fit.py", "gate.py", "likelihoods.py")
STAGE1_PATHS = ("src/clvpipe/core", "src/clvpipe/stage1", "config/datasets/cdnow.yaml")
PARAMS = {
    "pareto_nbd": ("r", "alpha", "s", "beta"),
    "bg_nbd": ("r", "alpha", "a", "b"),
}
LOGLIK = {"pareto_nbd": likelihoods.ll_pareto_nbd, "bg_nbd": likelihoods.ll_bgnbd}
N_ROWS = 30
R_META = ("raw_sha256", "customers", "zero_repeat", "R", "BTYD", "BTYDplus")

# The five fixed starting points of D2.12, the same for both Python methods.
STARTS: dict[str, tuple[dict[str, float], ...]] = {
    "pareto_nbd": (
        {"r": 1.0, "alpha": 8.0, "s": 0.8, "beta": 10.0},
        {"r": 0.5, "alpha": 12.0, "s": 0.4, "beta": 6.0},
        {"r": 1.5, "alpha": 5.0, "s": 1.2, "beta": 15.0},
        {"r": 2.0, "alpha": 10.0, "s": 0.6, "beta": 8.0},
        {"r": 0.8, "alpha": 6.0, "s": 1.0, "beta": 12.0},
    ),
    "bg_nbd": (
        {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
        {"r": 0.5, "alpha": 12.0, "a": 0.5, "b": 2.0},
        {"r": 1.5, "alpha": 5.0, "a": 1.5, "b": 4.0},
        {"r": 2.0, "alpha": 10.0, "a": 2.0, "b": 5.0},
        {"r": 0.8, "alpha": 6.0, "a": 0.8, "b": 2.5},
    ),
}

CHANGED = {
    "code_sha256": "model code",
    "relevant_sha256": "relevant code",
    "published_sha256": "published values",
    "btydplus_sha256": "R result",
    "stage1_run_id": "Stage 1 run",
    "input_sha256": "CDNOW numbers",
    "libs": "library versions",
}


@dataclass(frozen=True)
class GateFit:
    """One model fitted one way; `converged` is None for the R result.

    Basis: 3.2.1.3; H-18; decision 7 of S2.1c.
    """

    model: str
    method: str
    params: Mapping[str, float]
    loglik: float
    converged: bool | None
    starts: tuple[Mapping[str, object], ...] = ()


@dataclass(frozen=True)
class GateRow:
    """One number against its published value; `param` is a parameter name or `log_lik`.

    Basis: 3.2.1.3; Table 3.12 (`gate_check`); D2.1.
    """

    model: str
    method: str
    param: str
    published: float
    estimate: float
    difference: float
    tolerance: float
    tolerance_kind: str
    passed: bool


@dataclass(frozen=True)
class GateFingerprint:
    """The seven values that can change the result of the gate.

    Basis: Stage 2 SPEC 4.2; decisions 11, 20, 21 and 22 of S2.1c.
    """

    code_sha256: str
    relevant_sha256: str
    published_sha256: str
    btydplus_sha256: str
    stage1_run_id: str
    input_sha256: str
    libs: str


@dataclass(frozen=True)
class GatePass:
    """The pass that allows a fit on another dataset.

    Basis: decision 22 of S2.1c.
    """

    attempt_id: int
    run_id: str
    git_commit: str
    fingerprint: GateFingerprint


@dataclass(frozen=True)
class GateResult:
    """What one finished gate run compared.

    Basis: 3.2.1.3; Stage 2 SPEC 4.2.
    """

    run_id: str
    rows: tuple[GateRow, ...]
    passed: bool


def _config_dir(config_dir: Path | None) -> Path:
    return paths.repo_root() / "config" if config_dir is None else Path(config_dir)


def _sha256_lf(path: Path) -> str:
    """Return the SHA-256 of a file with Windows line endings read as Linux ones.

    Basis: K-6; decision 4 of S2.1c.
    """
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _sha256_files(files: Sequence[Path]) -> str:
    """Return one SHA-256 for several files: their sorted `path NUL hash LF` lines, hashed.

    Paths are relative to the repository, so a renamed file changes the result.

    Basis: K-6; decision 4 of S2.1c.
    """
    root = paths.repo_root()
    lines = sorted(f"{p.relative_to(root).as_posix()}\0{_sha256_lf(p)}\n" for p in files)
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def code_sha256() -> str:
    """Return the hash of the MAP, likelihood and research-fit implementation.

    Basis: Stage 2 SPEC 4.2; K-6; decision 4 of S2.1c.
    """
    folder = paths.repo_root() / "src" / "clvpipe" / "stage2"
    return _sha256_files([folder / name for name in MODEL_FILES])


def relevant_files() -> tuple[Path, ...]:
    """Return every file whose change can change the gate or the data it reads, in order.

    These are all Python and SQL files of `core` and `stage1`, the package file, the five
    Stage 2 files that determine the gate or research fit, and the CDNOW configuration.

    Basis: decision 11 of S2.1c.
    """
    root = paths.repo_root()
    package = root / "src" / "clvpipe"
    files = {package / "__init__.py", root / "config" / "datasets" / "cdnow.yaml"}
    for folder in ("core", "stage1"):
        files |= {p for p in (package / folder).rglob("*") if p.suffix in (".py", ".sql")}
    files |= {package / "stage2" / name for name in STAGE2_FILES}
    return tuple(sorted(p for p in files if p.is_file()))


def stage1_run_succeeded(conn: sqlite3.Connection, split_ids: Sequence[str] = (SPLIT,)) -> bool:
    """Return True when the newest Stage 1 run and all specified split builders succeeded.

    A run whose checks fail keeps its files for inspection, so its split can still be in the
    file. A newer run that failed or never finished also stops the gate, even when the split
    is that of an older run.

    Basis: Section 11 of the Stage 1 to Stage 2 contract (`run` status); 3.2.11; R3 of S2.1c.
    """
    newest = conn.execute(
        "SELECT status FROM run WHERE stage = 1 ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if newest != ("succeeded",) or not split_ids:
        return False
    for split_id in split_ids:
        built = conn.execute(
            "SELECT r.status FROM split s JOIN run r ON r.run_id = s.run_id WHERE s.split_id = ?",
            (split_id,),
        ).fetchone()
        if built != ("succeeded",):
            return False
    return True


def stage1_data_is_current(conn: sqlite3.Connection) -> bool:
    """Return True when the code that built the CDNOW data is the code of the current commit.

    The commit of the Stage 1 run is compared with HEAD over `core`, `stage1` and the CDNOW
    configuration. A run of uncommitted code and an unknown commit are not current.

    Basis: decision 11 of S2.1c.
    """
    row = conn.execute(
        "SELECT r.git_commit, r.git_dirty FROM split s JOIN run r ON r.run_id = s.run_id"
        " WHERE s.split_id = ?",
        (SPLIT,),
    ).fetchone()
    git = shutil.which("git")
    if row is None or row[1] or git is None:
        return False
    done = subprocess.run(  # noqa: S603
        [git, "-C", str(paths.repo_root()), "diff", "--quiet", "--no-ext-diff", row[0], "HEAD",
         "--", *STAGE1_PATHS],
        capture_output=True, check=False,
    )  # fmt: skip
    return done.returncode == 0


def _published(config_dir: Path | None) -> dict[str, Any]:
    """Return the `cdnow` part of `published.yaml`.

    Basis: H-04; C-01; Stage 2 SPEC Section 5.
    """
    path = _config_dir(config_dir) / PUBLISHED_FILE
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))[DATASET]
    except (OSError, UnicodeDecodeError, yaml.YAMLError, KeyError, TypeError) as exc:
        raise ConfigError(PUBLISHED_FILE.as_posix(), DATASET, "cannot be read") from exc


def _input_rows(conn: sqlite3.Connection) -> list[tuple[int, float, float]]:
    """Return the sorted (x, t_x, t_cal) rows of split `gate`; none is an integrity failure.

    The rows are sorted by their own values, not by customer key, so the key of one laptop
    does not change their order.

    Basis: 3.2.1.3; H-20; decisions 2 and 13 of S2.1c.
    """
    rows = conn.execute(
        "SELECT x, t_x, t_cal FROM customer_calib WHERE split_id = ? ORDER BY x, t_x, t_cal",
        (SPLIT,),
    ).fetchall()
    if not rows:
        raise IntegrityFailure("gate_input", f"the {DATASET} file holds no rows of split {SPLIT}")
    return rows


def _btydplus_path(config_dir: Path | None) -> Path:
    path = _config_dir(config_dir) / BTYDPLUS_FILE
    if not path.is_file():
        raise GateRefused(f"the R result is missing ({BTYDPLUS_FILE.as_posix()})")
    return path


def fingerprint(conn: sqlite3.Connection, *, config_dir: Path | None = None) -> GateFingerprint:
    """Work out the seven values from the current files, data and libraries.

    Basis: decisions 4, 11, 20, 21 and 22 of S2.1c.
    """
    rows = _input_rows(conn)
    found = conn.execute("SELECT run_id FROM split WHERE split_id = ?", (SPLIT,)).fetchone()
    if found is None:
        raise IntegrityFailure("gate_input", f"the {DATASET} file holds no split {SPLIT}")
    return GateFingerprint(
        code_sha256=code_sha256(),
        relevant_sha256=_sha256_files(relevant_files()),
        published_sha256=hashing.config_sha256(_published(config_dir)),
        btydplus_sha256=_sha256_lf(_btydplus_path(config_dir)),
        stage1_run_id=found[0],
        input_sha256=hashlib.sha256(hashing.canonical_json([list(r) for r in rows])).hexdigest(),
        libs=hashing.canonical_json(registry.lib_versions()).decode("utf-8"),
    )


def compare(fits: Sequence[GateFit], published: Mapping[str, Any]) -> list[GateRow]:
    """Compare every parameter and log-likelihood with its published value.

    A parameter passes inside the relative limit and a log-likelihood inside the absolute one,
    and a difference equal to the limit passes.

    Basis: 3.2.1.3; D2.1; C-01; decisions 5 and 18 of S2.1c.
    """
    rows: list[GateRow] = []
    for found in fits:
        names = PARAMS[found.model]
        if set(found.params) != set(names):
            raise ValueError(f"{found.model} needs exactly these parameters: {', '.join(names)}")
        values = {**found.params, "log_lik": found.loglik}
        for name in (*names, "log_lik"):
            target, estimate = float(published[found.model][name]), float(values[name])
            absolute = name == "log_lik"
            tolerance = float(
                published["log_lik_tolerance" if absolute else "parameter_tolerance_relative"]
            )
            limit = tolerance if absolute else tolerance * abs(target)
            difference = estimate - target
            rows.append(
                GateRow(
                    found.model, found.method, name, target, estimate, difference, tolerance,
                    "absolute" if absolute else "relative", abs(difference) <= limit,
                )
            )  # fmt: skip
    return rows


def read_btydplus(cfg: DatasetConfig, *, config_dir: Path | None = None) -> list[GateFit]:
    """Read the saved R result and refuse one that is missing, incomplete or of another input.

    The result must name the SHA-256 of the CDNOW file in the configuration and the published
    counts of customers, so it comes from the same sample.

    Basis: 3.2.1.3; 3.2.4; G1; the BTYDplus items of S2.1c; T2.28.
    """
    path = _btydplus_path(config_dir)
    try:
        table = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise GateRefused("the R result cannot be read") from exc
    if not table or table[0] != ["section", "model", "name", "value"]:
        raise GateRefused("the R result has another header")
    if any(len(line) != 4 for line in table[1:]):
        raise GateRefused("the R result has a line without exactly four values")
    values = {(section, model, name): value for section, model, name, value in table[1:]}
    expected = {("meta", "", name) for name in R_META} | {
        ("estimate", model, name) for model in PARAMS for name in (*PARAMS[model], "log_lik")
    }
    if len(values) != len(table) - 1 or set(values) != expected:
        raise GateRefused("the R result does not hold exactly its 16 lines")

    sample = _published(config_dir)["sample"]
    wanted = {
        "raw_sha256": str(cfg.files[0].sha256),
        "customers": str(sample["customers"]),
        "zero_repeat": str(sample["zero_repeat_calibration"]),
    }
    for name, value in wanted.items():
        if values["meta", "", name] != value:
            raise GateRefused(f"the R result comes from another input ({name} differs)")

    fits = []
    for model, names in PARAMS.items():
        numbers = {}
        for name in (*names, "log_lik"):
            text = values["estimate", model, name]
            try:
                numbers[name] = float(text)
            except ValueError as exc:
                raise GateRefused(f"the R result has no number for {model} {name}") from exc
            if not math.isfinite(numbers[name]):
                raise GateRefused(f"the R result has no finite number for {model} {name}")
        fits.append(
            GateFit(model, "btydplus", {n: numbers[n] for n in names}, numbers["log_lik"], None)
        )
    return fits


def _python_fits(data: pd.DataFrame) -> list[GateFit]:
    """Fit both models by MAP and by our own maximum likelihood from the fixed starts.

    The log-likelihood of each fit is evaluated here at its parameters with our own function.

    Basis: 3.2.1.3; Stage 2 SPEC 4.2; D2.2; D2.12; H-17; H-18; decision 6 of S2.1c.
    """
    fits = []
    for method, run in (("map", fit.fit_map), ("mle", likelihoods.fit_mle)):
        for model, names in PARAMS.items():
            found = run(model, data, STARTS[model])
            params = {name: float(found["params"][name]) for name in names}
            loglik = LOGLIK[model](*params.values(), data["x"], data["t_x"], data["t_cal"])
            fits.append(
                GateFit(
                    model, method, params, float(loglik), bool(found["converged"]),
                    tuple(found["starts"]),
                )
            )  # fmt: skip
    return fits


def _save_attempt(run: RunHandle, found: GateFingerprint) -> int:
    """Save the attempt of this run before its fits start, and return its number.

    Basis: decisions 11, 15 and 22 of S2.1c.
    """
    values = asdict(found)
    names = ", ".join(["run_id", "git_commit", *values])
    marks = ", ".join("?" * (len(values) + 2))
    commit = run.conn.execute(
        "SELECT git_commit FROM run WHERE run_id = ?", (run.run_id,)
    ).fetchone()[0]
    with db.transaction(run.conn):
        cursor = run.conn.execute(
            f"INSERT INTO gate_attempt ({names}) VALUES ({marks})",  # noqa: S608
            (run.run_id, commit, *values.values()),
        )
    if cursor.lastrowid is None:
        raise IntegrityFailure("gate_attempt", "the attempt has no number")
    return cursor.lastrowid


def _save_rows(
    run: RunHandle, fits: Sequence[GateFit], rows: Sequence[GateRow], *, n_customers: int
) -> None:
    """Save the six fits, their parameters and the comparison, all or nothing.

    Basis: Table 3.12 (`model_fit`, `model_param`, `gate_check`); decision 8 of S2.1c.
    """
    with db.transaction(run.conn):
        for found in fits:
            fit_id = run.conn.execute(
                "INSERT INTO model_fit (split_id, model, method, label, converged, loglik,"
                " n_customers, starts, run_id) VALUES (?, ?, ?, 'gate', ?, ?, ?, ?, ?)",
                (
                    SPLIT,
                    found.model,
                    found.method,
                    None if found.converged is None else int(found.converged),
                    found.loglik,
                    n_customers,
                    json.dumps(list(found.starts), sort_keys=True),
                    run.run_id,
                ),
            ).lastrowid
            run.conn.executemany(
                "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?, ?, ?, ?)",
                [(fit_id, name, value, run.run_id) for name, value in found.params.items()],
            )
            run.conn.executemany(
                "INSERT INTO gate_check (fit_id, param, published, estimate, difference,"
                " tolerance, tolerance_kind, passed, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (fit_id, r.param, r.published, r.estimate, r.difference, r.tolerance,
                     r.tolerance_kind, int(r.passed), run.run_id)
                    for r in rows
                    if (r.model, r.method) == (found.model, found.method)
                ],
            )  # fmt: skip


def _table(rows: Sequence[GateRow]) -> list[str]:
    """Return the comparison as text lines, one per number, with a pass mark.

    Basis: Stage 2 SPEC 4.2; the Stage 2 code walkthrough, Section 4.
    """
    lines = [
        f"{'model':<11}{'method':<10}{'number':<9}{'published':>12}{'estimate':>14}"
        f"{'difference':>13}{'limit':>8}  mark"
    ]
    for r in rows:
        limit = f"{r.tolerance:.0%}" if r.tolerance_kind == "relative" else f"{r.tolerance:g}"
        lines.append(
            f"{r.model:<11}{r.method:<10}{r.param:<9}{r.published:>12.4f}{r.estimate:>14.6f}"
            f"{r.difference:>13.6f}{limit:>8}  {'pass' if r.passed else 'FAIL'}"
        )
    return lines


def _differences(saved: GateFingerprint, now: GateFingerprint) -> str:
    """Name what differs between two fingerprints, in words; empty when nothing does.

    Basis: decision 22 of S2.1c.
    """
    return ", ".join(
        CHANGED[f.name]
        for f in fields(GateFingerprint)
        if getattr(saved, f.name) != getattr(now, f.name)
    )


def run_gate(
    cfg: DatasetConfig,
    *,
    seed: int = 0,
    config_dir: Path | None = None,
    show: Callable[[str], None] = print,
) -> GateResult:
    """Run the gate on the saved CDNOW file and save a pass when all 30 numbers are right.

    Everything that can be refused is refused before the run starts, so a trial run never
    becomes the newest run. That includes CDNOW data whose newest Stage 1 run, or the run that
    built its split, did not succeed. The attempt is saved before the fits. A number outside its
    limit, or a Python fit that did not converge, raises `GateFailed` after the rows are saved.
    The seven values are worked out again before the pass is saved.

    Basis: 3.2.1.3; 3.2.2.2; Stage 2 SPEC 4.2; D2.1; D2.12; C-01; C-13; decisions 2, 5, 7, 11,
    13, 15 and 22 of S2.1c; R3 of S2.1c.
    """
    if cfg.dataset_id != DATASET:
        raise GateRefused(f"the gate runs on {DATASET} only, not on {cfg.dataset_id}")
    if registry.git_state().dirty:
        raise GateRefused("the working tree has uncommitted changes; commit them first")
    with closing(db.open_main(cfg, readonly=True)) as conn:
        _input_rows(conn)
        if not stage1_run_succeeded(conn):
            raise GateRefused(
                "the newest Stage 1 run of the CDNOW data did not succeed; run stage1 run again"
            )
        if not stage1_data_is_current(conn):
            raise GateRefused(
                "the CDNOW data was built by older Stage 1 code; run stage1 run again"
            )
    read_btydplus(cfg, config_dir=config_dir)
    settings = {
        "dataset": cfg.model_dump(mode="json"),
        "published": _published(config_dir),
        "starts": {model: list(starts) for model, starts in STARTS.items()},
    }

    with registry.run_context(
        cfg, stage=2, step="gate", increment=INCREMENT, resolved_config=settings, seed=seed
    ) as run:
        db.migrate(run.conn, [2])
        before = fingerprint(run.conn, config_dir=config_dir)
        attempt = _save_attempt(run, before)
        # Everything the comparison uses is read between the two fingerprints.
        data = pd.DataFrame(_input_rows(run.conn), columns=["x", "t_x", "t_cal"])
        r_fits = read_btydplus(cfg, config_dir=config_dir)
        published = _published(config_dir)
        fits = [*_python_fits(data), *r_fits]
        rows = compare(fits, published)
        _save_rows(run, fits, rows, n_customers=len(data))
        for line in _table(rows):
            show(line)

        failed = [f"{r.model} {r.method} {r.param}" for r in rows if not r.passed]
        if failed:
            raise GateFailed(f"outside the limit: {', '.join(failed)}")
        loose = [f"{f.model} {f.method}" for f in fits if f.converged is False]
        if loose:
            raise GateFailed(f"did not converge: {', '.join(loose)}")
        changed = _differences(before, fingerprint(run.conn, config_dir=config_dir))
        if changed or registry.git_state().dirty:
            raise GateRefused(f"changed while the gate was running: {changed or 'other files'}")
        with db.transaction(run.conn):
            run.conn.execute(
                "INSERT INTO gate_pass (attempt_id, created_at) VALUES (?, ?)",
                (attempt, db.utc_now()),
            )
        result = GateResult(run.run_id, tuple(rows), passed=True)
    show(f"CDNOW gate passed: {N_ROWS} of {N_ROWS} numbers, run {result.run_id}")
    return result


def require_gate(*, config_dir: Path | None = None) -> GatePass:
    """Return the pass that allows a fit on another dataset, or refuse.

    The newest gate run must have finished with a pass; there is no fallback to an older one.
    The seven values, worked out again from the current files, data and libraries, must equal
    those saved with the run. Its 30 rows must be there and all passed. A research fit saves the
    run ID of the returned pass in `model_fit.gate_run_id`.

    Basis: 3.2.1.3; Stage 2 SPEC 4.2; H-19; K-5; decisions 1, 3, 11, 14 and 22 of S2.1c.
    """
    cfg = config.load_dataset_config(DATASET, config_dir)
    names = [f.name for f in fields(GateFingerprint)]
    with closing(db.open_main(cfg, readonly=True)) as conn:
        known = conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'table'"
            " AND name IN ('gate_attempt', 'gate_pass', 'gate_check')"
        ).fetchone()[0]
        row = None
        if known == 3:
            row = conn.execute(
                "SELECT a.attempt_id, a.run_id, a.git_commit, p.attempt_id, r.status,"  # noqa: S608
                f" {', '.join('a.' + name for name in names)}"
                " FROM gate_attempt a JOIN run r ON r.run_id = a.run_id"
                " LEFT JOIN gate_pass p ON p.attempt_id = a.attempt_id"
                " ORDER BY a.attempt_id DESC LIMIT 1"
            ).fetchone()
        if row is None:
            raise GateRefused(f"no pass recorded. Run {COMMAND}")
        attempt_id, run_id, commit, passed, status = row[:5]
        if passed is None or status != "succeeded":
            raise GateRefused(
                f"the newest gate run has no pass (its status is {status}). Run {COMMAND}"
            )
        saved = GateFingerprint(*row[5:])
        changed = _differences(saved, fingerprint(conn, config_dir=config_dir))
        if changed:
            raise GateRefused(f"changed since the pass: {changed}. Run {COMMAND}")
        counted = conn.execute(
            "SELECT count(*), coalesce(sum(passed), 0) FROM gate_check WHERE run_id = ?", (run_id,)
        ).fetchone()
        if counted != (N_ROWS, N_ROWS):
            raise GateRefused(f"the pass has {counted[1]} passed rows of {N_ROWS}. Run {COMMAND}")
    return GatePass(attempt_id, run_id, commit, saved)
