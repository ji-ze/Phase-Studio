# W7 — EDMA identity, threshold matrix and external reference audit

## Outcome

**OVĚŘENO:** the earlier identity failure was largely caused by a wrong EDMA composition (`Pb8 S8 O8`). With the stoichiometric composition **Pb4 S4 O16**, Pb1 and S1 are retained in both deblurred and Superflip-symmetrized maps.

**OVĚŘENO:** raw Superflip maps retain five EDMA sites in every one of the 15 stored cycles across run_0001, run_0003 and run_0004. Deblurred maps retain only two or three sites. The first persistent scientific degradation therefore occurs in the raw → deblur transition, before the subsequent EDMA call and before final CIF export.

**OVĚŘENO:** on the identical deblurred map, Superflip `perform symmetry` reduces Pnma residual asymmetry but does not improve the EDMA model. At the production-equivalent 0.50 σ threshold it removes all three oxygen sites. Automatic symmetrization is therefore **not justified** and remains disabled.

**NEOVĚŘENO:** no alternative deblur, threshold or symmetrization settings were approved or enabled. The matrix is diagnostic, not a tuning result.

## 1. Input, peak-selection and M40 parsing

The independent audit uses:

- raw XPLOR map: `run_0004/cycle_004/cycle_004_superflip.xplor`;
- deblurred XPLOR map: `run_0004/cycle_004/cycle_004_deblurred.xplor`;
- Superflip `perform symmetry` output: `symmetry_probe_run4/w7_deblur_symmetrized.xplor`;
- fixed-origin independent Pnma projection: `edma_threshold_matrix/independent_group_projection.xplor`;
- stored EDMA `.inp`, `.coo`, `.m40` and subprocess logs;
- corrected composition Pb4 S4 O16 and all eight Pnma operations;
- `maxima all`, `fullcell no`, composition-based atom selection and relative `chlimlist`.

The parser separates:

- **raw local maxima** from `.coo` (position, center of charge, charge, density, volume);
- **selected EDMA/Jana sites** from `.m40` (label and fractional coordinates).

A disappearing weak peak, a removed peak and a changed M40 composition are reported separately.

## 2. Corrected 0.50 σ identity probe

Evidence: `edma_identity_corrected/before/` and `edma_identity_corrected/after/`.

- Deblurred: Pb1, S1, O1.
- Superflip symmetry: Pb1, S1.
- Difference: one weak O1 maximum is removed; **S1 is not removed**.

The earlier reports claiming S1 loss were corrected. The old Pb8 S8 O8 files remain as provenance, but their identity interpretation is invalid.

## 3. Fixed threshold matrix

The threshold plan was saved before execution in `edma_threshold_matrix/threshold_plan.json`. It fixes four maps, thresholds **0.25 / 0.35 / 0.50 / 0.65 σ**, identical composition and identical EDMA selection rules. No threshold was selected for production.

Observed M40 site counts:

- **Raw Superflip:** 5 / 5 / 5 / 5 sites at 0.25 / 0.35 / 0.50 / 0.65 σ. Labels remain Pb1, S1, O1, O2, O3.
- **Deblurred:** 5 / 4 / 3 / 3 sites. The 0.25 σ run has all five labels, but its extra oxygen assignment does not reproduce all reference positions; 0.35 σ retains four and ≥0.50 σ only three.
- **Superflip `perform symmetry`:** 6 / 6 / 2 / 2 sites. The two low thresholds contain extra weak maxima, not a recovery of the reference model.
- **Independent fixed-origin projection:** 3 / 2 / 2 / 2 sites.

The full 16-case result, including absolute plimits, all raw peaks, M40 sites, hashes and reference assignments, is in `edma_threshold_matrix/edma_threshold_matrix.json`.

## 4. External reference comparison

The original local `phase_studio_reference_for_metrics.cif` contains cell and symmetry but no atom coordinates, so it cannot validate atomic identity. Two public COD records were archived with hashes:

1. COD 1528837, anglesite PbSO4, Pnma, Sahl (1963), cell 8.516 × 5.399 × 6.989 Å [1].
2. COD 9000652, anglesite PbSO4, Pbnm setting, Miyake et al. (1978), cell 6.959 × 8.482 × 5.398 Å [2].

For COD 1528837, one common periodic origin translation is fitted **only from Pb and S anchors**. Oxygen positions do not participate in this fit. Sites are then matched species-by-species under all eight Pnma operations using bijective minimum-distance assignment.

Raw Superflip at all four thresholds gives:

- Pb: 0.000 Å;
- S: 0.072 Å;
- O1: 0.171 Å;
- reference O3 → model O2: 0.123 Å;
- reference O2 → model O3: 0.706 Å.

Thus four of five independent reference sites are within 0.5 Å and the remaining oxygen region is present but approximate. Oxygen labels are assigned bijectively; O2/O3 label order alone is not treated as identity.

Deblurred at 0.25 σ gives Pb/S and two accurate oxygen matches, but the third oxygen candidate is 1.756 Å from its assigned reference. At ≥0.50 σ only Pb, S and one oxygen remain. Superflip symmetry at ≥0.50 σ leaves only Pb and S. Symmetrization therefore worsens reference completeness.

The independent COD 9000652 cross-check, after axis conversion and the same Pb/S origin policy, agrees with the raw-model result: Pb 0.000 Å, S 0.062 Å, O1 0.156 Å, O2 0.123 Å and O3 0.691 Å. See `edma_threshold_matrix/COD_9000652_crosscheck.json`.

**Audit correction:** the first matrix pass used incorrectly transcribed reference oxygen coordinates. That pass is preserved as `initial_incorrect_reference_parse.json` and is explicitly invalid. The final pass uses the atom values read from the SHA-256-identified archived CIFs. The corrected matrix, not the initial pass, supports the conclusions above.

## 5. Localization across stored cycles

Evidence:

- `W7_RUN1_ALL_CYCLES_LOCALIZATION.json`;
- `W7_RUN3_ALL_CYCLES_LOCALIZATION.json`;
- `W7_ALL_CYCLES_LOCALIZATION.json` (run_0004);
- `W7_REPARTITIONING_RATIO_AUDIT.json`;
- `W7_XPLOR_FEEDBACK_VERIFIER.json`.

Across **15 stored cycles**:

- raw Superflip Pnma maximum relative L2: **8.08e-7 to 2.36e-6**;
- deblurred Pnma maximum relative L2: **0.1729 to 0.2530**;
- raw/deblurred EDMA site counts: **5/3 in six cycles and 5/2 in nine cycles**.

The next Superflip input inherits the asymmetric deblurred map. Superflip nevertheless produces a nearly symmetric raw map again, after which deblur reintroduces the asymmetry and site loss. The independently recomputed repartitioning ratios conserve intensity, match non-overlap reflections and use zero fallbacks. Repartitioning can propagate the faulty map, but the numerical audit does not identify it as the origin of the first failure.

The final handoff contains the deblurred-derived incomplete M40/CIF model. No automatic symmetrization or origin shift is applied during export.

## 6. Scientific decision

- **Do not enable automatic Superflip symmetrization.** It improves a numerical symmetry metric while degrading the EDMA/reference model.
- **Do not describe the low-threshold matrix as a validated fix.** It establishes peak/threshold sensitivity only.
- **Keep production binaries and default workflow unchanged.**
- The next diagnostic target is the deblurring algorithm and its density normalization/threshold semantics, not EDMA identity labels or automatic origin shifting.

## Sources

[1] Crystallography Open Database, entry 1528837, https://www.crystallography.net/cod/1528837.cif — SHA-256 `5e612fa30d28d3568fd607c0a92587ff6af603a5deace5b4885f3c2b76bc4a26` [ledger].
[2] Crystallography Open Database, entry 9000652, https://www.crystallography.net/cod/9000652.cif — SHA-256 `46f39d39da66796171ba3548b8b5366bf712324186da01b09207d3d45c7a19a0` [ledger].
