"""Addendum 3.16.13 visual/behaviour check: dominant processing panel,
collapsible powder intensity repartitioning, 0-100 % map contribution slider,
percent semantics, metadata line. Offline fixtures only."""
import os,sys,time,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
os.environ.setdefault('QT_QPA_PLATFORM','offscreen');os.environ['PHASE_STUDIO_STARTUP_PROBE']='1'
os.environ.pop('SHARPED_API_TOKEN',None)
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication,QDialog
from PySide6.QtTest import QTest
from phase_studio import jana_superflip as js
from phase_studio.credentials import CredentialStore
from phase_studio.ui_style import apply_phase_studio_style
OUT=ROOT/'build/addendum_3_16_13';OUT.mkdir(parents=True,exist_ok=True)
qt=QApplication([]);apply_phase_studio_style(qt)
def settle():
    for _ in range(80):qt.processEvents();QTest.qWait(5)
def snap(name,widget):
    settle();assert widget.grab().save(str(OUT/(name+'.png'))),name
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    QSettings.setDefaultFormat(QSettings.IniFormat);QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,tmp)
    imports=js._qt_imports
    factory=lambda org,name:QSettings(str(base/(name+'.ini')),QSettings.IniFormat)
    jana=base/'Jana';(jana/'SUPERFLIP').mkdir(parents=True)
    for name in ('superflip.exe','EDMA.exe'):(jana/'SUPERFLIP'/name).write_bytes(b'never executed')
    with patch.object(js,'_qt_imports',lambda:imports()|{'QSettings':factory}), \
         patch.object(js,'credential_store',CredentialStore(backend=None)), \
         patch.object(QDialog,'exec',lambda self:QDialog.Rejected), \
         patch.object(js,'application_dir',lambda:jana), \
         patch.object(js.SharpEDServerClient,'get_models',lambda self:SimpleNamespace(models=[js.SHARPED_ONE_CYCLE_MODEL,js.SHARPED_ITERATIVE_MODEL],default_model=js.SHARPED_ONE_CYCLE_MODEL)):
        powder=base/'powder.inflip'
        powder.write_text('title powder_fixture_31613\nperform CF\ndimension 3\ncell 10 11 12 90 90 90\n'
            'spacegroup P1\ncomposition C2\ndataformat intensity fwhm\nfbegin\n1 0 0 10 0.1\n2 0 0 8 0.2\nendf\n')
        w=js._JanaWorkflowWizard([],powder);w.run();w.dialog.show();settle()
        deadline=time.monotonic()+5
        while w.model_cache['inflight']:
            settle();w.refresh_timer.timeout.emit();QTest.qWait(5)
            assert time.monotonic()<deadline
        settle()
        w.cycles.setValue(3)
        assert w.feedback_is_powder,'fixture must be verified powder input'
        assert w.powder_group.isVisibleTo(w.dialog),'powder group shown for powder input'
        # Collapsed by default: only heading + short description + checkbox.
        assert not w.powder_parameters.isVisibleTo(w.dialog)
        assert w.powder_wavelength_status.isVisibleTo(w.powder_group)
        snap('31613-powder-collapsed',w.dialog)
        w.powder_enabled_checkbox.setChecked(True);settle()
        assert w.powder_parameters.isVisibleTo(w.dialog)
        w.powder_wavelength_spin.setValue(1.5406);settle()
        # Percent semantics: 0-100 with two-way slider synchronisation.
        assert w.powder_mix_spin.suffix()==' %'
        w.powder_mix_spin.setValue(35.0);settle()
        assert w.powder_mix_slider.value()==35
        w.powder_mix_slider.setValue(60);settle()
        assert abs(w.powder_mix_spin.value()-60.0)<1e-9
        assert w._check_run_validity() is None,'35-60 % contribution is not a no-op'
        assert w.processing_panel.isVisibleTo(w.dialog)
        assert w.input_metadata_line.text(),'metadata line populated'
        snap('31613-powder-expanded',w.dialog)
        w.powder_enabled_checkbox.setChecked(False);settle()
        assert not w.powder_parameters.isVisibleTo(w.dialog),'unchecked collapses parameters'
        w.dialog.close()
        # End-to-end backend conversion: build_options maps 0-100 % back to
        # the preserved 0-1 range (verified through run() like the unit
        # tests do; build_options itself is local to run()).
        p2=js._JanaWorkflowWizard([],powder)
        def configure(dialog):
            p2.powder_enabled_checkbox.setChecked(True)
            p2.powder_mix_spin.setValue(60.0)
            p2.result['action']='recycle'
            return QDialog.Accepted
        with patch.object(QDialog,'exec',configure): options=p2.run()
        assert abs(options.powder_map_ratio_mix-0.6)<1e-9,options.powder_map_ratio_mix
        p2.dialog.close()
print('PASS 3.16.13 powder UI: collapse, percent slider, metadata line, backend conversion')
