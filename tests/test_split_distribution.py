"""Distribution boundaries and transactional Jana lifecycle; no real installation touched."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phase_studio import jana_integration as ji
from phase_studio.version import VERSION, display_version


class SplitDistributionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "Jana2020"
        self.target = self.root / "SUPERFLIP"
        self.target.mkdir(parents=True)
        (self.target / "superflip.exe").write_bytes(b"original-superflip")
        (self.target / "EDMA.exe").write_bytes(b"unchanged-edma")
        self.payload = Path(self.temp.name) / "payload"
        (self.payload / "_internal").mkdir(parents=True)
        (self.payload / "superflip.exe").write_bytes(b"wrapper")
        (self.payload / "_internal/runtime.dll").write_bytes(b"runtime")

    def install(self, version=VERSION):
        result = ji.install_or_update_integration(self.target, self.payload, bundled_version=version)
        self.assertTrue(result.success, result.message)
        self.assertEqual((self.target / "EDMA.exe").read_bytes(), b"unchanged-edma")

    def snapshot(self):
        return {str(p.relative_to(self.target)): p.read_bytes() for p in self.target.rglob("*") if p.is_file()}

    def test_canonical_version(self):
        # The canonical version is whatever phase_studio.version declares;
        # this test enforces that every component agrees with it and that
        # the string stays a well-formed PEP 440-style version (no per-cycle
        # hard pin: the pin drifted from 2.0.7 to 2.0.8-development).
        import re

        self.assertRegex(VERSION, r"^\d+\.\d+\.\d+(?:-development)?$")
        self.assertEqual(ji.bundled_integration_version(), VERSION)
        import phase_studio.app as app, phase_studio.jana_superflip as wizard
        self.assertEqual(app.__version__, VERSION)
        self.assertEqual(wizard.__version__, VERSION)
        self.assertIn('version = { attr = "phase_studio.version.VERSION" }', (ROOT / "pyproject.toml").read_text())

    def test_installer_import_does_not_load_scientific_gui(self):
        code = "import sys; import phase_studio.jana_installer; assert 'phase_studio.app' not in sys.modules; assert 'phase_studio.jana_superflip' not in sys.modules"
        subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=True)

    def test_onefile_installer_uses_private_embedded_payload(self):
        bundle = Path(self.temp.name) / "onefile-temp"
        payload_package = bundle / "JanaIntegrationPayload"
        package_payload = __import__("runpy").run_path(
            str(ROOT / "packaging/tools/package_jana_payload.py")
        )["package_payload"]
        package_payload(self.payload, payload_package)
        adjacent = Path(self.temp.name) / "public"
        adjacent.mkdir()
        import shutil
        shutil.copytree(self.payload, adjacent / "JanaIntegration")
        with patch.object(sys, "frozen", True, create=True), \
             patch.object(sys, "_MEIPASS", str(bundle), create=True), \
             patch.object(sys, "executable", str(adjacent / "installer.exe")):
            extracted = ji.resolve_bundled_jana_payload_dir()
            self.assertIsNotNone(extracted)
            self.assertNotEqual(extracted, adjacent / "JanaIntegration")
            self.assertEqual(self.snapshot_payload(extracted), self.snapshot_payload(self.payload))
            installed = ji.install_or_update_integration(self.target, extracted)
            self.assertTrue(installed.success, installed.message)
        ji._cleanup_embedded_payload()
        self.assertTrue((self.target / "superflip.exe").is_file())
        self.assertTrue((self.target / "_internal/runtime.dll").is_file())

    @staticmethod
    def snapshot_payload(root):
        return {str(path.relative_to(root)): path.read_bytes()
                for path in Path(root).rglob("*") if path.is_file()}

    def test_embedded_payload_rejects_path_escape(self):
        import zipfile
        package = Path(self.temp.name) / "unsafe"
        package.mkdir()
        archive = package / "jana-wrapper.zip"
        manifest = package / "jana-wrapper-manifest.json"
        data = b"escape"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("../escape.exe", data)
        import hashlib
        manifest.write_text(json.dumps({"format": 1, "files": [{
            "path": "../escape.exe", "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }]}))
        with self.assertRaisesRegex(ValueError, "unsafe path"):
            ji._extract_verified_payload(archive, manifest)
        self.assertFalse((package.parent / "escape.exe").exists())

    def test_entrypoint_versions(self):
        for module in ("phase_studio", "phase_studio.jana_installer"):
            output = subprocess.check_output([sys.executable, "-m", module, "--version"], cwd=ROOT, text=True)
            self.assertEqual(output.strip(), VERSION)

    def test_detection_install_and_remove(self):
        with patch.object(ji, "default_jana_root_candidates", return_value=[]):
            self.assertEqual(ji.detect_jana_root([self.target / "EDMA.exe"]), self.root)
        self.install()
        self.assertEqual((self.target / "superflip_original.exe").read_bytes(), b"original-superflip")
        marker, error = ji.read_marker(self.target)
        self.assertFalse(error)
        self.assertEqual(marker.version, VERSION)
        self.assertEqual(marker.payload_hash, ji._sha256_file(self.target / "superflip.exe"))
        self.assertTrue(ji.remove_integration(self.target).success)
        self.assertEqual(self.snapshot(), {"superflip.exe": b"original-superflip", "EDMA.exe": b"unchanged-edma"})

    def test_108_update_and_repair(self):
        self.install("1.0.8")
        self.assertEqual(ji.classify_install_state(ji.inspect_jana_superflip_dir(self.target)), ji.IntegrationState.UPDATE_AVAILABLE)
        (self.payload / "superflip.exe").write_bytes(b"new-wrapper")
        self.install()
        (self.target / "superflip.exe").unlink()
        self.assertEqual(ji.classify_install_state(ji.inspect_jana_superflip_dir(self.target)), ji.IntegrationState.REPAIR_REQUIRED)
        self.install()
        self.assertEqual((self.target / "superflip.exe").read_bytes(), b"new-wrapper")

    def test_unknown_files_and_marker_are_not_overwritten(self):
        (self.target / "_internal").mkdir()
        (self.target / "_internal/foreign.dll").write_bytes(b"foreign")
        before = self.snapshot()
        self.assertFalse(ji.install_or_update_integration(self.target, self.payload).success)
        self.assertEqual(before, self.snapshot())

    def test_wrapper_hash_conflict_blocks_update_and_remove(self):
        self.install()
        (self.target / "superflip.exe").write_bytes(b"unknown-replacement")
        before = self.snapshot()
        self.assertFalse(ji.install_or_update_integration(self.target, self.payload).success)
        self.assertFalse(ji.remove_integration(self.target).success)
        self.assertEqual(before, self.snapshot())

    def test_foreign_marker_blocks_update_and_remove(self):
        self.install()
        path = self.target / ji.MARKER_FILENAME
        marker = json.loads(path.read_text())
        marker["product"] = "Unrelated program"
        path.write_text(json.dumps(marker))
        before = self.snapshot()
        self.assertFalse(ji.install_or_update_integration(self.target, self.payload).success)
        self.assertFalse(ji.remove_integration(self.target).success)
        self.assertEqual(before, self.snapshot())

    def test_install_rollback_after_wrapper_swap(self):
        before = self.snapshot()
        real_move = ji.shutil.move
        def fail_runtime(source, dest, *args, **kwargs):
            if Path(source).parent.name == ji.STAGING_DIR_NAME and Path(source).name == "_internal":
                raise OSError("synthetic runtime swap failure")
            return real_move(source, dest, *args, **kwargs)
        with patch.object(ji.shutil, "move", side_effect=fail_runtime):
            self.assertFalse(ji.install_or_update_integration(self.target, self.payload).success)
        self.assertEqual(before, self.snapshot())

    def test_update_rollback_before_backup_move(self):
        self.install("1.0.8")
        before = self.snapshot()
        real_move = ji.shutil.move
        def fail_backup(source, dest, *args, **kwargs):
            if str(dest).endswith(ji.BACKUP_EXE_SUFFIX):
                raise OSError("synthetic locked original wrapper")
            return real_move(source, dest, *args, **kwargs)
        with patch.object(ji.shutil, "move", side_effect=fail_backup):
            self.assertFalse(ji.install_or_update_integration(self.target, self.payload).success)
        self.assertEqual(before, self.snapshot())

    def test_remove_rollback_preserves_previous_installation(self):
        self.install()
        before = self.snapshot()
        real_move = ji.shutil.move
        def fail_restore(source, dest, *args, **kwargs):
            if Path(source).name == ji.ORIGINAL_EXE_NAME:
                raise OSError("synthetic restore failure")
            return real_move(source, dest, *args, **kwargs)
        with patch.object(ji.shutil, "move", side_effect=fail_restore):
            self.assertFalse(ji.remove_integration(self.target).success)
        self.assertEqual(before, self.snapshot())

    def test_missing_original_prevents_removal(self):
        self.install()
        (self.target / ji.ORIGINAL_EXE_NAME).unlink()
        before = self.snapshot()
        self.assertFalse(ji.remove_integration(self.target).success)
        self.assertEqual(before, self.snapshot())

    def test_installer_dialog_drives_lifecycle(self):
        from PySide6.QtWidgets import QApplication, QLabel, QMessageBox
        from phase_studio.jana_installer import create_integration_dialog
        app = QApplication.instance() or QApplication([])
        self.install("1.0.8")
        with patch.object(ji, "default_jana_root_candidates", return_value=[self.root]), \
             patch.object(ji, "resolve_bundled_jana_payload_dir", return_value=self.payload), \
             patch.object(ji, "authenticode_signature_status", return_value="unsigned"), \
             patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            dialog = create_integration_dialog()
            # (Addendum 3.16.20 §11) normal UI shows only the clean display
            # version (e.g. "2.0.8"), not the full development identity.
            self.assertIn(display_version(), dialog.windowTitle())
            self.assertEqual(dialog.path_edit.text(), str(self.root))
            status_text = " ".join(label.text() for label in dialog.status_group.findChildren(QLabel))
            self.assertIn("SUPERFLIP directory detected", status_text)
            self.assertIn("Original Superflip detected", status_text)
            self.assertIn("EDMA detected", status_text)
            self.assertIn("Integration package: Ready", dialog.signature_label.text())
            self.assertIn("Package integrity:", dialog.signature_label.text())
            self.assertIn("Digital signature: Not present", dialog.signature_label.text())
            self.assertEqual(dialog.primary_button.text(), "Update integration")
            dialog.primary_button.click()
            self.assertEqual(dialog.primary_button.text(), "Repair integration")
            (self.target / "superflip.exe").unlink()
            dialog.refresh_status(self.root)
            dialog.primary_button.click()
            self.assertTrue((self.target / "superflip.exe").is_file())
            dialog.remove_button.click()
            self.assertEqual(dialog.primary_button.text(), "Install integration")
            dialog.primary_button.click()
            self.assertTrue((self.target / ji.MARKER_FILENAME).is_file())
            dialog.deleteLater()
            app.processEvents()

    def test_standalone_has_result_export_action_but_no_management_action(self):
        from PySide6.QtWidgets import QApplication, QPushButton
        from phase_studio.app import IterativeSuperflipPipelineQtGUI
        app = QApplication.instance() or QApplication([])
        with patch.object(IterativeSuperflipPipelineQtGUI, "load_settings"), \
             patch.object(IterativeSuperflipPipelineQtGUI, "save_settings"), \
             patch.object(IterativeSuperflipPipelineQtGUI, "refresh_sharped_models"):
            win = IterativeSuperflipPipelineQtGUI()
            self.assertFalse(win.jana_action_btn.isHidden())
            self.assertEqual(win.jana_action_btn.text(), "Save map and model")
            self.assertFalse(win.jana_action_btn.isEnabled())
            self.assertFalse(hasattr(win, "open_install_to_jana_dialog"))
            self.assertFalse(any("Install" in button.text() or "Repair" in button.text()
                                 for button in win.findChildren(QPushButton)))
            win.timer.stop()
            win.close()
            win.deleteLater()
            app.processEvents()

    def test_store_selects_only_standalone(self):
        script = (ROOT / "packaging/build_store_msix.ps1").read_text()
        self.assertIn('PhaseStudioStore.spec', script)
        self.assertIn('--profile store', script)
        self.assertNotIn('JanaSigningCertificate', script)
        self.assertIn('Store packaging refuses a Jana installation payload', script)
        self.assertIn('$Version = $canonicalVersion', script)

    def test_public_release_contract_is_standalone_and_developer_archive(self):
        build = (ROOT / "packaging/build_windows.ps1").read_text()
        spec = (ROOT / "packaging/pyinstaller/PhaseStudio.spec").read_text()
        self.assertIn('PhaseStudio-$Version-x64.exe', build)
        self.assertIn('PhaseStudio-Jana2020-$Version.zip', build)
        self.assertIn('Phase_studio.exe', build)
        self.assertNotIn('JanaInstaller', build)
        self.assertIn('$publicFiles.Count -ne $expected.Count', build)
        self.assertIn('a.binaries, a.datas', spec)
        self.assertIn('"JanaIntegrationPayload"', spec)
        self.assertIn('Splash(', spec)
        self.assertIn('phase_studio_splash.png', spec)
        self.assertIn('splash, splash.binaries, a.binaries, a.datas', spec)
        self.assertIn('PHASE_STUDIO_STARTUP_PROBE', (ROOT / "phase_studio/app.py").read_text(encoding="utf-8"))
        self.assertIn('PHASE_STUDIO_STARTUP_PROBE', (ROOT / "phase_studio/jana_installer.py").read_text(encoding="utf-8"))
        self.assertTrue((ROOT / "phase_studio/assets/phase_studio_splash.png").is_file())
        self.assertTrue((ROOT / "phase_studio/assets/fonts/ScienceGothic-Variable.ttf").is_file())
        self.assertTrue((ROOT / "phase_studio/assets/fonts/OFL-Science-Gothic.txt").is_file())
        self.assertIn('(str(project_dir / "phase_studio" / "assets"), "phase_studio/assets")', spec)
        self.assertTrue((ROOT / "packaging/pyinstaller/PhaseStudioStore.spec").is_file())

    def test_portable_distribution_manifest_schema_is_stable(self):
        portable = __import__("runpy").run_path(
            str(ROOT / "packaging/pyinstaller/portable_runtime.py")
        )
        manifest_path = Path(self.temp.name) / "portable-runtime.json"
        portable["write_portable_manifest"](
            manifest_path,
            app="PhaseStudio",
            staged_runtime=[{"name": "vcruntime140.dll", "version": "14.0", "source": "wheel"}],
            qt_report={"pyside6_version": "6.x", "shiboken6_version": "6.x", "pyside6_path": "Qt"},
            removed_ucrt=["ucrtbase.dll"],
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(set(manifest), {
            "app", "python", "python_prefix", "qt", "msvc_runtime",
            "removed_app_local_ucrt", "required_binaries",
        })
        self.assertEqual(manifest["app"], "PhaseStudio")
        self.assertEqual(manifest["qt"], {
            "pyside6_version": "6.x", "shiboken6_version": "6.x", "pyside6_path": "Qt",
        })
        self.assertEqual(manifest["msvc_runtime"], [
            {"name": "vcruntime140.dll", "version": "14.0", "source": "wheel"},
        ])
        self.assertEqual(manifest["removed_app_local_ucrt"], ["ucrtbase.dll"])
        self.assertEqual(
            manifest["required_binaries"],
            ["Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll"],
        )

    def test_scientific_functions_match_integrated_baseline(self):
        git = r"C:\Program Files\Git\cmd\git.exe" if os.name == "nt" else "git"
        # Pin the released starting point; main can advance independently.
        baseline_ref = "v2.0.3"
        for filename in ("app.py", "jana_superflip.py", "sharped_server_client.py", "sharped_map_scaling.py"):
            baseline = subprocess.check_output([git, "show", f"{baseline_ref}:phase_studio/{filename}"], cwd=ROOT).decode()
            current = (ROOT / "phase_studio" / filename).read_text(encoding="utf-8")
            def functions(text):
                result = {}
                for node in ast.parse(text).body:
                    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    if filename == 'app.py' and text == current:
                        # Permit only the exact reviewed metadata/readiness
                        # additions. Every remaining numerical AST stays pinned.
                        from readiness_ast_guard_207 import restore_reviewed_readiness
                        restore_reviewed_readiness(node)
                    if filename == 'app.py' and node.name == 'read_hkl' and (text == current or 'observe_reflection_read' in text):
                        # Only three exact read-only observer calls are permitted;
                        # parser, filtering, ordering and return AST remain pinned.
                        hooks=[n for n in ast.walk(node) if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='observe_reflection_read']
                        expected=ast.parse("observe_reflection_read('start',hkl_path)\nobserve_reflection_read('line',hkl_path,line=line,reflection=r,include_000=include_000)\nobserve_reflection_read('finish',hkl_path)").body
                        self.assertEqual(sorted(map(ast.dump,hooks)),sorted(map(ast.dump,expected)))
                        for parent in ast.walk(node):
                            for _field,value in ast.iter_fields(parent):
                                if isinstance(value,list):value[:]=[child for child in value if child not in hooks]
                    if filename == 'app.py' and text == current and node.name == 'redistribute_overlap_reflections':
                        from native_overlap_guard_207 import restore_estimated_dispatch
                        restore_estimated_dispatch(node)
                        validation=ast.parse('validate_powder_reflections(reflections,mode)').body[0]
                        validations=[n for n in node.body if ast.dump(n)==ast.dump(validation)]
                        self.assertEqual(len(validations),1)
                        node.body.remove(validations[0])
                        # Permit only two exact read-only observations, including
                        # the no-groups return. The complete numerical AST stays pinned.
                        hooks=[n for n in ast.walk(node) if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='record_feedback_observation']
                        self.assertEqual(len(hooks),2)
                        expected=ast.parse("record_feedback_observation('powder', locals())").body[0]
                        for hook in hooks:self.assertEqual(ast.dump(hook),ast.dump(expected))
                        for parent in ast.walk(node):
                            for _field,value in ast.iter_fields(parent):
                                if isinstance(value,list):value[:]=[child for child in value if child not in hooks]
                    if filename == "app.py" and node.name == "_copy_verified_handoff_artifact" and text == current:
                        # Only shorten the atomic temporary basename to avoid
                        # MAX_PATH. Keep every byte/hash/fsync/replace guard pinned.
                        assignments = [(i, statement) for i, statement in enumerate(node.body)
                            if isinstance(statement, ast.Assign) and any(
                                isinstance(target, ast.Name) and target.id == "temporary"
                                for target in statement.targets)]
                        self.assertEqual(len(assignments), 1)
                        index, assignment = assignments[0]
                        expected = ast.parse('temporary = target.with_name(f".{uuid.uuid4().hex[:16]}.tmp")').body[0]
                        self.assertEqual(ast.dump(assignment), ast.dump(expected))
                        node.body[index] = ast.parse('temporary = target.with_name(f".{target.name}.tmp-{os.getpid()}-{threading.get_ident()}")').body[0]
                    if filename == "app.py" and node.name == "element_color" and text == current:
                        # Permit only the opt-in visual palette prelude. Keep
                        # the entire original default color calculation pinned
                        # to the released AST; do not exempt this function.
                        prelude = ast.parse("application = QApplication.instance()\n"
                            "if application is not None and getattr(application, '_phase_color_palette', 'phase') == 'cpk':\n"
                            "    pass\n").body
                        self.assertEqual(ast.dump(node.body[1]), ast.dump(prelude[0]))
                        self.assertIsInstance(node.body[2], ast.If)
                        self.assertEqual(ast.dump(node.body[2].test), ast.dump(prelude[1].test))
                        del node.body[1:3]
                    if filename == 'app.py' and text == current and node.name == 'composition_from_atoms':
                        # 2.0.8 (Addendum 3.16.12): documentation-only docstring
                        # ("Count independent site records..."); the entire
                        # numerical AST stays pinned to the released baseline.
                        docstrings = [i for i, statement in enumerate(node.body)
                                      if isinstance(statement, ast.Expr)
                                      and isinstance(statement.value, ast.Constant)
                                      and isinstance(statement.value.value, str)]
                        self.assertEqual(docstrings, [0])
                        node.body.pop(0)
                    result[node.name] = ast.dump(node, include_attributes=False)
                return result
            old, new = functions(baseline), functions(current)
            if filename == 'app.py':
                # Intentional, release-blocking scientific correction. Pin ONLY
                # these reviewed policy/parser/export functions to its immutable
                # commit; all other numerical bodies retain the released baseline.
                # Independent 6-mode goldens and real native checks are documented
                # in FWHM_SCIENTIFIC_CORRECTION_2_0_7.md. This is not an exemption.
                policy_ref='ca40e03'
                policy_text=subprocess.check_output([git,'show',f'{policy_ref}:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                pinned=functions(policy_text)
                policy_names={'parse_reflection_line','read_hkl','merge_duplicate_reflections',
                    'reflection_signal_to_noise','reflection_amplitude_signal_to_noise',
                    '_passes_reflection_filters','write_observed_reflections',
                    'write_standardized_hkl_with_phase','write_shelx_fcf',
                    'export_phased_reflections_from_map','estimate_sigma_for_reflection_value',
                    'write_superflip_input','validate_reflection_filter_policy','filtered_reflections',
                    'uncertainty_export_reflections','powder_superflip_keywords','validate_powder_reflections'}
                old.update({name:pinned[name] for name in policy_names})
                # Only native wavelength metadata precedence changes here.
                # Filtering, numerical grouping and uncertainty policy stay ca40e03.
                lambda_text=subprocess.check_output([git,'show','05ec127:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                old['powder_superflip_keywords']=functions(lambda_text)['powder_superflip_keywords']
                # Reviewed IO/metadata-only boundaries: immutable publication,
                # unchanged serializer, and reuse of existing recommendation objects.
                # Concurrent-reader, rollback, serialized-byte and strict metric-AST
                # regressions retain independent numerical/identity assertions.
                io_text=subprocess.check_output([git,'show','c049386:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                io_functions=functions(io_text)
                for name in ('normalize_xplor_for_strict_reader','normalize_xplor_for_superflip_modelfile',
                             '_publish_protocol_transaction','write_map_quality_report'):
                    old[name]=io_functions[name]
                # Reviewed local IO/metadata repair only. Numerical bodies retain
                # their existing independent historical pins and goldens.
                handoff_text=subprocess.check_output([git,'show','5cd82e4:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                handoff_functions=functions(handoff_text)
                for name in ('_jana_original_m50','_publish_protocol_transaction','_write_handoff_snapshot'):
                    old[name]=handoff_functions[name]
                # Independent direct-sum/Gemmi/native-Superflip checks establish
                # the intentional phase-sign correction. Pin exactly these three
                # numerical bodies; all other historical comparisons remain strict.
                phase_text=subprocess.check_output([git,'show','7396e0f:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                phase_functions=functions(phase_text)
                for name in ('xplor_fft_intensity_phase','xplor_fft_predictions_from_map',
                             'synthesize_xplor_map_from_phases'):
                    old[name]=phase_functions[name]
                semantics_text=subprocess.check_output([git,'show','4ece13d:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                semantics_functions=functions(semantics_text)
                for name in ('merge_duplicate_reflections','extract_embedded_hkl_from_inflip'):
                    old[name]=semantics_functions[name]
                native_text=subprocess.check_output([git,'show','12559f2:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                old['extract_embedded_hkl_from_inflip']=functions(native_text)['extract_embedded_hkl_from_inflip']
                old['resolve_hkl_analysis_inputs']=functions(native_text)['resolve_hkl_analysis_inputs']
                boundary_text=subprocess.check_output([git,'show','2232071:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                old['assign_powder_overlap_groups']=functions(boundary_text)['assign_powder_overlap_groups']
                holdout_text=subprocess.check_output([git,'show','8a40fa1:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                old['compute_rfree']=functions(holdout_text)['compute_rfree']
                export_text=subprocess.check_output([git,'show','7011573:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                old['write_superflip_input']=functions(export_text)['write_superflip_input']
                # 2.0.7/2.0.8 reviewed commits own these bodies verbatim in the
                # working tree (AST-verified against the commits): the 2.0.7
                # consolidated PS-IMP-01/02 state (5bda1dc) and the 2.0.8
                # Jana2020 zero-count token fix (782059d). Pinning keeps a
                # strict future-drift guard while the released-v2.0.3
                # comparison no longer fails on the reviewed changes.
                # Behaviour pins: FOM/Score split and saved-run score
                # (test_psimp01_02_superflip_fom_score), source-CIF
                # provenance pass-through (test_jana_completion), zero-count
                # composition tokens (test_208_jana_zero_composition), XPLOR
                # tail/header fast paths (test_psbug02_xplor_tail,
                # test_xplor_fast_paths).
                review_text=subprocess.check_output([git,'show','5bda1dc:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                review_functions=functions(review_text)
                for name in ('structure_formula_from_cif','parse_superflip_log_metrics',
                             'reference_context_from_metadata','reference_context_with_external_atom_sites',
                             'xplor_tail_mean_sigma','xplor_voxel_keyword_from_grid'):
                    old[name]=review_functions[name]
                old['parse_inflip_crystallography']=functions(
                    subprocess.check_output([git,'show','782059d:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                )['parse_inflip_crystallography']
                # Adversarial audit corrections retain immutable body guards;
                # independent counterexamples live in test_numerical_adversarial_207.
                audit_text=subprocess.check_output([git,'show','54f63e6:phase_studio/app.py'],cwd=ROOT).decode('utf8')
                audit_functions=functions(audit_text)
                for name in ('frac_distance_angstrom','parse_cif_atoms','expanded_unique_atoms',
                             '_phase_studio_float7','format_superflip_fixed_reflection',
                             'write_observed_reflections','write_standardized_hkl_with_phase','write_shelx_fcf',
                             'xplor_fft_intensity_phase','xplor_fft_predictions_from_map',
                             'synthesize_xplor_map_from_phases','compose_random_phase_map','xplor_map_correlation'):
                    old[name]=audit_functions[name]
            excluded = {"create_phase_studio_logo_pixmap", "create_phase_studio_app_icon", "apply_phase_studio_app_icon",
                        "create_phase_studio_brand_header", "create_phase_studio_context_banner", "apply_safe_dialog_geometry",
                        "fitted_dialog_client_size", "fit_dialog_to_available_screen", "classify_log_record",
                        # Explicitly extended for immutable validation holdouts;
                        # the existing correction formula remains unchanged.
                        "apply_map_feedback_to_reflections", "atom_recall_precision",
                        # Explicit profile-aware per-cycle/source reporting.
                        "write_metrics_csv"}
            if filename == "jana_superflip.py":
                # 2.0.5 moves the existing launcher preflight before window
                # creation. Numerical writers and Jana protocol stay pinned.
                # test_autosolve_window_routing and remediation tests cover it.
                excluded.add("launch_autosolve_from_jana")
            if filename == "app.py":
                # 2.0.4 explicitly modernizes only the HKL diagnostic load and
                # coverage analysis: shared cached parsing, invalid-index
                # reporting, undefined shells and an inclusive resolution edge.
                # test_hkl_diagnostics.py independently enumerates the edge and
                # pins capabilities; test_scientific_core.py retains d98 goldens.
                # Phasing, symmetry providers and scientific writers remain
                # subject to the unchanged AST comparisons below.
                excluded |= {"build_hkl_load_result", "analyze_hkl_data"}
                # Optional UI-only inclusion of metrics rows without maps.
                # Default candidate output/metrics are separately compared in
                # test_ui_unavailable_option_does_not_change_available_candidates_or_metrics.
                # No quality calculation or ranking function is exempted.
                excluded |= {"result_candidates_from_results"}
                # API orchestration is pinned by test_sharped_api_contract.py;
                # DEFAULT resolution here was restored from commit 396270c.
                # Performance-only wrappers and in-memory FFT reuse are pinned
                # by test_performance.py; the numerical outputs remain covered
                # by the golden scientific suite.
                excluded |= {"run_sharped_deblur", "assess_xplor_map",
                             "run_superflip_cycle", "run_superflip_symmetrize_map",
                             "run_edma_on_xplor", "run_command",
                             "xplor_fft_predictions", "compose_fobs_phicalc_map",
                             # Moved byte-for-byte policies are pinned by
                             # test_scientific_core.py and inflip_io.py.
                             "split_inflip_line", "inflip_first_token",
                             "insert_before_fbegin", "without_inflip_keywords",
                             "inflip_header_for_m80", "define_m80_inflip_from_model"}
                # Uncalled legacy Authenticode warning chain; current
                # requirement/error dialogs own executable guidance.
                excluded |= {"resolve_executable_for_validation", "warn_if_windows_unsigned_exe"}
                # Moved unchanged with the workflow-metrics presentation.
                excluded |= {"robust_detail_range"}
                # Presentation aliases accepted by the metadata-source combo;
                # authoritative resolution is covered by test_final_ui.py.
                excluded |= {"normalize_metadata_source", "normalize_input_source_mode"}
                # 2.0.2 composition presentation now carries a typed,
                # run-wide Jana model authority (m40 sites + m50 atom types,
                # symmetry and explicit unitsnumb). The crystallographic
                # cell/space-group/input composition values returned by these
                # functions are unchanged; dedicated viewer tests pin the new
                # authority and forbid EDMA peak-count substitution.
                excluded |= {
                    "read_reference_crystal_metadata", "resolve_crystal_metadata",
                    "crystal_metadata_composition_label",
                }
                # Startup-only handoff from PyInstaller's extraction splash to
                # the existing Qt splash; no scientific code is involved.
                excluded |= {"main"}
                # 2.0.0: moved unchanged into phase_studio/xplor_io.py so the
                # lightweight Jana wrapper can share XPLOR I/O without
                # importing the full scientific GUI (needed for shared
                # large-map SharpED tiling); see the follow-up assertion below.
                excluded |= {"read_xplor_map", "write_xplor_map", "_xplor_numbers", "_xplor_float_values"}
                # 2.0.0: removed entirely. Its only purpose was coarsening
                # Superflip's own voxel grid to fit the SharpED upload-size
                # limit; the scientific grid is no longer degraded to satisfy
                # an upload constraint -- oversized maps use tiled SharpED
                # inference instead (phase_studio/sharped_tiling.py).
                excluded |= {"sharped_limited_superflip_voxel"}
                # 2.0.0: removed entirely. Its only behavior was a size check
                # that raised a hard error above the upload limit; that
                # decision now belongs to sharped_tiling.decide_sharped_
                # submission, which tiles instead of failing.
                excluded |= {"prepare_xplor_for_sharped_upload"}
                # 2.0.0: gained an additional jana_m90_path source (Autosolve
                # Option B's FWHM branch), inserted into the existing
                # priority chain between manual entry and the .inflip lambda
                # line; the three original sources' own resolution is
                # unchanged. See parse_m90_wavelength/resolve_jana_m90_path.
                excluded |= {"resolve_powder_wavelength"}
                # 2.0.0: busy=True now actually switches the per-cycle
                # progress bar to indeterminate (setRange(0, 0)) instead of
                # being silently ignored -- benefits the full GUI too, not
                # just Autosolve's borrowed progress bars; the determinate
                # range/value path is unchanged.
                excluded |= {"_apply_cycle_progress_state"}
                # 2.0.8 Addendum 3.16.20 §5 / 3.16.22 §1: the workflow-steps
                # display order now follows the user-prescribed narrative
                # (Superflip -> SharpED -> EDMA). Presentation only: every
                # stage-eligibility guard is byte-identical to the released
                # baseline -- only the order of two stages.append calls
                # swapped. The new order and the per-state step list are
                # pinned by test_run_overview_steps.py and
                # test_workflow_states.py.
                excluded |= {"cycle_progress_stages"}
                # 2.0.2 release-blocker repair: Result Selection now passes
                # the exact hash-pinned EDMA CIF into the established
                # maxcycles=0 Jana m80/m81 conversion instead of reconstructing
                # the handoff independently from only source/cycle map state.
                # Dedicated Jana completion tests pin this new byte-identity
                # contract, mutation failure, and absence of workflow reruns.
                excluded |= {"return_phase_studio_result_to_jana", "perform_jana_handoff"}
                # Explicit physical ADPs retain shared Uiso conversion/export limits.
                # 2.0.6 corrects the former density-as-Biso assumption: EDMA
                # peak density uses column 8 (not x_coc); peak m40 is byte-preserved and unknown CIF/PDB ADPs omitted.
                # test_edma_peak_protocol pins actual exported files and exact
                # canonical promotion of provenance, map and peak-model identity.
                excluded |= {
                    "expand_atoms_by_symmetry", "parse_cif_atoms", "edma_asu_atoms",
                    "composition_from_full_cell_atoms", "expanded_unique_atoms",
                    "write_structure_cif", "write_structure_pdb", "write_structure_bundle",
                    "write_filtered_cif",
                    "run_edma_on_xplor", "promote_threshold_structure", "parse_edma_coo",
                }
                # 2.0.8 Addendum 3.16.12: edma_asu_composition_from_cif gained
                # a pure memoisation wrapper (cache keyed by resolved path,
                # mtime_ns and size, fed to an lru_cached helper) so repeated
                # result-viewer redraws stop re-parsing the same CIF. The
                # returned composition string is unchanged; composition-
                # sensitive suites (test_process_launch, test_jana_native_
                # resolution_208, test_208_edma_*, test_result_selection_
                # viewer) pin the values. clean_element_symbol got the same
                # treatment (body moved verbatim into an lru_cached helper).
                excluded |= {"edma_asu_composition_from_cif", "clean_element_symbol"}
                # 2.0.8 Addendum 3.16.12: parse_composition_counts now keeps
                # Fractional counts and rescales them by the smallest exact
                # integer factor (per-unit-cell budget), so mixed-occupancy
                # projects (e.g. Mn0.125 O0.375 Pr0.0625 Sr0.0625) keep their
                # stoichiometric ratios instead of every sub-unity count
                # collapsing to one atom. Integer grammars are byte-identical;
                # test_208_edma_fractional_composition (20 checks) and
                # test_208_jana_zero_composition (10 checks) pin the new
                # behaviour, and test_208_edma_cif_m40_parity (8) pins the
                # EDMA side effects.
                excluded |= {"parse_composition_counts"}
                # 2.0.8 Addendum 3.16.12: jana_model_composition reads Jana's
                # m40 site-occupancy factors as already normalized to the
                # general-position multiplicity (EDMA WriteAtom writes
                # site_multiplicity / Nsym), so the count now uses the full
                # space-group operation count instead of re-expanding each
                # site through symmetry, which undercounted special positions.
                # test_208_edma_cif_m40_parity (8/8) pins the Jana side.
                excluded |= {"jana_model_composition"}
                # 2.0.8 Addendum 3.16.12 W7 verdict: user-facing validation
                # log lines say "Round" (Superflip + SharpED rounds) where
                # 2.0.3 said "Cycle". Terminology only; the analysis in
                # jana_model_composition above is the scientific change and
                # jana_model_composition is already excluded above.
                excluded |= {"format_validation_log_line"}
                # 2.0.8 long-path safety (Windows): the handoff snapshot
                # helpers route through jana_handoff_io.filesystem_path so
                # snapshot directories beyond MAX_PATH stay reachable, and the
                # failure marker states honestly that publication was NOT
                # committed. Byte identity, rollback and long-path behaviour
                # are pinned by test_handoff_long_path_208 and
                # test_handoff_regressions_207.
                excluded |= {"_next_handoff_snapshot_dir", "_write_handoff_snapshot"}
            elif filename == "jana_superflip.py":
                # UI-only requirement routing: the former generic token warning
                # became unreachable once the shared dedicated remediation dialog
                # was connected, so its removal is intentional and non-scientific.
                excluded |= {"launch_phase_studio_from_jana", "main", "_show_missing_token_warning",
                             "extract_embedded_hkl",
                             "deblur_with_sharped", "split_inline_comment", "split_inflip_line",
                             "first_token", "line_has_xplor_output", "insert_before_fbegin",
                             "ensure_xplor_output", "without_keywords", "add_modelseed_modelfile",
                             "apply_reference_override", "inflip_header_for_m80", "define_m80_inflip"}
                # 2.0.2 handoff repair: the running wrapper's own integration
                # root must win over C:\Jana2020 and PATH. Jana completion
                # tests pin alternate-root resolution and version diagnostics.
                # The final lightweight handoff input is also now created in
                # the authoritative Jana project and removed after use; the
                # former implementation wrote it under the wrapper's installed
                # ``deblurrer`` directory. This changes runtime placement only;
                # dedicated completion tests pin the generated input and map.
                excluded |= {
                    "resolve_original_superflip", "build_jana_handoff_import",
                    "resolve_active_jana_superflip", "run_final_jana_handoff",
                    "run_jana_superflip", "log_wrapper_runtime_identity",
                }
                # 2.0.8 Addendum 3.16.13 (UI): _qt_imports gained QSlider for
                # the powder map-contribution slider. Import surface only --
                # no scientific code; the wizard capture suites and
                # test_map_feedback_applicability pin the slider behaviour.
                excluded |= {"_qt_imports"}
                # 2.0.8: PHASE_STUDIO_TEST_JANA_ROOT is a development-only
                # (non-frozen) Jana installation override, and run_process
                # now starts children from the sanitized environment
                # whitelist with a deadline-bounded reader (PS-BUG-01).
                # Pinned by test_native_env_guard, test_208_superflip_
                # preference, test_jana_native_resolution_208 and
                # test_jana_script_entry_207.
                excluded |= {"resolve_jana_installation_root", "run_process"}
            elif filename == "sharped_server_client.py":
                # These split-catalog helpers postdate the restored historical
                # client. The one-host behavior is pinned by its contract test.
                excluded |= {"normalize_server_url", "model_selection", "current_model_catalog",
                             "model_catalog_status", "apply_model_catalog", "sync_model_catalog",
                             "resolve_effective_model"}
            for name in old.keys() - excluded:
                # 2.0.4 explicitly renames the user-facing family. Normalize
                # this literal only; retain every scientific/control-flow AST
                # comparison, rather than excluding affected functions.
                # 2.0.8 clarifies the same message with per-unit-cell
                # semantics (counts are per unit cell, never per formula or
                # per asymmetric unit); normalize that literal too.
                normalize_label = lambda value: (
                    value.replace("Model prediction", "Structure prediction")
                    .replace(
                        "syntax with counts per unit cell (never per formula or per asymmetric unit), for example",
                        "syntax, for example",
                    )
                    if value
                    else value
                )
                self.assertEqual(normalize_label(old[name]), normalize_label(new.get(name)), f"{filename}:{name}")
            if filename == "app.py":
                # These authorities already reside in modules in the release.
                # Compare against their released locations, retaining AST guards.
                # read_xplor_map is excluded from the released-location guard:
                # 2.0.8 gained a vectorized NumPy fast path for %12.5E value
                # lines (_xplor_fast_layer_values) with a strict-regex
                # fallback; test_xplor_fast_paths.py pins the fast path
                # against the full/strict parse on every record class.
                for module, names in {
                    "workflow_metrics_ui.py": ("robust_detail_range",),
                    "input_context.py": ("normalize_input_source_mode",),
                    "xplor_io.py": ("write_xplor_map", "_xplor_numbers", "_xplor_float_values"),
                }.items():
                    released = functions(subprocess.check_output(
                        [git, "show", f"{baseline_ref}:phase_studio/{module}"], cwd=ROOT,
                    ).decode())
                    current_functions = functions((ROOT / "phase_studio" / module).read_text(encoding="utf-8"))
                    if module=='xplor_io.py':
                        text=(ROOT/'phase_studio'/module).read_text(encoding='utf8')
                        nodes={n.name:n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)}
                        for function,call in [('read_xplor_map','validate_xplor_layout(grid, axis_order)'),
                                              ('write_xplor_map',"validate_xplor_layout(grid, xmap.axis_order or 'ZYX')")]:
                            expected=ast.parse(call).body[0]
                            hooks=[n for n in nodes[function].body if ast.dump(n)==ast.dump(expected)]
                            self.assertEqual(len(hooks),1)
                            nodes[function].body.remove(hooks[0])
                            current_functions[function]=ast.dump(nodes[function],include_attributes=False)
                        reviewed=functions(subprocess.check_output(
                            [git,'show','eaf6708:phase_studio/xplor_io.py'],cwd=ROOT).decode('utf8'))
                        self.assertEqual(current_functions['validate_xplor_layout'],reviewed['validate_xplor_layout'])
                    for name in names:
                        self.assertIn(name, released)
                        self.assertEqual(released[name], current_functions.get(name), f"{module}:{name}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
