"""The Table 3.13 checks of a Stage 1 run: before it starts, after it ends, and across files.

`preflight` refuses a run before anything is written. `check_main` returns one result per
rule on a finished main file; the runner raises on the first failure, and `stage1 check`
prints them all. `cross_dataset_report` finds every public main file and checks that each
holds one dataset. No check opens a sealed file as a database: `sealed_hash` hashes its bytes
only, the one read outside `stage1.splits` and `stage2.holdout` that SD-112 allows, and the
split builder checks its contents while it holds the writer (CONTRIBUTING rule 4; K-2).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from clvpipe.core import config, db, guard, hashing, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import (
    ClvError,
    DirtyTreeError,
    IntegrityFailure,
    PathRefused,
    RuleSViolation,
    SchemaDriftError,
    StageFrozenError,
)
from clvpipe.stage1 import report, splits
from clvpipe.stage1.splits import SealedSummary

HEX64 = re.compile(r"[0-9a-f]{64}")
# Section 7.9 (pack S1.3): no column name of a main file holds one of these words.
PERSONAL_TOKENS = frozenset(
    {
        "name",
        "username",
        "user",
        "buyer",
        "receiver",
        "recipient",
        "phone",
        "mobile",
        "email",
        "mail",
        "address",
        "contact",
    }
)
RULES = ("R1_unattributed", "R2_status", "R3_duplicate", "R4_non_positive", "R5_outside_months")
# Columns of the dataset row that come from the config and never change after the first run.
CONFIG_COLUMNS = ("loader", "source", "currency", "minor_unit_exp", "timezone", "coverage_basis")
LINKED_SOURCE = (
    "A source file must sit inside the data folder, not link to a file elsewhere;"
    " copy the file in place of the link"
)


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one integrity rule on one file.

    Basis: Table 3.13 (Integrity Rules Enforced by the Project Database).
    """

    check: str
    passed: bool
    detail: str


def _tables(conn: sqlite3.Connection) -> list[str]:
    """Return the file's own tables in name order, without SQLite's internal ones."""
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        " ORDER BY name"
    )
    return [row[0] for row in rows]


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')]


def _schema_identical() -> None:
    """Refuse a core Stage 1 schema that differs from the documented copy byte for byte.

    Basis: 3.2.12; T1.02; pack S1.9b Section 9.3 (`schema_identical`).
    """
    documented = paths.repo_root() / db.DOCS_SCHEMA
    core = db.SCHEMA_DIR / "stage1.sql"
    if not documented.is_file() or documented.read_bytes() != core.read_bytes():
        raise SchemaDriftError("core/schema/stage1.sql differs from docs/stages/stage1/schema.sql")


def _shown_source(cfg: DatasetConfig, spec_path: str, member: Path, joined: Path) -> str:
    """Name a refused source file without the name of a local dataset's file.

    A local file is named by the custodian and can hold a person's name or address, so the
    refusal names only the folder of the config entry, also when the entry names one file.
    A public file keeps its path from the data folder.

    Basis: 3.3.1; 3.3.3; SD-110.
    """
    if cfg.role != "local":
        return member.relative_to(paths.data_dir()).as_posix()
    if member == joined:
        folder = PurePosixPath(spec_path).parent.as_posix()
    else:
        folder = spec_path.rstrip("/")
    return f"a file in {folder}/"


def _sources_inside_data_folder(cfg: DatasetConfig) -> None:
    """Refuse a source file that resolves outside the data folder, such as a link elsewhere.

    The run records each source file by its path from the data folder (SD-110), and a link
    elsewhere would record a file the data folder does not hold.

    Basis: 3.2.11; 3.2.12; Table 3.12 (`artifact`); SD-110.
    """
    base = paths.data_dir()
    root = base.resolve()
    for spec in cfg.files:
        joined = Path(os.path.normpath(base / spec.path))
        members = sorted(joined.iterdir()) if joined.is_dir() else [joined]
        for member in members:
            if member.exists() and not member.resolve().is_relative_to(root):
                shown = _shown_source(cfg, spec.path, member, joined)
                raise PathRefused(shown, reason=LINKED_SOURCE)


def _check_existing_main(cfg: DatasetConfig) -> None:
    """Refuse a frozen main file, or one whose config values differ from the config's.

    A file that cannot be read here, such as one with a hot journal or one that is not a
    database, is left to `db.clear_unusable_main`, which recovers or refuses it.

    Basis: 3.2.5; C-25; SD-8; SD-37; SD-114.
    """
    path = paths.main_path(cfg)
    if not path.exists():
        return
    try:
        conn = db.connect(path, readonly=True)
    except sqlite3.DatabaseError:
        return
    try:
        if db.has_freeze(conn):
            raise StageFrozenError(cfg.dataset_id)
        if "dataset" not in _tables(conn):
            return
        listed = ", ".join(CONFIG_COLUMNS)
        row = conn.execute(f"SELECT {listed} FROM dataset").fetchone()  # noqa: S608
    except sqlite3.DatabaseError:
        return
    finally:
        conn.close()
    if row is None:
        return
    changed = [
        column
        for column, stored in zip(CONFIG_COLUMNS, row, strict=True)
        if stored != getattr(cfg, column)
    ]
    if changed:
        raise IntegrityFailure(
            "config_matches_file",
            f"the config's {', '.join(changed)} differ from the main file of {cfg.dataset_id},"
            " which keeps the values of its first run; set the main file aside to rebuild it",
        )


def preflight(cfg: DatasetConfig, *, allow_dirty: bool) -> None:
    """Refuse a Stage 1 run before anything is written or removed.

    In order: the custodian guard of a local dataset; the data and secrets folders outside
    the repository; a clean working tree or `--allow-dirty`; the two schema copies equal; every
    source file inside the data folder; an existing main file not frozen and built with the
    same config values.

    Basis: 3.2.11; 3.2.12; 3.3.3; Table 3.13; pack S1.9b Sections 9.2 and 9.3; SD-31;
    SD-110; SD-114.
    """
    guard.ensure_custodian(cfg)
    paths.data_dir()
    paths.secrets_dir()
    state = registry.git_state()
    if state.dirty and not allow_dirty:
        raise DirtyTreeError()
    _schema_identical()
    _sources_inside_data_folder(cfg)
    _check_existing_main(cfg)


def build_run_id(conn: sqlite3.Connection) -> str | None:
    """Return the run that wrote the file's Stage 1 data tables, or None before any build.

    Basis: Table 3.12; SD-8; SD-95.
    """
    # The table names are the fixed BUILD_TABLES of the report writer, never input.
    union = " UNION ".join(f"SELECT run_id FROM {table}" for table in report.BUILD_TABLES)  # noqa: S608
    runs = sorted(row[0] for row in conn.execute(union))
    return runs[0] if len(runs) == 1 else None


def _one_dataset(conn: sqlite3.Connection, dataset_id: str) -> CheckResult:
    """Exactly one dataset row, of this dataset, and no run of another dataset.

    Basis: Table 3.13 (row 3, datasets never mix); D1.15; T1.28.
    """
    name = "one_dataset_per_file"
    ids = [row[0] for row in conn.execute("SELECT dataset_id FROM dataset")]
    if len(ids) != 1:
        return CheckResult(name, False, f"{dataset_id} holds {len(ids)} dataset rows")
    if ids[0] != dataset_id:
        return CheckResult(name, False, f"the main file of {dataset_id} holds {ids[0]}")
    others = conn.execute(
        "SELECT DISTINCT dataset_id FROM run WHERE dataset_id != ? ORDER BY dataset_id",
        (dataset_id,),
    ).fetchall()
    if others:
        return CheckResult(name, False, f"{dataset_id} holds a run of {others[0][0]}")
    return CheckResult(name, True, f"{dataset_id} holds {dataset_id} only")


def _dataset_rows(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM dataset").fetchone()[0]


def _rule_s(conn: sqlite3.Connection) -> CheckResult:
    """Rule S of the split builder, on a file with its one dataset row.

    Without that row the tier is unknown, so the rule cannot be evaluated (SD-112).

    Basis: 3.2.5; Table 3.13 (row 1); D1.6; SD-7; SD-112; pack S1.7 Section 8.8.
    """
    if _dataset_rows(conn) != 1:
        return CheckResult("rule_s", False, "could not be checked: no single dataset row")
    try:
        splits.assert_rule_s(conn)
    except (IntegrityFailure, RuleSViolation) as exc:
        return CheckResult("rule_s", False, exc.message)
    return CheckResult("rule_s", True, "nothing after the reporting cutoff")


def _sealed_hash(
    cfg: DatasetConfig, conn: sqlite3.Connection, sealed_sha256: str | None
) -> CheckResult:
    """The sealed file's bytes hash to the value on the reporting or gate split row.

    The file is hashed as bytes and never opened as a database, and `core.sealed` is not
    imported: the hash-only read that SD-112 records.

    Basis: 3.2.5; 3.2.12; Table 3.13 (row 1); pack S1.9b Section 9.3; SD-112.
    """
    name = "sealed_hash"
    stored = sorted({row[0] for row in conn.execute("SELECT sealed_sha256 FROM split")} - {None})
    path = paths.sealed_path(cfg)
    if not stored:
        if sealed_sha256 is not None or path.exists():
            return CheckResult(name, False, "a sealed file exists but no split row holds its hash")
        return CheckResult(name, True, "no sealed file")
    if len(stored) > 1:
        return CheckResult(name, False, f"split rows hold {len(stored)} sealed hashes")
    if sealed_sha256 is not None and stored[0] != sealed_sha256:
        return CheckResult(name, False, "the split row's hash is not the one the builder made")
    if not path.is_file():
        return CheckResult(name, False, "the sealed file is missing")
    if hashing.sha256_file(path) != stored[0]:
        return CheckResult(name, False, "the sealed file's bytes do not match the split row")
    return CheckResult(name, True, f"the sealed file matches sha256:{stored[0][:12]}")


def _no_personal_columns(conn: sqlite3.Connection) -> CheckResult:
    """No column name holds a Section 7.9 token; SQLite's own tables are not the file's.

    `sqlite_sequence`, which SQLite adds for an AUTOINCREMENT column, has a column `name`.

    Basis: 3.3.1; Table 3.13 (row 4); pack S1.3 Section 7.9; SD-112.
    """
    found = []
    for table in _tables(conn):
        for column in _columns(conn, table):
            words = set(re.split(r"[_\s]+", column.lower()))
            if words & PERSONAL_TOKENS:
                found.append(f"{table}.{column}")
    if found:
        return CheckResult("no_personal_columns", False, f"personal columns: {', '.join(found)}")
    return CheckResult("no_personal_columns", True, "no column name holds a personal word")


def _key_format(conn: sqlite3.Connection) -> CheckResult:
    """Every `customer_key` is 64 lower-case hexadecimal characters.

    Basis: 3.2.12 (keyed hash); Table 3.13 (row 4).
    """
    tables = [t for t in _tables(conn) if "customer_key" in _columns(conn, t)]
    for table in tables:
        bad = conn.execute(
            f'SELECT COUNT(*) FROM "{table}" WHERE length(customer_key) != 64'  # noqa: S608
            " OR customer_key GLOB '*[^0-9a-f]*'"
        ).fetchone()[0]
        if bad:
            return CheckResult("key_format", False, f"{table} holds {bad} malformed keys")
    return CheckResult("key_format", True, f"{len(tables)} tables of customer keys checked")


def _ledger_chain(
    cfg: DatasetConfig,
    conn: sqlite3.Connection,
    run_id: str | None,
    sealed: SealedSummary | None,
) -> CheckResult:
    """The run's rules chain, and the last count equals the lines written to both files.

    The gate dataset has no ledger, a benchmark cut stops at R4, and every other dataset runs
    R1 to R5. Without the sealed summary, as in `stage1 check`, the last count is compared
    with the main file only when no sealed file exists.

    Basis: Table 3.13 (row 5); T1.15; D1.16; SD-70; SD-112.
    """
    name = "ledger_chain"
    if run_id is None:
        return CheckResult(name, False, "the main file holds no Stage 1 build")
    rows = conn.execute(
        "SELECT rule, rows_in, rows_out FROM cleaning_ledger WHERE run_id = ? ORDER BY seq",
        (run_id,),
    ).fetchall()
    expected = () if cfg.role == "gate" else RULES if cfg.r5 else RULES[:4]
    found = tuple(row[0] for row in rows)
    if found != expected:
        return CheckResult(
            name, False, f"the ledger holds {list(found)}, expected {list(expected)}"
        )
    if not rows:
        return CheckResult(name, True, "no cleaning rules for the gate dataset")
    for before, after in zip(rows, rows[1:], strict=False):
        if before[2] != after[1]:
            return CheckResult(name, False, f"{after[0]} starts at {after[1]}, not {before[2]}")
    main_lines = conn.execute("SELECT COUNT(*) FROM line_item").fetchone()[0]
    if sealed is not None:
        written = main_lines + sealed.rows.get("line_item", 0)
    elif not paths.sealed_path(cfg).exists():
        written = main_lines
    else:
        return CheckResult(name, True, "the rules chain; the last count is checked in the run")
    if rows[-1][2] != written:
        return CheckResult(name, False, "the last rule's count is not the lines written")
    return CheckResult(name, True, f"{len(rows)} rules chain to the lines written")


def _report_clean(cfg: DatasetConfig, conn: sqlite3.Connection, run_id: str | None) -> CheckResult:
    """The report on disk is this run's, unchanged, and holds no 64-character hash.

    A customer key is a 64-character hash, so this also keeps every key out (SD-89).

    Basis: 3.3.5; Table 3.13; T1.26; SD-88; SD-89; SD-112.
    """
    name = "report_clean"
    folder = paths.reports_dir(cfg)
    files = [folder / report.REPORT_JSON, folder / report.REPORT_MD]
    if not all(path.is_file() for path in files):
        return CheckResult(name, False, "the report files are missing")
    texts = [path.read_text(encoding="utf-8") for path in files]
    if any(HEX64.search(text) for text in texts):
        return CheckResult(name, False, "a report holds a 64-character hash")
    if json.loads(texts[0]).get("run", {}).get("run_id") != run_id:
        return CheckResult(name, False, "the report on disk belongs to another run")
    recorded = dict(
        conn.execute(
            "SELECT kind, sha256 FROM artifact WHERE run_id = ?"
            " AND kind IN ('report_json', 'report_md')",
            (run_id,),
        ).fetchall()
    )
    on_disk = {
        "report_json": hashing.sha256_file(files[0]),
        "report_md": hashing.sha256_file(files[1]),
    }
    if recorded != on_disk:
        return CheckResult(name, False, "the report files differ from the ones the run recorded")
    return CheckResult(name, True, "aggregate only, as the run recorded it")


def _coverage_set(conn: sqlite3.Connection) -> CheckResult:
    """Coverage, the number of complete months and the tier are filled in (SD-37).

    The first and last complete month may stay empty only when there is no complete month.

    Basis: Table 3.12 (`dataset`); D1.4; SD-37; SD-112.
    """
    row = conn.execute(
        "SELECT coverage_start, coverage_end, n_complete_months, tier, first_complete_month,"
        " last_complete_month FROM dataset"
    ).fetchone()
    if row is None:
        return CheckResult("coverage_set", False, "the main file has no dataset row")
    names = ("coverage_start", "coverage_end", "n_complete_months", "tier")
    missing = [n for n, v in zip(names, row[:4], strict=True) if v is None]
    if row[2] and (row[4] is None or row[5] is None):
        missing.append("first_complete_month or last_complete_month")
    if missing:
        return CheckResult("coverage_set", False, f"the dataset row lacks {', '.join(missing)}")
    return CheckResult("coverage_set", True, f"{row[0]} to {row[1]}, L = {row[2]}, tier {row[3]}")


def check_main(
    cfg: DatasetConfig,
    conn: sqlite3.Connection,
    run_id: str | None,
    sealed: SealedSummary | None,
    sealed_sha256: str | None,
) -> list[CheckResult]:
    """Run every post-run rule of Table 3.13 on a main file and return one result each.

    `run_id` is the build run; `sealed` and `sealed_sha256` come from the split builder in a
    run and are None in `stage1 check`. A rule that cannot be evaluated fails with its reason.

    Basis: Table 3.13 (Integrity Rules Enforced by the Project Database); 3.2.12; 3.3.5;
    pack S1.9b Section 9.3; SD-37; SD-112.
    """
    checks: list[tuple[str, Callable[[], CheckResult]]] = [
        ("one_dataset_per_file", lambda: _one_dataset(conn, cfg.dataset_id)),
        ("rule_s", lambda: _rule_s(conn)),
        ("sealed_hash", lambda: _sealed_hash(cfg, conn, sealed_sha256)),
        ("no_personal_columns", lambda: _no_personal_columns(conn)),
        ("key_format", lambda: _key_format(conn)),
        ("ledger_chain", lambda: _ledger_chain(cfg, conn, run_id, sealed)),
        ("report_clean", lambda: _report_clean(cfg, conn, run_id)),
        ("coverage_set", lambda: _coverage_set(conn)),
    ]
    results = []
    for name, check in checks:
        try:
            results.append(check())
        except (ClvError, sqlite3.Error, OSError, ValueError) as exc:
            detail = exc.message if isinstance(exc, ClvError) else type(exc).__name__
            results.append(CheckResult(name, False, f"could not be checked: {detail}"))
    return results


def cross_dataset_report(data_dir: Path, config_dir: Path | None = None) -> list[CheckResult]:
    """Check every main file under `<data_dir>/public` read-only: one dataset per file.

    Each file is found by its folder, `public/<id>/<id>.sqlite`, and read through its config.
    `report.crosscheck` checks the dataset rows (SD-94); this adds the run rows. Local files
    are not opened: the custodian checks them with `stage1 check` (SD-113).

    Basis: Table 3.13 (datasets never mix); 3.2.12; D1.15; T1.28; SD-94; SD-113.
    """
    public = Path(data_dir) / "public"
    if not public.is_dir():
        return []
    results = []
    for folder in sorted(p for p in public.iterdir() if p.is_dir()):
        main = folder / f"{folder.name}.sqlite"
        if not main.is_file():
            continue
        try:
            cfg = config.load_dataset_config(folder.name, config_dir)
            if paths.main_path(cfg) != main.resolve():
                raise IntegrityFailure(
                    "one_dataset_per_file", "the data folder is not CLV_DATA_DIR"
                )
            report.crosscheck([cfg])
            with closing(db.connect(main, readonly=True)) as conn:
                results.append(_one_dataset(conn, cfg.dataset_id))
        except ClvError as exc:
            results.append(
                CheckResult("one_dataset_per_file", False, f"{folder.name}: {exc.message}")
            )
    return results
