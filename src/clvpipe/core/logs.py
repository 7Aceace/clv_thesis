"""Logging with a redacting filter on every handler.

Logs carry counts, dates and dataset IDs only. As a second line of defence, the filter
replaces any run of 64 or more hexadecimal characters, any email address and any Philippine
mobile number with a placeholder before a record reaches a handler. A logger's own filters see
only records logged on that logger, not those passed up from child loggers, so the filter sits
on the handlers. Stage code gets loggers with `logging.getLogger(__name__)` and adds no handler.
"""

from __future__ import annotations

import logging
import re
import sys

_PATTERNS = (
    (re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{64,}(?![0-9A-Fa-f])"), "[hex64]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"), "[email]"),
    (re.compile(r"(?<!\d)(?:\+?63|0)[\s-]?9\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)"), "[phone]"),
)
_FORMAT = "%(levelname)s %(name)s: %(message)s"


def redact(text: str) -> str:
    """Replace hashes, email addresses and Philippine mobile numbers with placeholders.

    Basis: 3.3.1; Section 4.7 (logging); SD-33.
    """
    for pattern, placeholder in _PATTERNS:
        text = pattern.sub(placeholder, text)
    return text


class RedactingFilter(logging.Filter):
    """Redact the formatted message, exception text and stack text of every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.getMessage())
        record.args = None
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            record.exc_text = redact(record.exc_text)
        if record.stack_info:
            record.stack_info = redact(record.stack_info)
        return True


_FILTER = RedactingFilter()


class _PipelineHandler(logging.StreamHandler):
    """The standard-error handler that `setup` installs once."""


def setup(level: int | str = logging.INFO) -> None:
    """Install the pipeline's handler and put the redacting filter on every root handler.

    Calling it again changes the level and adds no second handler.

    Basis: 3.3.1; Section 4.7 (logging); SD-33.
    """
    root = logging.getLogger()
    if not any(isinstance(handler, _PipelineHandler) for handler in root.handlers):
        handler = _PipelineHandler(sys.stderr)
        handler.setFormatter(logging.Formatter(_FORMAT))
        root.addHandler(handler)
    for handler in root.handlers:
        if _FILTER not in handler.filters:
            handler.addFilter(_FILTER)
    if _FILTER not in root.filters:
        root.addFilter(_FILTER)
    root.setLevel(level)
