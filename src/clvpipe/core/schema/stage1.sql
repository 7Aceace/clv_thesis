-- core/schema/stage1.sql
-- Stage 1 schema for one dataset. Applied to the main file and the sealed file.
-- Basis: 3.2.12, Table 3.12, Table 3.13; D1.5, D1.6, D1.7, D1.15; SD-37, SD-66, SD-99, SD-103.
-- Money columns ending _minor, and line_item money columns, hold INTEGER minor units.
-- Money columns ending _amt hold currency units as REAL (model boundary).
-- Dates are TEXT YYYY-MM-DD; timestamps are naive local TEXT YYYY-MM-DDTHH:MM:SS.
-- value_minor of orders and holdout_orders, and v1_amt and monetary_conv of customer_calib
-- and customer_full, may be zero only in the gate dataset (SD-99): 3.2.1.3 keeps the
-- published CDNOW sample whole, and 3.2.3 keeps zero values out of every other dataset.

CREATE TABLE schema_version (
    stage       INTEGER PRIMARY KEY CHECK (stage BETWEEN 1 AND 4),
    sha256      TEXT    NOT NULL CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    applied_at  TEXT    NOT NULL
) STRICT;

CREATE TABLE dataset (
    dataset_id            TEXT    PRIMARY KEY
                          CHECK (dataset_id GLOB '[a-z]*' AND dataset_id NOT GLOB '*[^a-z0-9_]*'),
    file_kind             TEXT    NOT NULL CHECK (file_kind IN ('main', 'sealed')),
    role                  TEXT    NOT NULL
                          CHECK (role IN ('local', 'benchmark', 'comparison', 'gate', 'synthetic', 'benchmark_cut')),
    loader                TEXT    NOT NULL CHECK (loader IN ('shopee', 'online_retail_ii', 'pakistan', 'cdnow')),
    source                TEXT    NOT NULL,
    currency              TEXT    NOT NULL CHECK (length(currency) = 3),
    minor_unit_exp        INTEGER NOT NULL CHECK (minor_unit_exp BETWEEN 0 AND 3),
    timezone              TEXT    NOT NULL,
    coverage_basis        TEXT    NOT NULL CHECK (coverage_basis IN ('declared', 'observed', 'published')),
    coverage_start        TEXT    CHECK (coverage_start GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    coverage_end          TEXT    CHECK (coverage_end   GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    first_complete_month  TEXT    CHECK (first_complete_month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    last_complete_month   TEXT    CHECK (last_complete_month  GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    n_complete_months     INTEGER CHECK (n_complete_months >= 0),
    tier                  TEXT    CHECK (tier IN ('long', 'short', 'too_short', 'gate', 'none')),
    features_disabled     TEXT    NOT NULL DEFAULT '[]',
    created_at            TEXT    NOT NULL,
    CHECK (coverage_start <= coverage_end),
    CHECK ((coverage_start IS NULL) = (coverage_end IS NULL))   -- SD-37: unknown until S1.5
) STRICT;

CREATE TRIGGER dataset_one_row
BEFORE INSERT ON dataset
WHEN (SELECT count(*) FROM dataset) >= 1
BEGIN
    SELECT RAISE(ABORT, 'dataset table holds exactly one row per file');
END;

CREATE TRIGGER dataset_identity_fixed
BEFORE UPDATE OF dataset_id, file_kind, role ON dataset
BEGIN
    SELECT RAISE(ABORT, 'dataset identity is fixed once registered');
END;

CREATE TABLE run (
    run_id          TEXT    PRIMARY KEY CHECK (length(run_id) = 32 AND run_id NOT GLOB '*[^0-9a-f]*'),
    dataset_id      TEXT    NOT NULL REFERENCES dataset (dataset_id),
    stage           INTEGER NOT NULL CHECK (stage BETWEEN 1 AND 4),
    step            TEXT    NOT NULL,
    increment       TEXT    NOT NULL CHECK (increment GLOB 'S[1-4].[0-9]*'),
    status          TEXT    NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    git_commit      TEXT    NOT NULL CHECK (length(git_commit) = 40 AND git_commit NOT GLOB '*[^0-9a-f]*'),
    git_dirty       INTEGER NOT NULL CHECK (git_dirty IN (0, 1)),
    allow_dirty     INTEGER NOT NULL CHECK (allow_dirty IN (0, 1)),
    config_sha256   TEXT    NOT NULL CHECK (length(config_sha256) = 64 AND config_sha256 NOT GLOB '*[^0-9a-f]*'),
    seed            INTEGER NOT NULL CHECK (seed >= 0),
    lib_versions    TEXT    NOT NULL,
    started_at      TEXT    NOT NULL,
    finished_at     TEXT,
    error_class     TEXT,
    CHECK (git_dirty = 0 OR allow_dirty = 1),
    CHECK ((status = 'running') = (finished_at IS NULL)),
    CHECK (status = 'failed' OR error_class IS NULL)
) STRICT;

CREATE TABLE artifact (
    artifact_id  INTEGER PRIMARY KEY,
    run_id       TEXT    NOT NULL REFERENCES run (run_id),
    kind         TEXT    NOT NULL
                 CHECK (kind IN ('source_file', 'sealed_file', 'report_json', 'report_md',
                                 'model_file')),
    rel_path     TEXT    NOT NULL,
    size_bytes   INTEGER NOT NULL CHECK (size_bytes >= 0),
    sha256       TEXT    NOT NULL CHECK (length(sha256) = 64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    UNIQUE (run_id, rel_path)
) STRICT;

CREATE TABLE cleaning_ledger (
    run_id        TEXT    NOT NULL REFERENCES run (run_id),
    rule          TEXT    NOT NULL
                  CHECK (rule IN ('R1_unattributed', 'R2_status', 'R3_duplicate', 'R4_non_positive', 'R5_outside_months')),
    seq           INTEGER NOT NULL CHECK (seq BETWEEN 1 AND 5),
    rows_in       INTEGER NOT NULL CHECK (rows_in >= 0),
    rows_removed  INTEGER NOT NULL CHECK (rows_removed >= 0),
    rows_out      INTEGER NOT NULL CHECK (rows_out >= 0),
    CHECK (rows_out = rows_in - rows_removed),
    PRIMARY KEY (run_id, rule)
) STRICT;

CREATE TABLE order_header (
    order_id                TEXT    PRIMARY KEY CHECK (length(order_id) BETWEEN 1 AND 64),
    customer_key            TEXT    NOT NULL
                            CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    order_ts                TEXT    NOT NULL
                            CHECK (order_ts GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'),
    order_date              TEXT    NOT NULL CHECK (order_date = substr(order_ts, 1, 10)),
    n_lines                 INTEGER NOT NULL CHECK (n_lines >= 1),
    value_minor             INTEGER NOT NULL CHECK (value_minor > 0),
    platform_voucher_minor  INTEGER NOT NULL DEFAULT 0 CHECK (platform_voucher_minor >= 0),
    seller_voucher_minor    INTEGER NOT NULL DEFAULT 0 CHECK (seller_voucher_minor >= 0),
    bundle_discount_minor   INTEGER NOT NULL DEFAULT 0 CHECK (bundle_discount_minor >= 0),
    coin_cashback_minor     INTEGER NOT NULL DEFAULT 0 CHECK (coin_cashback_minor >= 0),
    card_discount_minor     INTEGER NOT NULL DEFAULT 0 CHECK (card_discount_minor >= 0),
    is_discounted           INTEGER NOT NULL CHECK (is_discounted IN (0, 1)),
    run_id                  TEXT    NOT NULL REFERENCES run (run_id),
    CHECK (is_discounted = (platform_voucher_minor + seller_voucher_minor + bundle_discount_minor
                            + coin_cashback_minor + card_discount_minor > 0))
) STRICT;

CREATE TABLE line_item (
    order_id                   TEXT    NOT NULL REFERENCES order_header (order_id) DEFERRABLE INITIALLY DEFERRED,
    line_no                    INTEGER NOT NULL CHECK (line_no >= 1),
    customer_key               TEXT    NOT NULL
                               CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    order_timestamp            TEXT    NOT NULL
                               CHECK (order_timestamp GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'),
    order_status               TEXT    NOT NULL CHECK (order_status = 'completed'),
    quantity                   INTEGER NOT NULL CHECK (quantity > 0),
    line_net_value             INTEGER NOT NULL CHECK (line_net_value > 0),
    sku_id                     TEXT,
    product_category           TEXT,
    returned_quantity          INTEGER CHECK (returned_quantity >= 0),
    platform_voucher_value     INTEGER CHECK (platform_voucher_value >= 0),
    seller_voucher_value       INTEGER CHECK (seller_voucher_value >= 0),
    bundle_discount_value      INTEGER CHECK (bundle_discount_value >= 0),
    coin_cashback_value        INTEGER CHECK (coin_cashback_value >= 0),
    card_discount_value        INTEGER CHECK (card_discount_value >= 0),
    delivery_province          TEXT,
    order_completed_timestamp  TEXT
                               CHECK (order_completed_timestamp IS NULL OR order_completed_timestamp GLOB
                                      '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'),
    run_id                     TEXT    NOT NULL REFERENCES run (run_id),
    PRIMARY KEY (order_id, line_no)
) STRICT;

CREATE TABLE orders (
    occasion_id             INTEGER PRIMARY KEY CHECK (occasion_id >= 1),
    customer_key            TEXT    NOT NULL
                            CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    occasion_date           TEXT    NOT NULL CHECK (occasion_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    value_minor             INTEGER NOT NULL CHECK (value_minor >= 0),
    n_orders                INTEGER NOT NULL CHECK (n_orders >= 1),
    n_orders_discounted     INTEGER NOT NULL CHECK (n_orders_discounted BETWEEN 0 AND n_orders),
    platform_voucher_minor  INTEGER NOT NULL DEFAULT 0 CHECK (platform_voucher_minor >= 0),
    seller_voucher_minor    INTEGER NOT NULL DEFAULT 0 CHECK (seller_voucher_minor >= 0),
    bundle_discount_minor   INTEGER NOT NULL DEFAULT 0 CHECK (bundle_discount_minor >= 0),
    coin_cashback_minor     INTEGER NOT NULL DEFAULT 0 CHECK (coin_cashback_minor >= 0),
    card_discount_minor     INTEGER NOT NULL DEFAULT 0 CHECK (card_discount_minor >= 0),
    run_id                  TEXT    NOT NULL REFERENCES run (run_id),
    UNIQUE (customer_key, occasion_date)
) STRICT;

CREATE TRIGGER orders_zero_only_gate_insert
BEFORE INSERT ON orders
WHEN NEW.value_minor = 0 AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'orders: a zero value is allowed only for role gate');
END;

CREATE TRIGGER orders_zero_only_gate_update
BEFORE UPDATE OF value_minor ON orders
WHEN NEW.value_minor = 0 AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'orders: a zero value is allowed only for role gate');
END;

CREATE TABLE holdout_orders (
    occasion_id             INTEGER PRIMARY KEY CHECK (occasion_id >= 1),
    customer_key            TEXT    NOT NULL
                            CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    occasion_date           TEXT    NOT NULL CHECK (occasion_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    value_minor             INTEGER NOT NULL CHECK (value_minor >= 0),
    n_orders                INTEGER NOT NULL CHECK (n_orders >= 1),
    n_orders_discounted     INTEGER NOT NULL CHECK (n_orders_discounted BETWEEN 0 AND n_orders),
    platform_voucher_minor  INTEGER NOT NULL DEFAULT 0 CHECK (platform_voucher_minor >= 0),
    seller_voucher_minor    INTEGER NOT NULL DEFAULT 0 CHECK (seller_voucher_minor >= 0),
    bundle_discount_minor   INTEGER NOT NULL DEFAULT 0 CHECK (bundle_discount_minor >= 0),
    coin_cashback_minor     INTEGER NOT NULL DEFAULT 0 CHECK (coin_cashback_minor >= 0),
    card_discount_minor     INTEGER NOT NULL DEFAULT 0 CHECK (card_discount_minor >= 0),
    run_id                  TEXT    NOT NULL REFERENCES run (run_id),
    UNIQUE (customer_key, occasion_date)
) STRICT;

CREATE TRIGGER holdout_orders_zero_only_gate_insert
BEFORE INSERT ON holdout_orders
WHEN NEW.value_minor = 0 AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'holdout_orders: a zero value is allowed only for role gate');
END;

CREATE TRIGGER holdout_orders_zero_only_gate_update
BEFORE UPDATE OF value_minor ON holdout_orders
WHEN NEW.value_minor = 0 AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'holdout_orders: a zero value is allowed only for role gate');
END;

CREATE TABLE split (
    split_id            TEXT    PRIMARY KEY CHECK (split_id IN ('selection', 'reporting', 'adversarial', 'gate')),
    tier                TEXT    NOT NULL CHECK (tier IN ('long', 'short', 'gate')),
    calib_start         TEXT    NOT NULL,
    calib_end           TEXT    NOT NULL,
    holdout_start       TEXT,
    holdout_end         TEXT,
    calib_months        INTEGER,
    holdout_months      INTEGER,
    calib_ref           TEXT    REFERENCES split (split_id),
    peak_window         TEXT    CHECK (peak_window GLOB '[0-1][0-9]-[0-1][0-9]'),
    peak_window_basis   TEXT,
    skipped             INTEGER NOT NULL DEFAULT 0 CHECK (skipped IN (0, 1)),
    skipped_reason      TEXT,
    n_customers_calib   INTEGER CHECK (n_customers_calib >= 0),
    n_new_in_holdout    INTEGER CHECK (n_new_in_holdout >= 0),
    share_x0            REAL    CHECK (share_x0 BETWEEN 0.0 AND 1.0),
    sealed_sha256       TEXT    CHECK (sealed_sha256 IS NULL
                                       OR (length(sealed_sha256) = 64 AND sealed_sha256 NOT GLOB '*[^0-9a-f]*')),
    run_id              TEXT    NOT NULL REFERENCES run (run_id),
    CHECK (calib_start <= calib_end),
    CHECK (split_id = 'gate' OR skipped = 1 OR (calib_months >= 12 AND holdout_months IN (2, 12))),
    CHECK (skipped = 1 OR holdout_start IS NOT NULL),
    CHECK (skipped = 0 OR (holdout_start IS NULL AND holdout_end IS NULL)),
    CHECK (holdout_start IS NULL OR calib_end < holdout_start),
    CHECK (holdout_start IS NULL OR holdout_start <= holdout_end),
    CHECK ((skipped = 1) = (skipped_reason IS NOT NULL)),
    CHECK (calib_ref IS NULL OR split_id = 'adversarial'),
    CHECK (sealed_sha256 IS NULL OR split_id IN ('reporting', 'gate'))
) STRICT;

CREATE TABLE customer_calib (
    split_id        TEXT    NOT NULL REFERENCES split (split_id),
    customer_key    TEXT    NOT NULL
                    CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    x               INTEGER NOT NULL CHECK (x >= 0),
    t_x             REAL    NOT NULL CHECK (t_x >= 0),
    t_cal           REAL    NOT NULL CHECK (t_cal >= t_x),
    m_x_amt         REAL    NOT NULL CHECK (m_x_amt >= 0),
    v1_amt          REAL    NOT NULL CHECK (v1_amt >= 0),
    recency_conv    REAL    NOT NULL CHECK (recency_conv >= 0),
    frequency_conv  INTEGER NOT NULL CHECK (frequency_conv = x + 1),
    monetary_conv   REAL    NOT NULL CHECK (monetary_conv >= 0),
    run_id          TEXT    NOT NULL REFERENCES run (run_id),
    CHECK (x > 0 OR (t_x = 0 AND m_x_amt = 0)),
    CHECK (x = 0 OR m_x_amt > 0),
    PRIMARY KEY (split_id, customer_key)
) STRICT;

CREATE TRIGGER customer_calib_zero_only_gate_insert
BEFORE INSERT ON customer_calib
WHEN (NEW.v1_amt = 0 OR NEW.monetary_conv = 0) AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'customer_calib: a zero value is allowed only for role gate');
END;

CREATE TRIGGER customer_calib_zero_only_gate_update
BEFORE UPDATE OF v1_amt, monetary_conv ON customer_calib
WHEN (NEW.v1_amt = 0 OR NEW.monetary_conv = 0) AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'customer_calib: a zero value is allowed only for role gate');
END;

CREATE TABLE customer_full (
    customer_key    TEXT    PRIMARY KEY
                    CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    x               INTEGER NOT NULL CHECK (x >= 0),
    t_x             REAL    NOT NULL CHECK (t_x >= 0),
    t_cal           REAL    NOT NULL CHECK (t_cal >= t_x),
    m_x_amt         REAL    NOT NULL CHECK (m_x_amt >= 0),
    v1_amt          REAL    NOT NULL CHECK (v1_amt >= 0),
    recency_conv    REAL    NOT NULL CHECK (recency_conv >= 0),
    frequency_conv  INTEGER NOT NULL CHECK (frequency_conv = x + 1),
    monetary_conv   REAL    NOT NULL CHECK (monetary_conv >= 0),
    run_id          TEXT    NOT NULL REFERENCES run (run_id),
    CHECK (x > 0 OR (t_x = 0 AND m_x_amt = 0)),
    CHECK (x = 0 OR m_x_amt > 0)
) STRICT;

CREATE TRIGGER customer_full_zero_only_gate_insert
BEFORE INSERT ON customer_full
WHEN (NEW.v1_amt = 0 OR NEW.monetary_conv = 0) AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'customer_full: a zero value is allowed only for role gate');
END;

CREATE TRIGGER customer_full_zero_only_gate_update
BEFORE UPDATE OF v1_amt, monetary_conv ON customer_full
WHEN (NEW.v1_amt = 0 OR NEW.monetary_conv = 0) AND (SELECT role FROM dataset) IS NOT 'gate'
BEGIN
    SELECT RAISE(ABORT, 'customer_full: a zero value is allowed only for role gate');
END;

CREATE TABLE holdout_actual (
    split_id      TEXT    NOT NULL REFERENCES split (split_id),
    customer_key  TEXT    NOT NULL
                  CHECK (length(customer_key) = 64 AND customer_key NOT GLOB '*[^0-9a-f]*'),
    y             INTEGER NOT NULL CHECK (y >= 0),
    run_id        TEXT    NOT NULL REFERENCES run (run_id),
    PRIMARY KEY (split_id, customer_key)
) STRICT;
