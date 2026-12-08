"""UI-4: the demo uses its own data and secrets folders, never the defaults or a real folder.

Basis: UI-4; UI-11; REAL_DATA_PROTOCOL Section 1; 3.3.3.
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


def test_ui_4_data_folder_without_local_is_marked(data_dirs) -> None:
    (data_dirs.data / "public" / "cdnow").mkdir(parents=True)  # the CDNOW copy comes first
    source.demo_folders()
    assert (data_dirs.data / source.DEMO_MARKER).is_file()


def test_ui_4_unmarked_folder_with_local_refused(data_dirs) -> None:
    """The custodian's real data folder, under any name, has content and no marker (UI-11)."""
    (data_dirs.data / "local" / "ato").mkdir(parents=True)
    with pytest.raises(source.DemoRefused, match="holds local/ and has no .clvpipe-demo marker"):
        source.demo_folders()
    assert not (data_dirs.data / source.DEMO_MARKER).exists()


def test_ui_4_marked_folder_may_hold_local(data_dirs) -> None:
    """An upload writes local/<id>/ inside the demo folder (UI-11, SD-118)."""
    source.demo_folders()
    (data_dirs.data / "local" / "ato" / "raw").mkdir(parents=True)
    data, _secrets = source.demo_folders()
    assert data == data_dirs.data.resolve()
