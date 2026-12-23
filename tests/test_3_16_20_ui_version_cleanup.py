"""Addendum 3.16.20 -- user-facing UI shows the display version only.

Development/build-provenance markers (the "-development" suffix,
"Development" labels, commit hash, build timestamp, packaging variant,
dirty flag) must not appear on visible UI surfaces (badges, titles,
tooltips, accessible names). Full identity stays available in the About
collapsible diagnostics, the execution log and --build-id.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_ui_version_cleanup_suite():
    result = subprocess.run([sys.executable, __file__, '--child'], cwd=ROOT,
        env=os.environ | {'QT_QPA_PLATFORM': 'offscreen'},
        capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr


def check():
    sys.path[:0] = [str(ROOT)]
    from PySide6.QtWidgets import QApplication, QLabel
    from phase_studio.version import VERSION, display_version
    from phase_studio.about_ui import AboutDialog
    from phase_studio.update_ui import UpdateNotice
    from phase_studio.ui_branding import create_phase_studio_brand_header

    qt = QApplication([])
    assert display_version() == '2.0.8' and VERSION == '2.0.8-development'
    forbidden = ('-development', 'Development', 'dirty', 'experimental-onefile',
                 'without-qt-gl')

    def assert_clean(text, surface):
        for marker in forbidden:
            assert marker not in text, f'{surface} leaks {marker!r}: {text!r}'

    # 1) About dialog: clean badge, build identity only in collapsible details.
    about = AboutDialog(None, jana=False)
    about.show(); qt.processEvents()
    assert about.version_label.text() == '2.0.8'
    assert_clean(about.version_label.text(), 'About badge')
    assert not about.build_details.isVisible()
    about.diagnostics_button.setChecked(True)
    qt.processEvents()
    assert about.build_details.isVisible()
    details = about.build_details.text()
    assert VERSION in details and 'Build' in details
    assert_clean(about.citation, 'About citation')
    assert '-development' not in about.windowTitle()

    # 2) Shared brand header badge + tooltip stay clean.
    header = create_phase_studio_brand_header()
    badge = header.findChild(QLabel, 'versionBadge')
    assert badge.text() == '2.0.8'
    assert_clean(badge.toolTip(), 'brand badge tooltip')

    # 3) Update notice (installed ahead of published stable): neutral truth.
    from phase_studio.update_checker import Release
    class _Parent:
        pass
    notice = UpdateNotice(None, release=None, mode='standalone', failed=False,
                         latest_stable=Release((2, 0, 6)))
    assert notice.title.text() == 'No updates available'
    message = notice.message.text()
    assert 'newer than the latest stable release' in message
    assert 'Installed version: 2.0.8' in notice.versions.text()
    assert 'Latest stable release: 2.0.6' in notice.versions.text()
    assert_clean(message, 'update notice')
    assert_clean(notice.versions.text(), 'update notice versions')
    notice.close()

    print('OK: UI version cleanup suite passed')


if __name__ == '__main__':
    check()
