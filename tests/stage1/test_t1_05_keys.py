"""T1.05: per-dataset keys are 32 owner-only bytes, never inside the repository, never replaced."""

from __future__ import annotations

import os
import stat

import pytest

from clvpipe.core import keys, paths
from clvpipe.core.errors import KeyFileError

posix_only = pytest.mark.skipif(
    os.name != "posix", reason="owner, group and other mode bits exist on POSIX systems only"
)


def test_t1_05_new_key_is_32_bytes_mode_0600(synthetic_cfg):
    path = keys.create_key(synthetic_cfg)
    assert len(path.read_bytes()) == 32
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert keys.load_key(synthetic_cfg) == path.read_bytes()


def test_t1_05_create_refuses_path_inside_repo(fake_repo, tmp_path, monkeypatch, make_cfg):
    inside = fake_repo / "thesis-data"
    inside.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(inside))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(fake_repo / "thesis-secrets"))
    cfg = make_cfg("synthetic_t1", "synthetic")
    with pytest.raises(KeyFileError) as refusal:
        keys.create_key(cfg)
    assert str(refusal.value) == (
        "Key file problem for synthetic_t1: the key path is inside the repository"
    )
    assert list(inside.rglob("*")) == []

    # A data folder that is a symbolic link into the repository is refused the same way.
    link = tmp_path / "linked-data"
    try:
        link.symlink_to(inside, target_is_directory=True)
    except OSError:
        pytest.skip("this system does not allow symbolic links")
    monkeypatch.setenv("CLV_DATA_DIR", str(link))
    with pytest.raises(KeyFileError):
        keys.create_key(cfg)
    assert list(inside.rglob("*")) == []


def test_t1_05_create_refuses_overwrite(synthetic_cfg):
    path = keys.create_key(synthetic_cfg)
    before = path.read_bytes()
    with pytest.raises(KeyFileError) as refusal:
        keys.create_key(synthetic_cfg)
    assert str(refusal.value) == (
        "Key file problem for synthetic_t1: a key file already exists and is never overwritten"
    )
    assert path.read_bytes() == before


def test_t1_05_load_refuses_wrong_length(synthetic_cfg):
    path = paths.key_path(synthetic_cfg)
    path.parent.mkdir(parents=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.write(descriptor, b"\x00" * 31)
    os.close(descriptor)
    with pytest.raises(KeyFileError) as refusal:
        keys.load_key(synthetic_cfg)
    assert str(refusal.value) == (
        "Key file problem for synthetic_t1: the key file holds 31 bytes, not 32"
    )


@posix_only
def test_t1_05_load_refuses_group_readable_key(synthetic_cfg):
    path = keys.create_key(synthetic_cfg)
    path.chmod(0o640)
    with pytest.raises(KeyFileError) as refusal:
        keys.load_key(synthetic_cfg)
    message = str(refusal.value)
    assert message.startswith("Key file problem for synthetic_t1: ")
    assert "640" in message
    assert "owner-only" in message


def test_t1_05_public_key_lives_in_dataset_folder(synthetic_cfg, local_cfg, data_dirs):
    data = data_dirs.data.resolve()
    assert paths.key_path(synthetic_cfg) == data / "public" / "synthetic_t1" / "synthetic_t1.key"
    assert paths.key_path(local_cfg) == data_dirs.secrets.resolve() / "local_t1.key"
    created = keys.create_key(synthetic_cfg)
    assert created == paths.key_path(synthetic_cfg)
    assert not data_dirs.secrets.exists()


@posix_only
def test_t1_05_create_refuses_link_at_key_path(synthetic_cfg, tmp_path):
    path = paths.key_path(synthetic_cfg)
    path.parent.mkdir(parents=True)
    target = tmp_path / "elsewhere.key"
    path.symlink_to(target)
    with pytest.raises(KeyFileError) as refusal:
        keys.create_key(synthetic_cfg)
    assert (
        str(refusal.value) == "Key file problem for synthetic_t1: the key path is a symbolic link"
    )
    assert not target.exists()
    target.write_bytes(b"\x00" * 32)
    target.chmod(0o600)
    with pytest.raises(KeyFileError, match="symbolic link"):
        keys.load_key(synthetic_cfg)
