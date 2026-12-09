-- core/schema/stage2.sql
-- Stage 2 schema for one dataset. Applied to the main file, beside the Stage 1 schema.
-- Basis: 3.2.1.3, 3.2.4 to 3.2.6, 3.2.12, Table 3.12, Table 3.13; Stage 2 SPEC 2, 4.3 to 4.9;
-- D2.1, D2.3, D2.4, D2.12; SD-99; decisions 8, 9, 10, 11, 15, 21 and 22 of S2.1c; group
-- decisions G6 and G7; R1, R2; H-23; decisions T1 to T11 of the Stage 2 defense tables
-- (DECISIONS.md).
-- No table links to the split table: a Stage 1 rerun replaces the split rows, and a link would
-- make that rerun fail. split_id is plain text that the code checks.
-- gate_check, gate_attempt and gate_pass hold rows in the CDNOW file only, and no row of the
-- gate can be edited, deleted or replaced. Only the newest gate_attempt can receive a
-- gate_pass.

CREATE TABLE model_fit (
    fit_id       INTEGER PRIMARY KEY,
    split_id     TEXT    NOT NULL CHECK (length(split_id) > 0),
    model        TEXT    NOT NULL CHECK (model IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd', 'gamma_gamma')),
    method       TEXT    NOT NULL CHECK (method IN ('map', 'mle', 'mcmc', 'btydplus')),
    label        TEXT    NOT NULL CHECK (label IN ('gate', 'research', 'deployment_unvalidated')),
    converged    INTEGER CHECK (converged IN (0, 1)),
    loglik       REAL,                -- NULL only for a fit with no finite start (T3)
    n_customers  INTEGER NOT NULL CHECK (n_customers >= 0),
    starts       TEXT    NOT NULL,
    artifact_id  INTEGER REFERENCES artifact (artifact_id),
    gate_run_id  TEXT    CHECK (length(gate_run_id) = 32 AND gate_run_id NOT GLOB '*[^0-9a-f]*'),
    run_id       TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((method = 'btydplus') = (converged IS NULL)),
    CHECK ((label = 'gate') = (gate_run_id IS NULL)),  -- a research fit names the pass it used
    CHECK (converged IS NOT 1 OR (loglik IS NOT NULL AND n_customers > 0)),
    CHECK (label <> 'gate' OR loglik IS NOT NULL)
) STRICT;

CREATE TABLE model_param (
    fit_id    INTEGER NOT NULL REFERENCES model_fit (fit_id),
    param     TEXT    NOT NULL CHECK (length(param) > 0),
    estimate  REAL    NOT NULL,
    sd        REAL    CHECK (sd >= 0),
    hdi_low   REAL,
    hdi_high  REAL,
    r_hat     REAL    CHECK (r_hat > 0),      -- MCMC only (S2.7, R1)
    ess_bulk  REAL    CHECK (ess_bulk >= 0),  -- MCMC only (S2.7, R1)
    run_id    TEXT    NOT NULL REFERENCES run (run_id),
    CHECK (hdi_low <= hdi_high),
    CHECK ((hdi_low IS NULL) = (hdi_high IS NULL)),
    PRIMARY KEY (fit_id, param)
) STRICT;

CREATE TABLE gate_check (
    fit_id          INTEGER NOT NULL REFERENCES model_fit (fit_id),
    param           TEXT    NOT NULL CHECK (length(param) > 0),
    published       REAL    NOT NULL,
    estimate        REAL    NOT NULL,
    difference      REAL    NOT NULL,
    tolerance       REAL    NOT NULL CHECK (tolerance > 0),
    tolerance_kind  TEXT    NOT NULL CHECK (tolerance_kind IN ('relative', 'absolute')),
    passed          INTEGER NOT NULL CHECK (passed IN (0, 1)),
    run_id          TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((param = 'log_lik') = (tolerance_kind = 'absolute')),
    CHECK (difference = estimate - published),
    CHECK (passed = (abs(difference) <= CASE tolerance_kind
                                        WHEN 'relative' THEN tolerance * abs(published)
                                        ELSE tolerance END)),
    PRIMARY KEY (fit_id, param)
) STRICT;

CREATE TABLE gate_attempt (
    attempt_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT    NOT NULL UNIQUE REFERENCES run (run_id),
    git_commit        TEXT    NOT NULL CHECK (length(git_commit) = 40 AND git_commit NOT GLOB '*[^0-9a-f]*'),
    code_sha256       TEXT    NOT NULL CHECK (length(code_sha256) = 64 AND code_sha256 NOT GLOB '*[^0-9a-f]*'),
    relevant_sha256   TEXT    NOT NULL CHECK (length(relevant_sha256) = 64 AND relevant_sha256 NOT GLOB '*[^0-9a-f]*'),
    published_sha256  TEXT    NOT NULL CHECK (length(published_sha256) = 64 AND published_sha256 NOT GLOB '*[^0-9a-f]*'),
    btydplus_sha256   TEXT    NOT NULL CHECK (length(btydplus_sha256) = 64 AND btydplus_sha256 NOT GLOB '*[^0-9a-f]*'),
    stage1_run_id     TEXT    NOT NULL CHECK (length(stage1_run_id) = 32 AND stage1_run_id NOT GLOB '*[^0-9a-f]*'),
    input_sha256      TEXT    NOT NULL CHECK (length(input_sha256) = 64 AND input_sha256 NOT GLOB '*[^0-9a-f]*'),
    libs              TEXT    NOT NULL
) STRICT;

CREATE TABLE gate_pass (
    attempt_id  INTEGER PRIMARY KEY REFERENCES gate_attempt (attempt_id),
    created_at  TEXT    NOT NULL
) STRICT;

-- The tables of S2.2 to S2.6 (decisions T1 to T11 of the Stage 2 defense tables). None links
-- to split (decision 9 of S2.1c). Rows that hold anything dated after the reporting cutoff
-- wait for the freeze row (Rule S; SPEC 4.5, 4.6, 4.8; R2).

-- Basis: D2.3; SPEC 4.3 step 3; T1. The readable copy of the MBG/NBD decision.
CREATE TABLE model_trigger (
    run_id      TEXT    NOT NULL REFERENCES run (run_id),
    dataset_id  TEXT    NOT NULL REFERENCES dataset (dataset_id),
    model       TEXT    NOT NULL CHECK (model = 'mbg_nbd'),
    share_x0    REAL    NOT NULL CHECK (share_x0 BETWEEN 0.0 AND 1.0),
    threshold   REAL    NOT NULL CHECK (threshold BETWEEN 0.0 AND 1.0),
    enabled     INTEGER NOT NULL CHECK (enabled IN (0, 1)),
    CHECK (enabled = (share_x0 > threshold)),   -- D2.3: strictly above the threshold
    PRIMARY KEY (run_id, model)
) STRICT;

-- Basis: D2.4; T2. One verdict per run and split, or a reason when r is undefined.
CREATE TABLE independence_check (
    check_id     INTEGER PRIMARY KEY,
    split_id     TEXT    NOT NULL CHECK (split_id IN ('selection', 'reporting')),
    n_customers  INTEGER NOT NULL CHECK (n_customers >= 0),
    pearson_r    REAL    CHECK (pearson_r BETWEEN -1.0 AND 1.0),
    ci_low       REAL    CHECK (ci_low BETWEEN -1.0 AND 1.0),
    ci_high      REAL    CHECK (ci_high BETWEEN -1.0 AND 1.0),
    passed       INTEGER CHECK (passed IN (0, 1)),
    reason       TEXT    CHECK (length(reason) > 0),
    run_id       TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((passed IS NULL) = (pearson_r IS NULL)),
    CHECK (passed IS NOT NULL OR reason IS NOT NULL),
    CHECK ((ci_low IS NULL) = (ci_high IS NULL)),
    CHECK (ci_low IS NULL OR pearson_r IS NOT NULL),
    CHECK (ci_low <= ci_high),
    UNIQUE (run_id, split_id)
) STRICT;

-- Basis: 3.2.13; Table 3.12; SPEC 4.8 step 6; T2.24; T4. Keyed by fit, customer and horizon.
CREATE TABLE forecast (
    forecast_id         INTEGER PRIMARY KEY,
    fit_id              INTEGER NOT NULL REFERENCES model_fit (fit_id),
    monetary_fit_id     INTEGER REFERENCES model_fit (fit_id),
    split_id            TEXT    NOT NULL CHECK (split_id IN ('selection', 'reporting', 'full')),
    customer_key        TEXT    NOT NULL
                        CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    label               TEXT    NOT NULL
                        CHECK (label IN ('validated_calibration', 'deployment_unvalidated')),
    horizon             TEXT    NOT NULL
                        CHECK (horizon IN ('holdout', '30_days', '90_days', '12_months')),
    horizon_weeks       REAL    NOT NULL CHECK (horizon_weeks > 0),
    expected_txn        REAL    NOT NULL CHECK (expected_txn >= 0),
    p_alive             REAL    NOT NULL CHECK (p_alive BETWEEN 0.0 AND 1.0),
    expected_spend_amt  REAL    CHECK (expected_spend_amt >= 0),
    clv_amt             REAL,
    clv_hdi_low_amt     REAL,
    clv_hdi_high_amt    REAL,
    run_id              TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((label = 'deployment_unvalidated') = (split_id = 'full')),
    CHECK (label = 'deployment_unvalidated' OR horizon IN ('holdout', '12_months')),
    CHECK (label = 'validated_calibration' OR horizon <> 'holdout'),
    CHECK ((expected_spend_amt IS NULL AND clv_amt IS NULL) OR monetary_fit_id IS NOT NULL),
    CHECK ((clv_hdi_low_amt IS NULL) = (clv_hdi_high_amt IS NULL)),
    CHECK (clv_hdi_low_amt IS NULL OR clv_amt IS NOT NULL),
    CHECK (clv_hdi_low_amt <= clv_hdi_high_amt),
    UNIQUE (fit_id, customer_key, horizon)
) STRICT;

-- Basis: Table 3.12; SPEC 4.5; Rule S; T2.13, T2.17; T5, T6. A rerun adds rows.
CREATE TABLE validation_metric (
    metric_id       INTEGER PRIMARY KEY,
    split_id        TEXT    NOT NULL CHECK (split_id IN ('selection', 'reporting')),
    predictor       TEXT    NOT NULL
                    CHECK (predictor IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd', 'persistence')),
    fit_id          INTEGER REFERENCES model_fit (fit_id),
    mae             REAL    NOT NULL CHECK (mae >= 0),
    rmse            REAL    NOT NULL CHECK (rmse >= 0),
    spearman        REAL    CHECK (spearman BETWEEN -1.0 AND 1.0),
    n_scored        INTEGER NOT NULL CHECK (n_scored >= 0),
    n_new_excluded  INTEGER NOT NULL CHECK (n_new_excluded >= 0),
    run_id          TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((predictor = 'persistence') = (fit_id IS NULL)),
    CHECK (rmse - mae >= -1e-9),   -- RMSE is never below MAE (T2.13)
    UNIQUE (run_id, split_id, predictor)
) STRICT;

-- Basis: Table 3.12; SPEC 4.5; Rule S; D2.6; T2.17; T5, T6. The hiatus row has months, a
-- model row a threshold.
CREATE TABLE classification_metric (
    metric_id       INTEGER PRIMARY KEY,
    split_id        TEXT    NOT NULL CHECK (split_id IN ('selection', 'reporting')),
    predictor       TEXT    NOT NULL
                    CHECK (predictor IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd', 'hiatus')),
    fit_id          INTEGER REFERENCES model_fit (fit_id),
    threshold       REAL    CHECK (threshold > 0.0 AND threshold < 1.0),
    hiatus_months   INTEGER CHECK (hiatus_months > 0),
    tp              INTEGER NOT NULL CHECK (tp >= 0),
    fp              INTEGER NOT NULL CHECK (fp >= 0),
    tn              INTEGER NOT NULL CHECK (tn >= 0),
    fn              INTEGER NOT NULL CHECK (fn >= 0),
    n_scored        INTEGER NOT NULL CHECK (n_scored >= 0),
    n_new_excluded  INTEGER NOT NULL CHECK (n_new_excluded >= 0),
    run_id          TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((predictor = 'hiatus') = (fit_id IS NULL)),
    CHECK ((predictor = 'hiatus') = (hiatus_months IS NOT NULL)),
    CHECK ((predictor = 'hiatus') = (threshold IS NULL)),
    CHECK (tp + fp + tn + fn = n_scored),
    UNIQUE (run_id, split_id, predictor)
) STRICT;

-- Basis: SPEC 4.5; Rule S; T2.16; H-23; C-25; T7. One row per dataset, written once. The
-- long tier names its selected fit, on the selection split. The short tier names none: it
-- freezes its candidates and the rule, and freeze_choice records the choice (H-23).
CREATE TABLE freeze (
    dataset_id         TEXT    PRIMARY KEY REFERENCES dataset (dataset_id),
    tier               TEXT    NOT NULL CHECK (tier IN ('long', 'short')),
    selected_on        TEXT    NOT NULL CHECK (selected_on IN ('selection', 'reporting')),
    selected_model     TEXT    CHECK (selected_model IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd')),
    selected_fit_id    INTEGER REFERENCES model_fit (fit_id),
    flagged_same_data  INTEGER NOT NULL CHECK (flagged_same_data IN (0, 1)),
    evidence           TEXT    NOT NULL CHECK (json_valid(evidence)),
    rule               TEXT    NOT NULL CHECK (length(rule) > 0),
    git_commit         TEXT    NOT NULL CHECK (length(git_commit) = 40 AND git_commit NOT GLOB '*[^0-9a-f]*'),
    created_at         TEXT    NOT NULL
                       CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    run_id             TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((tier = 'long') = (selected_on = 'selection')),
    CHECK (flagged_same_data = (tier = 'short')),
    CHECK ((selected_model IS NULL) = (selected_fit_id IS NULL)),
    CHECK ((tier = 'short') = (selected_fit_id IS NULL)),   -- the short tier chooses later (H-23)
    CHECK (json_type(evidence, '$.candidates') = 'array'
           AND json_array_length(evidence, '$.candidates') > 0)
) STRICT;

-- Basis: 3.2.6; SPEC 4.5; Rule S; T2.16; H-23; C-37; T11. The short tier's choice: the frozen
-- rule applied to the frozen candidates after the sealed reporting holdout opens. One row per
-- dataset, written once.
CREATE TABLE freeze_choice (
    dataset_id       TEXT    PRIMARY KEY REFERENCES freeze (dataset_id),
    selected_model   TEXT    NOT NULL CHECK (selected_model IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd')),
    selected_fit_id  INTEGER NOT NULL REFERENCES model_fit (fit_id),
    metric_id        INTEGER NOT NULL REFERENCES validation_metric (metric_id),
    created_at       TEXT    NOT NULL
                     CHECK (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    run_id           TEXT    NOT NULL REFERENCES run (run_id)
) STRICT;

-- Basis: Table 3.12; SPEC 4.7 steps 2 and 3; T8. Long tier only, after the freeze.
CREATE TABLE seasonality_gap (
    split_id   TEXT    NOT NULL CHECK (split_id IN ('adversarial', 'reporting')),
    month      TEXT    NOT NULL CHECK (month = 'all' OR month GLOB '[0-9][0-9][0-9][0-9]-[0-1][0-9]'),
    fit_id     INTEGER NOT NULL REFERENCES model_fit (fit_id),
    actual     INTEGER NOT NULL CHECK (actual >= 0),
    expected   REAL    NOT NULL CHECK (expected > 0),
    ratio      REAL    NOT NULL CHECK (ratio >= 0),
    gap        REAL,
    run_id     TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((split_id = 'reporting') = (month = 'all')),
    CHECK ((month = 'all') = (gap IS NULL)),
    CHECK (abs(ratio - actual / expected) <= 1e-9 * (1.0 + ratio)),
    PRIMARY KEY (run_id, split_id, month)
) STRICT;

-- Basis: R1, R2; D1.6; SD-99; T9. The checks of customer_full in stage1.sql, for the
-- columns it copies; rows only after the freeze.
CREATE TABLE customer_full_features (
    customer_key    TEXT    PRIMARY KEY
                    CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    x               INTEGER NOT NULL CHECK (x >= 0),
    recency_conv    REAL    NOT NULL CHECK (recency_conv >= 0),
    frequency_conv  INTEGER NOT NULL CHECK (frequency_conv = x + 1),
    monetary_conv   REAL    NOT NULL CHECK (monetary_conv >= 0),
    run_id          TEXT    NOT NULL REFERENCES run (run_id)
) STRICT;

-- The rules of a new row. Gate rows are append-only: INSERT OR REPLACE passes the edit and
-- delete triggers below, so the first rule of each table refuses a row that would take the
-- place of another.

CREATE TRIGGER model_fit_new_row
BEFORE INSERT ON model_fit
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM model_fit WHERE fit_id = NEW.fit_id AND label = 'gate')
        THEN RAISE(ABORT, 'model_fit: the fits of the gate are append-only')
        WHEN EXISTS (SELECT 1 FROM model_fit WHERE fit_id = NEW.fit_id)
        THEN RAISE(ABORT, 'model_fit is append-only (T5)')
        WHEN NEW.label = 'gate' AND (SELECT role FROM dataset) IS NOT 'gate'
        THEN RAISE(ABORT, 'model_fit: label gate is allowed only in the gate dataset')
        WHEN NEW.label = 'deployment_unvalidated' AND NOT EXISTS (SELECT 1 FROM freeze)
        THEN RAISE(ABORT, 'model_fit: a deployment fit needs the freeze row (T2.24)')
        WHEN NEW.label = 'deployment_unvalidated' AND NEW.split_id IS NOT 'full'
        THEN RAISE(ABORT, 'model_fit: a deployment fit is on customer_full, split full (T2.24)')
        WHEN NEW.label = 'deployment_unvalidated' AND NEW.model <> 'gamma_gamma'
         AND NEW.model IS NOT (SELECT coalesce(f.selected_model, c.selected_model)
                               FROM freeze f
                               LEFT JOIN freeze_choice c ON c.dataset_id = f.dataset_id)
        THEN RAISE(ABORT, 'model_fit: a deployment fit is of the frozen family or Gamma-Gamma (T2.24, T11)')
    END;
END;

CREATE TRIGGER model_param_new_row
BEFORE INSERT ON model_param
WHEN EXISTS (SELECT 1 FROM model_param
             WHERE fit_id = NEW.fit_id AND param = NEW.param)
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM model_fit WHERE fit_id = NEW.fit_id AND label = 'gate')
        THEN RAISE(ABORT, 'model_param: the fits of the gate are append-only')
        ELSE RAISE(ABORT, 'model_param is append-only (T5)')
    END;
END;

CREATE TRIGGER gate_check_new_row
BEFORE INSERT ON gate_check
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM gate_check WHERE fit_id = NEW.fit_id AND param = NEW.param)
        THEN RAISE(ABORT, 'gate_check is append-only')
        WHEN (SELECT role FROM dataset) IS NOT 'gate'
        THEN RAISE(ABORT, 'gate_check: rows are allowed only in the gate dataset')
    END;
END;

CREATE TRIGGER gate_attempt_new_row
BEFORE INSERT ON gate_attempt
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM gate_attempt
                     WHERE attempt_id = NEW.attempt_id OR run_id = NEW.run_id)
        THEN RAISE(ABORT, 'gate_attempt is append-only')
        WHEN (SELECT role FROM dataset) IS NOT 'gate'
        THEN RAISE(ABORT, 'gate_attempt: rows are allowed only in the gate dataset')
        WHEN NOT EXISTS (SELECT 1 FROM run
                         WHERE run_id = NEW.run_id AND stage = 2 AND step = 'gate'
                           AND status = 'running' AND git_dirty = 0
                           AND git_commit = NEW.git_commit)
        THEN RAISE(ABORT, 'gate_attempt: needs its own running gate run of committed code')
    END;
END;

CREATE TRIGGER gate_attempt_is_newest
AFTER INSERT ON gate_attempt
WHEN NEW.attempt_id <> (SELECT max(attempt_id) FROM gate_attempt)
BEGIN
    SELECT RAISE(ABORT, 'gate_attempt: a new attempt is the newest one');
END;

CREATE TRIGGER gate_pass_new_row
BEFORE INSERT ON gate_pass
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM gate_pass WHERE attempt_id = NEW.attempt_id)
        THEN RAISE(ABORT, 'gate_pass is append-only')
        WHEN NEW.attempt_id IS NOT (SELECT max(attempt_id) FROM gate_attempt)
        THEN RAISE(ABORT, 'gate_pass: only the newest attempt can receive a pass')
        WHEN NOT EXISTS (SELECT 1 FROM gate_attempt a JOIN run r ON r.run_id = a.run_id
                         WHERE a.attempt_id = NEW.attempt_id AND r.status = 'running'
                           AND r.git_dirty = 0 AND r.git_commit = a.git_commit)
        THEN RAISE(ABORT, 'gate_pass: needs a running gate run of committed code')
        WHEN (SELECT count(*) FROM gate_check c JOIN gate_attempt a ON a.run_id = c.run_id
              WHERE a.attempt_id = NEW.attempt_id) <> 30
          OR (SELECT count(*)
              FROM gate_check c
              JOIN model_fit f ON f.fit_id = c.fit_id
              JOIN gate_attempt a ON a.run_id = c.run_id AND a.run_id = f.run_id
              WHERE a.attempt_id = NEW.attempt_id AND c.passed = 1 AND f.label = 'gate'
                AND f.method IN ('map', 'mle', 'btydplus')
                AND ((f.model = 'pareto_nbd' AND c.param IN ('r', 'alpha', 's', 'beta', 'log_lik'))
                  OR (f.model = 'bg_nbd' AND c.param IN ('r', 'alpha', 'a', 'b', 'log_lik')))
             ) <> 30
          OR (SELECT count(DISTINCT f.model || ' ' || f.method)
              FROM gate_check c
              JOIN model_fit f ON f.fit_id = c.fit_id
              JOIN gate_attempt a ON a.run_id = c.run_id
              WHERE a.attempt_id = NEW.attempt_id) <> 6
          OR (SELECT count(DISTINCT c.fit_id)
              FROM gate_check c JOIN gate_attempt a ON a.run_id = c.run_id
              WHERE a.attempt_id = NEW.attempt_id) <> 6
        THEN RAISE(ABORT, 'gate_pass: needs the 30 passed rows of its own run')
        WHEN EXISTS (SELECT 1
                     FROM gate_check c
                     JOIN model_fit f ON f.fit_id = c.fit_id
                     JOIN gate_attempt a ON a.run_id = c.run_id
                     WHERE a.attempt_id = NEW.attempt_id
                       AND f.method IN ('map', 'mle') AND f.converged <> 1)
        THEN RAISE(ABORT, 'gate_pass: every Python fit of its run must converge')
    END;
END;

-- No edit and no delete.

CREATE TRIGGER gate_check_no_update
BEFORE UPDATE ON gate_check
BEGIN
    SELECT RAISE(ABORT, 'gate_check is append-only');
END;

CREATE TRIGGER gate_check_no_delete
BEFORE DELETE ON gate_check
BEGIN
    SELECT RAISE(ABORT, 'gate_check is append-only');
END;

CREATE TRIGGER gate_attempt_no_update
BEFORE UPDATE ON gate_attempt
BEGIN
    SELECT RAISE(ABORT, 'gate_attempt is append-only');
END;

CREATE TRIGGER gate_attempt_no_delete
BEFORE DELETE ON gate_attempt
BEGIN
    SELECT RAISE(ABORT, 'gate_attempt is append-only');
END;

CREATE TRIGGER gate_pass_no_update
BEFORE UPDATE ON gate_pass
BEGIN
    SELECT RAISE(ABORT, 'gate_pass is append-only');
END;

CREATE TRIGGER gate_pass_no_delete
BEFORE DELETE ON gate_pass
BEGIN
    SELECT RAISE(ABORT, 'gate_pass is append-only');
END;

CREATE TRIGGER model_fit_gate_no_update
BEFORE UPDATE ON model_fit
WHEN NEW.label = 'gate'
  OR EXISTS (SELECT 1 FROM model_fit WHERE fit_id IN (OLD.fit_id, NEW.fit_id) AND label = 'gate')
BEGIN
    SELECT RAISE(ABORT, 'model_fit: the fits of the gate are append-only');
END;

CREATE TRIGGER model_fit_gate_no_delete
BEFORE DELETE ON model_fit
WHEN OLD.label = 'gate'
BEGIN
    SELECT RAISE(ABORT, 'model_fit: the fits of the gate are append-only');
END;

CREATE TRIGGER model_param_gate_no_update
BEFORE UPDATE ON model_param
WHEN EXISTS (SELECT 1 FROM model_fit
             WHERE fit_id IN (OLD.fit_id, NEW.fit_id) AND label = 'gate')
BEGIN
    SELECT RAISE(ABORT, 'model_param: the fits of the gate are append-only');
END;

CREATE TRIGGER model_param_gate_no_delete
BEFORE DELETE ON model_param
WHEN EXISTS (SELECT 1 FROM model_fit WHERE fit_id = OLD.fit_id AND label = 'gate')
BEGIN
    SELECT RAISE(ABORT, 'model_param: the fits of the gate are append-only');
END;

-- The freeze (SPEC 4.5; T2.16, T2.17): one row per dataset, written once, never changed. Every
-- candidate in its evidence is a research fit on the split named in selected_on, with its
-- fit_id and converged flag. A converged long-tier candidate also names its selection metric,
-- with the same MAE and RMSE, and the selected fit has the lowest MAE (RMSE breaks an exact
-- tie). A short-tier candidate carries no score, as none exists before the freeze (T6, T7).

CREATE TRIGGER freeze_new_row
BEFORE INSERT ON freeze
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM freeze)
        THEN RAISE(ABORT, 'freeze: a dataset has one freeze row, written once')
        WHEN NEW.dataset_id IS NOT (SELECT dataset_id FROM dataset)
          OR NEW.tier IS NOT (SELECT tier FROM dataset)
        THEN RAISE(ABORT, 'freeze: the row must name this dataset and its tier')
        WHEN EXISTS (SELECT 1 FROM json_each(NEW.evidence, '$.candidates') j
                     WHERE NOT EXISTS (SELECT 1 FROM model_fit
                                       WHERE fit_id = json_extract(j.value, '$.fit_id')
                                         AND label = 'research' AND split_id = NEW.selected_on))
        THEN RAISE(ABORT, 'freeze: every candidate must be a research fit on the split named in selected_on (T7)')
        WHEN (SELECT count(*) FROM json_each(NEW.evidence, '$.candidates'))
          <> (SELECT count(DISTINCT m.model) FROM json_each(NEW.evidence, '$.candidates') j
              JOIN model_fit m ON m.fit_id = json_extract(j.value, '$.fit_id'))
        THEN RAISE(ABORT, 'freeze: each candidate must be a different model (T7)')
        WHEN EXISTS (SELECT 1 FROM json_each(NEW.evidence, '$.candidates') j
                     JOIN model_fit m ON m.fit_id = json_extract(j.value, '$.fit_id')
                     WHERE json_type(j.value, '$.converged') IS NOT 'integer'
                        OR json_extract(j.value, '$.converged') IS NOT m.converged)
        THEN RAISE(ABORT, 'freeze: each candidate must carry the convergence of its fit (T7)')
        WHEN NEW.tier = 'short'
         AND EXISTS (SELECT 1 FROM json_each(NEW.evidence, '$.candidates') j
                     WHERE json_type(j.value, '$.metric_id') IS NOT NULL
                        OR json_type(j.value, '$.mae') IS NOT NULL
                        OR json_type(j.value, '$.rmse') IS NOT NULL)
        THEN RAISE(ABORT, 'freeze: a short-tier candidate carries no score before the freeze (T6, T7)')
        WHEN NEW.tier = 'long'
         AND EXISTS (SELECT 1 FROM json_each(NEW.evidence, '$.candidates') j
                     WHERE json_extract(j.value, '$.converged') = 1
                       AND NOT EXISTS (SELECT 1 FROM validation_metric v
                                       WHERE v.metric_id = json_extract(j.value, '$.metric_id')
                                         AND v.split_id = 'selection'
                                         AND v.fit_id = json_extract(j.value, '$.fit_id')
                                         AND abs(v.mae - json_extract(j.value, '$.mae')) <= 1e-9
                                         AND abs(v.rmse - json_extract(j.value, '$.rmse')) <= 1e-9))
        THEN RAISE(ABORT, 'freeze: each converged long-tier candidate must name its selection metric, with its MAE and RMSE (T7)')
        WHEN NEW.tier = 'long'
         AND (SELECT count(DISTINCT v.run_id) FROM json_each(NEW.evidence, '$.candidates') j
              JOIN validation_metric v ON v.metric_id = json_extract(j.value, '$.metric_id')) > 1
        THEN RAISE(ABORT, 'freeze: the metrics of the candidates must come from one run (T5, T7)')
        WHEN NEW.selected_fit_id IS NOT NULL
         AND NOT EXISTS (SELECT 1 FROM json_each(NEW.evidence, '$.candidates') j
                         WHERE json_extract(j.value, '$.fit_id') = NEW.selected_fit_id)
        THEN RAISE(ABORT, 'freeze: the selected fit must be one of the candidates (T7)')
        WHEN NEW.selected_fit_id IS NOT NULL
         AND NOT EXISTS (SELECT 1 FROM model_fit
                         WHERE fit_id = NEW.selected_fit_id AND label = 'research'
                           AND converged = 1 AND model = NEW.selected_model
                           AND split_id = NEW.selected_on)
        THEN RAISE(ABORT, 'freeze: the selected fit must be a converged research fit of the selected model on the split named in selected_on (T7)')
        WHEN NEW.tier = 'long'
         AND EXISTS (SELECT 1 FROM json_each(NEW.evidence, '$.candidates') j
                     JOIN json_each(NEW.evidence, '$.candidates') s
                       ON json_extract(s.value, '$.fit_id') = NEW.selected_fit_id
                     JOIN validation_metric v ON v.metric_id = json_extract(j.value, '$.metric_id')
                     JOIN validation_metric c ON c.metric_id = json_extract(s.value, '$.metric_id')
                     WHERE json_extract(j.value, '$.converged') = 1
                       AND (v.mae < c.mae - 1e-9
                            OR (abs(v.mae - c.mae) <= 1e-9 AND v.rmse < c.rmse - 1e-9)))
        THEN RAISE(ABORT, 'freeze: another candidate has a lower MAE, or the same MAE and a lower RMSE (3.2.6)')
        WHEN NOT EXISTS (SELECT 1 FROM run
                         WHERE run_id = NEW.run_id AND stage = 2 AND status = 'running'
                           AND git_dirty = 0 AND git_commit = NEW.git_commit)
        THEN RAISE(ABORT, 'freeze: needs its own running Stage 2 run of committed code')
    END;
END;

CREATE TRIGGER freeze_no_update
BEFORE UPDATE ON freeze
BEGIN
    SELECT RAISE(ABORT, 'freeze: the row cannot be changed');
END;

CREATE TRIGGER freeze_no_delete
BEFORE DELETE ON freeze
BEGIN
    SELECT RAISE(ABORT, 'freeze: the row cannot be deleted');
END;

-- The short tier's choice (H-23; T11): the lowest MAE among the converged candidates of the
-- freeze row, scored at the reporting origin, with both baselines, in the run that writes the
-- choice; that run uses the commit recorded in the freeze row. An exact tie (to 1e-9) goes to
-- the lower RMSE, and a remaining tie follows D2.9 in the code (T2.16).

CREATE TRIGGER freeze_choice_new_row
BEFORE INSERT ON freeze_choice
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM freeze_choice)
        THEN RAISE(ABORT, 'freeze_choice: a dataset has one choice, written once')
        WHEN NOT EXISTS (SELECT 1 FROM freeze WHERE dataset_id = NEW.dataset_id AND tier = 'short')
        THEN RAISE(ABORT, 'freeze_choice: needs the short-tier freeze row of this dataset (H-23)')
        WHEN NOT EXISTS (SELECT 1 FROM run
                         WHERE run_id = NEW.run_id AND stage = 2 AND status = 'running'
                           AND git_dirty = 0 AND git_commit = (SELECT git_commit FROM freeze))
        THEN RAISE(ABORT, 'freeze_choice: needs its own running Stage 2 run of the commit in the freeze row (T11)')
        WHEN NOT EXISTS (SELECT 1 FROM validation_metric
                         WHERE run_id = NEW.run_id AND split_id = 'reporting'
                           AND predictor = 'persistence')
          OR NOT EXISTS (SELECT 1 FROM classification_metric
                         WHERE run_id = NEW.run_id AND split_id = 'reporting'
                           AND predictor = 'hiatus')
        THEN RAISE(ABORT, 'freeze_choice: needs both baselines scored at the reporting origin in its run (H-23)')
        WHEN NOT EXISTS (SELECT 1 FROM freeze f, json_each(f.evidence, '$.candidates') j
                         JOIN model_fit m ON m.fit_id = json_extract(j.value, '$.fit_id')
                         WHERE m.fit_id = NEW.selected_fit_id AND m.model = NEW.selected_model
                           AND m.converged = 1)
        THEN RAISE(ABORT, 'freeze_choice: the selected fit must be a converged candidate of the freeze row (T11)')
        WHEN NOT EXISTS (SELECT 1 FROM validation_metric
                         WHERE metric_id = NEW.metric_id AND split_id = 'reporting'
                           AND fit_id = NEW.selected_fit_id AND run_id = NEW.run_id)
        THEN RAISE(ABORT, 'freeze_choice: needs the reporting metric of the selected fit from its own run (T11)')
        WHEN EXISTS (SELECT 1 FROM freeze f, json_each(f.evidence, '$.candidates') j
                     JOIN model_fit m ON m.fit_id = json_extract(j.value, '$.fit_id')
                     WHERE m.converged = 1
                       AND NOT EXISTS (SELECT 1 FROM validation_metric v
                                       WHERE v.fit_id = m.fit_id AND v.split_id = 'reporting'
                                         AND v.run_id = NEW.run_id))
        THEN RAISE(ABORT, 'freeze_choice: every converged candidate needs its reporting metric in this run (T11)')
        WHEN EXISTS (SELECT 1 FROM freeze f, json_each(f.evidence, '$.candidates') j
                     JOIN model_fit m ON m.fit_id = json_extract(j.value, '$.fit_id')
                     JOIN validation_metric v ON v.fit_id = m.fit_id AND v.split_id = 'reporting'
                                             AND v.run_id = NEW.run_id
                     JOIN validation_metric c ON c.metric_id = NEW.metric_id
                     WHERE m.converged = 1
                       AND (v.mae < c.mae - 1e-9
                            OR (abs(v.mae - c.mae) <= 1e-9 AND v.rmse < c.rmse - 1e-9)))
        THEN RAISE(ABORT, 'freeze_choice: another candidate has a lower MAE, or the same MAE and a lower RMSE (3.2.6)')
    END;
END;

CREATE TRIGGER freeze_choice_no_update
BEFORE UPDATE ON freeze_choice
BEGIN
    SELECT RAISE(ABORT, 'freeze_choice: the row cannot be changed');
END;

CREATE TRIGGER freeze_choice_no_delete
BEFORE DELETE ON freeze_choice
BEGIN
    SELECT RAISE(ABORT, 'freeze_choice: the row cannot be deleted');
END;

-- The tables of a run are append-only (T5): a rerun adds rows under its own run_id, so no row
-- is edited, deleted or replaced, and a check made on insert still holds later (T6, T2.16).
-- INSERT OR REPLACE passes the edit and delete triggers, so the first trigger of each table
-- refuses a row that would take the place of another. customer_full_features stays open: an
-- S2.6 rerun replaces it, and its zero rule covers updates (T9).

CREATE TRIGGER model_fit_no_update
BEFORE UPDATE ON model_fit
WHEN OLD.label <> 'gate' AND NEW.label <> 'gate'
BEGIN
    SELECT RAISE(ABORT, 'model_fit is append-only (T5)');
END;

CREATE TRIGGER model_fit_no_delete
BEFORE DELETE ON model_fit
WHEN OLD.label <> 'gate'
BEGIN
    SELECT RAISE(ABORT, 'model_fit is append-only (T5)');
END;

CREATE TRIGGER model_param_no_update
BEFORE UPDATE ON model_param
WHEN NOT EXISTS (SELECT 1 FROM model_fit
                 WHERE fit_id IN (OLD.fit_id, NEW.fit_id) AND label = 'gate')
BEGIN
    SELECT RAISE(ABORT, 'model_param is append-only (T5)');
END;

CREATE TRIGGER model_param_no_delete
BEFORE DELETE ON model_param
WHEN NOT EXISTS (SELECT 1 FROM model_fit WHERE fit_id = OLD.fit_id AND label = 'gate')
BEGIN
    SELECT RAISE(ABORT, 'model_param is append-only (T5)');
END;

CREATE TRIGGER validation_metric_new_row
BEFORE INSERT ON validation_metric
WHEN EXISTS (SELECT 1 FROM validation_metric
             WHERE metric_id = NEW.metric_id
                OR (run_id = NEW.run_id AND split_id = NEW.split_id AND predictor = NEW.predictor))
BEGIN
    SELECT RAISE(ABORT, 'validation_metric is append-only (T5)');
END;

CREATE TRIGGER validation_metric_no_update
BEFORE UPDATE ON validation_metric
BEGIN
    SELECT RAISE(ABORT, 'validation_metric is append-only (T5)');
END;

CREATE TRIGGER validation_metric_no_delete
BEFORE DELETE ON validation_metric
BEGIN
    SELECT RAISE(ABORT, 'validation_metric is append-only (T5)');
END;

CREATE TRIGGER classification_metric_new_row
BEFORE INSERT ON classification_metric
WHEN EXISTS (SELECT 1 FROM classification_metric
             WHERE metric_id = NEW.metric_id
                OR (run_id = NEW.run_id AND split_id = NEW.split_id AND predictor = NEW.predictor))
BEGIN
    SELECT RAISE(ABORT, 'classification_metric is append-only (T5)');
END;

CREATE TRIGGER classification_metric_no_update
BEFORE UPDATE ON classification_metric
BEGIN
    SELECT RAISE(ABORT, 'classification_metric is append-only (T5)');
END;

CREATE TRIGGER classification_metric_no_delete
BEFORE DELETE ON classification_metric
BEGIN
    SELECT RAISE(ABORT, 'classification_metric is append-only (T5)');
END;

CREATE TRIGGER forecast_new_row
BEFORE INSERT ON forecast
WHEN EXISTS (SELECT 1 FROM forecast
             WHERE forecast_id = NEW.forecast_id
                OR (fit_id = NEW.fit_id AND customer_key = NEW.customer_key
                    AND horizon = NEW.horizon))
BEGIN
    SELECT RAISE(ABORT, 'forecast is append-only (T5)');
END;

CREATE TRIGGER forecast_no_update
BEFORE UPDATE ON forecast
BEGIN
    SELECT RAISE(ABORT, 'forecast is append-only (T5)');
END;

CREATE TRIGGER forecast_no_delete
BEFORE DELETE ON forecast
BEGIN
    SELECT RAISE(ABORT, 'forecast is append-only (T5)');
END;

CREATE TRIGGER independence_check_new_row
BEFORE INSERT ON independence_check
WHEN EXISTS (SELECT 1 FROM independence_check
             WHERE check_id = NEW.check_id
                OR (run_id = NEW.run_id AND split_id = NEW.split_id))
BEGIN
    SELECT RAISE(ABORT, 'independence_check is append-only (T5)');
END;

CREATE TRIGGER independence_check_no_update
BEFORE UPDATE ON independence_check
BEGIN
    SELECT RAISE(ABORT, 'independence_check is append-only (T5)');
END;

CREATE TRIGGER independence_check_no_delete
BEFORE DELETE ON independence_check
BEGIN
    SELECT RAISE(ABORT, 'independence_check is append-only (T5)');
END;

CREATE TRIGGER model_trigger_new_row
BEFORE INSERT ON model_trigger
WHEN EXISTS (SELECT 1 FROM model_trigger
             WHERE (run_id = NEW.run_id AND model = NEW.model))
BEGIN
    SELECT RAISE(ABORT, 'model_trigger is append-only (T5)');
END;

CREATE TRIGGER model_trigger_no_update
BEFORE UPDATE ON model_trigger
BEGIN
    SELECT RAISE(ABORT, 'model_trigger is append-only (T5)');
END;

CREATE TRIGGER model_trigger_no_delete
BEFORE DELETE ON model_trigger
BEGIN
    SELECT RAISE(ABORT, 'model_trigger is append-only (T5)');
END;

CREATE TRIGGER seasonality_gap_new_row
BEFORE INSERT ON seasonality_gap
WHEN EXISTS (SELECT 1 FROM seasonality_gap
             WHERE (run_id = NEW.run_id AND split_id = NEW.split_id AND month = NEW.month))
BEGIN
    SELECT RAISE(ABORT, 'seasonality_gap is append-only (T5)');
END;

CREATE TRIGGER seasonality_gap_no_update
BEFORE UPDATE ON seasonality_gap
BEGIN
    SELECT RAISE(ABORT, 'seasonality_gap is append-only (T5)');
END;

CREATE TRIGGER seasonality_gap_no_delete
BEFORE DELETE ON seasonality_gap
BEGIN
    SELECT RAISE(ABORT, 'seasonality_gap is append-only (T5)');
END;

-- Rows that wait for the freeze. A reporting-origin metric of a long-tier or short-tier dataset
-- (T2.17; Rule S; T6), a deployment forecast (T2.24), a seasonality gap (SPEC 4.7) and the copy
-- of customer_full (R2). Both tiers have a sealed reporting holdout, so Rule S covers both.

CREATE TRIGGER validation_metric_reporting_after_freeze
BEFORE INSERT ON validation_metric
WHEN NEW.split_id = 'reporting' AND (SELECT tier FROM dataset) IN ('long', 'short')
 AND NOT EXISTS (SELECT 1 FROM freeze)
BEGIN
    SELECT RAISE(ABORT, 'validation_metric: a reporting metric needs the freeze row (T2.17, Rule S)');
END;

CREATE TRIGGER classification_metric_reporting_after_freeze
BEFORE INSERT ON classification_metric
WHEN NEW.split_id = 'reporting' AND (SELECT tier FROM dataset) IN ('long', 'short')
 AND NOT EXISTS (SELECT 1 FROM freeze)
BEGIN
    SELECT RAISE(ABORT, 'classification_metric: a reporting metric needs the freeze row (T2.17, Rule S)');
END;

CREATE TRIGGER forecast_deployment_after_freeze
BEFORE INSERT ON forecast
WHEN NEW.label = 'deployment_unvalidated' AND NOT EXISTS (SELECT 1 FROM freeze)
BEGIN
    SELECT RAISE(ABORT, 'forecast: a deployment forecast needs the freeze row (T2.24)');
END;

-- A model's metric is the score of its own fit: the predictor is the fit's model, and the fit
-- is a research fit of the metric's split, so the selection rules of T7 and T11 compare the
-- right scores (SPEC 4.4, 4.5; T5). AFTER, so the CHECKs report first.

CREATE TRIGGER validation_metric_fit_matches
AFTER INSERT ON validation_metric
WHEN NEW.fit_id IS NOT NULL
 AND NOT EXISTS (SELECT 1 FROM model_fit
                 WHERE fit_id = NEW.fit_id AND model = NEW.predictor
                   AND split_id = NEW.split_id AND label = 'research')
BEGIN
    SELECT RAISE(ABORT, 'validation_metric: the predictor must be the model of its fit, a research fit of the same split (T5)');
END;

CREATE TRIGGER classification_metric_fit_matches
AFTER INSERT ON classification_metric
WHEN NEW.fit_id IS NOT NULL
 AND NOT EXISTS (SELECT 1 FROM model_fit
                 WHERE fit_id = NEW.fit_id AND model = NEW.predictor
                   AND split_id = NEW.split_id AND label = 'research')
BEGIN
    SELECT RAISE(ABORT, 'classification_metric: the predictor must be the model of its fit, a research fit of the same split (T5)');
END;

-- A forecast comes from a transaction fit of its own split, a research fit for a validated
-- forecast and a deployment fit for a deployment one; its spend comes from the Gamma-Gamma fit
-- of the same split and label (SPEC 4.4, 4.8; T4). AFTER, so the CHECKs report first.

CREATE TRIGGER forecast_fit_matches
AFTER INSERT ON forecast
BEGIN
    SELECT CASE
        WHEN NOT EXISTS (SELECT 1 FROM model_fit
                         WHERE fit_id = NEW.fit_id AND model <> 'gamma_gamma'
                           AND split_id = NEW.split_id
                           AND label = CASE NEW.label WHEN 'deployment_unvalidated'
                                       THEN 'deployment_unvalidated' ELSE 'research' END)
        THEN RAISE(ABORT, 'forecast: the fit must be a transaction fit of the same split and label (T4)')
        WHEN NEW.monetary_fit_id IS NOT NULL
         AND NOT EXISTS (SELECT 1 FROM model_fit m JOIN model_fit t ON t.fit_id = NEW.fit_id
                         WHERE m.fit_id = NEW.monetary_fit_id AND m.model = 'gamma_gamma'
                           AND m.split_id = t.split_id AND m.label = t.label)
        THEN RAISE(ABORT, 'forecast: the spend must come from the Gamma-Gamma fit of the same split and label (T4)')
    END;
END;

CREATE TRIGGER seasonality_gap_after_freeze
BEFORE INSERT ON seasonality_gap
BEGIN
    SELECT CASE
        WHEN NOT EXISTS (SELECT 1 FROM freeze)
        THEN RAISE(ABORT, 'seasonality_gap: needs the freeze row (SPEC 4.7)')
        WHEN (SELECT tier FROM dataset) IS NOT 'long'
        THEN RAISE(ABORT, 'seasonality_gap: only a long-tier dataset has an adversarial split')
    END;
END;

CREATE TRIGGER customer_full_features_after_freeze
BEFORE INSERT ON customer_full_features
WHEN NOT EXISTS (SELECT 1 FROM freeze)
BEGIN
    SELECT RAISE(ABORT, 'customer_full_features: needs the freeze row (R2)');
END;

-- A zero monetary value is allowed only in the gate dataset (SD-99), as in customer_full.

CREATE TRIGGER customer_full_features_zero_only_gate_insert
BEFORE INSERT ON customer_full_features
WHEN NEW.monetary_conv = 0 AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'customer_full_features: a zero value is allowed only for role gate (SD-99)');
END;

CREATE TRIGGER customer_full_features_zero_only_gate_update
BEFORE UPDATE OF monetary_conv ON customer_full_features
WHEN NEW.monetary_conv = 0 AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'customer_full_features: a zero value is allowed only for role gate (SD-99)');
END;
