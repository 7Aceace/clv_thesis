# The second check of the CDNOW gate: maximum-likelihood fits in R.
#
# It reads the CDNOW sample, counts the customers again, fits Pareto/NBD and BG/NBD, and saves
# ten numbers. It compares nothing with the published values: the gate does that. Run it once,
# outside the Python environment, from the repository folder:
#
#   Rscript scripts/btydplus_check.R <path of CDNOW_sample.txt> config/constants/btydplus_cdnow.txt
#
# BTYDplus has no maximum-likelihood fit of Pareto/NBD, so that fit comes from BTYD, the package
# that BTYDplus builds on. The BG/NBD fit is the BG/CNBD-k of BTYDplus with k = 1.
#
# Basis: 3.2.1.3; 3.2.4; G1 to G3; the BTYDplus items of S2.1c; T2.28.

CALIBRATION_END <- as.Date("1997-09-30")
CUSTOMERS <- 2357L
ZERO_REPEAT <- 1411L

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2) {
  stop("usage: Rscript scripts/btydplus_check.R <CDNOW_sample.txt> <result.txt>", call. = FALSE)
}
source_file <- args[1]
result_file <- args[2]
for (package in c("BTYD", "BTYDplus")) {
  if (!requireNamespace(package, quietly = TRUE)) {
    stop("the package ", package, " is not installed", call. = FALSE)
  }
}

# R puts the path of a file in its own errors and warnings. Every step that opens a file runs
# in here, so a problem stops the script with a fixed text that holds no path.
without_path <- function(step, message) {
  stop_here <- function(condition) stop(message, call. = FALSE)
  tryCatch(step, warning = stop_here, error = stop_here)
}

sha256 <- function(path) {
  if (exists("sha256sum", envir = asNamespace("tools"), inherits = FALSE)) {
    return(unname(get("sha256sum", envir = asNamespace("tools"))(path)))
  }
  if (requireNamespace("digest", quietly = TRUE)) {
    return(digest::digest(file = path, algo = "sha256"))
  }
  value <- sub(" .*$", "", system2("sha256sum", shQuote(path), stdout = TRUE, stderr = FALSE))
  if (!identical(grepl("^[0-9a-f]{64}$", value), TRUE)) stop("no SHA-256")
  value
}

save_result <- function(lines, path) {
  connection <- file(path, open = "wb")   # binary, so every system writes LF
  on.exit(try(close(connection), silent = TRUE))
  writeLines(lines, connection, sep = "\n")
  flush(connection)
}

# The sample has five columns: two customer numbers, the date, the units and the value. The
# second number is the customer of the 1/10th sample.
raw <- without_path(
  read.table(source_file, colClasses = "character"), "the CDNOW sample cannot be read"
)
if (ncol(raw) != 5) stop("the CDNOW sample must have five columns", call. = FALSE)
elog <- data.frame(cust = raw[[2]], date = as.Date(raw[[3]], format = "%Y%m%d"))
if (anyNA(elog$date)) stop("a date cannot be read", call. = FALSE)

# Several purchases of one customer on one day are one purchase occasion; times are in weeks.
cbs <- BTYDplus::elog2cbs(elog, units = "week", T.cal = CALIBRATION_END)
customers <- nrow(cbs)
zero_repeat <- sum(cbs$x == 0)
if (customers != CUSTOMERS || zero_repeat != ZERO_REPEAT) {
  stop("found ", customers, " customers and ", zero_repeat, " with no repeat purchase, not ",
       CUSTOMERS, " and ", ZERO_REPEAT, call. = FALSE)
}

check_fit <- function(values, n, model) {
  values <- as.numeric(unlist(values))
  if (length(values) != n || !all(is.finite(values)) || any(values <= 0)) {
    stop(model, " has no usable fit", call. = FALSE)
  }
  values
}

# Each model is fitted once from the default start and twice more from its own answer.
calibration <- as.matrix(cbs[, c("x", "t.x", "T.cal")])
pareto <- check_fit(BTYD::pnbd.EstimateParameters(calibration), 4, "Pareto/NBD")
for (again in 1:2) {
  pareto <- check_fit(
    BTYD::pnbd.EstimateParameters(calibration, par.start = pareto), 4, "Pareto/NBD"
  )
}
pareto_ll <- BTYD::pnbd.cbs.LL(pareto, calibration)

# The answer of BG/CNBD-k is k, r, alpha, a, b; k stays 1.
bgnbd <- check_fit(BTYDplus::bgcnbd.EstimateParameters(cbs, k = 1), 5, "BG/NBD")
for (again in 1:2) {
  bgnbd <- check_fit(
    BTYDplus::bgcnbd.EstimateParameters(cbs, k = 1, par.start = bgnbd[2:5]), 5, "BG/NBD"
  )
}
if (bgnbd[1] != 1) stop("k must be 1 for BG/NBD", call. = FALSE)
bgnbd_ll <- BTYDplus::bgcnbd.cbs.LL(bgnbd, cbs)

raw_sha256 <- without_path(sha256(source_file), "the CDNOW sample has no SHA-256")
number <- function(value) sprintf("%.17g", value)
line <- function(section, model, name, value) paste(section, model, name, value, sep = ",")
lines <- c(
  "section,model,name,value",
  line("meta", "", "raw_sha256", raw_sha256),
  line("meta", "", "customers", customers),
  line("meta", "", "zero_repeat", zero_repeat),
  line("meta", "", "R", paste(R.version$major, R.version$minor, sep = ".")),
  line("meta", "", "BTYD", as.character(utils::packageVersion("BTYD"))),
  line("meta", "", "BTYDplus", as.character(utils::packageVersion("BTYDplus"))),
  line("estimate", "pareto_nbd", c("r", "alpha", "s", "beta"), number(pareto)),
  line("estimate", "pareto_nbd", "log_lik", number(pareto_ll)),
  line("estimate", "bg_nbd", c("r", "alpha", "a", "b"), number(bgnbd[2:5])),
  line("estimate", "bg_nbd", "log_lik", number(bgnbd_ll))
)
without_path(save_result(lines, result_file), "the result cannot be written")
cat(lines, sep = "\n")
