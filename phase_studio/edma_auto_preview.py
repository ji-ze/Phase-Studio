"""Addendum 3.16.22 SS7 -- EXPERIMENTAL Auto-threshold preview for the
Result Selection panel.

STATUS: RESEARCH PREVIEW ONLY. This widget is NOT instantiated anywhere in
the production Result Selection (or any other default window). It exists
so the SS7 presentation concept can be reviewed and screenshotted; the
production scientific ranking, the default 0.50 sigma threshold and the
Result Selection layout are untouched by this module.

The values shown in a live session would come from
``phase_studio.edma_adaptive_diagnostic`` evidence; the module never runs
EDMA itself and never mutates run state. The neutral site-count message
follows the user-prescribed wording: no "N of M sites" completeness claim
unless M is independently and unambiguously established.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

#: User-prescribed wording (SS7 example) for the fewer-sites case.
FEWER_SITES_MESSAGE = (
    "EDMA selected fewer candidate sites from this SharpED map than from the "
    "corresponding Superflip map under the displayed settings. Site count alone "
    "does not establish completeness or model quality."
)


@dataclass(frozen=True)
class AutoThresholdPreviewModel:
    """Display values for the preview (all illustrative until fed by
    diagnostic evidence)."""

    threshold_sigma: float
    threshold_mode: str = "Auto"
    independent_sites: int = 0
    stable_sites: int = 0
    uncertain_sites: int = 0
    model_assessment: str = "Review recommended"
    fewer_sites_note: Optional[str] = None

    def threshold_label(self) -> str:
        return f"Illustrative {self.threshold_sigma:.2f} half-range units"

    def stability_label(self) -> str:
        return f"{self.stable_sites} threshold-persistent · {self.uncertain_sites} nonpersistent"


def fewer_sites_neutral_note(sharped_sites: int, superflip_sites: int) -> Optional[str]:
    """Neutral informative message when SharpED found fewer sites.

    Returns ``None`` when SharpED did NOT find fewer sites (no message
    then). Never formats a completeness ratio: per SS7, ``N of M`` is not a
    scientific completeness claim unless M is independently established.
    """
    if sharped_sites >= superflip_sites:
        return None
    return FEWER_SITES_MESSAGE


class AutoThresholdPreviewPanel(QFrame):
    """Compact SS7 preview card (EDMA threshold / Independent sites / Site
    stability / Model assessment + − Atoms, + Atoms, Reset to Auto,
    Details)."""

    def __init__(self, model: AutoThresholdPreviewModel, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("autoThresholdPreview")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._model = model

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)

        header = QLabel("EDMA threshold scan — diagnostic mock-up")
        header.setObjectName("autoThresholdHeader")
        layout.addWidget(header)
        disclaimer = QLabel(
            "ILLUSTRATIVE ONLY · not applied to production, ranking or Jana2020."
        )
        disclaimer.setObjectName("autoThresholdDisclaimer")
        disclaimer.setWordWrap(True)
        layout.addWidget(disclaimer)
        key = QLabel("Illustrative scan point (wrapper half-range scale; not statistical σ)")
        key.setWordWrap(True)
        value = QLabel(model.threshold_label())
        value.setObjectName("autoThresholdValue")
        row = QHBoxLayout()
        row.addWidget(key)
        row.addStretch(1)
        row.addWidget(value)
        layout.addLayout(row)

        for label_text, value_text, value_name in (
            ("Selected symmetry-independent candidate sites", str(model.independent_sites), "sitesValue"),
            ("Threshold persistence (not correctness)", model.stability_label(), "stabilityValue"),
            ("Crystallographic validation", "Not performed (illustrative preview)", "assessmentValue"),
        ):
            row = QHBoxLayout()
            key = QLabel(label_text)
            val = QLabel(value_text)
            val.setObjectName(value_name)
            row.addWidget(key)
            row.addStretch(1)
            row.addWidget(val)
            layout.addLayout(row)

        if model.fewer_sites_note:
            note = QLabel(model.fewer_sites_note)
            note.setObjectName("fewerSitesNote")
            note.setWordWrap(True)
            layout.addWidget(note)

        buttons = QHBoxLayout()
        self.btn_fewer = QPushButton("Previous scan point")
        self.btn_more = QPushButton("Next scan point")
        self.btn_reset = QPushButton("Production baseline (0.50 units)")
        self.btn_details = QPushButton("Diagnostic details")
        for button in (self.btn_fewer, self.btn_more, self.btn_reset, self.btn_details):
            button.setEnabled(False)  # Mock-up: no EDMA data or action is wired here.
            buttons.addWidget(button)
        layout.addLayout(buttons)

        self._apply_styles()

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            "#autoThresholdPreview { background: #ffffff; border: 1px solid #b8c4d6;"
            " border-radius: 6px; font-family: 'Segoe UI', 'Arial', sans-serif; }"
            " QLabel { color: #243447; font-size: 12px;"
            " font-family: 'Segoe UI', 'Arial', sans-serif; }"
            " #autoThresholdHeader { background: #193958; color: #ffffff;"
            " font-weight: 700; font-size: 15px; padding: 10px 12px; }"
            " #autoThresholdDisclaimer { background: #fff3d4; color: #754a00;"
            " font-weight: 600; padding: 7px 10px; }"
            " #autoThresholdValue, #sitesValue, #stabilityValue {"
            " font-weight: 600; color: #1f3a5f; }"
            " #assessmentValue { font-weight: 600; color: #8a5a00; }"
            " #fewerSitesNote { color: #5a6b7f; font-size: 11px; font-style: italic; }"
            " QPushButton { padding: 4px 10px;"
            " font-family: 'Segoe UI', 'Arial', sans-serif; }"
        )

    def model(self) -> AutoThresholdPreviewModel:
        return self._model
