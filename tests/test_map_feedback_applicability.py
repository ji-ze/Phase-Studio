"""Existing feedback numerics, uncertainty applicability and Wizard submission."""
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

class FeedbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import QSettings
        cls.settings=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.settings.cleanup)
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,cls.settings.name)
        from PySide6.QtWidgets import QApplication
        from phase_studio.ui_style import apply_phase_studio_style
        cls.qtapp = QApplication.instance() or QApplication([])
        apply_phase_studio_style(cls.qtapp)

    def setUp(self):
        from phase_studio import app, jana_superflip
        self.a, self.j = app, jana_superflip
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        jana_root = self.root / 'JanaActive'
        tools = jana_root / 'SUPERFLIP'
        tools.mkdir(parents=True)
        (tools / 'superflip.exe').write_bytes(b'controlled scientific executable fixture')
        (tools / 'EDMA.exe').write_bytes(b'controlled EDMA fixture')
        active = patch.object(self.j,'application_dir',return_value=jana_root)
        active.start()
        self.addCleanup(active.stop)

    def feedback(self, rows, mode, threshold, damping=.5):
        import gemmi
        predictions = {(1, 0, 0): (4., 0.), (2, 0, 0): (16., 0.), (3, 0, 0): (4., 0.)}
        with patch.object(self.a, 'xplor_fft_predictions', return_value=predictions):
            return self.a.apply_map_feedback_to_reflections(rows, mode, self.root/'map.xplor',
                gemmi.UnitCell(10,10,10,90,90,90), 0, False, 0, True, damping, threshold, lambda s: None)

    def test_threshold_zero_preserves_existing_intensity_numerics_and_input(self):
        rows = [self.a.Reflection(i,0,0,v,None) for i,v in enumerate([10.,20.,30.],1)]
        before = [(r.value,r.sigma) for r in rows]
        out, change = self.feedback(rows, self.a.REFLECTION_DATA_MODE_INTENSITY, 0)
        self.assertEqual([r.value for r in out], [10.,30.,20.])
        self.assertEqual([(r.value,r.sigma) for r in rows], before)
        self.assertTrue(all(r.sigma is None for r in out))
        self.assertAlmostEqual(change, (0+50+100/3)/3)

    def test_actual_preparation_holdout_cannot_restore_invalid_fwhm_records(self):
        from test_jana_completion import make_run_config,CIF
        a=self.a
        with patch.multiple(a.IterativeSuperflipPipelineQtGUI,load_settings=lambda self:None,
                save_settings=lambda self:None,refresh_sharped_models=lambda self:None):
            window=a.IterativeSuperflipPipelineQtGUI()
        self.addCleanup(window.close);window.timer.stop()
        run=self.root/'run';run.mkdir()
        cfg=make_run_config(a,run,self.root/'unused.inflip')
        source=self.root/'observations.hkl'
        source.write_text(''.join(f'{h} 0 0 10 0.1\n' for h in range(1,101))+
            '1001 0 0 -1 0.1\n1002 0 0 nan 0.1\n1003 0 0 10 0\n1004 0 0 10 ?\n')
        before=source.read_bytes()
        reference=self.root/'reference.cif';reference.write_text(CIF)
        cfg.hkl=source;cfg.reference_cif=reference;cfg.input_source_mode=a.INPUT_MODE_EXTERNAL
        cfg.reflection_data_mode=a.REFLECTION_DATA_MODE_INTENSITY_FWHM
        cfg.i_over_sigma_min=0;cfg.resolution_d_min=0;cfg.powder_wavelength=1
        cfg.powder_separation_factor=.2
        cfg.compute_omit_maps=True;cfg.reconstruction_mode='superflip';cfg.modelfile_source='none'
        cfg.referencefile_mode='omit';cfg.map_export_format='xplor';cfg.randomseed='12345'
        cfg.cycles=1;cfg.sharped_map_value_exponent=1
        captured=[]
        with patch.object(window,'_run_pipeline_cycles',side_effect=lambda state:captured.append(state)),patch.object(
                a,'run_command',side_effect=AssertionError('No native process may run in this preparation test')):
            window.pipeline_worker(cfg)
        self.assertEqual(len(captured),1,list(window.msg_queue.queue))
        state=captured[0]
        self.assertEqual(len(state.validation_context.original_measured_reflections),100)
        self.assertEqual(len(state.current_reflections)+len(state.omit_test_hkls),100)
        self.assertTrue(state.omit_test_hkls)
        self.assertTrue(all(1<=r.h<=100 and math.isfinite(r.value) and r.sigma==.1 for r in state.current_reflections))
        self.assertEqual(source.read_bytes(),before)

    def test_measured_intensity_significance(self):
        rows = [self.a.Reflection(i,0,0,v,s) for i,(v,s) in enumerate([(10,1),(20,10),(30,1)],1)]
        out,_ = self.feedback(rows, self.a.REFLECTION_DATA_MODE_INTENSITY, 2.5)
        self.assertEqual([r.value for r in out], [10.,30.,30.])

    def test_amplitudes_use_first_order_intensity_significance(self):
        import gemmi
        rows = [self.a.Reflection(i,0,0,v,s) for i,(v,s) in enumerate([(2,.5),(4,1),(6,.5)],1)]
        predictions = {(i,0,0):(v,0) for i,v in enumerate([1.,9.,16.],1)}
        with patch.object(self.a,'xplor_fft_predictions',return_value=predictions):
            out,_ = self.a.apply_map_feedback_to_reflections(rows,self.a.REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA,
                self.root/'map.xplor',gemmi.UnitCell(10,10,10,90,90,90),0,False,0,True,.5,2.5,lambda s:None)
        self.assertAlmostEqual(out[1].value,math.sqrt(18.125))
        self.assertAlmostEqual(out[0].value,math.sqrt(3.125))
        self.assertEqual(out[2].value,6.)
        self.assertEqual([r.sigma for r in out],[.5,1,.5])

    def test_equivalent_intensities_amplitudes_phase_formats_and_strict_boundary(self):
        a=self.a
        for imode,fmode in [(a.REFLECTION_DATA_MODE_INTENSITY,a.REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA),
                           (a.REFLECTION_DATA_MODE_INTENSITY_PHASE_SIGMA,a.REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA)]:
            for threshold in (2.,2.5):
                fs=[a.Reflection(i,0,0,f,s,37.) for i,(f,s) in enumerate([(2,.5),(4,1),(6,.5)],1)]
                intensities=[a.Reflection(r.h,0,0,r.value**2,2*r.value*r.sigma,r.phase) for r in fs]
                fout,_=self.feedback(fs,fmode,threshold)
                iout,_=self.feedback(intensities,imode,threshold)
                for before,fr,ir in zip(fs,fout,iout):
                    self.assertAlmostEqual(fr.value**2,ir.value)
                    self.assertEqual(fr.sigma,before.sigma)
                    self.assertEqual(fr.phase,before.phase)
                    self.assertEqual(a.map_feedback_intensity_significance(before,fmode),
                        a.map_feedback_intensity_significance(intensities[before.h-1],imode))
                if threshold==2.:self.assertEqual([r.value for r in fout],[2,4,6])

    def test_significance_helper_rejects_unusable_measurements(self):
        a=self.a
        for mode in (a.REFLECTION_DATA_MODE_INTENSITY,a.REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA,
                     a.REFLECTION_DATA_MODE_INTENSITY_PHASE_SIGMA,a.REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA):
            for value,sigma in [(0,1),(-1,1),(float('nan'),1),(float('inf'),1),
                                (1,None),(1,0),(1,-1),(1,float('nan')),(1,float('inf'))]:
                self.assertIsNone(a.map_feedback_intensity_significance(a.Reflection(1,0,0,value,sigma),mode))
        for mode in (a.REFLECTION_DATA_MODE_INTENSITY_FWHM,a.REFLECTION_DATA_MODE_AMPLITUDE_FWHM,a.REFLECTION_DATA_MODE_AUTO):
            self.assertIsNone(a.map_feedback_intensity_significance(a.Reflection(1,0,0,1,.1),mode))

    def test_only_positive_significance_gate_changes_from_scientific_baseline(self):
        import ast
        import subprocess
        baseline='b628eb9da8b66f9b91b34ab87a6d67eebf0da78c'
        # The AST pin needs the historical PhaseStudio commits; skip when this
        # checkout (e.g. the 2.0.8 development repository) lacks them.
        probe=subprocess.run(['git','cat-file','-e',baseline],cwd=Path(self.a.__file__).parent.parent,
            capture_output=True)
        if probe.returncode!=0:
            self.skipTest('historical baseline commits not present in this repository')
        old=ast.parse(subprocess.check_output(['git','show',baseline+':phase_studio/app.py']).decode('utf-8'))
        new=ast.parse(Path(self.a.__file__).read_text(encoding='utf-8'))
        find=lambda tree:next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='apply_map_feedback_to_reflections')
        original,current=find(old),find(new)
        # The missing-completion orbit/extinction fix is independently checked
        # with real maps. Pin the complete corrected function, then normalize
        # only that reviewed branch for the historical correction-formula guard.
        reviewed=ast.parse(subprocess.check_output(['git','show','5d75bbf:phase_studio/app.py']).decode('utf8'))
        self.assertEqual(ast.dump(current),ast.dump(find(reviewed)))
        self.assertEqual(current.args.args[-1].arg,'spacegroup')
        self.assertEqual(ast.dump(current.args.defaults[-1]),ast.dump(ast.Constant(None)))
        current.args.args.pop();current.args.defaults.pop()
        missing_test=ast.dump(ast.parse('add_missing and missing_percent_limit > 0',mode='eval').body)
        old_missing=next(n for n in original.body if isinstance(n,ast.If) and ast.dump(n.test)==missing_test)
        new_missing=next(n for n in current.body if isinstance(n,ast.If) and ast.dump(n.test)==missing_test)
        restored=ast.parse(ast.unparse(old_missing)).body[0]
        sigma_nodes=[n for n in ast.walk(restored) if isinstance(n,ast.Assign) and
                     any(isinstance(t,ast.Name) and t.id=='sigma' for t in n.targets)]
        self.assertEqual(len(sigma_nodes),1)
        sigma_nodes[0].value=ast.Constant(None)
        current.body[current.body.index(new_missing)]=restored
        # Authorised FWHM correction: permit exactly the new refusal to invent
        # peak widths, and exactly removal of estimated measurement uncertainty.
        # Every existing correction formula/control-flow node remains pinned.
        width_guard=ast.parse("if reflection_mode_has_fwhm(mode) and add_missing:\n    raise ValueError('Missing-reflection completion cannot assign measured FWHM to new HKL. Disable completion for FWHM input; no widths or uncertainties are invented.')").body[0]
        width_nodes=[node for node in current.body if ast.dump(node)==ast.dump(width_guard)]
        self.assertEqual(len(width_nodes),1)
        current.body.remove(width_nodes[0])
        estimated=[node for node in ast.walk(current) if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='sigma' for target in node.targets)]
        self.assertEqual(len(estimated),1)
        self.assertEqual(ast.dump(estimated[0].value),ast.dump(ast.Constant(None)))
        estimated[0].value=ast.parse('estimate_sigma_for_reflection_value(current, value)',mode='eval').body
        hooks=[n for n in current.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='record_feedback_observation']
        self.assertEqual(len(hooks),1)
        self.assertEqual(ast.dump(hooks[0]),ast.dump(ast.parse("record_feedback_observation('map', locals())").body[0]))
        current.body.remove(hooks[0])  # Only the exact read-only observer is exempt; every calculation remains pinned.
        gates=[n for n in ast.walk(current) if isinstance(n,ast.If) and
            ast.dump(n.test)==ast.dump(ast.parse('max_i_over_sigma > 0',mode='eval').body)]
        self.assertEqual(len(gates),1)
        expected=ast.parse('significance = map_feedback_intensity_significance(r, mode)\n'
            'if significance is None or not significance < max_i_over_sigma:\n'
            '    corrected_reflections.append(r)\n    continue').body
        self.assertEqual([ast.dump(n) for n in gates[0].body],[ast.dump(n) for n in expected])
        gates[0].body=ast.parse('if r.value <= 0 or not math.isfinite(float(r.value)) or r.sigma is None or r.sigma <= 0 or not math.isfinite(float(r.sigma)) or (float(r.value) / float(r.sigma)) >= max_i_over_sigma:\n'
            '    corrected_reflections.append(r)\n    continue').body
        self.assertEqual(ast.dump(current),ast.dump(original))

    def test_amplitude_threshold_zero_preserves_existing_damping_and_zero_behavior(self):
        a=self.a
        rows=[a.Reflection(i,0,0,f,None,23.) for i,f in enumerate([0.,4.,6.],1)]
        out,_=self.feedback(rows,a.REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA,0,.5)
        # Original median scale = median(16/16,36/4) = 5; no significance gate.
        self.assertAlmostEqual(out[0].value,math.sqrt(10))
        self.assertAlmostEqual(out[1].value,math.sqrt(48))
        self.assertAlmostEqual(out[2].value,math.sqrt(28))
        self.assertEqual([(r.value,r.sigma,r.phase) for r in rows],[(0.,None,23.),(4.,None,23.),(6.,None,23.)])
        measured=[a.Reflection(r.h,0,0,r.value,1.,r.phase) for r in rows]
        gated,_=self.feedback(measured,a.REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA,2.5,.5)
        self.assertEqual(gated[0].value,0.)
        self.assertAlmostEqual(gated[1].value,math.sqrt(48))
        self.assertEqual(gated[2].value,6.)

    def test_fwhm_can_only_use_existing_uncertainty_independent_mode(self):
        rows = [self.a.Reflection(i,0,0,v,.0527) for i,v in enumerate([10.,20.,30.],1)]
        out,_ = self.feedback(rows,self.a.REFLECTION_DATA_MODE_INTENSITY_FWHM,0)
        self.assertEqual([r.value for r in out],[10.,30.,20.])
        self.assertEqual([r.sigma for r in out],[.0527]*3)
        with self.assertRaisesRegex(ValueError,'FWHM'):
            self.feedback(rows,self.a.REFLECTION_DATA_MODE_INTENSITY_FWHM,2)
        with self.assertRaisesRegex(ValueError,'FWHM'):
            self.feedback(rows,self.a.REFLECTION_DATA_MODE_AMPLITUDE_FWHM,2)

    def test_nonfinite_or_missing_uncertainties_do_not_pass_significance_filter(self):
        for sigma in [None,0,-1,float('nan'),float('inf')]:
            rows = [self.a.Reflection(i,0,0,v,sigma) for i,v in enumerate([10.,20.,30.],1)]
            with self.assertRaisesRegex(ValueError,'measured uncertainties'):
                self.feedback(rows,self.a.REFLECTION_DATA_MODE_INTENSITY,100)
        rows=[self.a.Reflection(1,0,0,10,float('nan')),self.a.Reflection(2,0,0,20,10),self.a.Reflection(3,0,0,30,None)]
        out,_=self.feedback(rows,self.a.REFLECTION_DATA_MODE_INTENSITY,2.5)
        self.assertEqual([r.value for r in out],[10.,30.,30.])

    def test_zero_sentinel_does_not_secretly_filter_zero_observed_values(self):
        # Historical code also corrects zero observations if the map predicts
        # a positive intensity. Do not falsely label the mode "nonzero only".
        rows = [self.a.Reflection(1,0,0,0,None),self.a.Reflection(2,0,0,20,None)]
        out,_ = self.feedback(rows,self.a.REFLECTION_DATA_MODE_INTENSITY,0)
        self.assertGreater(out[0].value,0)

    def input_file(self, powder=True):
        from test_wizard_text_clipping import write_inflip
        path = write_inflip(self.root)
        if powder:
            path.write_text(path.read_text().replace('dataformat amplitude','dataformat intensity fwhm'),encoding='utf8')
        return path

    def wizard(self, powder=True):
        from PySide6.QtWidgets import QDialog
        w = self.j._JanaWorkflowWizard([],self.input_file(powder))
        with patch.object(QDialog,'exec',return_value=QDialog.Rejected): w.run()
        # The user-authorized simple path has no significance editor and
        # always bypasses observed filtering; Full Configuration owns it.
        self.assertFalse(hasattr(w,'observed_threshold'))
        self.assertEqual(w._observed_filter_threshold(), 0.0)
        w.dialog.show()
        for _ in range(20): self.qtapp.processEvents()
        w.cycles.setValue(3)
        w.workflow_state['key'] = self.j.WORKFLOW_SUPERFLIP_SHARPED
        w.model_cache['loaded'] = True
        models = ['PEAK A (model prediction)','SEED (cyclic CF)']
        w.model_catalog['values'] = tuple(models)
        w.model_catalog['provenance'] = 'offline'
        w.model.addItems(models)
        w.model_policy_error = ''
        # 2.0.8: single-page Wizard; powder availability is synced directly.
        w._sync_powder_availability()
        w.stack.setCurrentWidget(w.page2)
        self.addCleanup(w.dialog.close)
        for _ in range(10): self.qtapp.processEvents()
        return w

    def test_feedback_noop_messages_keep_original_values(self):
        # 2.0.8: Map Feedback mechanisms were removed from the Jana Wizard.
        # The Jana execution configuration hard-disables them even when the
        # saved settings still carry enabled=True from earlier versions.
        w = self.wizard(powder=False)
        w.settings.setValue('intensity_correction_enabled', True)
        w.settings.setValue('missing_completion_enabled', True)
        options = w._build_options('recycle')
        self.assertFalse(options.enable_missing_completion)
        self.assertFalse(options.enable_intensity_correction)
        self.assertEqual(options.intensity_damping, 0.0)
        self.assertEqual(options.missing_max_added_percent, 0.0)
        self.assertEqual(options.missing_start_cycle, 1)
        powder = self.wizard()
        powder.powder_enabled_checkbox.setChecked(True)
        powder.powder_mix_spin.setValue(0)
        self.assertEqual(powder.powder_mix_spin.value(), 0)
        self.assertTrue(powder.powder_mix_spin.isEnabled())

    def test_dynamic_warning_cycles_order_and_noop_states(self):
        w = self.wizard()
        before = w.inflip_path.read_bytes()
        # Powder repartitioning requires more than one round.
        # (Addendum 3.16.25 §3) the long explanation was replaced by the
        # short approved text.
        w.cycles.setValue(1)
        self.assertIn('Requires at least two rounds', w._powder_unavailable_reason() or '')
        self.assertFalse(w.powder_enabled_checkbox.isEnabled())
        self.assertFalse(w.powder_start_cycle_spin.isEnabled())
        self.assertTrue(w.powder_availability_note.isVisibleTo(w.dialog))
        w.cycles.setValue(3)
        self.assertTrue(w.powder_group.isVisibleTo(w.dialog))
        self.assertTrue(w.powder_enabled_checkbox.isEnabled())
        # (Addendum 3.16.13) parameter rows live in the collapsible
        # powder_parameters container, not on the outer powder form.
        self.assertIn('round', w.powder_parameters_layout.labelForField(w.powder_start_cycle_spin).text().lower())
        w.powder_start_cycle_spin.setValue(2)
        self.assertEqual(w.powder_start_cycle_spin.value(), 2)
        w.cycles.setValue(2)
        self.assertLessEqual(w.powder_start_cycle_spin.value(), w.cycles.value())
        self.assertEqual(w.inflip_path.read_bytes(), before)
        w.powder_enabled_checkbox.setChecked(False)
        # (Addendum 3.16.17 §8) the static short description moved from an
        # always-visible powder_note label into the panel tooltip; what
        # collapses when unchecked is the parameter area.
        self.assertIn('Redistributes intensity', w.powder_group.toolTip())
        self.assertFalse(w.powder_parameters.isVisibleTo(w.dialog))

    def test_powder_panels_independent_and_no_fake_sigma(self):
        w = self.wizard()
        self.assertEqual(w._observed_filter_threshold(), 0.0)
        self.assertTrue(w.powder_group.isVisibleTo(w.dialog))
        self.assertFalse(w.feedback_has_uncertainty)
        # FWHM is not measurement uncertainty: the intensity-significance
        # filter must stay unavailable (no fabricated sigma).
        w.settings.setValue('intensity_correction_enabled', True)
        self.assertFalse(w._build_options('recycle').enable_intensity_correction)

    def test_single_crystal_keeps_completion_and_actual_uncertainty_gate(self):
        w = self.wizard(False)
        self.assertFalse(w.powder_group.isVisibleTo(w.dialog))
        reason = w._powder_unavailable_reason()
        self.assertTrue(reason and ('Powder' in reason or 'powder' in reason))
        self.assertFalse(w.feedback_has_uncertainty)  # Native trailing numbers are not sigma.
        external = self.root / 'explicit-measured-F-sigma.hkl'
        external.write_text('# h k l F sigma(F)\n1 0 0 12 .1\n', encoding='utf8')
        w.input_reflections = self.a.read_hkl(external, 4, 5)
        w._detect_reflection_data_mode = lambda: self.a.REFLECTION_DATA_MODE_AMPLITUDE_MEASURED_SIGMA
        w._sync_powder_availability()
        self.assertTrue(w.feedback_has_uncertainty)

    def test_stale_legacy_reflection_mode_cannot_override_embedded_fwhm(self):
        path = self.input_file(powder=False)
        text = path.read_text(encoding='utf8')
        text = text.replace('dataformat amplitude', 'reflection_data_mode intensity\ndataformat intensity fwhm')
        path.write_text(text, encoding='utf8')
        loaded = self.a.build_hkl_load_result(
            self.a.build_hkl_analysis_request_from_inflip(path, work_dir=self.root)
        )
        self.assertEqual(loaded.data_mode, self.a.REFLECTION_DATA_MODE_INTENSITY_FWHM)
        self.assertTrue(loaded.format_verified)
        self.assertTrue(loaded.diagnostics.data_type.startswith('Powder'))
        self.assertFalse(loaded.diagnostics.available('significance'))
        from types import SimpleNamespace
        run_config = SimpleNamespace(input_source_mode=self.a.INPUT_MODE_INFLIP,
            reflection_data_mode=self.a.REFLECTION_DATA_MODE_AUTO, hkl=Path(''), jana_inflip=path)
        effective_mode = self.a.IterativeSuperflipPipelineQtGUI._resolve_configured_data_mode(object(), run_config)
        self.assertEqual(effective_mode, self.a.REFLECTION_DATA_MODE_INTENSITY_FWHM)
        from PySide6.QtWidgets import QDialog
        w = self.j._JanaWorkflowWizard([], path)
        with patch.object(QDialog, 'exec', return_value=QDialog.Rejected): w.run()
        w.input_reflections = loaded.reflections
        w.hkl_load_result = loaded
        for _ in range(5): self.qtapp.processEvents()
        w._sync_powder_availability()
        self.assertEqual(w._detect_reflection_data_mode(), loaded.data_mode)
        self.assertEqual(w.reflection_type_value.text(), 'Powder / polycrystalline')
        self.assertEqual(w.reflection_format_value.text(), self.a.format_reflection_data_mode(loaded.data_mode))
        self.assertFalse(w.feedback_has_uncertainty)
        self.assertTrue(w.powder_group.isVisibleTo(w.dialog))

    def test_embedded_declared_layout_rejects_extra_inconsistent_columns(self):
        path = self.input_file(powder=False)
        rows = path.read_text(encoding='utf8').replace('dataformat amplitude', 'dataformat intensity fwhm')
        lines = rows.splitlines()
        first = lines.index('fbegin') + 1
        lines[first] += ' 0.5'
        rows = '\n'.join(lines) + '\n'
        path.write_text(rows, encoding='utf8')
        self.assertIsNone(self.a._verified_embedded_reflection_data_mode_from_inflip(path))
        request = self.a.build_hkl_analysis_request_from_inflip(path, work_dir=self.root)
        with self.assertRaisesRegex(ValueError, 'could not be verified'):
            self.a.build_hkl_load_result(request)
        from types import SimpleNamespace
        run_config = SimpleNamespace(input_source_mode=self.a.INPUT_MODE_INFLIP,
            reflection_data_mode=self.a.REFLECTION_DATA_MODE_AUTO, hkl=Path(''), jana_inflip=path,
            map_feedback_intensity_enabled=True)
        with self.assertRaisesRegex(ValueError, 'could not be verified'):
            self.a.IterativeSuperflipPipelineQtGUI._resolve_configured_data_mode(object(), run_config)

    def test_declared_dataitemwidths_phase_sigma_layout_remains_verified(self):
        path = self.input_file(powder=False)
        lines = path.read_text(encoding='utf8').splitlines()
        lines = [line for line in lines if line.strip() != 'dataformat amplitude']
        begin = lines.index('fbegin')
        lines.insert(begin, 'dataitemwidths 4 15 15')
        for index in range(begin + 1, len(lines)):
            if lines[index].strip() == 'endf':
                break
            fields = lines[index].split()
            lines[index] = ' '.join(fields[:4] + ['0.0', '1.0'])
        path.write_text('\n'.join(lines) + '\n', encoding='utf8')
        loaded = self.a.build_hkl_load_result(
            self.a.build_hkl_analysis_request_from_inflip(path, work_dir=self.root)
        )
        self.assertEqual(loaded.data_mode, self.a.REFLECTION_DATA_MODE_FOBS_ZERO_PHASE_SIGMA)
        self.assertTrue(loaded.format_verified)
        self.assertEqual(loaded.reflections[0].phase, 0.0)
        self.assertEqual(loaded.reflections[0].sigma, 1.0)

    def test_unverified_map_feedback_does_not_fabricate_type_or_sigma(self):
        path = self.input_file(powder=False)
        path.write_text(path.read_text(encoding='utf8').replace('dataformat amplitude', ''), encoding='utf8')
        from PySide6.QtWidgets import QDialog
        w = self.j._JanaWorkflowWizard([], path)
        with patch.object(QDialog, 'exec', return_value=QDialog.Rejected): w.run()
        w.hkl_load_result = None
        w.input_reflections = []
        w._sync_powder_availability()
        self.assertEqual(w.reflection_type_value.text(), 'Not verified')
        self.assertFalse(w.feedback_has_uncertainty)
        self.assertFalse(w.powder_group.isVisibleTo(w.dialog))
        w.dialog.close()

    def test_full_configuration_uses_same_intensity_significance_unit(self):
        a=self.a
        with patch.object(a.IterativeSuperflipPipelineQtGUI,'load_settings'),patch.object(a.IterativeSuperflipPipelineQtGUI,'save_settings'),patch.object(a.IterativeSuperflipPipelineQtGUI,'refresh_sharped_models'):
            win=a.IterativeSuperflipPipelineQtGUI()
        self.addCleanup(win.close)
        win.inputs['map_feedback_intensity_enabled'].setChecked(True)
        from PySide6.QtWidgets import QLabel
        self.assertTrue(any(label.text()=='I/σ(I) limit' for label in win.findChildren(QLabel)))
        self.assertIn('I/σ(I) ≈ F/[2σ(F)]',win.inputs['map_feedback_intensity_max_i_over_sigma'].toolTip())
        from PySide6.QtCore import QSettings
        settings=QSettings(str(self.root/'existing-settings.ini'),QSettings.IniFormat)
        key='inputs/map_feedback_intensity_max_i_over_sigma'
        settings.setValue(key,'3.0')
        settings.setValue('inputs/reflection_data_mode',a.REFLECTION_DATA_MODE_AMPLITUDE_DUMMY_SIGMA)
        win.settings=settings
        with patch.object(win,'refresh_sharped_models'):
            a.IterativeSuperflipPipelineQtGUI.load_settings(win)
        self.assertEqual(win.inputs['map_feedback_intensity_max_i_over_sigma'].value(),3.)
        a.IterativeSuperflipPipelineQtGUI.save_settings(win)
        self.assertEqual(float(settings.value(key)),3.)

    def test_one_cycle_collapses_parameters_preserves_values_and_does_not_block(self):
        w = self.wizard()
        w.powder_enabled_checkbox.setChecked(True)
        w.powder_start_cycle_spin.setValue(2)
        w.cycles.setValue(1)
        w.model_policy_error = ''
        self.assertFalse(w.powder_start_cycle_spin.isEnabled())
        self.assertFalse(w.powder_enabled_checkbox.isEnabled())
        self.assertIsNone(w._check_run_validity())
        w.cycles.setValue(3)
        self.assertTrue(w.powder_enabled_checkbox.isEnabled())
        # The disable at one round never silently re-enables itself.
        w.powder_enabled_checkbox.setChecked(True)
        self.assertLessEqual(w.powder_start_cycle_spin.value(), w.cycles.value())
        self.assertTrue(w.powder_start_cycle_spin.isEnabled())

    def test_invalid_wavelength_blocks_active_powder_only(self):
        w = self.wizard()
        w.powder_enabled_checkbox.setChecked(True)
        self.assertIn('No wavelength found in the project', w._check_run_validity())
        w.powder_wavelength_spin.setValue(1.5406)
        # 2.0.8 (Addendum 3.15.12 P0.3): a valid wavelength alone is not
        # enough -- a zero map contribution is a scientific no-op and blocks
        # the run until the user raises it or disables repartitioning.
        self.assertIn('Map contribution is 0',w._check_run_validity())
        w.powder_mix_spin.setValue(50.0)
        self.assertIsNone(w._check_run_validity())
        w.powder_wavelength_spin.setValue(0)
        w.powder_enabled_checkbox.setChecked(False)
        self.assertIsNone(w._check_run_validity())

    def test_nonfinite_resolved_wavelength_cannot_bypass_wizard_guard(self):
        from unittest.mock import patch
        w = self.wizard()
        w.powder_enabled_checkbox.setChecked(True)
        w.powder_mix_spin.setValue(50.0)
        for invalid in (float('nan'), float('inf'), -1.0, 0.0):
            with self.subTest(invalid=invalid), \
                 patch.object(w, '_map_feedback_wavelength', return_value=(invalid, 'manual entry')), \
                 patch.object(w.powder_wavelength_spin, 'value', return_value=1.0):
                self.assertIn('No wavelength found in the project', w._check_run_validity())

    def test_wavelength_input_hidden_automatic_provenance_line(self):
        # (User directive 2026-12-21) the wavelength INPUT is hidden from the
        # wizard: .m90/.inflip auto-detection is sufficient.
        # (Addendum 3.16.25 §5) the auto-resolved value and its source are
        # no longer DISPLAYED either: the line (and its reserved space) is
        # gone; the resolved pair is kept for diagnostics only.
        w = self.wizard()
        w.powder_enabled_checkbox.setChecked(True)
        with patch.object(w, '_map_feedback_wavelength',
                          return_value=(1.5418, 'm90 (Block 1)')):
            w._refresh_powder_field_warnings()
        self.assertFalse(w.powder_wavelength_spin.isVisibleTo(w.dialog))
        label = w.powder_parameters_layout.labelForField(w.powder_wavelength_spin)
        self.assertIsNotNone(label)
        self.assertFalse(label.isVisibleTo(w.dialog))
        self.assertEqual(w.powder_wavelength_spin.value(), 0.0)
        # Auto-resolved: no visible line, but the diagnostic pair is kept.
        self.assertFalse(w.powder_wavelength_status.isVisibleTo(w.dialog))
        self.assertEqual(w._auto_wavelength_diagnostic, (1.5418, 'm90 (Block 1)'))
        self.assertTrue(w.powder_separation_spin.isVisibleTo(w.dialog))

    def test_wavelength_hidden_missing_source_warns_at_project_level(self):
        # With the input gone, the missing-wavelength fix must point at the
        # project files, not at a wizard field.
        w = self.wizard()
        w.powder_enabled_checkbox.setChecked(True)
        with patch.object(w, '_map_feedback_wavelength',
                          return_value=(0.0, 'none')):
            w._refresh_powder_field_warnings()
        self.assertIn('No wavelength found in the project', w.powder_wavelength_status.text())
        self.assertIn('.m90', w.powder_wavelength_status.text())
        self.assertIn('#9c5d10', w.powder_wavelength_status.styleSheet())

    def test_overlap_grouping_threshold_presentation(self):
        # (Addendum 3.16.27 §4 / Astra review 3.16.27) the renamed control
        # states direction and BOTH defaults at the point of decision; the
        # formula, transitive-grouping rule and Superflip equivalence stay
        # in the tooltip. The previously advertised "typical 0.5-3.0" band
        # is gone: no documented source exists for it.
        w = self.wizard()
        w.powder_enabled_checkbox.setChecked(True)
        row_label = w.powder_parameters_layout.labelForField(
            w.powder_separation_spin.parentWidget())
        self.assertIsNotNone(row_label)
        self.assertEqual(row_label.text(), "Overlap grouping threshold")
        self.assertEqual(w.powder_separation_suffix.text(), "\u00d7 average FWHM")
        self.assertTrue(w.powder_separation_suffix.isVisibleTo(w.dialog))
        helper = w.powder_separation_helper.text()
        self.assertIn("Higher values can merge more reflections", helper)
        self.assertNotIn("0.5", helper)
        self.assertIn("Phase Studio starts at 1.0", helper)
        self.assertIn("Superflip native default 0.2", helper)
        self.assertEqual(helper.count("\n"), 1)
        self.assertTrue(w.powder_separation_helper.styleSheet() != "")
        self.assertTrue(w.powder_separation_helper.isVisibleTo(w.dialog))
        self.assertEqual(w.powder_separation_spin.singleStep(), 0.1)
        self.assertEqual(w.powder_separation_spin.value(), 1.0)
        self.assertEqual(w.powder_separation_spin.decimals(), 3)
        self.assertAlmostEqual(w.powder_separation_spin.minimum(), 0.001, places=6)
        self.assertAlmostEqual(w.powder_separation_spin.maximum(), 89.999, places=6)
        tooltip = w.powder_separation_spin.toolTip()
        self.assertIn("grouped transitively", tooltip)
        self.assertIn("fwhmseparation", tooltip)
        self.assertIn("Phase Studio starts at 1.0", tooltip)
        self.assertIn("default is 0.2", tooltip)
        self.assertNotIn("Typical values", tooltip)
        # the value handed to the backend is unchanged
        self.assertAlmostEqual(w._build_options('recycle').powder_separation_factor,
                               1.0, places=6)
        w.powder_separation_spin.setValue(2.5)
        self.assertAlmostEqual(w._build_options('recycle').powder_separation_factor,
                               2.5, places=6)

    def test_expanded_form_geometry_and_fixed_footer(self):
        from PySide6.QtWidgets import QLabel
        from PySide6.QtCore import QPoint
        w=self.wizard()
        w._adjust_dialog_size=lambda:None
        w.powder_enabled_checkbox.setChecked(True);w.powder_wavelength_spin.setValue(1.)
        for width,height in [(900,820),(740,580)]:
            w.dialog.resize(width,height)
            for _ in range(20):self.qtapp.processEvents()
            w._size_stack_to_current_page(w.dialog.width())
            for _ in range(20):self.qtapp.processEvents()
            self.assertFalse(w.scroll_area.isAncestorOf(w.footer))
            self.assertTrue(w.footer.isVisible())
            self.assertFalse(w.scroll_area.horizontalScrollBar().isVisible())
            for group in [w.powder_group]:
                for label in group.findChildren(QLabel):
                    if not label.isVisible():continue
                    need=label.heightForWidth(label.width()) if label.wordWrap() else label.fontMetrics().height()
                    self.assertGreaterEqual(label.height(),need)
                    at=label.mapTo(group,QPoint())
                    self.assertGreaterEqual(at.x(),0)
                    self.assertLessEqual(at.x()+label.width(),group.width())
    def test_one_cycle_and_zero_mode_submission(self):
        from PySide6.QtWidgets import QDialog
        for cycles in [1,3]:
            w=self.j._JanaWorkflowWizard([],self.input_file())
            loaded=self.a.build_hkl_load_result(
                self.a.build_hkl_analysis_request_from_inflip(w.inflip_path,work_dir=self.root))
            w.hkl_load_result=loaded
            w.input_reflections=loaded.reflections
            def configure(dialog):
                w.workflow_state['key']=self.j.WORKFLOW_SUPERFLIP_SHARPED
                w.cycles.setValue(cycles)
                w.powder_enabled_checkbox.setChecked(True)
                w._sync_powder_availability()
                w.result['action']='phase_recycling'
                return QDialog.Accepted
            with patch.object(QDialog,'exec',configure): options=w.run()
            # 2.0.8: Map Feedback mechanisms are always disabled for Jana runs.
            self.assertFalse(options.enable_intensity_correction)
            self.assertFalse(options.enable_missing_completion)
            self.assertEqual(options.enable_powder_repartition,cycles>1)
            self.assertEqual(options.intensity_sigma_threshold,0)
            w.dialog.close()

    def test_automatic_wavelength_uses_matching_project_m90_and_keeps_precision(self):
        w=self.wizard()
        w.inflip_path.with_suffix('.m90').write_text('datblock Block1\nlambda 1.541866\nend\n',encoding='utf8')
        w.powder_enabled_checkbox.setChecked(True)
        w.powder_wavelength_spin.setValue(0)
        self.assertEqual(w._map_feedback_wavelength()[0],1.541866)
        # 2.0.8 (Addendum 3.15.12 P0.3): positive map contribution required
        # for the repartitioning to be scientifically effective.
        w.powder_mix_spin.setValue(50.0)
        self.assertIsNone(w._check_run_validity())
        from PySide6.QtWidgets import QDialog
        path=self.input_file()
        path.with_suffix('.m90').write_text('lambda 1.541866\nend\n',encoding='utf8')
        submitted=self.j._JanaWorkflowWizard([],path)
        def configure(dialog):
            submitted.workflow_state['key']=self.j.WORKFLOW_SUPERFLIP_SHARPED
            submitted.cycles.setValue(3)
            submitted.powder_enabled_checkbox.setChecked(True)
            submitted.result['action']='phase_recycling'
            return QDialog.Accepted
        with patch.object(QDialog,'exec',configure): options=submitted.run()
        self.assertEqual(submitted.powder_wavelength_spin.value(),0)
        self.assertEqual(options.powder_wavelength,1.541866)
        submitted.dialog.close()

    def test_actual_cycle_engine_combines_methods_and_retries_without_double_application(self):
        import gemmi
        import numpy as np
        from test_jana_completion import make_run_config, CIF
        from phase_studio.xplor_io import XplorMap
        a=self.a
        for intensity,powder,fail_powder,cycles,start in [(True,False,False,2,1),(False,True,False,2,1),(True,True,False,2,1),(True,True,True,2,1),(True,True,False,3,2)]:
            with self.subTest(intensity=intensity,powder=powder,retry=fail_powder):
                work=self.root/f'engine-{intensity}-{powder}-{fail_powder}-{cycles}-{start}'
                work.mkdir()
                inflip=work/'input.inflip';inflip.write_text('title fixture\n')
                cfg=make_run_config(a,work,inflip)
                cfg.cycles=cycles;cfg.reconstruction_mode='superflip';cfg.referencefile_mode='omit'
                cfg.modelfile_source='none';cfg.map_export_format='xplor';cfg.structure_export_format='cif'
                cfg.reflection_data_mode=a.REFLECTION_DATA_MODE_INTENSITY_FWHM
                cfg.run_sharped=False;cfg.run_edma_superflip=False;cfg.run_edma_deblurred=False
                cfg.run_superflip=True
                cfg.superflip_exe=work/'controlled-native-executable.fixture'
                cfg.superflip_exe.write_text('Unit-test stub only; no native execution claimed.')
                cfg.map_feedback_intensity_enabled=intensity;cfg.map_feedback_intensity_from_cycle=start
                cfg.map_feedback_intensity_damping=.5;cfg.map_feedback_intensity_max_i_over_sigma=0
                cfg.redistribute_overlaps=powder;cfg.powder_redistribution_from_cycle=start
                cfg.powder_wavelength=1.;cfg.powder_separation_factor=.2;cfg.powder_redistribution_mix=1.
                rows=[a.Reflection(1,0,0,10.,.1),a.Reflection(0,1,0,20.,.1)]
                observed=work/'original.hkl';observed.write_text('1 0 0 10 .1\n0 1 0 20 .1\n')
                original=observed.read_bytes()
                cell=gemmi.UnitCell(10,10,10,90,90,90)
                context=a.ReferenceContext(work/'ref.cif',work/'ref.cif',cell,gemmi.SpaceGroup('P 1'),'P 1','C 1',[])
                state=a.PipelineState(cfg=cfg,ref_ctx=context,observed_hkls={cfg.reflection_data_mode:observed},
                    configured_data_mode=cfg.reflection_data_mode,referencefile_mode='omit',explicit_superflip_referencefile=None,
                    modelfile_mode='none',use_xplor_modelfile=False,use_cif_modelfile=False,use_superflip_xplor_modelfile=False,
                    sharped_elements='C',exclude_labels=[],progress_stages=a.cycle_progress_stages(cfg),current_reflections=rows)
                coordinates=np.indices((16,16,16))
                data=np.cos(2*np.pi*coordinates[0]/16)+2*np.cos(2*np.pi*coordinates[1]/16)
                xmap=XplorMap('feedback fixture',(16,0,15,16,0,15,16,0,15),(10,10,10,90,90,90),'ZYX',data)
                source_map=work/'source.xplor';a.write_xplor_map(source_map,xmap)
                expected=rows
                if intensity: expected,_=a.apply_map_feedback_to_reflections(expected,cfg.reflection_data_mode,source_map,cell,0,False,0,True,.5,0,lambda s:None)
                if powder: expected,_=a.redistribute_overlap_reflections(expected,cfg.reflection_data_mode,source_map,cell,1.,.2,1.,lambda s:None)
                calls=[];inputs=[];powder_calls=[0]
                real_intensity=a.apply_map_feedback_to_reflections;real_powder=a.redistribute_overlap_reflections
                def flip(directory,prefix,_context,input_hkl,*args,**kwargs):
                    inputs.append((prefix,Path(input_hkl)))
                    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
                    # The mocked native producer must supply the same strict
                    # input/log protocol as production; do not bypass capture.
                    from phase_studio.native_overlap import native_powder_keywords
                    header='cell 10 10 10 90 90 90\nspacegroup P 1\ncomposition C1\n'
                    (directory/(prefix+'.inflip')).write_text(header+native_powder_keywords('',1,.2)+'\ndataformat intensity fwhm\nfbegin\n'+Path(input_hkl).read_text()+'\nendf\n')
                    (directory/(prefix+'.sflog')).write_text('Number of reflections in the input file: 2\nNumber of overlapping reflections: 2\nNumber of overlap groups: 1\nReflections read from the input file and averaged:\nN H K L F ArrayLocation Group\n1: 1 0 0 1 1 1\n2: 0 1 0 1 2 1\nMaximum indices in expanded reflection set:\n')
                    path=directory/(prefix+'.xplor');a.write_xplor_map(path,xmap);return path
                def correct(*args,**kwargs):
                    calls.append('intensity');return real_intensity(*args,**kwargs)
                def repartition(*args,**kwargs):
                    calls.append('powder');powder_calls[0]+=1
                    self.assertFalse(kwargs['native_grouping'].provenance()['estimate_used'])
                    if fail_powder and powder_calls[0]==1: raise RuntimeError('controlled powder failure')
                    return real_powder(*args,**kwargs)
                def structure(path,*args,**kwargs):
                    Path(path).parent.mkdir(parents=True,exist_ok=True)
                    Path(path).write_text(CIF,encoding='utf8')
                with patch.object(a.IterativeSuperflipPipelineQtGUI,'load_settings'),patch.object(a.IterativeSuperflipPipelineQtGUI,'save_settings'):
                    win=a.IterativeSuperflipPipelineQtGUI()
                self.addCleanup(win.close)
                with patch.object(a,'run_superflip_cycle',side_effect=flip),patch.object(a,'parse_superflip_cycle_metrics',return_value=a.SuperflipLogMetrics()), \
                     patch.object(a,'export_phased_reflections_from_map'),patch.object(a,'write_structure_bundle',side_effect=structure), \
                     patch.object(a,'write_metrics_csv'),patch.object(a,'write_map_quality_report'), \
                     patch.object(a,'apply_map_feedback_to_reflections',side_effect=correct),patch.object(a,'redistribute_overlap_reflections',side_effect=repartition):
                    if fail_powder:
                        with self.assertRaisesRegex(RuntimeError,'controlled powder failure'): win._run_pipeline_cycles(state)
                        self.assertEqual([r.value for r in state.current_reflections],[10.,20.])
                    win._run_pipeline_cycles(state)
                sequence=(['intensity'] if intensity else [])+(['powder'] if powder else [])
                self.assertEqual(calls,sequence*(2 if fail_powder else 1))
                self.assertEqual([prefix for prefix,_ in inputs],[f'cycle_{n:03d}_superflip' for n in range(1,cycles+1)])
                derived=work/f'cycle_{cycles:03d}_map_feedback_for_superflip.hkl'
                self.assertEqual(inputs[-1][1],derived)
                if start==2:self.assertEqual(inputs[1][1],observed)
                self.assertTrue(derived.is_file())
                written=a.read_hkl(derived,value_col=4,sigma_col=5,include_000=False)
                actual={(r.h,r.k,r.l):r for r in written}
                for r in expected:
                    self.assertAlmostEqual(actual[(r.h,r.k,r.l)].value,r.value,places=5)
                    self.assertEqual(actual[(r.h,r.k,r.l)].sigma,r.sigma)
                self.assertEqual(observed.read_bytes(),original)
                self.assertEqual([r.value for r in rows],[10.,20.])
                self.assertEqual(state.completed_cycles,cycles)

    def test_real_project_powder_metadata_and_original_input_unchanged(self):
        source=os.environ.get('PHASE_STUDIO_TEST_INFLIP')
        if not source: self.skipTest('opt-in real project')
        from shutil import copyfile
        source=Path(source);original=source.read_bytes()
        local=self.root/source.name;copyfile(source,local)
        m90=source.with_suffix('.m90')
        if m90.is_file():copyfile(m90,local.with_suffix('.m90'))
        request=self.a.build_hkl_analysis_request_from_inflip(local,work_dir=self.root)
        result=self.a.build_hkl_load_result(request)
        self.assertEqual(result.data_mode,self.a.REFLECTION_DATA_MODE_INTENSITY_FWHM)
        self.assertGreater(len(result.reflections),0)
        from PySide6.QtWidgets import QDialog
        w=self.j._JanaWorkflowWizard([],local)
        with patch.object(QDialog,'exec',return_value=QDialog.Rejected):w.run()
        w.dialog.show()
        for _ in range(20):self.qtapp.processEvents()
        w.cycles.setValue(3);w._go_to_map_feedback()
        self.assertTrue(w.powder_group.isVisible() and w.intensity_group.isVisible())
        self.assertFalse(w.feedback_has_uncertainty)
        w.intensity_enabled_checkbox.setChecked(True)
        self.assertFalse(w.intensity_sigma_spin.isEnabled())
        if m90.is_file():self.assertEqual(w._map_feedback_wavelength()[0],self.a.parse_m90_wavelength(m90))
        self.assertEqual([(r.value,r.sigma) for r in w.input_reflections],[(r.value,r.sigma) for r in result.reflections])
        self.assertEqual(source.read_bytes(),original)
        real_map=os.environ.get('PHASE_STUDIO_TEST_MAP')
        if real_map:
            import hashlib
            map_path=Path(real_map);map_hash=hashlib.sha256(map_path.read_bytes()).hexdigest()
            before=[(r.h,r.k,r.l,r.value,r.sigma) for r in result.reflections]
            corrected,change=self.a.apply_map_feedback_to_reflections(result.reflections,result.data_mode,map_path,result.cell,0,False,0,True,.3,0,lambda s:None)
            wavelength,_source=w._map_feedback_wavelength()
            combined,powder_change=self.a.redistribute_overlap_reflections(corrected,result.data_mode,map_path,result.cell,wavelength,.2,1.,lambda s:None)
            self.assertEqual([(r.h,r.k,r.l,r.sigma) for r in combined],[(r.h,r.k,r.l,r.sigma) for r in result.reflections])
            self.assertEqual([(r.h,r.k,r.l,r.value,r.sigma) for r in result.reflections],before)
            self.assertEqual(hashlib.sha256(map_path.read_bytes()).hexdigest(),map_hash)
            self.assertIsNotNone(change)
            derived=self.root/'real-project-map-feedback.hkl'
            count=self.a.write_observed_reflections(derived,combined,0,data_mode=result.data_mode,cell=result.cell)
            round_trip=self.a.read_hkl(derived,value_col=4,sigma_col=5,include_000=False)
            self.assertEqual(len(round_trip),count)
            self.assertEqual([(r.h,r.k,r.l,r.sigma) for r in round_trip],[(r.h,r.k,r.l,r.sigma) for r in combined if (r.h,r.k,r.l)!=(0,0,0)])
            print(f'REAL MAP: {map_path.name}, SHA256 {map_hash}; intensity change {change:.8g}%; powder change {powder_change}; wavelength {wavelength:.10g}; {len(combined)} derived reflections; source map unchanged')
        print(f'REAL INPUT: {source.name}, {len(result.reflections)} parsed reflections; original bytes unchanged')
        w.dialog.close()

if __name__=='__main__': unittest.main()
