"""Keyed hashing of usernames into `customer_key`.

A username is normalized with Unicode NFKC and stripped of surrounding whitespace, with its
case kept, then hashed with HMAC-SHA256 under the dataset's 32-byte key. The lower-case hex
digest is the `customer_key`. An empty username is never hashed. Only counts leave this
module; no username is logged, stored or returned.
"""

from __future__ import annotations

import hashlib
import hmac
import unicodedata
from collections.abc import Sequence


def normalize(username: str) -> str:
    """Return the username in NFKC form without surrounding whitespace; case is kept.

    Basis: 3.2.12 (keyed hash); stage SPEC 4.4; D1.3.
    """
    return unicodedata.normalize("NFKC", username).strip()


def hash_usernames(usernames: Sequence[object], key: bytes) -> list[str | None]:
    """Return one `customer_key` per username, or None where the username is empty.

    `customer_key = HMAC-SHA256(key, normalize(username).encode("utf-8")).hexdigest()`. A
    username that is None or empty after normalization gives None and is never hashed, so
    rule R1 can remove the row. A value that is not text is a programming error.

    Basis: 3.2.12 (keyed hash; no username column); 3.3.1; stage SPEC 4.4; D1.3.
    """
    keys: list[str | None] = []
    seen: dict[str, str | None] = {}
    for username in usernames:
        if username is None:
            keys.append(None)
            continue
        if not isinstance(username, str):
            raise TypeError("a username must be text or None")
        if username not in seen:
            text = normalize(username)
            seen[username] = (
                hmac.new(key, text.encode("utf-8"), hashlib.sha256).hexdigest() if text else None
            )
        keys.append(seen[username])
    return keys


def case_fold_collisions(usernames: Sequence[object]) -> int:
    """Count how many keys would merge if usernames were also case-folded.

    The count is the number of distinct normalized usernames minus the number of distinct
    case-folded normalized usernames. Empty and missing usernames are left out.

    Basis: stage SPEC 4.4 (rule 3); D1.3.
    """
    names = {normalize(u) for u in usernames if isinstance(u, str)} - {""}
    return len(names) - len({name.casefold() for name in names})
