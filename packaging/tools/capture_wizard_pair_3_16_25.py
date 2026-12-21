"""(Addendum 3.16.25 §10/§11) final wizard screenshots at the user's exact
reference dimensions: powder off 950x846 and powder on 950x1086.
"""
import os, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.pop('SHARPED_API_TOKEN', None)

from PySide6.QtCore import QRect
from PySide6.QtGui import QScreen
from PySide6.QtWidgets import QApplication, QDialog

from phase_studio import jana_superflip as js
from phase_studio.credentials import CredentialStore
from phase_studio.ui_style import apply_phase_studio_style
from test_wizard_text_clipping import write_inflip

OUT = ROOT / 'build' / 'addendum_3_16_25'
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    qt = QApplication([])
    apply_phase_studio_style(qt)

    def settle(w, rounds: int = 25):
        for _ in range(rounds):
            qt.processEvents()
        w._size_stack_to_current_page(w.dialog.width())
        for _ in range(rounds):
            qt.processEvents()

    def pump(w):
        from PySide6.QtTest import QTest
        deadline = time.monotonic() + 4
        while w.model_cache.get('inflight') and time.monotonic() < deadline:
            qt.processEvents()
            w.refresh_timer.timeout.emit()
            QTest.qWait(5)

    with tempfile.TemporaryDirectory() as tmp, \
            patch.object(QScreen, 'availableGeometry', return_value=QRect(0, 0, 1920, 1040)):
        base = Path(tmp)
        source = write_inflip(base)
        source.write_text(
            source.read_text(encoding='utf8').replace(
                'dataformat amplitude', 'dataformat intensity fwhm'),
            encoding='utf8')
        jana = base / 'Jana'
        (jana / 'SUPERFLIP').mkdir(parents=True)
        for name in ('superflip.exe', 'EDMA.exe'):
            (jana / 'SUPERFLIP' / name).write_bytes(b'UI fixture never executed')

        peak, seed = js.SHARPED_ONE_CYCLE_MODEL, js.SHARPED_ITERATIVE_MODEL

        def models(_client):
            return SimpleNamespace(models=[peak, seed, 'Extra catalogue model'],
                                    default_model=seed, provenance='offline')

        with patch.object(js, 'application_dir', lambda: jana), \
                patch.object(js, 'credential_store', CredentialStore(backend=None)), \
                patch.object(QDialog, 'exec', lambda self: QDialog.Rejected), \
                patch.object(js.SharpEDServerClient, 'get_models', models):
            w = js._JanaWorkflowWizard([], source)
            w.run()
            w.dialog.show()
            settle(w)
            pump(w)
            settle(w)
            w.cycles.setValue(2)

            # --- powder OFF at the user's reference size ---
            w.powder_enabled_checkbox.setChecked(False)
            w._refresh_run_validation_message()
            w.dialog.resize(950, 846)
            settle(w)
            off = OUT / 'wizard-powder-off-950x846.png'
            assert w.dialog.grab().save(str(off)), 'grab failed'
            print(f'saved {off} ({w.dialog.width()}x{w.dialog.height()})')

            # --- powder ON at the user's reference size ---
            with patch.object(w, '_map_feedback_wavelength',
                              return_value=(1.541866, 'Jana2020 .m90 file')):
                w.powder_enabled_checkbox.setChecked(True)
                w.powder_mix_spin.setValue(25.0)
                w._refresh_run_validation_message()
                w.dialog.resize(950, 1086)
                settle(w)
            on = OUT / 'wizard-powder-on-950x1086.png'
            assert w.dialog.grab().save(str(on)), 'grab failed'
            print(f'saved {on} ({w.dialog.width()}x{w.dialog.height()})')
            w.dialog.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
