-- core/schema/stage2.sql
-- Stage 2 schema for one dataset. Applied to the main file, beside the Stage 1 schema.
-- Basis: 3.2.1.3, 3.2.12, Table 3.12, Table 3.13; D2.1, D2.12; decisions 8, 9, 10, 11, 15, 21
-- and 22 of S2.1c; group decisions G6 and G7.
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
    loglik       REAL    NOT NULL,
    n_customers  INTEGER NOT NULL CHECK (n_customers > 0),
    starts       TEXT    NOT NULL,
    artifact_id  INTEGER REFERENCES artifact (artifact_id),
    gate_run_id  TEXT    CHECK (length(gate_run_id) = 32 AND gate_run_id NOT GLOB '*[^0-9a-f]*'),
    run_id       TEXT    NOT NULL REFERENCES run (run_id),
    CHECK ((method = 'btydplus') = (converged IS NULL)),
    CHECK ((label = 'gate') = (gate_run_id IS NULL))   -- a research fit names the pass it used
) STRICT;

CREATE TABLE model_param (
    fit_id    INTEGER NOT NULL REFERENCES model_fit (fit_id),
    param     TEXT    NOT NULL CHECK (length(param) > 0),
    estimate  REAL    NOT NULL,
    sd        REAL    CHECK (sd >= 0),
    hdi_low   REAL,
    hdi_high  REAL,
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

-- The rules of a new row. Gate rows are append-only: INSERT OR REPLACE passes the edit and
-- delete triggers below, so the first rule of each table refuses a row that would take the
-- place of another.

CREATE TRIGGER model_fit_new_row
BEFORE INSERT ON model_fit
BEGIN
    SELECT CASE
        WHEN EXISTS (SELECT 1 FROM model_fit WHERE fit_id = NEW.fit_id AND label = 'gate')
        THEN RAISE(ABORT, 'model_fit: the fits of the gate are append-only')
        WHEN NEW.label = 'gate' AND (SELECT role FROM dataset) IS NOT 'gate'
        THEN RAISE(ABORT, 'model_fit: label gate is allowed only in the gate dataset')
    END;
END;

CREATE TRIGGER model_param_new_row
BEFORE INSERT ON model_param
WHEN EXISTS (SELECT 1 FROM model_param p JOIN model_fit f ON f.fit_id = p.fit_id
             WHERE p.fit_id = NEW.fit_id AND p.param = NEW.param AND f.label = 'gate')
BEGIN
    SELECT RAISE(ABORT, 'model_param: the fits of the gate are append-only');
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
