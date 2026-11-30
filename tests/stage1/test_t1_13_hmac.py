"""T1.13: customer_key is HMAC-SHA256 of the NFKC-normalized, trimmed username (D1.3)."""

from __future__ import annotations

import re

import pytest
from helpers import files

from clvpipe.stage1 import loaders, pseudonymize

KEY = bytes(range(32))
ALPHA = "5525a8d5c504af5adaec3b1e6b98f7fad02cd7d09650ec133e7afd3dfa7e836e"
ALPHA_UPPER = "3c037242462d353a432a7a448d9b5e20ba27d648a330bf4f9f3a176bf6deea6d"
BETA = "915437b724200e0ae4200f13ac7a14126b633881298a6255020fb84e3ff94579"


@pytest.mark.parametrize(
    ("username", "expected"),
    [
        ("syn_alpha", ALPHA),
        (" syn_alpha ", ALPHA),
        ("ｓｙｎ_ａｌｐｈａ", ALPHA),  # full-width letters fold to ASCII under NFKC
        ("SYN_ALPHA", ALPHA_UPPER),
        ("syn_beta", BETA),
    ],
    ids=["plain", "surrounding-spaces", "full-width", "upper-case", "second-user"],
)
def test_t1_13_known_answer_vectors(username, expected):
    assert pseudonymize.hash_usernames([username], KEY) == [expected]


def test_t1_13_stable_for_one_key():
    names = ["syn_alpha", "syn_beta", "syn_alpha"]
    first = pseudonymize.hash_usernames(names, KEY)
    assert first == [ALPHA, BETA, ALPHA]
    assert pseudonymize.hash_usernames(names, KEY) == first
    assert all(re.fullmatch(r"[0-9a-f]{64}", value) for value in first)


def test_t1_13_changes_with_key():
    other = bytes(range(1, 33))
    assert pseudonymize.hash_usernames(["syn_alpha"], other) != [ALPHA]


def test_t1_13_case_preserved_whitespace_trimmed():
    assert pseudonymize.normalize("\t Syn_Alpha  ") == "Syn_Alpha"
    assert pseudonymize.hash_usernames(["syn_alpha\t"], KEY) == [ALPHA]
    assert pseudonymize.hash_usernames(["Syn_Alpha"], KEY) != [ALPHA]


def test_t1_13_empty_username_not_hashed(synthetic_cfg):
    assert pseudonymize.hash_usernames(["", "   ", None, "　"], KEY) == [None] * 4
    records = [files.record("250101AAA001", "syn_alpha"), files.record("250101AAA002", "  ")]
    files.write_csv(files.raw_folder(synthetic_cfg) / "orders.csv", files.rows(records))
    frame = loaders.intake(synthetic_cfg, files.column_map(), files.status_map()).frame
    keys = frame["customer_key"].tolist()
    assert re.fullmatch(r"[0-9a-f]{64}", keys[0])
    assert keys[1] is None


def test_t1_13_case_fold_collision_count(synthetic_cfg):
    names = ["syn_alpha", "SYN_ALPHA", "syn_alpha ", "Syn_Beta", "syn_beta", "syn_gamma", "", None]
    # Five distinct normalized names fold to three, so two keys would merge.
    assert pseudonymize.case_fold_collisions(names) == 2
    records = [files.record(f"250101AAA{n:03d}", name) for n, name in enumerate(names)]
    files.write_csv(files.raw_folder(synthetic_cfg) / "orders.csv", files.rows(records))
    report = loaders.intake(synthetic_cfg, files.column_map(), files.status_map()).report
    assert report.case_fold_collisions == 2
