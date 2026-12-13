"""Named refusals and their exit codes.

Every refusal the pipeline raises on purpose derives from ClvError and carries the exact
message of build specification Section 4.5. The command line prints that message and exits
with the class's code: 2 for a usage or configuration problem, 3 for a refusal and 4 for an
integrity failure. No message contains a username, customer key, phone, email or address. A
message can quote a file name, a sheet name or a status label, so every message passes through
the log redactor as it is built.

Basis: Table 3.3 (Accepted Formats); Table 3.4 (Required Fields); Table 3.13 (Integrity Rules
Enforced by the Project Database); SD-2; SD-14; SD-30; SD-31; SD-63.
"""

from __future__ import annotations

from collections.abc import Sequence

from clvpipe.core.logs import redact

REAL_DATA_PROTOCOL = "docs/process/REAL_DATA_PROTOCOL.md"


class ClvError(Exception):
    """Base of every named refusal; `message` is the exact text the command line prints.

    The text is redacted as it is built: a run of 64 or more hexadecimal characters, an email
    address or a Philippine mobile number inside a quoted name or label becomes a placeholder,
    and so does the account folder of a home path, such as the one `PathRefused` quotes.

    Basis: Section 4.5; 3.3.1; SD-33; SD-63; SD-68.
    """

    exit_code = 5

    def __init__(self, message: str) -> None:
        message = redact(message)
        super().__init__(message)
        self.message = message


class ConfigError(ClvError):
    """A config, column map or status map fails validation.

    Basis: Section 4.1; Section 4.2.
    """

    exit_code = 2

    def __init__(self, file: object, field: str, reason: str) -> None:
        super().__init__(f"Invalid configuration in {file}: {field}: {reason}")


class CustodianRefused(ClvError):
    """A condition of the custodian guard fails.

    Basis: 3.3.3; stage SPEC 4.1; SD-14.
    """

    exit_code = 3

    def __init__(self, condition: str) -> None:
        super().__init__(
            f"Refused: {condition}. Local datasets run only from the custodian's plain terminal. "
            f"See {REAL_DATA_PROTOCOL}."
        )


class KeyFileError(ClvError):
    """A key is missing, malformed, too widely readable, misplaced or about to be replaced.

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-27; SD-28; SD-29.
    """

    exit_code = 3

    def __init__(self, dataset_id: str, reason: str) -> None:
        super().__init__(f"Key file problem for {dataset_id}: {reason}")


class PathRefused(ClvError):
    """A data or secrets path resolves inside the repository, or a source file outside the
    data folder.

    Without `reason` the message is the repository refusal; the Stage 1 runner passes its own
    reason for a source file that links out of the data folder.

    Basis: 3.2.12; 3.3.3; SD-110.
    """

    exit_code = 3

    def __init__(self, path: object, *, reason: str | None = None) -> None:
        if reason is None:
            super().__init__(f"Data paths must be outside the repository: {path}")
        else:
            super().__init__(f"{reason}: {path}")


class FileFormatRefused(ClvError):
    """An upload is not an accepted export format.

    Basis: Table 3.3 (Accepted Formats); stage SPEC 4.2.
    """

    exit_code = 3
    LEGACY_XLS = "Legacy .xls files are not accepted. Re-export or save the file as .xlsx."
    NOT_AN_EXPORT = "Upload an .xlsx or .csv export."


class FileContentRefused(ClvError):
    """Text decoding, delimiter, header or archive problem.

    `<file>` is the path relative to CLV_DATA_DIR, followed by `, sheet <name>` for a sheet.

    Basis: Table 3.3 (Accepted Formats); SD-2; SD-3; SD-50; SD-51; SD-53; SD-62.
    """

    exit_code = 3
    NOT_UTF8 = "The .csv file is not UTF-8 text. Re-export it as UTF-8 or as .xlsx."
    NO_DELIMITER = "The .csv delimiter could not be determined. Use comma, semicolon or tab."
    NO_HEADER = "No header row with every required field was found in the first 20 rows of {file}."
    ARCHIVE_MEMBER = "The archive holds a file that is not accepted: {member}."
    ARCHIVE_TOO_LARGE = "The archive is too large to read safely."
    DUPLICATE_HEADER = "The header row of {file} names {header} more than once."
    RAGGED_ROWS = (
        "{n} rows of {file} do not hold as many cells as the header row (first rows: {rows})."
        " Quote every cell that contains the delimiter, or export the file as .xlsx."
    )


class RequiredFieldMissing(ClvError):
    """A required field does not resolve through the column map.

    Basis: Table 3.4 (Required Fields); SD-2.
    """

    exit_code = 3

    def __init__(self, field: str, map_name: str) -> None:
        super().__init__(
            f"Required field missing: {field}. "
            f"Map it in config/column_maps/{map_name}.yaml (Table 3.4)."
        )


class UnmappedStatus(ClvError):
    """Order status values outside the status map; a status is a platform label.

    Basis: Table 3.4 (Required Fields); D1.2; SD-2.
    """

    exit_code = 3

    def __init__(self, values: Sequence[tuple[str, int]], map_name: str) -> None:
        listed = ", ".join(f"{value} ({count})" for value, count in values)
        super().__init__(
            f"Unmapped order status values: {listed}. "
            f"Add each to config/status_maps/{map_name}.yaml as completed or removed (D1.2)."
        )


class ParseFailure(ClvError):
    """A required cell cannot be parsed; nothing is dropped silently.

    Basis: SD-17.
    """

    exit_code = 3

    def __init__(self, field: str, n_rows: int, file: str, first_rows: Sequence[int]) -> None:
        rows = ", ".join(str(row) for row in first_rows)
        super().__init__(
            f"Could not parse {field} in {n_rows} rows of {file} (first rows: {rows}). "
            "Check the column map options."
        )


class CoverageGap(ClvError):
    """The declared ranges of several export files leave a gap.

    Basis: D1.4; SD-16.
    """

    exit_code = 3

    def __init__(self, start: object, end: object) -> None:
        super().__init__(f"Declared export ranges leave a gap from {start} to {end}.")


class DirtyTreeError(ClvError):
    """The commit of a run cannot be recorded faithfully.

    Basis: 3.2.11; SD-31.
    """

    exit_code = 2
    DIRTY = (
        "The working tree has uncommitted changes. Commit them. "
        "--allow-dirty (recorded in the run row) works only for a step that takes it; "
        "freeze, report and seasonality do not."
    )
    NOT_A_CHECKOUT = "The repository is not a Git checkout, so the commit cannot be recorded."

    def __init__(self, *, not_a_checkout: bool = False) -> None:
        super().__init__(self.NOT_A_CHECKOUT if not_a_checkout else self.DIRTY)


class MainFileMissing(ClvError):
    """A main file is opened without `create` before Stage 1 has built it.

    Basis: SD-30.
    """

    exit_code = 2

    def __init__(self, dataset_id: str) -> None:
        super().__init__(f"No main file for {dataset_id}. Run stage1 run first.")


class SchemaDriftError(ClvError):
    """A schema script or a file's recorded schema differs from the contract.

    Basis: 3.2.12; T1.02.
    """

    exit_code = 4

    def __init__(self, detail: str) -> None:
        super().__init__(f"Schema mismatch: {detail}")


class StageFrozenError(ClvError):
    """Stage 1 data would change after a Stage 2 freeze.

    Basis: SD-8; C-25.
    """

    exit_code = 3

    def __init__(self, dataset_id: str) -> None:
        super().__init__(
            f"Stage 1 data for {dataset_id} is frozen by a Stage 2 freeze row. "
            "A rerun needs a group decision (N5)."
        )


class SealedWriteRefused(ClvError):
    """A precondition of writing the sealed file fails.

    Basis: 3.2.5; D1.15.
    """

    exit_code = 3

    def __init__(self, dataset_id: str, reason: str) -> None:
        super().__init__(f"Sealed file refused for {dataset_id}: {reason}")


class SealedReadRefused(ClvError):
    """A precondition of reading the sealed file fails.

    Basis: 3.2.5; SD-1.
    """

    exit_code = 3

    def __init__(self, dataset_id: str, reason: str) -> None:
        super().__init__(f"Sealed file refused for {dataset_id}: {reason}")


class RuleSViolation(ClvError):
    """A row dated after the cutoff would reach the main file.

    Basis: 3.2.5; SD-7.
    """

    exit_code = 4

    def __init__(self, table: str, n_rows: int, cutoff: object) -> None:
        super().__init__(f"Rule S violation in {table}: {n_rows} rows dated after {cutoff}.")


class IntegrityFailure(ClvError):
    """A rule of Table 3.13 does not hold.

    Basis: Table 3.13 (Integrity Rules Enforced by the Project Database); SD-38.
    """

    exit_code = 4

    def __init__(self, check: str, detail: str) -> None:
        super().__init__(f"Integrity check failed: {check}: {detail}")


class GateRefused(ClvError):
    """The CDNOW gate cannot start, or no valid pass allows a fit.

    Basis: 3.2.1.3; Stage 2 SPEC 4.2; decisions 11 to 14 and 22 of S2.1c.
    """

    exit_code = 3

    def __init__(self, reason: str) -> None:
        super().__init__(f"CDNOW gate refused: {reason}")


class GateFailed(ClvError):
    """A number of the CDNOW gate is outside its limit, or a fit did not converge.

    Basis: 3.2.1.3; D2.1; decisions 5, 7 and 12 of S2.1c.
    """

    exit_code = 4

    def __init__(self, reason: str) -> None:
        super().__init__(f"CDNOW gate failed: {reason}")
