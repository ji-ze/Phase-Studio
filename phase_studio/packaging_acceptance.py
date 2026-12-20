"""Explicit frozen-package diagnostics; no login or remote scientific jobs.

This path is entered only with --packaging-acceptance and a caller-selected
output directory. All settings/credentials are isolated for the diagnostic run.
An additional opt-in saved-map check exercises local native EDMA only.
"""
import json,os,time,hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def run(directory):
    if os.environ.get('PHASE_STUDIO_INTERACTIVE_GUI_ACCEPTANCE') == '1':
        from .interactive_gui_acceptance import run as run_interactive
        return run_interactive(directory)
    if os.environ.get('PHASE_STUDIO_NATIVE_HANDOFF_ACCEPTANCE') == '1':
        from .handoff_acceptance import run as run_handoff
        return run_handoff(directory)
    if os.environ.get('PHASE_STUDIO_GUI_POLISH_ACCEPTANCE') == '1':
        from .gui_polish_acceptance import run as run_gui_polish
        return run_gui_polish(directory)
    if os.environ.get('PHASE_STUDIO_ABOUT_UI_ACCEPTANCE') == '1':
        from .about_ui_acceptance import run as run_about_ui
        return run_about_ui(directory)
    if os.environ.get('PHASE_STUDIO_INPUT_UI_ACCEPTANCE')=='1':
        from .input_ui_acceptance import run as run_input_ui
        try:
            return run_input_ui(directory)
        except Exception as error:
            import traceback
            output=Path(directory)
            output.mkdir(parents=True,exist_ok=True)
            (output/'report.json').write_text(json.dumps(dict(passed=False,error=str(error),error_type=type(error).__name__,technical_details=traceback.format_exc())),encoding='utf8')
            raise SystemExit(1)
    if os.environ.get('PHASE_STUDIO_MAP_LOADING_ACCEPTANCE_INPUT'):
        from .map_loading_acceptance import run as run_map_loading
        return run_map_loading(directory,os.environ['PHASE_STUDIO_MAP_LOADING_ACCEPTANCE_INPUT'])
    if os.environ.get('PHASE_STUDIO_EDMA_ACCEPTANCE_INPUT'):
        from .edma_acceptance import run_saved_map_check
        return run_saved_map_check(directory, os.environ['PHASE_STUDIO_EDMA_ACCEPTANCE_INPUT'])
    directory=Path(directory).absolute();directory.mkdir(parents=True,exist_ok=True)
    responsive=os.environ.get('PHASE_STUDIO_RESPONSIVE_ACCEPTANCE')=='1'
    started=time.perf_counter();report: dict[str, object]={'offline':True,'scientific_run':False,'real_jana':False,'controlled_fixtures':True}
    os.environ['PHASE_STUDIO_STARTUP_PROBE']='1'
    from PySide6.QtCore import QSettings,QTimer,QLocale,Qt,QRect
    from PySide6.QtGui import QScreen
    from PySide6.QtWidgets import QApplication,QDialog,QFileDialog,QToolButton
    from PySide6.QtTest import QTest
    from . import credentials
    from .credentials import CredentialStore
    store=CredentialStore(backend=None)
    credentials.credential_store=store
    from . import jana_superflip as js,update_ui
    from .ui_style import apply_phase_studio_style
    from .version import VERSION
    app=QApplication.instance() or QApplication([]);apply_phase_studio_style(app)
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,str(directory/'settings'))
    screen_patch=None
    if app.platformName()=='offscreen' or responsive:
        # Explicit 1920x1040 physical acceptance viewport; the offscreen
        # plugin's small default is not a representative high-DPI monitor.
        scale=float(os.environ.get('QT_SCALE_FACTOR','1'))
        width,height=map(int,os.environ.get('PHASE_STUDIO_ACCEPTANCE_SCREEN','1920x1040').split('x'))
        screen_patch=patch.object(QScreen,'availableGeometry',return_value=QRect(0,0,int(width/scale),int(height/scale)))
        screen_patch.start()
    factory=lambda org,name:QSettings(str(directory/(name+'.ini')),QSettings.IniFormat)
    state=update_ui.UpdateState(factory('PhaseStudio','updates'),directory/'updates.lock');state.set_enabled(False)
    app._phase_studio_updates=update_ui.UpdateService(app,state=state,automatic_allowed=False)
    programs=directory/'Jana'/'SUPERFLIP';programs.mkdir(parents=True,exist_ok=True)
    for name in ('superflip.exe','EDMA.exe'):(programs/name).write_bytes(b'Never execute: path-resolution fixture')
    source=directory/'input.inflip'
    source.write_text('title packaging_fixture\nperform CF\noutputformat xplor\ndimension 3\ncell 10 11 12 90 90 90\nspacegroup P1\ncomposition C2\ndataformat intensity\nfbegin\n1 0 0 10\n0 1 0 20\nendf\n',encoding='utf8')
    if responsive:
        # Controlled powder data, never a user's project or real API job.
        source.write_text('title responsive_fixture\nperform CF\noutputformat xplor\ndimension 3\ncell 8.2512 18.8436 6.7032 90 92.58 90\nspacegroup P1\ncomposition C9 O N Cl\ndataformat intensity fwhm\nfbegin\n'+
                          '\n'.join(f'{i%8-4} {i//8%8-4} {i//64+1} {10000 if i==343 else (i%50+1)/10} {0.05+i%7*.001}' for i in range(344))+'\nendf\n',encoding='utf8')
    source_bytes=source.read_bytes()
    def settle():
        for _ in range(20):app.processEvents()
    screenshots=[]
    def snap(name,widget):
        settle();assert widget.isVisible()
        assert widget.grab().save(str(directory/(name+'.png')))
        screenshots.append(name)
    try:
        imports=js._qt_imports
        with patch.object(js,'_qt_imports',lambda:imports()|{'QSettings':factory}),patch.object(js,'credential_store',store),\
                patch.object(js,'application_dir',lambda:programs.parent),patch.object(QDialog,'exec',lambda self:QDialog.Rejected),\
                patch.object(js.SharpEDServerClient,'get_models',lambda self:SimpleNamespace(models=[js.SHARPED_ONE_CYCLE_MODEL,js.SHARPED_ITERATIVE_MODEL],default_model=js.SHARPED_ONE_CYCLE_MODEL,provenance='offline')):
            # Preflight (superflip/EDMA/SharpED reachability) is a separate
            # deployment concern; this harness exercises the packaged GUI only,
            # so the remediation loop is bypassed the same way the model
            # catalogue is (offline fixtures above).
            preflight_patch=patch.object(js._JanaWorkflowWizard,'_ensure_workflow_requirements',lambda self,needs_sharped:True)
            preflight_patch.start()
            wizard=js._JanaWorkflowWizard([],source);wizard.run();wizard.dialog.show();settle()
            # run() stops refresh_timer after the patched QDialog.exec returns;
            # restart it so the asynchronous model fetch can complete under the
            # harness's processEvents() loop exactly as the real event loop would.
            if wizard.model_cache['inflight'] and not wizard.refresh_timer.isActive():
                wizard.refresh_timer.start()
            readiness=dict(version=VERSION,pid=os.getpid(),visible=wizard.dialog.isVisible(),platform=app.platformName(),
                locale=QLocale.system().name(),ready_seconds=time.perf_counter()-started,title=wizard.dialog.windowTitle())
            (directory/'visible.json').write_text(json.dumps(readiness),encoding='utf8')
            assert readiness['visible'];report.update(readiness)
            snap('01-wizard',wizard.dialog)
            report['initial_geometry']=wizard.dialog.geometry().getRect()
            report['workflow_scroll']=wizard.scroll_area.verticalScrollBar().maximum()
            if responsive and report['workflow_scroll']:
                wizard.scroll_area.verticalScrollBar().setValue(report['workflow_scroll']);snap('01c-workflow-scrolled',wizard.dialog)
                wizard.scroll_area.verticalScrollBar().setValue(0);settle()
            if responsive:
                initial=wizard.dialog.geometry()
                wizard.dialog.resize(max(640,initial.width()-80),max(400,initial.height()-80));snap('01b-manual-resize',wizard.dialog)
                wizard.dialog.setGeometry(initial);settle()
                report['all_cards_visible']=all(wizard.scroll_area.viewport().rect().contains(w.mapTo(wizard.scroll_area.viewport(),w.rect().bottomRight())) for w in
                    (wizard.map_group,wizard.cycles_row,wizard.model,wizard.primary_button))
            if os.environ.get('PHASE_STUDIO_ACCEPTANCE_STARTUP_ONLY')=='1':
                report['ok']=True
            else:
                # 2.0.8 single-page Jana Wizard: the removed 2.0.0 action tiles
                # (superflip_sharped_tile etc.) are replaced by the always-visible
                # "Superflip + SharpED rounds" configuration directly on page2.
                settle()
                deadline=time.monotonic()+10
                while wizard.model_cache['inflight']:
                    settle();QTest.qWait(10);assert time.monotonic()<deadline
                wizard.cycles.setValue(3)
                if responsive:
                    snap('02a-configuration',wizard.dialog)
                    wizard.model.showPopup();snap('02b-model-popup',wizard.model.view().window());wizard.model.hidePopup()
                # 2.0.8 single-page Wizard: powder feedback controls live on the
                # configuration page (page2) and are exercised BEFORE the
                # primary button accepts the dialog; there is no page3 anymore.
                if responsive:
                    wizard.powder_enabled_checkbox.setChecked(True);settle();snap('02c-feedback-enabled',wizard.dialog)
                    report['powder_applicable']=wizard.feedback_is_powder
                    report['wavelength_missing']=wizard._map_feedback_wavelength()[0]==0
                    wizard.powder_wavelength_spin.setValue(1.5406);settle();snap('02d-feedback-manual-wavelength',wizard.dialog)
                    report['manual_wavelength']=wizard._map_feedback_wavelength()[0]
                    source.with_suffix('.m90').write_text('lambda 1.541866\nend\n',encoding='utf8')
                    wizard.powder_wavelength_spin.setValue(0);settle();snap('02dd-feedback-automatic-wavelength',wizard.dialog)
                    assert wizard._map_feedback_wavelength()[0]==1.541866
                    report['automatic_wavelength']=wizard._map_feedback_wavelength()[0]
                    if wizard.scroll_area.verticalScrollBar().maximum():
                        wizard.scroll_area.verticalScrollBar().setValue(wizard.scroll_area.verticalScrollBar().maximum())
                        snap('02de-feedback-scrolled-footer',wizard.dialog)
                    wizard.scroll_area.verticalScrollBar().setValue(0);settle()
                if responsive:
                    # 2.0.8: powder repartitioning additionally requires a
                    # verified HKL column format, which this packaging harness
                    # deliberately does not load; re-disable the control so the
                    # Run path itself stays exercisable (format verification has
                    # its own scientific test coverage).
                    wizard.powder_enabled_checkbox.setChecked(False);settle()
                wizard.primary_button.click();settle()
                assert wizard.result['action']=='recycle'
                report['wizard_navigation']=True
                from .sharped_access import SharpEDAccessDialog
                access=SharpEDAccessDialog(wizard.dialog,store=store);access.show();snap('03-account',access);access.close()
                menu=wizard.update_menu.menu();menu.popup(wizard.update_menu.mapToGlobal(wizard.update_menu.rect().bottomLeft()));snap('04-menu',menu);menu.hide()
                assert js.resolve_active_jana_superflip(programs)==programs/'superflip.exe'
                report['superflip_resolution']=True
        if not report.get('ok'):
            from . import app as a,hkl_diagnostics as hd,hkl_diagnostics_ui as hu,structure_camera as camera,result_selection as selection
            _check_scientific_interchange(a, report, directory)
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
            import numpy as np,gemmi
            with patch.object(a,'QSettings',factory),patch.object(camera,'QSettings',factory),patch.object(selection,'QSettings',factory),\
                    patch.object(a.IterativeSuperflipPipelineQtGUI,'load_settings',lambda self:None),\
                    patch.object(a.IterativeSuperflipPipelineQtGUI,'save_settings',lambda self:None),\
                    patch.object(a.IterativeSuperflipPipelineQtGUI,'refresh_sharped_models',lambda self:None):
                backend=a.IterativeSuperflipPipelineQtGUI();backend.timer.stop()
                _check_feedback_significance(a, backend, wizard, report, directory, snap)
                hkl=directory/'fixture.hkl'
                hkl.write_text('\n'.join(f'{i%8-4} {i//8%8-4} {i//64+1} {10000 if i==343 else (i%50+1)/10} {0.05+i%7*.001}' for i in range(344)) if responsive else
                               '\n'.join(f'{h} {k} 1 {h*k+.125} .0527' for h in range(1,8) for k in range(1,7)))
                mode=a.REFLECTION_DATA_MODE_INTENSITY_FWHM
                raw=list(hd.read_diagnostic_reflections(hkl,mode)[0]);cell=gemmi.UnitCell(8.2512,18.8436,6.7032,90,92.58,90);sg=gemmi.SpaceGroup('P 1 21/n 1')
                loaded=a.HklLoadResult(hkl,mode,cell,sg,sg.xhm(),'Controlled packaging fixture',*a.reflection_columns_for_mode(mode),raw,a.merge_duplicate_reflections(raw))
                loaded.diagnostics=hd.build_diagnostics(loaded,fwhm_units='degrees_2theta',overlap_groups={(1,1,1):1,(2,1,1):1})
                analysis=a.analyze_hkl_data(hkl,mode,cell,sg,sg.xhm(),loaded.source_note,_loaded=loaded)
                diagnostics=hu.presentation_report(analysis)
                diagnostics.export_json(directory/'hkl-report.json',analysis);hd.export_shell_csv(directory/'hkl-report.csv',diagnostics)
                validation=hu.validation_dialog(backend,loaded);validation.show();snap('05-hkl-validation',validation)
                if responsive:
                    assert validation.hkl_table.model().rowCount()==344
                    validation.hkl_table.scrollToBottom();snap('05b-validation-last-records',validation)
                    validation.hkl_table.sortByColumn(3,Qt.DescendingOrder);snap('05c-validation-numeric-sort',validation)
                    assert validation.hkl_table.model().index(0,3).data(Qt.UserRole)==10000
                    validation.hkl_table.selectRow(0);validation.hkl_copy_selected_button.click();snap('05d-validation-copy',validation)
                validation.close()
                complete=hu.completeness_dialog(backend,analysis);complete.show();snap('06-completeness',complete)
                if responsive:
                    complete.hkl_histogram_focus.setCurrentIndex(1);snap('06b-histogram-detail',complete)
                    complete.hkl_histogram_focus.setCurrentIndex(0);snap('06c-histogram-full',complete)
                    advanced=hu._detail_dialog(complete,diagnostics);advanced.show()
                    for index in range(7):
                        advanced.hkl_details_tabs.setCurrentIndex(index);snap('06d-advanced-'+str(index),advanced)
                    advanced.close()
                for index in range(complete.hkl_plot_tabs.count()):
                    complete.hkl_plot_tabs.setCurrentIndex(index);snap('07-plots-'+str(index),complete)
                for extension in ('png','pdf','svg'):
                    complete.hkl_figure.savefig(directory/('completeness.'+extension))
                report['plots']=True;report['hkl_records']=len(raw);complete.close()
                figure=Figure(figsize=(7,4));canvas=FigureCanvasQTAgg(figure)
                grid=np.arange(256,dtype=float).reshape(16,16)/255;figure.add_subplot().imshow(grid)
                canvas.show();canvas.draw();snap('08-density-array',canvas)
                # Matplotlib may advertise AVIF even if the frozen Pillow
                # deliberately omits its codec. Only report formats that
                # actually exported successfully from this executable.
                available_formats=[];unavailable_formats={}
                for extension in canvas.get_supported_filetypes():
                    if extension in ('pgf','eps','ps'):continue  # external TeX/PostScript is not an acceptance prerequisite
                    try:
                        figure.savefig(directory/('image-format.'+extension))
                    except (RuntimeError, ValueError, OSError) as exc:
                        unavailable_formats[extension]=str(exc)
                        if extension != 'avif':
                            raise  # An unexpected failure must fail acceptance.
                    else:
                        available_formats.append(extension)
                report['image_formats']=sorted(available_formats)
                report['unavailable_image_formats']=unavailable_formats
                report['avif_export_available']='avif' in available_formats
                report['array_sha256']=hashlib.sha256(grid.tobytes()).hexdigest();canvas.close()
                from .map_quality import ResultCandidate,MapQualityMetrics,ValidationProfile,profile_definition,recommend_best_result
                from .result_selection import ResultSelectionDialog,create_result_preview_host
                cif=directory/'structure.cif'
                cif.write_text("data_fixture\n_cell_length_a 10\n_cell_length_b 10\n_cell_length_c 10\n_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n_space_group_name_H-M_alt 'P 1'\nloop_\n_atom_site_label\n_atom_site_type_symbol\n_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\nC1 C 0.1 0.1 0.1\nO1 O 0.22 0.1 0.1\n")
                from .xplor_io import XplorMap,write_xplor_map,read_xplor_map
                density=np.arange(64,dtype=float).reshape(4,4,4)/63
                map_path=directory/'controlled-map.xplor'
                write_xplor_map(map_path,XplorMap('Controlled packaging fixture',(4,0,3,4,0,3,4,0,3),(10,10,10,90,90,90),'ZYX',density))
                assert np.allclose(read_xplor_map(map_path).data,density.ravel(),atol=1e-5)
                report['map_array_sha256']=hashlib.sha256(density.tobytes()).hexdigest()
                candidates=[ResultCandidate(cycle=i,source='superflip',map_path=str(map_path),structure_path=str(cif),metrics=MapQualityMetrics(amplitude_rf=.3/i),candidate_id='controlled-'+str(i),edma_sigma=1.,unit_cell=(10,10,10,90,90,90),space_group='P 1',edma_asu_composition='C1 O1') for i in (1,2,3)]
                profile=ValidationProfile.REFERENCE_FREE
                selector=ResultSelectionDialog(backend,candidates,[],profile,profile_definition(profile),recommend_best_result(profile,candidates),recommend_best_result(profile,[]),
                    superflip_tab_available=True,sharped_tab_available=False,initial_source='superflip',map_feedback_intensity_enabled=False,jana_context=False,
                    preview_host=create_result_preview_host(backend,gemmi.UnitCell(10,10,10,90,90,90),30,-60),parse_structure=a.parse_cif_atoms,reference_atoms=[],source_title=lambda source:'Superflip',feedback_directory=directory/'review-run')
                selector.show();selector.resize(1200,760);snap('09-result-selection',selector)
                assert selector._resolved_preview is not None and selector._action_button.isEnabled()
                before=selector._resolved_preview
                camera_button=next(button for button in selector.findChildren(QToolButton) if button.text()=='Camera')
                camera_button.menu().popup(camera_button.mapToGlobal(camera_button.rect().bottomLeft()))
                snap('09a-camera',camera_button.menu());camera_button.menu().hide()
                selector._open_fullscreen();settle()
                detached=next(w for w in app.topLevelWidgets() if w is not selector and w.isFullScreen())
                snap('10-fullscreen',detached);detached.close()
                assert selector._resolved_preview==before
                report['rendered_atoms']=len(before.atoms);report['candidate_id']=selector.preview_candidate_id
                cfg=_check_lambda_camera(a, backend, cif, report, directory, snap)
                _check_final_review(a,backend,selector,candidates,map_path,cif,cfg,report,directory,snap)
                selector.close();backend.close()
            dialog=QFileDialog(wizard.dialog,'Phase Studio controlled file-dialog acceptance',str(directory));dialog.setFileMode(QFileDialog.ExistingFile)
            QTimer.singleShot(250,dialog.reject);dialog.exec();report['file_dialog_open_close']=True
            from .error_reporting import build_error_report,show_phase_studio_error
            def close_error():
                for w in app.topLevelWidgets():
                    if w.objectName()=='phaseStudioErrorDialog':snap('11-error',w);w.reject()
            QTimer.singleShot(100,close_error);show_phase_studio_error(wizard.dialog,build_error_report(ValueError('Controlled packaging check'),subsystem='Packaging',operation='Offline acceptance'))
            from .ui_branding import phase_studio_brand_runtime_report
            report['branding']=phase_studio_brand_runtime_report('packaging-acceptance')
            report['original_input_unchanged']=source.read_bytes()==source_bytes
            assert report['original_input_unchanged']
            report['ok']=True
    except Exception as exc:
        import traceback
        report.update(ok=False,error_type=type(exc).__name__,details=traceback.format_exc())
    finally:
        report['screenshots']=screenshots
        (directory/'acceptance.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf8')
        for widget in app.topLevelWidgets():widget.close()
        settle()
        if screen_patch is not None:screen_patch.stop()
    return 0 if report.get('ok') else 1


def _check_scientific_interchange(a, report, directory):
    """Actual bundled numerical execution; no native or remote process mocks."""
    import numpy as np
    data=np.zeros((8,8,8));data[0,0,1]=1.
    xmap=a.XplorMap('off-origin phase probe',(8,0,7,8,0,7,8,0,7),
                    (10,10,10,90,90,90),'ZYX',data.ravel())
    intensity,phase=a.xplor_fft_predictions_from_map(xmap,[(1,0,0)])[(1,0,0)]
    assert abs(intensity-1)<1e-12 and abs(phase-45)<1e-12
    source=directory/'scientific-native-dummy.inflip'
    source.write_text('dataformat amplitude phase dummy\nfbegin\n1 0 0 12 .25 123\nendf\n',encoding='utf8')
    extracted=a.extract_embedded_hkl_from_inflip(source,directory/'scientific-input')
    row=a.read_hkl(extracted,4,6,True)[0]
    assert row.phase==90 and row.sigma is None
    report['scientific_interchange']={'execution':'actual bundled NumPy FFT and native-format parsing',
        'off_origin_phase_deg':phase,'intensity':intensity,'native_phase_deg':row.phase,
        'native_dummy_uncertainty':row.sigma,'live_inference':False}
    x=np.arange(32)
    coefficients=[1.,2.,3.,2.,4.,6.]
    density=sum(2*fc*np.cos(2*np.pi*h*x/32)/32 for h,fc in enumerate(coefficients,1))
    measured=[a.FrozenReflection(h,0,0,fo) for h,fo in enumerate([1.,2.,3.,1.,2.,3.],1)]
    context=a.make_validation_context(measured,free_hkls=[(h,0,0) for h in (4,5,6)])
    metrics=a.compute_map_quality(density,(32,0,31,1,0,0,1,0,0),(10,10,10,90,90,90),'ZYX',context)
    assert abs(metrics.r_work)<1e-12 and abs(metrics.r_free-1)<1e-12
    report['scientific_interchange']['work_scaled_free_r']=metrics.r_free
    # Adversarial audit counterexamples must execute from each frozen bundle.
    import gemmi
    cell=gemmi.UnitCell(10,10,12,90,90,60)
    distance=a.frac_distance_angstrom(cell,[.49,.49,0],[0,0,0])
    assert abs(distance-(25.03**.5))<1e-12
    atom=a.AtomSite('C','C',np.array([.137,.219,.323]))
    assert len(a.expanded_unique_atoms([atom],cell,gemmi.SpaceGroup('C 2')))==4
    forbidden,_=a.synthesize_xplor_map_from_phases([a.Reflection(0,1,0,1,None)],
        a.REFLECTION_DATA_MODE_AMPLITUDE_MEASURED_SIGMA,xmap.grid,xmap.cell,'ZYX',
        {(0,1,0):0},'forbidden',gemmi.SpaceGroup('P 21'))
    assert np.max(abs(forbidden.data))==0
    scaled=a.scaled_amplitude_metrics(np.array([2.,4.,6.])*1e200,np.array([1.,2.,3.])*1e200)
    assert abs(scaled.scale-2)<1e-14 and scaled.r_factor<1e-14
    tiny=directory/'scientific-tiny.hkl'
    a.write_observed_reflections(tiny,[a.Reflection(1,0,0,1e-9,2e-10)],0,a.REFLECTION_DATA_MODE_INTENSITY)
    restored=a.read_hkl(tiny)[0]
    assert restored.value==1e-9 and restored.sigma==2e-10
    report['scientific_interchange']['adversarial_audit']={
        'periodic_distance_angstrom':distance,'centered_sites':4,
        'forbidden_density_max':0,'extreme_scale_r':scaled.r_factor,
        'small_intensity':restored.value,'small_sigma':restored.sigma}


def _check_feedback_significance(a, backend, wizard, report, directory, snap):
    """Frozen UI + actual correction gate, controlled predictions and no network.

    2.0.8: the Jana Wizard is single-page and no longer carries the standalone
    map-feedback page (page3); wizard-side UI assertions run only when that
    page exists, while the scientific correction-gate checks always run.
    """
    import gemmi
    import math
    backend.inputs['map_feedback_intensity_enabled'].setChecked(True)
    control = backend.inputs['map_feedback_intensity_max_i_over_sigma']
    assert backend.input_labels['map_feedback_intensity_max_i_over_sigma'].text() == 'I/σ(I) limit'
    assert 'I/σ(I) ≈ F/[2σ(F)]' in control.toolTip()
    for index in range(backend.basic_tabs.count()):
        if 'map feedback' in backend.basic_tabs.tabText(index).casefold():
            backend.basic_tabs.setCurrentIndex(index)
    backend.category_tabs.setCurrentIndex(0)
    backend.resize(1100, 800)
    backend.show()
    predictions = {(1,0,0):(1.,0.), (2,0,0):(9.,0.), (3,0,0):(16.,0.)}
    results = []
    for mode in (a.REFLECTION_DATA_MODE_INTENSITY, a.REFLECTION_DATA_MODE_INTENSITY_PHASE_SIGMA,
                 a.REFLECTION_DATA_MODE_AMPLITUDE_MEASURED_SIGMA, a.REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA):
        amplitude = a.reflection_mode_is_amplitude(mode)
        backend._set_widget_value_from_string(backend.inputs['reflection_data_mode'],a.format_reflection_data_mode(mode))
        rows = [a.Reflection(i,0,0,f if amplitude else f*f,s if amplitude else 2*f*s,37.)
                for i,(f,s) in enumerate(((2.,.5),(4.,1.),(6.,.5)),1)]
        original = [(r.value,r.sigma,r.phase) for r in rows]
        if hasattr(wizard,'_sync_page3_for_data_type'):
            with patch.object(wizard,'_detect_reflection_data_mode',return_value=mode),                     patch.object(wizard,'input_reflections',rows,create=True):
                wizard._sync_page3_for_data_type()
                wizard.stack.setCurrentWidget(wizard.page3)
                wizard.intensity_enabled_checkbox.setChecked(True)
                wizard.intensity_damping_spin.setValue(.5)
                assert wizard.intensity_form.labelForField(wizard.intensity_sigma_spin).text() == 'I/σ(I) limit'
                assert 'F/[2σ(F)]' in wizard.intensity_sigma_spin.toolTip()
                if amplitude:
                    assert 'first-order approximation' in wizard.intensity_note.text()
        for threshold in (2.,2.5):
            control.setValue(threshold)
            with patch.object(a,'xplor_fft_predictions',return_value=predictions):
                updated,_ = a.apply_map_feedback_to_reflections(rows,mode,directory/'controlled-map.xplor',
                    gemmi.UnitCell(10,10,10,90,90,90),0,False,0,True,.5,control.value(),lambda s:None)
            expected = (4.,16.,36.) if threshold == 2. else (3.125,18.125,36.)
            assert all(math.isclose(r.value*r.value if amplitude else r.value,value,abs_tol=1e-10)
                       for r,value in zip(updated,expected))
            assert [(r.sigma,r.phase) for r in updated] == [(r.sigma,r.phase) for r in rows]
            results.append(dict(format=mode,ui='configuration',limit=control.value(),passed=True))
        assert [(r.value,r.sigma,r.phase) for r in rows] == original
        suffix = 'amplitude' if amplitude else 'intensity'
        if not a.reflection_mode_has_phase(mode):
            snap('12-map-significance-configuration-'+suffix,backend)
    # Sentinel bypass and width-only rejection use the same frozen authority.
    if hasattr(wizard,'_sync_page3_for_data_type'):
        with patch.object(wizard,'_detect_reflection_data_mode',return_value=a.REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA),                 patch.object(wizard,'input_reflections',[a.Reflection(1,0,0,12,.1)],create=True):
            wizard._sync_page3_for_data_type()
            assert not wizard.feedback_has_uncertainty
            assert not wizard.intensity_sigma_spin.isEnabled()
    zeros = [a.Reflection(1,0,0,0.,None),a.Reflection(2,0,0,4.,None)]
    with patch.object(a,'xplor_fft_predictions',return_value=predictions):
        updated,_ = a.apply_map_feedback_to_reflections(zeros,a.REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA,
            directory/'controlled-map.xplor',gemmi.UnitCell(10,10,10,90,90,90),0,False,0,True,.5,0,lambda s:None)
    assert updated[0].value > 0
    for mode in (a.REFLECTION_DATA_MODE_INTENSITY_FWHM,a.REFLECTION_DATA_MODE_AMPLITUDE_FWHM):
        try:
            a.apply_map_feedback_to_reflections(zeros,mode,directory/'controlled-map.xplor',
                gemmi.UnitCell(10,10,10,90,90,90),0,False,0,True,.5,2,lambda s:None)
        except ValueError as error:
            assert 'FWHM' in str(error)
        else:
            raise AssertionError('FWHM was treated as an uncertainty')
    report['map_feedback_significance'] = dict(checks=results,zero_bypasses_filter=True,
        fwhm_rejected=True,observations_unchanged=True,shared_unit='I/σ(I)')
    backend.close()


def _check_lambda_camera(a, backend, cif, report, directory, snap):
    """Real gestures and native keyword propagation inside each frozen profile."""
    from PySide6.QtCore import Qt, QPoint
    from PySide6.QtTest import QTest
    from unittest.mock import patch
    source=directory/'lambda-camera.inflip'
    source.write_text('cell 10 10 10 90 90 90\nspacegroup P1\ncomposition C2\ndataformat intensity fwhm\nfbegin\n1 0 0 10 .1\nendf\n')
    source.with_suffix('.m90').write_text('lambda 1.541866\nend\n')
    path_value=backend._path_value;combo_value=backend._combo_value
    with patch.object(backend,'_path_value',side_effect=lambda key: str(source) if key=='jana_inflip' else ('' if key in ('hkl','reference_cif','first_cycle_modelfile') else path_value(key))),patch.object(backend,'_combo_value',side_effect=lambda key: a.INPUT_MODE_INFLIP if key=='input_source_mode' else combo_value(key)),patch.object(backend,'_resolve_crystal_metadata_from_inputs',return_value=a.resolve_crystal_metadata(a.METADATA_SOURCE_INFLIP,jana_inflip=source)):
        backend.inputs['redistribute_overlaps'].setChecked(False)
        cfg=backend.get_config()
        assert not cfg.redistribute_overlaps and cfg.powder_wavelength==1.541866
        assert a.powder_superflip_keywords('',cfg.powder_wavelength)=='lambda 1.541866'
        report['native_fwhm_wavelength']={'value':cfg.powder_wavelength,'source':cfg.wavelength_source,'feedback':False}
    atoms=a.parse_cif_atoms(cif)
    for attribute in ('reference_atoms_for_plot','superflip_atoms_for_plot','deblur_atoms_for_plot'):
        setattr(backend,attribute,list(atoms))
    backend._update_structure_views();backend.show()
    for _ in range(8):a.QApplication.processEvents()
    trace=[]
    for index in range(3):
        canvas=backend.structure_canvas;axes=backend._structure_interactive_axes
        for axis in axes:axis.view_init(23,41,roll=17)
        canvas.draw();box=axes[index].get_window_extent();ratio=canvas.device_pixel_ratio
        point=QPoint(int((box.x0+box.width*.4)/ratio),int((canvas.figure.bbox.height-box.y0-box.height*.5)/ratio))
        QTest.mousePress(canvas,Qt.LeftButton,Qt.NoModifier,point)
        for dx,dy in ((12,8),(27,19),(42,26)):
            QTest.mouseMove(canvas,point+QPoint(dx,dy),30)
            a.QApplication.processEvents()
        QTest.mouseRelease(canvas,Qt.LeftButton,Qt.NoModifier,point+QPoint(42,26))
        a.QApplication.processEvents()
        values=[tuple(round(float(getattr(axis,k)),7) for k in ('elev','azim','roll')) for axis in axes]
        assert values[0]!=(23.,41.,17.) and len(set(values))==1,values
        trace.append(values)
        backend._update_structure_views()
        assert all(tuple(round(float(getattr(axis,k)),7) for k in ('elev','azim','roll'))==values[0] for axis in backend._structure_interactive_axes)
    report['synchronized_qt_drag']=trace
    snap('12-synchronized-camera',backend)
    return cfg


def _check_final_review(a,backend,selector,candidates,map_path,cif,cfg,report,directory,snap):
    from .run_provenance import safe
    from .run_review import candidate_transfer_rows
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication,QDialog
    cfg.cycles=5;cfg.work_dir=directory/'review-run';cfg.work_dir.mkdir();cfg.run_id='offline-review-fixture'
    backend.last_run_config=cfg;backend._active_run_id=cfg.run_id
    backend._jana_wizard_handoff_available=lambda:False
    completed=[a.CycleResult(c.cycle,'none',None,None,map_path,cif,None,map_path,cif,None,
        superflip_quality=c.metrics,deblur_quality=c.metrics,run_id=cfg.run_id) for c in candidates]
    backend.results=completed[:2]
    diagnostic=a.RunDiagnosticLog(cfg.work_dir/'log.txt',cfg);backend._run_diagnostic_log=diagnostic;p=diagnostic.provenance
    for result in completed[:2]:p.manifest['cycles'][str(result.cycle)]=dict(status='completed',source_cycle=result.cycle,result=safe(result),reflection_input={})
    backend._set_run_status('Running');backend._apply_cycle_progress_state(a.CycleProgressState(3,5,'Superflip',1,7,busy=True))
    backend.stop_btn.click()
    assert p.manifest['status']=='stopping_after_current_cycle' and p.manifest['finished'] is None
    backend.results=completed
    p.manifest['cycles']['3']=dict(status='completed',source_cycle=3,result=safe(completed[2]),reflection_input={})
    state=SimpleNamespace(cfg=cfg,run_id=cfg.run_id,provenance=p,diagnostic_log=None,completed_cycles=2)
    assert backend._finalize_completed_cycle(state,3,['Superflip'])
    p.finish('stopped');backend._poll_queue()
    assert p.manifest['status']=='stopped' and p.manifest['completed_cycles']==3
    assert '3 of 5' in backend.log_text.toPlainText()
    for c in candidates:p.event('log','Superflip',c.cycle,dict(message=f'Controlled cycle {c.cycle} scientific event',category='SCIENTIFIC_RESULT'))
    p.checkpoint();selector._sync_action_button();selector.refresh_feedback();selector._execution_log_button.click()
    viewer=selector._run_log_viewer;viewer.cycle_filter.setChecked(True);viewer.family_filter.setChecked(True)
    viewer.kind.setCurrentIndex(viewer.kind.findData('scientific'));viewer.search.setText('Controlled')
    assert f'Controlled cycle {selector.selected_candidate.cycle} scientific event' in viewer.text.toPlainText()
    assert '3 of 5' in viewer.status.text()
    snap('13-filtered-execution-log',viewer);snap('14-controlled-stop',backend)
    def close_details():
        for dialog in QApplication.topLevelWidgets():
            if dialog.isVisible() and dialog.windowTitle() in ('Why this round?','Confirm selected result export'):
                snap('15-'+('recommendation-reason' if dialog.windowTitle()=='Why this round?' else 'export-identity'),dialog);dialog.reject()
    QTimer.singleShot(150,close_details);selector._why_cycle_button.click()
    before=len(p.manifest['selections'])
    QTimer.singleShot(150,close_details)
    assert not a.confirm_candidate_transfer(selector,candidate_transfer_rows(selector.selected_candidate,cfg,directory/'exports'))
    assert len(p.manifest['selections'])==before
    report['persisted_result_log']=dict(nonmodal=not viewer.isModal(),cycle=viewer.cycle,family=viewer.family,search=True)
    report['controlled_stop']=dict(status=p.manifest['status'],completed_cycles=3,planned_cycles=5,codes=[item['code'] for item in p.manifest['lifecycle']])
    report['export_confirmation_cancel_keeps_selection_pending']=True
    viewer.close();diagnostic.close()
    backend._run_diagnostic_log=None;backend.last_run_config=None
    original=(cfg.work_dir/'events.jsonl').read_bytes()
    with patch.object(a.QFileDialog,'getExistingDirectory',return_value=str(cfg.work_dir)):
        backend.execution_log_open_button.click()
        historical=backend._execution_log_viewers[-1]
        assert '3 of 5' in historical.status.text() and (cfg.work_dir/'events.jsonl').read_bytes()==original
        historical.close()
    report['saved_log_access_without_worker']=True
