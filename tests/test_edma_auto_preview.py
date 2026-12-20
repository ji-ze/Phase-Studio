"""Addendum 3.16.22 SS7 -- experimental Auto-threshold preview tests.

The preview widget must stay OUT of the production Result Selection (this
suite enforces that), render the SS7 presentation rows, and use the neutral
fewer-sites wording without any completeness ratio.
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QLabel, QPushButton, QWidget  # noqa: E402

import phase_studio.app as appmod  # noqa: E402
from phase_studio.edma_auto_preview import (  # noqa: E402
    FEWER_SITES_MESSAGE,
    AutoThresholdPreviewModel,
    AutoThresholdPreviewPanel,
    fewer_sites_neutral_note,
)


@pytest.fixture(scope="module")
def qtapp():
    app = appmod.QApplication.instance() or appmod.QApplication([])
    yield app


def _instantiate_in(window) -> bool:
    return any(isinstance(w, AutoThresholdPreviewPanel) for w in window.findChildren(QWidget))


def test_preview_renders_ss7_presentation(qtapp) -> None:
    model = AutoThresholdPreviewModel(
        threshold_sigma=0.14, independent_sites=5,
        stable_sites=4, uncertain_sites=1,
        fewer_sites_note=fewer_sites_neutral_note(4, 5),
    )
    panel = AutoThresholdPreviewPanel(model)
    labels = [w.text() for w in panel.findChildren(QLabel)]
    assert "EDMA threshold scan — diagnostic mock-up" in labels
    assert "Illustrative 0.14 half-range units" in labels
    assert "Selected symmetry-independent candidate sites" in labels
    assert "Threshold persistence (not correctness)" in labels
    assert "4 threshold-persistent · 1 nonpersistent" in labels
    assert "Crystallographic validation" in labels
    assert "Not performed (illustrative preview)" in labels
    assert any("not applied to production" in t for t in labels)
    assert any(FEWER_SITES_MESSAGE.startswith(t[:40]) for t in labels if t)


def test_preview_buttons_present(qtapp) -> None:
    panel = AutoThresholdPreviewPanel(AutoThresholdPreviewModel(threshold_sigma=0.14))
    buttons = [b.text() for b in panel.findChildren(QPushButton)]
    assert buttons == ["Previous scan point", "Next scan point", "Production baseline (0.50 units)", "Diagnostic details"]
    assert all(not b.isEnabled() for b in panel.findChildren(QPushButton))


def test_neutral_note_only_when_fewer() -> None:
    assert fewer_sites_neutral_note(3, 5) == FEWER_SITES_MESSAGE
    assert fewer_sites_neutral_note(5, 5) is None
    assert fewer_sites_neutral_note(7, 5) is None


def test_neutral_note_has_no_completeness_ratio() -> None:
    # SS7: never present "N of M sites" as scientific completeness.
    assert "of" not in FEWER_SITES_MESSAGE.replace("of the", "").replace("of sites", "")


def test_preview_absent_from_production_sources() -> None:
    # The preview is research-only: no production UI module may reference it.
    import phase_studio.jana_superflip as js

    app_text = open(appmod.__file__, encoding="utf-8").read()
    js_text = open(js.__file__, encoding="utf-8").read()
    assert "edma_auto_preview" not in app_text
    assert "edma_auto_preview" not in js_text
