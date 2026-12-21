"""2.0.8 Addendum 3.16.25 §3: the powder Enabled checkbox paints a visible check.

The widget-QSS era drew a solid navy square for the checked state with no
check glyph (QSS cannot draw one), so the toggle read as a plain colored
block. The checkbox now paints itself: bordered box when unchecked, navy
box with a contrasting WHITE check glyph when checked, across DPI 100 %,
125 % and 150 %, and in the disabled state the glyph stays visible.

This suite renders the actual widget to an image and checks pixels -- no
screenshot infrastructure needed.
"""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QImage, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QCheckBox, QWidget


class CheckGlyphPixelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _indicator_image(self, dpi_scale: float) -> QImage:
        """Render a standalone checkbox the way the wizard builds it."""
        # Re-enter the same construction path as the wizard: a locally
        # defined _CheckGlyphBox subclass. Build a fresh wizard-free
        # instance via the module's page2 factory is heavy; instead the
        # paint code is exercised through the wizard in the geometry
        # suites. Here we render the real wizard checkbox directly.
        from test_wizard_text_clipping import write_inflip
        from unittest.mock import patch
        import tempfile
        from phase_studio.ui_style import apply_phase_studio_style
        apply_phase_studio_style(self.app)
        from phase_studio import jana_superflip as js

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        binaries = root / 'Jana' / 'SUPERFLIP'
        binaries.mkdir(parents=True)
        for binary in ('superflip.exe', 'EDMA.exe'):
            (binaries / binary).write_bytes(b'fixture')
        inflip = write_inflip(root)
        inflip.write_text(inflip.read_text(encoding='utf8').replace(
            'dataformat amplitude', 'dataformat intensity fwhm'), encoding='utf8')
        from PySide6.QtWidgets import QDialog
        with patch.object(js, 'application_dir', lambda: binaries), \
                patch.object(QDialog, 'exec', return_value=QDialog.Rejected):
            wizard = js._JanaWorkflowWizard([], inflip)
            wizard.run()
        wizard.dialog.hide()
        box = wizard.powder_enabled_checkbox
        box.setEnabled(True)
        # Give the widget a deterministic size at the requested DPI.
        box.setStyleSheet('')
        box.resize(box.sizeHint())
        image = QImage(int(box.width() * dpi_scale), int(box.height() * dpi_scale),
                      QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        from PySide6.QtGui import QPainter
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.scale(dpi_scale, dpi_scale)
        box.render(painter, QPoint(0, 0), QRegion(), QWidget.RenderFlags())
        painter.end()
        wizard.dialog.close()
        return image, box

    def _box_region(self, image: QImage):
        """Sample only the indicator strip at the left edge (first quarter
        of the widget width); the bold navy 'Enabled' text must not be
        mistaken for the checked fill."""
        w, h = image.width(), image.height()
        xs = range(0, max(2, w // 4), max(1, w // 60))
        ys = range(0, h, max(1, h // 30))
        return xs, ys

    def _has_white_glyph(self, image: QImage) -> bool:
        xs, ys = self._box_region(image)
        white = 0
        for y in ys:
            for x in xs:
                c = image.pixelColor(x, y)
                # The glyph pen is pure #ffffff; the unchecked fill is
                # #f4f7fc (244,247,252) and must NOT count as a glyph.
                if c.red() >= 250 and c.green() >= 250 and c.blue() >= 250:
                    white += 1
        return white >= 3

    def _has_navy_box(self, image: QImage) -> bool:
        xs, ys = self._box_region(image)
        navy = 0
        for y in ys:
            for x in xs:
                c = image.pixelColor(x, y)
                if abs(c.red() - 0x00) < 70 and abs(c.green() - 0x5a) < 70 and abs(c.blue() - 0x9e) < 70 \
                        and c.blue() > c.red():
                    navy += 1
        return navy >= 8

    def _has_light_box_border(self, image: QImage) -> bool:
        # unchecked: border #5b7fb5, fill #f4f7fc
        xs, ys = self._box_region(image)
        border = 0
        for y in ys:
            for x in xs:
                c = image.pixelColor(x, y)
                if abs(c.red() - 0x5b) < 60 and abs(c.green() - 0x7f) < 60 and abs(c.blue() - 0xb5) < 60:
                    border += 1
        return border >= 4

    def test_checked_has_white_check_in_navy_box_at_dpi_100(self):
        image, box = self._indicator_image(1.0)
        box.setChecked(True)
        from PySide6.QtGui import QImage as QI, QPainter
        img2 = QI(image.width(), image.height(), QI.Format.Format_ARGB32)
        img2.fill(Qt.GlobalColor.transparent)
        p = QPainter(img2)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.scale(1.0, 1.0)
        box.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlags())
        p.end()
        self.assertTrue(self._has_navy_box(img2), 'checked box must be navy')
        self.assertTrue(self._has_white_glyph(img2), 'checked box must show a white check glyph')

    def test_unchecked_has_bordered_empty_box(self):
        image, box = self._indicator_image(1.0)
        box.setChecked(False)
        from PySide6.QtGui import QImage as QI, QPainter
        img2 = QI(image.width(), image.height(), QI.Format.Format_ARGB32)
        img2.fill(Qt.GlobalColor.transparent)
        p = QPainter(img2)
        box.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlags())
        p.end()
        self.assertFalse(self._has_navy_box(img2), 'unchecked box must not be solid navy')
        self.assertFalse(self._has_white_glyph(img2), 'unchecked box must not show a check glyph')
        self.assertTrue(self._has_light_box_border(img2), 'unchecked box must keep a visible border')

    def test_checked_white_check_visible_at_dpi_125_and_150(self):
        for scale in (1.25, 1.5):
            image, box = self._indicator_image(scale)
            box.setChecked(True)
            from PySide6.QtGui import QImage as QI, QPainter
            img2 = QI(image.width(), image.height(), QI.Format.Format_ARGB32)
            img2.fill(Qt.GlobalColor.transparent)
            p = QPainter(img2)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.scale(scale, scale)
            box.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlags())
            p.end()
            self.assertTrue(self._has_navy_box(img2), f'navy box at DPI {scale}')
            self.assertTrue(self._has_white_glyph(img2), f'white check glyph at DPI {scale}')

    def test_disabled_checked_keeps_visible_glyph(self):
        image, box = self._indicator_image(1.0)
        box.setChecked(True)
        box.setEnabled(False)
        from PySide6.QtGui import QImage as QI, QPainter
        img2 = QI(image.width(), image.height(), QI.Format.Format_ARGB32)
        img2.fill(Qt.GlobalColor.transparent)
        p = QPainter(img2)
        box.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlags())
        p.end()
        self.assertTrue(self._has_white_glyph(img2), 'disabled+checked must still show the white glyph')
        self.assertFalse(self._has_navy_box(img2), 'disabled box is muted, not full navy')

    def test_single_round_note_text_is_short(self):
        from test_wizard_text_clipping import write_inflip
        from unittest.mock import patch
        import tempfile
        from phase_studio import jana_superflip as js
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        binaries = root / 'Jana' / 'SUPERFLIP'
        binaries.mkdir(parents=True)
        for binary in ('superflip.exe', 'EDMA.exe'):
            (binaries / binary).write_bytes(b'fixture')
        inflip = write_inflip(root)
        inflip.write_text(inflip.read_text(encoding='utf8').replace(
            'dataformat amplitude', 'dataformat intensity fwhm'), encoding='utf8')
        from PySide6.QtWidgets import QDialog
        with patch.object(js, 'application_dir', lambda: binaries), \
                patch.object(QDialog, 'exec', return_value=QDialog.Rejected):
            wizard = js._JanaWorkflowWizard([], inflip)
            wizard.run()
        wizard.dialog.hide()
        wizard.cycles.setValue(1)
        reason = wizard._powder_unavailable_reason()
        self.assertEqual(reason, 'Requires at least two rounds.')
        wizard.dialog.close()


if __name__ == '__main__':
    unittest.main()
