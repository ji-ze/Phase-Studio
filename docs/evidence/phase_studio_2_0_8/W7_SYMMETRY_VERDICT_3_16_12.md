# W7 Symmetric Audit — Scientific Verdict (Addendum 3.16.12)

Source of truth: `docs/evidence/phase_studio_2_0_8/W7_SYMMETRY_FOURIER_AUDIT_3_16_11.json`
(run_id 3.16.11 audit, exit 0). Selected candidate: `run_0004:sharped:c004:t0.50`,
CIF sha256 `ee4f423fc7b4…0c6c`, space group Pnma (b-setting), 384 observed
reflections, 2 568 Friedel-closure reflections, 8 052 equivalent pairs,
hkl box maxima [10, 6, 8], 8 symmetry operations.

**Verdict: the SharpED deblur step does not preserve the point symmetry of the
input charge-density map. This is a real, quantified scientific finding — it is
NOT resolved by the successful audit exit (audit `result` field itself reads
`ANALYSIS_COMPLETE_NOT_A_WORKFLOW_PASS`).**

## 1. Numerical state of each map

| metric | raw Superflip | deblurred (SharpED) | symmetrized (Superflip `perform symmetry`) | independent group projection |
|---|---|---|---|---|
| Pnma-relative L2 deviation | 8.53e-07 | 2.246e-01 | 4.08e-07 | 1.21e-16 (exact) |
| map std / max | 3.870 / 88.663 | 0.5587 / 28.938 | 0.5578 / 25.282 | 0.5543 / 25.003 |
| equivalent-pair complex rel. error: max / RMS | 9.24e-04 / 3.5e-05 | 1.9999 / 0.5346 | 3e-06 / 1e-06 | 0 / 0 |
| equivalent-pair intensity rel. error: max / RMS | 1.414e-03 / 4.7e-05 | 9.935e-01 / 0.2663 | 6e-06 / 1e-06 | 0 / 0 |
| systematic absences: amplitude RMS (240 reflections) | 5.5e-04 | 48.34 | 3.7e-05 | 0.0 |
| absence-to-allowed RMS ratio (allowed RMS ≈ 391–3 024) | 0.0 | 0.1235 | 0.0 | 0.0 |

Reading of the rows:

- The **raw Superflip map** is symmetry-exact to single-precision round-off
  (equivalent pairs agree to ≤ 1.4e-03 relative in intensity; RMS 4.7e-05;
  forbidden reflections carry ~0 amplitude). It is the symmetry reference.
- The **deblurred map** breaks Pnma badly: equivalent-reflection complex
  amplitudes differ by up to ~200 % relative (max 1.9999 ≈ full sign flip),
  RMS 0.5346, median 0.1381; intensity agreement max 0.9935, RMS 0.2663.
  240 systematically absent reflections acquire amplitude RMS 48.34
  (12.35 % of the allowed-reflection RMS) — forbidden intensity is being
  *manufactured* by the deblur step, not just permuted.
- **Superflip `perform symmetry`** (with origin search, overall agreement
  factor 1.1 %, origin [0.9993, 0.9992, 0.9992]) restores exact symmetry:
  Pnma L2 4.08e-07, equivalent pairs ≤ 3e-06, absences ≤ 3.7e-05.
  It is a verified *repair* path, but note it re-searches the origin, so it is
  not a bit-identical fixed-origin operation.
- The **independent analytic group projection** (projecting the deblurred
  amplitudes onto the Pnma-invariant subspace) is exact by construction
  (1.2e-16 = machine epsilon) — it confirms the symmetric part of the
  deblurred map is well-defined and computable without Superflip, but per the
  audit's own limits it is a comparator, not a proposed replacement.

## 2. Systematic absences (240 forbidden reflections)

- raw: amplitude RMS 0.00055, max 0.00128 — absent as required.
- deblurred: amplitude RMS 48.34, max 117.88 — significant spurious density.
- symmetrized: RMS 3.7e-05 — clean again.
- projection: exactly 0 — the invariant subspace cannot contain forbidden
  amplitude.

## 3. Repartitioning hypothesis on symmetrized data (run_0003 cycle 4 case)

Feeding the *symmetrized* map where the deblurred map actually went would
change the repartitioned output materially:

- raw-Superflip-instead-of-deblurred: difference max 105.76, RMS 21.91,
  271 values changed above 5e-4; map-ratio difference max 0.0957, RMS 0.0294.
- projection-instead-of-deblurred: difference max 65.10, RMS 13.90,
  map-ratio max 0.4202, RMS 0.0543.

This says the symmetry defect is *not* numerically negligible for the
downstream powder-overlap repartitioning: a symmetric deblur would produce a
materially different (more constrained) repartitioned dataset. The hypothesis
was NOT executed in the workflow (audit limit #3).

## 4. Consequences and standing recommendation

1. **Confirmed:** Superflip output (the structure-solving engine) is
   symmetry-exact; the symmetry defect is introduced by the SharpED deblur
   step alone.
2. **Confirmed:** a repair exists and is already part of Superflip
   (`perform symmetry`, agreement 1.1 %) but it re-searches the origin.
3. **Open scientific problem (NEOVĚŘENO as a fix):** whether the deblur
   kernel should be symmetrized *before* application (group-projection
   pre-conditioning) or the map re-symmetrized *after* (current manual
   workaround). Both were quantified here; neither is implemented in the
   shipped workflow.
4. The successful audit exit changes no application parameter and no
   standard workflow (audit limit #1). The defect stands as a documented,
   quantified property of the 2.0.8 deblur path until a symmetrized deblur
   is independently validated (e.g. equivalent-pair RMS ≤ 1e-3 and absence
   ratio ≤ 1e-3 on a W7 dataset).

Provenance of this verdict: all numbers extracted programmatically from
`W7_SYMMETRY_FOURIER_AUDIT_3_16_11.json` (SHA of CIF and per-map XPLOR
SHA256 digests recorded therein); no value was recomputed or estimated.
