"""2.0.8 Addendum 3.15.10 regression: single SharpED viewer, space-group
provenance header, computed CC1/2 and resolution-at-mean-I/σ(I).

Focused checks (GUI offscreen, synthetic controlled fixtures, no native
tools, no inference):
- Jana Wizard launches hide the Reference/Superflip comparison columns and
  render exactly one SharpED subplot; standalone keeps all three panels.
- While a round is running in Jana mode, the single viewer shows an
  explicit pending state instead of the previous round's structure.
- The dark execution header shows input/working space group, an honest
  'Not determined' for the Superflip-proposed group, and the source round;
  it never presents the input group as newly determined.
- CC1/2 is computed from repeated NON-IDENTICAL observations of equivalent
  reflections and matches an independently precomputed correlation.
- Identical duplicated records are refused as CC1/2 evidence.
- resolution_at_mean_significance returns the correct crossing boundary,
  d_min when the threshold holds throughout, and explicit N/A reasons for
  FWHM powder input and all-below data.
"""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemmi
import numpy as np

from phase_studio import app as a
from phase_studio import hkl_diagnostics as d


class CcHalfTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.path = self.root / 'input.hkl'
        self.cell = gemmi.UnitCell(8.2512, 18.8436, 6.7032, 90, 92.58, 90)
        self.sg = gemmi.SpaceGroup('P 1 21/n 1')

    def tearDown(self):
        self.tmp.cleanup()

    def load(self, text, mode=None, **kwargs):
        self.path.write_text(text, encoding='utf8')
        mode = mode or a.REFLECTION_DATA_MODE_INTENSITY
        raw = list(d.read_diagnostic_reflections(self.path, mode)[0])
        columns = a.reflection_columns_for_mode(mode)
        result = a.HklLoadResult(self.path, mode, self.cell, self.sg, self.sg.xhm(),
                                 'Synthetic controlled fixture', *columns, raw,
                                 a.merge_duplicate_reflections(raw))
        result.diagnostics = d.build_diagnostics(result, **kwargs)
        return result

    def test_cc_half_from_repeated_observations(self):
        # Five unique reflections, each measured twice with different values
        # and genuine sigmas: true unmerged repeats. Expected CC1/2
        # (alternating halves by record order, covariance form) was
        # computed independently by hand/numpy: 0.9130.
        text = '\n'.join([
            '1 2 3 10 1', '1 2 3 14 1',
            '4 5 6 20 1', '4 5 6 22 1',
            '7 8 9 8 1', '7 8 9 4 1',
            '2 3 4 15 1', '2 3 4 13 1',
            '5 6 7 30 1', '5 6 7 26 1',
        ])
        report = self.load(text).diagnostics
        cc = report.statistic('cc_half')
        self.assertIsNotNone(cc)
        self.assertAlmostEqual(cc, 0.9130, delta=0.002)
        self.assertEqual(report.statistic('cc_half_reflection_groups'), 5)
        self.assertTrue(report.available('merging_statistics'))
        reason = next(c.reason for c in report.capabilities if c.name == 'merging_statistics')
        self.assertIn('CC1/2 = ', reason)

    def test_cc_half_refuses_identical_duplicates(self):
        text = '\n'.join([
            '1 2 3 10 1', '1 2 3 10 1',
            '4 5 6 20 1', '4 5 6 20 1',
        ])
        report = self.load(text).diagnostics
        self.assertIsNone(report.statistic('cc_half'))
        self.assertFalse(report.available('merging_statistics'))
        reason = next(c.reason for c in report.capabilities if c.name == 'merging_statistics')
        self.assertIn('identical', reason.lower())

    def test_cc_half_unavailable_without_repeats(self):
        text = '\n'.join(f'{h} 2 3 {h * 7} 1' for h in range(1, 9))
        report = self.load(text).diagnostics
        self.assertIsNone(report.statistic('cc_half'))
        self.assertFalse(report.available('merging_statistics'))

    def test_cc_half_refuses_powder_fwhm(self):
        text = '\n'.join([
            '1 2 3 10 .0527', '1 2 3 14 .0527',
            '4 5 6 20 .0527', '4 5 6 22 .0527',
        ])
        report = self.load(text, a.REFLECTION_DATA_MODE_INTENSITY_FWHM).diagnostics
        self.assertIsNone(report.statistic('cc_half'))


class ResolutionAtSignificanceTests(unittest.TestCase):
    def _analysis(self, reflections, bins, d_min=0.8):
        cell = gemmi.UnitCell(10, 10, 10, 90, 90, 90)
        return SimpleNamespace(
            data_mode=a.REFLECTION_DATA_MODE_INTENSITY,
            cell=cell,
            d_min=d_min,
            reflections_raw=reflections,
            bins=bins,
        )

    @staticmethod
    def _reflection(h, k, l, value, sigma=1.0):
        return SimpleNamespace(h=h, k=k, l=l, value=value, sigma=sigma, phase=None)

    def test_crossing_boundary(self):
        # c = 10 Å: (0,0,l) has sinθ/λ = l/20. Bins: (0,0.05] -> l=1,
        # (0.05,0.1] -> l=2, (0.1,0.15] -> l=3. l=1,2 have I/σ(I)=10,
        # l=3 has 2.5: crossing for threshold 3 is the third bin's lo edge.
        analysis = self._analysis(
            [self._reflection(0, 0, 1, 10), self._reflection(0, 0, 2, 10),
             self._reflection(0, 0, 3, 2.5)],
            [dict(lo=0.0, hi=0.05), dict(lo=0.05, hi=0.1), dict(lo=0.1, hi=0.15)],
        )
        boundary, reason = d.resolution_at_mean_significance(analysis, 3)
        self.assertIsNone(reason)
        self.assertAlmostEqual(boundary, 5.0, places=9)
        # 2.5 > 2, so threshold 2 holds throughout -> d_min.
        boundary, reason = d.resolution_at_mean_significance(analysis, 2)
        self.assertIsNone(reason)
        self.assertAlmostEqual(boundary, 0.8, places=9)

    def test_all_shells_below_threshold(self):
        analysis = self._analysis(
            [self._reflection(0, 0, 1, 1.5)],
            [dict(lo=0.0, hi=0.05)],
        )
        boundary, reason = d.resolution_at_mean_significance(analysis, 3)
        self.assertIsNone(boundary)
        self.assertIn('lowest-resolution', reason)

    def test_empty_shells_are_skipped(self):
        analysis = self._analysis(
            [self._reflection(0, 0, 1, 10), self._reflection(0, 0, 3, 1.0)],
            [dict(lo=0.0, hi=0.05), dict(lo=0.05, hi=0.1), dict(lo=0.1, hi=0.15)],
        )
        boundary, reason = d.resolution_at_mean_significance(analysis, 3)
        self.assertIsNone(reason)
        self.assertAlmostEqual(boundary, 5.0, places=9)

    def test_fwhm_never_treated_as_uncertainty(self):
        analysis = self._analysis(
            [self._reflection(0, 0, 1, 10)],
            [dict(lo=0.0, hi=0.05)],
        )
        analysis.data_mode = a.REFLECTION_DATA_MODE_INTENSITY_FWHM
        boundary, reason = d.resolution_at_mean_significance(analysis, 3)
        self.assertIsNone(boundary)
        self.assertIn('FWHM', reason)


class JanaSingleViewerTests(unittest.TestCase):
    def test_single_viewer_and_spacegroup_header(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        win = a.IterativeSuperflipPipelineQtGUI()
        win.setAttribute(Qt.WA_DontShowOnScreen, True)
        try:
            # Standalone: all three comparison columns stay visible.
            self.assertFalse(win._jana_single_viewer_mode())
            win._update_structure_views()
            self.assertEqual(len(win.structure_axes), 3)
            for panel in ('reference', 'superflip', 'deblur'):
                self.assertTrue(win.classic_review_controls[panel]['column'].isVisibleTo(win))
            self.assertFalse(win.spacegroup_status_label.isVisibleTo(win))

            # Jana mode: single SharpED viewer, hidden duplicate columns.
            win.jana_wizard_context.launched_from_jana_wizard = True
            win._apply_jana_comparison_mode()
            win._update_structure_views()
            self.assertTrue(win._jana_single_viewer_mode())
            self.assertEqual(len(win.structure_axes), 1)
            self.assertFalse(win.classic_review_controls['reference']['column'].isVisibleTo(win))
            self.assertFalse(win.classic_review_controls['superflip']['column'].isVisibleTo(win))
            self.assertTrue(win.classic_review_controls['deblur']['column'].isVisibleTo(win))
            self.assertTrue(win.structure_metadata_labels[0].isHidden())
            self.assertTrue(win.structure_metadata_labels[1].isHidden())
            self.assertFalse(win.structure_metadata_labels[2].isHidden())
            self.assertTrue(win.spacegroup_status_label.isVisibleTo(win))

            # Pending state while a round runs with older results available:
            # the single viewer must show the pending placeholder, never the
            # previous round's structure.
            captured = []
            original_plot = win._plot_structure_atoms

            def _capture(ax, atoms, empty_text="No structure available"):
                captured.append((atoms, empty_text))
                return ""

            win._plot_structure_atoms = _capture
            win._classic_candidates = lambda panel: [SimpleNamespace(cycle=2)]
            win._run_status = 'RUNNING'
            win.deblur_atoms_for_plot = [SimpleNamespace(element='O')]
            win._update_structure_views()
            self.assertEqual(len(captured), 1)
            self.assertEqual(captured[0][0], [])
            self.assertEqual(captured[0][1], 'Pending — current SharpED round in progress…')
            win._plot_structure_atoms = original_plot
            self.assertEqual(len(win.structure_axes), 1)
            self.assertEqual(win.structure_separators, [])

            # Space-group provenance: honest 'Not determined' for the
            # Superflip proposal; input group from crystal metadata.
            win._run_status = 'READY'
            metadata = a.CrystalMetadata(
                cell=gemmi.UnitCell(8.2512, 18.8436, 6.7032, 90, 92.58, 90),
                spacegroup=gemmi.SpaceGroup('P 1 21/n 1'),
                spacegroup_hm='P 1 21/n 1',
                composition='C48 H32 O16',
                source='Synthetic controlled fixture',
            )
            win.last_run_config = SimpleNamespace(
                cycles=3, work_dir=self._tmpdir(), crystal_metadata=metadata,
            )
            win._update_spacegroup_status()
            text = win.spacegroup_status_label.text()
            self.assertIn('P21/n', text)
            self.assertIn('Superflip proposed: Not determined', text)
            self.assertIn('Source round: Round 2', text)
            self.assertNotIn('determined by Superflip', text.replace('Not determined', ''))
        finally:
            win.close()
            win.deleteLater()

    @staticmethod
    def _tmpdir():
        import tempfile
        return Path(tempfile.mkdtemp())


def main() -> int:
    unittest.main(verbosity=1, exit=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
