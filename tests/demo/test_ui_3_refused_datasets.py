"""UI-3: the demo viewer reads synthetic and cdnow only and accepts no outside file.

Basis: UI-3; CONTRIBUTING Section 1, rule 2; 3.3.3.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from clvpipe.core import config, paths
from clvpipe.demo import source


@pytest.mark.parametrize("dataset_id", ["ato", "joenel", "online_retail_ii", "pakistan", "x"])
def test_ui_3_other_dataset_refused_before_its_config_is_read(dataset_id, monkeypatch) -> None:
    def no_load(*args, **kwargs):
        raise AssertionError("a refused dataset's config was read")

    monkeypatch.setattr(config, "load_dataset_config", no_load)
    with pytest.raises(source.DemoRefused, match="synthetic and cdnow datasets only"):
        source.dataset_config(dataset_id)


def test_ui_3_synthetic_and_cdnow_have_their_roles() -> None:
    assert source.dataset_config("synthetic").role == "synthetic"
    assert source.dataset_config("cdnow").role == "gate"


@pytest.mark.parametrize(("dataset_id", "wrong"), [("synthetic", "local"), ("cdnow", "benchmark")])
def test_ui_3_wrong_role_names_the_role_it_has_and_the_role_it_needs(
    dataset_id, wrong, monkeypatch
) -> None:
    load = config.load_dataset_config
    monkeypatch.setattr(
        config,
        "load_dataset_config",
        lambda *a, **k: load(*a, **k).model_copy(update={"role": wrong}),
    )
    with pytest.raises(source.DemoRefused) as caught:
        source.dataset_config(dataset_id)
    expected = source.ALLOWED_ROLES[dataset_id]
    assert caught.value.message == (f"The config of {dataset_id} has role {wrong}, not {expected}.")


def test_ui_3_foreign_file_in_export_folder_refuses_before_any_write(data_dirs) -> None:
    raw = data_dirs.data / "public" / "synthetic" / "raw"
    raw.mkdir(parents=True)
    (raw / "orders_export.xlsx").write_bytes(b"made up")
    with pytest.raises(source.DemoRefused, match="1 file"):
        source.build_and_run(7)
    assert sorted(p.name for p in raw.iterdir()) == ["orders_export.xlsx"]
    assert not (data_dirs.data / "public" / "synthetic" / "synthetic.sqlite").exists()


def test_ui_3_foreign_file_inside_fixtures_refuses_before_any_write(data_dirs) -> None:
    fixtures = data_dirs.data / "public" / "synthetic" / "raw" / "fixtures"
    fixtures.mkdir(parents=True)
    (fixtures / "orders_export.xlsx").write_bytes(b"made up")
    with pytest.raises(source.DemoRefused, match="1 file"):
        source.build_and_run(7)
    assert [p.name for p in fixtures.iterdir()] == ["orders_export.xlsx"]


def test_ui_3_builder_is_loaded_by_path_without_changing_sys_path() -> None:
    before = list(sys.path)
    builder = source._builder()
    assert sys.path == before
    assert Path(builder.__file__) == paths.repo_root().joinpath(*source.BUILDER_PATH)
    assert "shopee_like_a.xlsx" in builder.FILES
    assert "fixtures/manifest.json" in builder.FILES


def test_ui_3_no_upload_widget_on_the_synthetic_steps() -> None:
    """The build box has no uploader; the one uploader is the Seller upload page (UI-11)."""
    text = Path(source.__file__).with_name("app.py")
    with open(text, encoding="utf-8") as handle:
        app = handle.read()
    for page in ("def _build_box", "def _step_build", "def _step_results"):
        body = app.split(page, 1)[1].split("\ndef ", 1)[0]
        assert "file_uploader" not in body
