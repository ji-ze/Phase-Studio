"""Presentation guards for the 2.0.8 Wizard; no workflow is executed.

Updated for the single-page flow (Addendum 3.15.8 point 12): the workflow
tiles and the visible Input Summary page are gone, so the former tile and
files-form checks are replaced by their 2.0.8 counterparts.
"""
import os
import sys
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

def main():
    from PySide6.QtWidgets import QApplication, QDialog
    from phase_studio.ui_style import apply_phase_studio_style
    from phase_studio import jana_superflip as js
    app = QApplication.instance() or QApplication([])
    apply_phase_studio_style(app)
    QDialog.exec = lambda self: QDialog.Rejected
    wizard = js._JanaWorkflowWizard([], None)
    wizard._adjust_dialog_size = lambda: None
    wizard.run()
    wizard.dialog.show()
    checks = 0
    def check(condition):
        nonlocal checks
        assert condition
        checks += 1
    check(wizard.backing_window_holder['win'] is None)
    wizard.dialog.resize(900, 820)
    for _ in range(10): app.processEvents()

    # 2.0.8: the Wizard opens on the processing page; the input summary
    # (files form) lives in a hidden internal context and never shows.
    check(wizard.stack.currentWidget() is wizard.page2)
    check(not wizard.page1.isVisibleTo(wizard.dialog))
    wizard.files_toggle.setChecked(True)
    for _ in range(10): app.processEvents()
    check(not wizard.files_form_widget.isVisibleTo(wizard.dialog))
    wizard.files_toggle.setChecked(False)
    for _ in range(10): app.processEvents()
    check(not wizard.files_form_widget.isVisibleTo(wizard.dialog))

    # 2.0.8: the removed workflow tiles must stay removed.
    for gone in ('original_superflip_tile', 'superflip_sharped_tile',
                 'autosolve_tile', 'professional_mode_tile'):
        check(not hasattr(wizard, gone))

    for width, height in [(900, 820), (740, 580)]:
        wizard.dialog.resize(width, height)
        for _ in range(10): app.processEvents()
        wizard._size_stack_to_current_page(wizard.dialog.width())
        for _ in range(10): app.processEvents()
        check(not wizard.scroll_area.isAncestorOf(wizard.cancel_button))
        check(wizard.cancel_button.isVisible())
    check(wizard.backing_window_holder['win'] is None)
    wizard.dialog.close()
    print(f'All {checks} checks passed.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
