"""2.0.8 Addendum 3.15.10 §8: end-to-end scientific filter validation.

Executes the real execution-path chain (parser -> duplicate merge ->
filter policy -> Superflip reflection export) against authorized saved
data and artifacts. No new Superflip or SharpED execution is started;
the next-round side is validated against the saved blind-run log.

Chain under test (same functions the Wizard execution thread calls):
- read_hkl / merge_duplicate_reflections / filtered_reflections
- validate_reflection_filter_policy
- write_observed_reflections (the file actually handed to Superflip)
- parse_superflip_log_metrics (round-output parsing from saved artifacts)

Checks:
- I/sigma(I) threshold and resolution cutoff act on every record exactly
  as an independent recomputation predicts.
- FWHM powder input keeps widths, refuses significance filtering, and
  receives native overlap keywords.
- The exported Superflip .hkl round-trips: parsing it back yields the
  same filtered records, value for value.
- The authorized source files are byte-identical before and after the
  chain (SHA-256).
"""
import hashlib
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemmi

from phase_studio import app as a

AUDIT = Path('C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit')
WORK_HKL = AUDIT / 'audit/a8_scratch/2241373_work.hkl'
BLIND_LOG = AUDIT / 'audit/superflip_runs/SF_SF_2241373_BLIND_01/sf2241373.sflog'


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(65536), b''):
            digest.update(block)
    return digest.hexdigest()


class FilterEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert WORK_HKL.is_file(), f'authorized fixture missing: {WORK_HKL}'
        cls.source_hash = _sha256(WORK_HKL)

    @classmethod
    def tearDownClass(cls):
        # §8: original data must remain unchanged after the whole chain.
        assert _sha256(WORK_HKL) == cls.source_hash, 'source HKL was modified'

    def test_intensity_filter_chain_matches_independent_recomputation(self):
        cell = gemmi.UnitCell(6.83470, 11.12320, 13.15130, 90.4790, 93.2687, 102.3556)
        mode = a.REFLECTION_DATA_MODE_INTENSITY
        value_col, sigma_col, include_000 = a.reflection_columns_for_mode(mode)
        raw = a.read_hkl(WORK_HKL, value_col=value_col, sigma_col=sigma_col,
                         include_000=include_000)
        self.assertGreater(len(raw), 10000)
        refl = a.merge_duplicate_reflections(raw, mode)
        threshold = 2.0
        d_min = 0.80
        a.validate_reflection_filter_policy(mode, threshold)
        # Independent expectation: finite nonnegative value, genuine positive
        # sigma, I/sigma >= 2 and d >= 0.8 by the direct Bragg formula.
        expected = []
        seen = set()
        for r in refl:
            key = (r.h, r.k, r.l)
            if key in seen:  # merge keeps one record per unique hkl
                continue
            seen.add(key)
            if r.value is None or not math.isfinite(float(r.value)) or float(r.value) < 0:
                continue
            if r.sigma is None or not math.isfinite(float(r.sigma)) or float(r.sigma) <= 0:
                continue
            if float(r.value) / float(r.sigma) < threshold:
                continue
            d = a.reflection_d_spacing(cell, int(r.h), int(r.k), int(r.l))
            if d_min > 0 and d < d_min:
                continue
            expected.append(r)
        filtered = a.filtered_reflections(refl, mode, threshold, cell, d_min)
        self.assertEqual(len(filtered), len(expected))
        self.assertEqual(
            {(r.h, r.k, r.l) for r in filtered},
            {(r.h, r.k, r.l) for r in expected},
        )

        # The Superflip export: write, then parse back and compare.
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'superflip_input.hkl'
            count = a.write_observed_reflections(
                out, refl, i_over_sigma_min=threshold, data_mode=mode,
                cell=cell, resolution_d_min=d_min)
            self.assertEqual(count, len(expected))
            text = out.read_text(encoding='utf8')
            self.assertIn('# h k l Iobs sigma(Iobs)', text)
            reread = a.read_hkl(out, value_col=value_col, sigma_col=sigma_col,
                                 include_000=include_000)
            self.assertEqual(len(reread), len(expected))
            by_key = {(r.h, r.k, r.l): r for r in expected}
            for r in reread:
                source = by_key[(r.h, r.k, r.l)]
                self.assertAlmostEqual(float(r.value), max(0.0, float(source.value)), places=4)
                self.assertGreaterEqual(float(r.value) / float(r.sigma), threshold - 1e-3)

    def test_fwhm_powder_path_preserves_widths(self):
        mode = a.REFLECTION_DATA_MODE_INTENSITY_FWHM
        a.validate_reflection_filter_policy(mode, 0.0)
        with self.assertRaises(ValueError):
            a.validate_reflection_filter_policy(mode, 1.0)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'powder.hkl'
            rows = [(1, 0, 0, 120.0, 0.0527), (0, 2, 0, 84.0, 0.0531),
                    (1, 1, 1, 30.0, 0.0540), (2, 0, 0, 12.0, 0.0562)]
            src.write_text('\n'.join(f'{h} {k} {l} {v:.4f} {w:.5f}'
                                     for h, k, l, v, w in rows) + '\n', encoding='utf8')
            value_col, sigma_col, _ = a.reflection_columns_for_mode(mode)
            refl = a.merge_duplicate_reflections(
                a.read_hkl(src, value_col=value_col, sigma_col=sigma_col), mode)
            out = Path(tmp) / 'sf_powder.hkl'
            count = a.write_observed_reflections(out, refl, 0.0, mode)
            self.assertEqual(count, 4)
            text = out.read_text(encoding='utf8')
            self.assertIn('FWHM(degrees_2theta)', text)
            self.assertIn('never a measurement uncertainty', text)
            for h, k, l, v, w in rows:
                self.assertIn(f'{v:.4f}', text)
                self.assertIn(f'{w:.5f}', text)
            keywords = a.powder_superflip_keywords('', wavelength=1.5406)
            self.assertIn('lambda 1.5406', keywords)
            from phase_studio.native_overlap import native_powder_keywords
            native = native_powder_keywords('', 1.5406, 1.0)
            self.assertIn('lambda 1.5406', native)

    def test_saved_blind_run_log_parses_without_new_execution(self):
        assert BLIND_LOG.is_file(), f'saved artifact missing: {BLIND_LOG}'
        metrics = a.parse_superflip_log_metrics(BLIND_LOG)
        # The saved blind run is a single non-repeatmode attempt without a
        # saved-density table; the parser must stay empty rather than
        # fabricate metrics from per-cycle R lines or the Score.
        self.assertIsNone(metrics.saved_run)
        self.assertIsNone(metrics.rvalue)
        self.assertIsNone(metrics.fom)
        self.assertIsNone(metrics.fom_explicit)

        # A saved repeatmode artifact with a real saved-density table must
        # parse exactly the printed row (authorized saved artifact).
        seeded = AUDIT / 'audit/new_structures/1549066/branch_D/sf1549066_seeded.sflog'
        if seeded.is_file():
            seeded_metrics = a.parse_superflip_log_metrics(seeded)
            self.assertEqual(seeded_metrics.saved_run, 1)
            self.assertAlmostEqual(float(seeded_metrics.rvalue), 13.53, places=2)
            self.assertAlmostEqual(float(seeded_metrics.peaks), 1.07, places=2)
            self.assertAlmostEqual(float(seeded_metrics.symm), 2.14, places=2)


if __name__ == '__main__':
    unittest.main(verbosity=1)
    print('test_208_filter_end_to_end: OK')
