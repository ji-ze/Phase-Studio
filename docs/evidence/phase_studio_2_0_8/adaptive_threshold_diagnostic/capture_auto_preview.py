"""Offscreen screenshot of the SS7 experimental Auto-threshold preview
(values illustrative, clearly marked research preview)."""
import sys
from pathlib import Path

sys.path.insert(0, r"C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental")

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

import phase_studio.app as appmod
from phase_studio.edma_auto_preview import (
    AutoThresholdPreviewModel,
    AutoThresholdPreviewPanel,
    fewer_sites_neutral_note,
)

OUT = Path(r"C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental/docs/evidence/phase_studio_2_0_8/adaptive_threshold_diagnostic")
OUT.mkdir(parents=True, exist_ok=True)

app = appmod.QApplication.instance() or appmod.QApplication([])

from phase_studio.ui_style import apply_phase_studio_style

apply_phase_studio_style(app)

container = QWidget()
layout = QVBoxLayout(container)
layout.setContentsMargins(24, 24, 24, 24)

banner = QLabel("RESEARCH-ONLY ILLUSTRATIVE MOCK-UP · values are NOT diagnostic results or applied settings")
banner.setStyleSheet("color: #8a5a00; font-weight: 600; font-size: 12px; font-family: 'Segoe UI', 'Arial', sans-serif;")
layout.addWidget(banner)

panel = AutoThresholdPreviewPanel(
    AutoThresholdPreviewModel(
        threshold_sigma=0.14,
        independent_sites=5,
        stable_sites=4,
        uncertain_sites=1,
        fewer_sites_note=fewer_sites_neutral_note(4, 5),
    )
)
layout.addWidget(panel)
layout.addStretch(1)

container.resize(760, 340)
container.show()
app.processEvents()
target = OUT / "auto_threshold_ui_preview.png"
container.grab().save(str(target))
print("saved:", target)
