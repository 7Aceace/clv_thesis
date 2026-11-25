"""T1.04: the custodian guard refuses a local dataset unless all four conditions hold."""

from __future__ import annotations

import pytest

from clvpipe.core import db, guard
from clvpipe.core.errors import CustodianRefused


def _refused(condition: str) -> str:
    return (
        f"Refused: {condition}. Local datasets run only from the custodian's plain terminal. "
        "See docs/process/REAL_DATA_PROTOCOL.md."
    )


def _check(cfg, environ, terminal, blocked_file) -> None:
    stdin, stdout = terminal
    guard.require_custodian(
        cfg, environ=environ, stdin=stdin, stdout=stdout, blocked_env_file=blocked_file
    )


def test_t1_04_refuses_when_flag_unset(local_cfg, fake_tty, blocked_env_file):
    for environ in ({}, {"CLV_CUSTODIAN": "0"}, {"CLV_CUSTODIAN": "yes"}):
        with pytest.raises(CustodianRefused) as refusal:
            _check(local_cfg, environ, fake_tty("local_t1"), blocked_env_file)
        assert str(refusal.value) == _refused("CLV_CUSTODIAN is not set to 1")


def test_t1_04_refuses_when_blocked_variable_set(local_cfg, fake_tty, blocked_env_file):
    environ = {"CLV_CUSTODIAN": "1", "CLVTEST_AGENT_RUN": ""}
    with pytest.raises(CustodianRefused) as refusal:
        _check(local_cfg, environ, fake_tty("local_t1"), blocked_env_file)
    assert str(refusal.value) == _refused(
        "a blocked environment variable is set (CLVTEST_AGENT_RUN)"
    )


def test_t1_04_refuses_when_blocked_file_missing(local_cfg, fake_tty, tmp_path):
    with pytest.raises(CustodianRefused) as refusal:
        _check(local_cfg, {"CLV_CUSTODIAN": "1"}, fake_tty("local_t1"), tmp_path / "absent")
    assert str(refusal.value) == _refused("the blocked-variables file is missing")


def test_t1_04_refuses_when_blocked_file_empty(local_cfg, fake_tty, tmp_path):
    empty = tmp_path / "blocked_env"
    empty.write_text("# only a comment\n\n   \n", encoding="utf-8")
    with pytest.raises(CustodianRefused) as refusal:
        _check(local_cfg, {"CLV_CUSTODIAN": "1"}, fake_tty("local_t1"), empty)
    assert str(refusal.value) == _refused("the blocked-variables file is empty")


def test_t1_04_refuses_non_interactive(local_cfg, fake_tty, blocked_env_file):
    for terminal in (fake_tty("local_t1", stdin_tty=False), fake_tty("local_t1", stdout_tty=False)):
        with pytest.raises(CustodianRefused) as refusal:
            _check(local_cfg, {"CLV_CUSTODIAN": "1"}, terminal, blocked_env_file)
        assert str(refusal.value) == _refused(
            "standard input or output is not an interactive terminal"
        )
        assert terminal[1].getvalue() == ""


def test_t1_04_refuses_wrong_typed_id(local_cfg, fake_tty, blocked_env_file):
    terminal = fake_tty("local_t2")
    with pytest.raises(CustodianRefused) as refusal:
        _check(local_cfg, {"CLV_CUSTODIAN": "1"}, terminal, blocked_env_file)
    assert str(refusal.value) == _refused("the typed dataset id does not match")
    assert terminal[1].getvalue() == guard.CONFIRM_LINE


def test_t1_04_passes_when_all_hold(local_cfg, fake_tty, blocked_env_file):
    terminal = fake_tty("  local_t1  ")
    _check(local_cfg, {"CLV_CUSTODIAN": "1"}, terminal, blocked_env_file)
    assert terminal[1].getvalue() == guard.CONFIRM_LINE


def test_t1_04_public_dataset_skips_guard(synthetic_cfg):
    # No flag, no blocked-variables file and no terminal: a public dataset still opens.
    guard.ensure_custodian(synthetic_cfg)
    db.open_main(synthetic_cfg, create=True).close()


def test_t1_04_open_main_on_local_dataset_refused_before_any_file_is_created(
    local_cfg, data_dirs, blocked_env_file
):
    with pytest.raises(CustodianRefused) as refusal:
        db.open_main(local_cfg, create=True)
    assert str(refusal.value) == _refused("CLV_CUSTODIAN is not set to 1")
    assert list(data_dirs.data.iterdir()) == []
    assert not data_dirs.secrets.exists()


def test_t1_04_conditions_are_checked_in_order(local_cfg, fake_tty, tmp_path):
    blocked = tmp_path / "blocked_env"
    environ = {"CLVTEST_AGENT_RUN": "1"}

    def refusal(terminal) -> str | None:
        try:
            _check(local_cfg, environ, terminal, blocked)
        except CustodianRefused as refused:
            return str(refused)
        return None

    # Every condition fails at first; each fix reveals the next condition in order.
    assert refusal(fake_tty("wrong", stdin_tty=False)) == _refused("CLV_CUSTODIAN is not set to 1")
    environ["CLV_CUSTODIAN"] = "1"
    assert refusal(fake_tty("wrong", stdin_tty=False)) == _refused(
        "the blocked-variables file is missing"
    )
    blocked.write_text("# names\n", encoding="utf-8")
    assert refusal(fake_tty("wrong", stdin_tty=False)) == _refused(
        "the blocked-variables file is empty"
    )
    blocked.write_text("CLVTEST_AGENT_RUN\n", encoding="utf-8")
    assert refusal(fake_tty("wrong", stdin_tty=False)) == _refused(
        "a blocked environment variable is set (CLVTEST_AGENT_RUN)"
    )
    del environ["CLVTEST_AGENT_RUN"]
    assert refusal(fake_tty("wrong", stdin_tty=False)) == _refused(
        "standard input or output is not an interactive terminal"
    )
    assert refusal(fake_tty("wrong")) == _refused("the typed dataset id does not match")
    assert refusal(fake_tty("local_t1")) is None


def test_t1_04_refuses_unreadable_blocked_file(local_cfg, fake_tty, tmp_path):
    folder = tmp_path / "blocked_as_folder"
    folder.mkdir()
    not_text = tmp_path / "blocked_not_text"
    not_text.write_bytes(b"\xff\xfe\x00name\n")
    for blocked in (folder, not_text):
        with pytest.raises(CustodianRefused) as refused:
            _check(local_cfg, {"CLV_CUSTODIAN": "1"}, fake_tty("local_t1"), blocked)
        assert str(refused.value) == _refused("the blocked-variables file cannot be read")
