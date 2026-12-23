"""Opt-in source/frozen About diagnostics using real widgets, never network jobs."""
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch


def run(directory):
    from PySide6.QtCore import QRect, Qt, QUrl
    from PySide6.QtGui import QDesktopServices, QFontDatabase, QFontInfo, QScreen
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLabel, QTabWidget, QWidget
    from .about_ui import AboutDialog, LegalBrowser, show_about_dialog
    from .legal_content import legal_directory, source_text
    from .ui_branding import create_phase_studio_brand_header
    from .ui_style import apply_phase_studio_style

    output = Path(directory).absolute()
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    report = dict(offline=True, controlled_fixtures=True, physical_display=False,
                  platform=app.platformName(), profiles=[], screenshots=[])
    # Reproduce the previously broken initialization order before resolving UI
    # fonts. The backend may initially know only the application branding face.
    first_header = create_phase_studio_brand_header()
    report['fonts_before_ui'] = QFontDatabase.families()
    if os.environ.get('PHASE_STUDIO_ABOUT_UNSTYLED') != '1':
        apply_phase_studio_style(app)

    def settle():
        for _ in range(8):
            app.processEvents()

    def snap(name, widget):
        settle()
        assert widget.isVisible()
        assert widget.grab().save(str(output / (name + '.png')))
        report['screenshots'].append(name)

    def font_info(widget):
        info = QFontInfo(widget.font())
        return dict(requested=widget.font().family(), family=info.family(),
                    point_size=info.pointSizeF(), weight=int(info.weight()))

    def check_fonts(dialog):
        ordinary = [widget for widget in dialog.findChildren(QWidget)
                    if isinstance(widget, (QLabel, LegalBrowser))
                    and widget.objectName() not in ('brandTitle', 'brandSubtitle', 'brandLogo')]
        for widget in ordinary:
            assert QFontInfo(widget.font()).family() not in ('', 'Science Gothic'), widget.objectName()
        brand = dialog.findChild(QLabel, 'brandTitle')
        if brand:
            assert QFontInfo(brand.font()).family() == 'Science Gothic'

    scale = float(os.environ.get('QT_SCALE_FACTOR', '1'))
    viewport = QRect(0, 0, int(1920 / scale), int(1040 / scale))
    report.update(scale=scale, screen_logical=viewport.getRect())
    with patch.object(QScreen, 'availableGeometry', return_value=viewport):
        owner = QWidget()
        owner.setWindowTitle('Controlled About acceptance owner')
        owner.show()
        for jana in (False, True):
            prefix = 'jana' if jana else 'standalone'
            dialog = show_about_dialog(owner, jana=jana)
            settle()
            assert show_about_dialog(owner, jana=jana) is dialog
            assert dialog.tabs.count() == 4 and not dialog.findChildren(QTabWidget)
            assert dialog.tabs.currentIndex() == 0 and dialog.stack.currentIndex() == 0
            geometry = dialog.geometry()
            assert viewport.contains(dialog.frameGeometry())
            # Natural height now includes the integrated citation selector
            # (Addendum 3.16.29 §6); tab switches must not change geometry.
            assert 530 <= dialog.height() <= 600 or viewport.height() < 600
            check_fonts(dialog)
            profile = dict(profile=prefix, geometry=geometry.getRect(), dpr=dialog.devicePixelRatioF(),
                           body_font=font_info(dialog.findChild(QLabel, 'aboutBody')),
                           brand_font=font_info(dialog.findChild(QLabel, 'brandTitle')),
                           content_height=dialog.stack.height())
            for index, label in enumerate(('authors', 'license', 'third-party', 'citation')):
                dialog.tabs.setCurrentIndex(index)
                settle()
                assert dialog.stack.currentIndex() == index
                assert dialog.geometry() == geometry
                snap(prefix + '-' + label, dialog)
            dialog.tabs.setFocus(Qt.TabFocusReason)
            snap(prefix + '-focus-versus-selection', dialog)
            assert dialog.tabs.currentIndex() == 3
            # Test the actual citation action, including clipboard content.
            from PySide6.QtWidgets import QPushButton
            next(b for b in dialog.stack.currentWidget().findChildren(QPushButton)
                 if b.text() == 'Copy citation').click()
            assert QApplication.clipboard().text() == dialog.citation
            for name, third in (('LICENSE', False), ('THIRD_PARTY_NOTICES.md', True),
                                ('AUTHORS.md', False), ('CITATION.cff', False)):
                viewer = dialog.open_document(name, third_party=third, contacts=name == 'AUTHORS.md')
                settle()
                assert viewer.parentWidget() is dialog and viewer.isModal()
                assert viewer.raw_bytes == (legal_directory() / name).read_bytes()
                assert viewer.raw_text.replace('\r\n', '\n') == source_text(name)
                check_fonts(viewer)
                if name == 'AUTHORS.md':
                    snap(prefix + '-contacts-viewer', viewer)
                    viewer.browser.verticalScrollBar().setValue(viewer.browser.verticalScrollBar().maximum())
                    snap(prefix + '-collaboration-viewer', viewer)
                    viewer.original_authors.click()
                    assert 'SharpED' in viewer.browser.toPlainText()
                    snap(prefix + '-original-credits', viewer)
                elif name == 'CITATION.cff':
                    assert viewer.browser.toPlainText() == viewer.raw_text.replace('\r\n', '\n')
                    snap(prefix + '-citation-metadata', viewer)
                elif not third:
                    viewer.search.setText('permission')
                    viewer.find_next()
                    assert 'permission' in viewer.browser.textCursor().selectedText().lower()
                    viewer.copy_button.click()
                    assert QApplication.clipboard().text() == viewer.raw_text
                    with patch.object(QDesktopServices, 'openUrl', return_value=True) as opened:
                        viewer.original_button.click()
                        opened.assert_called_once_with(QUrl.fromLocalFile(str(legal_directory() / name)))
                    snap(prefix + '-mit-viewer', viewer)
                    profile['reader_font'] = font_info(viewer.browser)
                    viewer.original_layout.setChecked(True)
                    assert viewer.browser.toPlainText() == viewer.raw_text.replace('\r\n', '\n')
                    viewer.original_layout.setChecked(False)
                else:
                    selected = next((i for i, path in enumerate(viewer.paths) if path.name == 'GFDL-1.3.txt'),
                                    min(1, len(viewer.paths) - 1))
                    viewer.selector.setCurrentIndex(selected)
                    settle()
                    assert viewer.raw_bytes == viewer.path.read_bytes()
                    assert viewer.browser.toPlainText().strip()
                    # Reader reflow changes whitespace only for plain notices.
                    if viewer.path.suffix.lower() != '.md':
                        assert ''.join(viewer.raw_text.split()) == ''.join(viewer.browser.toPlainText().split())
                    assert viewer.browser.geometry().top() - viewer.source_label.geometry().bottom() < 20
                    snap(prefix + '-third-party-viewer', viewer)
                    # Optional asset: bundles that ship the rendered Qt notice
                    # (frozen Jana builds) are verified on it; source trees and
                    # bundles without it record the absence instead of dying
                    # in a StopIteration that masked all later checks.
                    html_notice = next((i for i, path in enumerate(viewer.paths)
                                       if path.name == 'Qt-third-party-notices.html'), None)
                    if html_notice is not None:
                        viewer.selector.setCurrentIndex(html_notice)
                        settle()
                        assert '<html' not in viewer.browser.toPlainText().lower()
                        assert 'Third-Party Code Used in Qt' in viewer.browser.toPlainText()
                        assert viewer.raw_bytes == viewer.path.read_bytes()
                        snap(prefix + '-qt-notices-rendered', viewer)
                    else:
                        profile['qt_notices_bundled'] = 'absent'
                    profile['selected_notice'] = viewer.source
                    profile['notice_count'] = len(viewer.paths)
                QTest.keyClick(viewer, Qt.Key_Escape)
                settle()
                assert not viewer.isVisible() and dialog.isVisible()
                assert dialog.geometry() == geometry
            QTest.keyClick(dialog, Qt.Key_Escape)
            settle()
            assert not dialog.isVisible()
            report['profiles'].append(profile)

        with patch.object(QScreen, 'availableGeometry', return_value=QRect(0, 0, 480, 520)):
            narrow = AboutDialog(owner, jana=False)
            narrow.show()
            settle()
            assert QRect(0, 0, 480, 520).contains(narrow.frameGeometry())
            assert narrow.rect().contains(narrow.close_button.geometry())
            check_fonts(narrow)
            snap('narrow-authors', narrow)
            profile = dict(geometry=narrow.geometry().getRect(),
                           content_scroll=narrow.stack.currentWidget().verticalScrollBar().maximum())
            assert narrow.tabs.count() == 4
            report['narrow'] = profile
            from PySide6.QtWidgets import QPushButton
            action = next(b for b in narrow.stack.currentWidget().findChildren(QPushButton)
                          if b.text() == 'Contacts and credits')
            action.setFocus(Qt.TabFocusReason)
            narrow.stack.currentWidget().ensureWidgetVisible(action)
            settle()
            from PySide6.QtCore import QPoint
            panel = narrow.stack.currentWidget()
            assert panel.viewport().rect().contains(QRect(action.mapTo(panel.viewport(), QPoint()), action.size()))
            snap('narrow-authors-action', narrow)
            narrow.close()
        with patch.object(QScreen, 'availableGeometry', return_value=QRect(0, 0, 640, 360)):
            short = AboutDialog(owner, jana=True)
            short.show()
            settle()
            assert QRect(0, 0, 640, 360).contains(short.frameGeometry())
            assert short.rect().contains(short.close_button.geometry())
            report['short'] = dict(geometry=short.geometry().getRect(), content_height=short.stack.height())
            snap('short-screen-authors', short)
            panel = short.stack.currentWidget()
            action = next(b for b in panel.findChildren(QPushButton) if b.text() == 'Contacts and credits')
            action.setFocus(Qt.TabFocusReason)
            panel.ensureWidgetVisible(action)
            settle()
            assert panel.viewport().rect().contains(QRect(action.mapTo(panel.viewport(), QPoint()), action.size()))
            snap('short-screen-authors-action', short)
            short.close()
        owner.close()
    first_header.deleteLater()
    originals = ('LICENSE', 'AUTHORS.md', 'CITATION.cff', 'THIRD_PARTY_NOTICES.md')
    report['legal_sha256'] = {name: hashlib.sha256((legal_directory() / name).read_bytes()).hexdigest()
                              for name in originals}
    report['passed'] = True
    (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    return 0
