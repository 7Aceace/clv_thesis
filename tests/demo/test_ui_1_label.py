"""UI-1: every banner labels the viewer as not S4.6 and not Figure 3.8.

The synthetic banner says it in full; the seller, public-upload and seller-upload banners end
with "Not S4.6, not Figure 3.8." (asked by Ayes on pull request 36, 22 December 2026), and so
does the Stage 2 results banner of UI-18.

Basis: UI-1; UI-17 (5).
"""

from __future__ import annotations

import pytest

from clvpipe.demo import app


@pytest.mark.parametrize(
    "name", ["SELLER_BANNER", "PUBLIC_BANNER", "UPLOAD_BANNER", "STAGE2_BANNER"]
)
def test_ui_1_every_banner_says_not_s4_6_not_figure_3_8(name: str) -> None:
    assert getattr(app, name).endswith("Not S4.6, not Figure 3.8.")


def test_ui_1_the_synthetic_banner_says_not_s4_6_not_figure_3_8() -> None:
    assert "not the Stage 4 dashboard (S4.6), not Figure 3.8" in app.BANNER
