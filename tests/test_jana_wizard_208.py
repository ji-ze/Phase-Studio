"""2.0.8 Jana Wizard simplification regression (Addendum 3.15.8 point 12).

Focused checks (GUI offscreen, no native tools, no inference):
- Wizard opens directly on the processing page; former first page (Input
  Summary / Reference / workflow tiles) and Map Feedback page are gone
  from the navigation flow.
- The Jana execution configuration hard-disables missing-reflection
  completion and map-supported intensity correction, including stale
  enabled settings from earlier versions.
- Powder repartitioning exists as a compact section on the processing
  page, hidden for non-powder input.
- Single fixed Superflip + SharpED workflow; rounds terminology.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from PySide6.QtWidgets import QApplication, QDialog
    from phase_studio.ui_style import apply_phase_studio_style
    from phase_studio import jana_superflip as js
    from phase_studio.jana_superflip import (
        WORKFLOW_SUPERFLIP_SHARPED,
    )

    app = QApplication.instance() or QApplication([])
    apply_phase_studio_style(app)
    QDialog.exec = lambda self: QDialog.Rejected
    wizard = js._JanaWorkflowWizard([], None)
    wizard._adjust_dialog_size = lambda: None
    wizard.run()
    wizard.dialog.show()
    checks = 0

    def check(condition, message):
        nonlocal checks
        assert condition, message
        checks += 1

    for _ in range(10):
        app.processEvents()

    # 1. Opens directly on the processing page.
    check(wizard.stack.currentWidget() is wizard.page2,
          "wizard must open directly on the processing page")
    check(wizard.back_button is None or not wizard.back_button.isVisibleTo(wizard.dialog),
          "no back navigation in the single-page flow")
    check(wizard.primary_button.text() == "Run phasing",
          "primary action is Run phasing, not Next")

    # 2. Single fixed workflow.
    check(wizard._current_workflow() == WORKFLOW_SUPERFLIP_SHARPED,
          "workflow is fixed to Superflip + SharpED")
    check(not hasattr(wizard, "workflow_cards"),
          "workflow tiles are gone")
    for gone in ("original_superflip_tile", "superflip_sharped_tile",
                 "autosolve_tile", "professional_mode_tile"):
        check(not hasattr(wizard, gone), f"{gone} removed")

    # 3. Map Feedback controls are gone from the Jana Wizard.
    for gone in ("missing_enabled_checkbox", "intensity_enabled_checkbox",
                 "missing_start_cycle_spin", "intensity_start_cycle_spin",
                 "intensity_damping_spin", "intensity_sigma_spin"):
        check(not hasattr(wizard, gone), f"{gone} removed")

    # 4. Powder repartitioning: compact section on the processing page,
    # hidden for non-verified (here: no .inflip) input.
    check(hasattr(wizard, "powder_group"), "powder section exists")
    check(not wizard.powder_group.isVisibleTo(wizard.dialog),
          "powder section hidden without verified powder input")
    check(wizard.powder_group.parent() is wizard.page2,
          "powder section lives on the processing page")

    # 5. Jana execution config hard-disables the two Map Feedback
    # mechanisms, even with stale enabled state inherited from an older
    # version.
    wizard.settings.setValue("missing_completion_enabled", True)  # stale
    wizard.settings.setValue("intensity_correction_enabled", True)  # stale
    options = wizard._build_options("recycle")
    check(options.enable_missing_completion is False,
          "missing completion hard-disabled in Jana execution config")
    check(options.enable_intensity_correction is False,
          "intensity correction hard-disabled in Jana execution config")
    check(options.cycles >= 1 and options.next_cycle_modelfile == "deblurred_xplor",
          "Superflip + SharpED pipeline unchanged")
    check(options.enable_powder_repartition is False,
          "powder repartitioning disabled for non-powder input")

    # 6. Rounds terminology.
    check(wizard.cycles_label.text() == "Superflip + SharpED rounds",
          "rounds label")

    # 7. Hidden input context preserved internally.
    check(hasattr(wizard, "reference_file") and hasattr(wizard, "model_file"),
          "reference/model handling preserved internally")
    check(hasattr(wizard, "hkl_load_result"),
          "HKL validation machinery preserved internally")

    # 8. Account: single compact entry, no disclosure on the main flow.
    check(wizard.connection_row.isVisibleTo(wizard.dialog),
          "compact account row visible")
    check(not hasattr(wizard, "connection_heading") or
          wizard.connection_heading.parent() is None or
          not wizard.connection_heading.isVisibleTo(wizard.dialog),
          "no SHARPED CONNECTION heading")
    check(not wizard.sharped_group.isVisibleTo(wizard.dialog),
          "advanced SharpED disclosure no longer shown")

    print(f"test_jana_wizard_208: {checks} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
