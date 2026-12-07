"""UI-4: the demo uses its own data and secrets folders, never the defaults or a local folder.

Basis: UI-4; REAL_DATA_PROTOCOL Section 1; 3.3.3.
"""

from __future__ import annotations

import pytest

from clvpipe.demo import source


def test_ui_4_own_folders_accepted(data_dirs) -> None:
    data, _secrets = source.demo_folders()
    assert data == data_dirs.data.resolve()


@pytest.mark.parametrize("variable", ["CLV_DATA_DIR", "CLV_SECRETS_DIR"])
def test_ui_4_unset_folder_refused(data_dirs, monkeypatch, variable) -> None:
    monkeypatch.delenv(variable)
    with pytest.raises(source.DemoRefused, match=f"Set {variable}"):
        source.demo_folders()


def test_ui_4_default_data_folder_refused(data_dirs, tmp_path, monkeypatch) -> None:
    home = tmp_path / "home"
    (home / "thesis-data").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CLV_DATA_DIR", str(home / "thesis-data"))
    with pytest.raises(source.DemoRefused, match="points at ~/thesis-data"):
        source.demo_folders()


def test_ui_4_data_folder_with_local_refused(data_dirs) -> None:
    (data_dirs.data / "local").mkdir()
    with pytest.raises(source.DemoRefused, match="holds a local folder"):
        source.demo_folders()
