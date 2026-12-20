# W7 — Powder (PbSO4) native import matrix — RESULTS (2026-12-17)

Tested on `development/2.0.8-jana-wizard`, EXE build 16:59 (PS-BUG-208 patched),
job `jana_test_install/jobs/w7_PbSO4` (PbSO4, Pnma, powder, 81 native overlap
groups, 5 rounds, Superflip + SharpED).

## Matrix

| ID | Scenario | Result |
|----|-----------|--------|
| P-A | Recommended round handoff (wrapper direct, no repartitioning) | **PASS** (earlier session; manifest, m40/m80/m81 parity) |
| P-B | Repartitioning enabled, recommended round | **PASS** (5 cycles, run_0001; conservation 81/81 × 4 cycles, 0 violations; manifest parity PASS) |
| P-C | **Earlier round after repartitioning** | **PASS** (run_0003, mix 0.500, λ 1.54187; round 3 selected via pixel-click; verified below) |
| P-D | **Jana-side native import** (Jana → Run Superflip → Use SharpED → wrapper → Pass → import) | **PASS** (run_0004/manifest run_0005; native m40/m50/m80/m81 published + hash-verified; "Accept last solution" completed) |

## P-C evidence (earlier round after repartitioning)

- run_0003: 5 cycles with `cycle_00N_powder_repartitioning.log` +
  `cycle_00N_map_feedback_for_superflip.hkl` (repartitioning active, mix 0.500).
- Round 3 selected in the result-selection dialog (row click via UIA
  DataItem-level click; UI reported round 3 selected before Pass).
- Handoff manifest (`output/run_0004/handed_to_jana`): Cycle 3, Source SharpED
  map, HANDED TO JANA: YES, protocol parity PASS.
- `_tmp.m40` SHA-256 == `run_0003/cycle_003/edma_deblurred/cycle_003_deblurred_edma.m40`
  (byte-identical) — the handed model IS round 3's EDMA model (Pb1 S1).
- `-deb.xplor` SHA-256 == `run_0003/cycle_003/cycle_003_deblurred.xplor`
  (byte-identical) — the handed map IS round 3's deblurred map.
- `density_alignment.json` (run_0004): correlation 0.9999999998,
  m81_rel_l2 1.45e-5, m80_rel_err 8.7e-6 → m80/m81 correspond to the same map.

## P-C/P-B intensity conservation (independent check)

`verify_powder_repartitioning_full.py` (full HKL-based):
- run_0001: 81/81 groups × 4 feedback cycles, 0 violations, 0 missing, 0 extra, 0 ungrouped_changed.
- run_0003: 81/81 groups × 4 feedback cycles, 0 violations, 0 missing, 0 extra, 0 ungrouped_changed.
- Report: `repartitioning_conservation_report.json` (per-run).

## P-D evidence (Jana-side native import)

Flow: Jana2020 (test install) opened with `PbSO4.m50` → toolbar "Run Superflip"
→ "Use SharpED" radio + "use previously prepared input file for Superflip"
checkbox (toggles False→True, honoured) → "Run SharpED".

- Jana resolves the wrapper via `HKLM\SOFTWARE\Jana2020\Jana2020\Path`
  (C:\Jana2020) → launches `C:\Jana2020\SharpED\Phase_studio.exe` (the deployed
  2.0.8-development build of 12-16 20:03, **pre-PS-BUG-208**). The test
  install's own SharpED exe (patched build) is NOT used by Jana for this path.
- With repartitioning DISABLED the deployed wrapper runs fine (the stale
  `cfg.run_superflip` read is short-circuited). Wrapper ran 5 rounds (run_0004),
  SharpED OAuth sign-in performed via the Connect dialog.
- Recommended round 4 passed via "Pass to Jana2020" (manifest run_0005: Cycle 4,
  Source SharpED map, HANDED TO JANA: YES, protocol parity PASS).
- **Native publication verified** (SHA-256 match, job file == staged handoff file):
  - `PbSO4.m40` == `PbSO4_Superflip.m40` (4e58b458…)
  - `PbSO4.m50` == `PbSO4_Superflip.m50` (7a1dcbc9…)
  - `PbSO4.m80` == `PbSO4_Superflip.m80` (706e8a36…)
  - `PbSO4.m81` == `PbSO4_Superflip.m81` (253949cd…)
- Jana's import branch: "Accept last solution" → Run Superflip dialog closed,
  `PbSO4.m40` rewritten by Jana at 18:23:47 (3 atoms Pb1/S1/O1 = the handed
  round-4 EDMA model).

## Findings (new, this session)

1. **Deployed-wrapper lag (documented, no action):** `C:\Jana2020\SharpED\Phase_studio.exe`
   is the 12-16 build with PS-BUG-208. The fixed build exists only in the test
   install's SharpED dir; Jana's HKLM path does not point there. The bug fires
   in the Jana-launched flow only when powder repartitioning is enabled
   (short-circuit otherwise). Deployment of the fixed build to C:\Jana2020 is a
   release action — intentionally NOT performed (constraint: C:\Jana2020
   unchanged).
2. **Jana-regenerated .inflip lacks `lambda`:** when Jana prepares the input for
   the SharpED engine it regenerates `PbSO4_Superflip.inflip` (deterministic
   content, hash fbf8cb4c…) WITHOUT the `lambda` keyword. The wrapper's powder
   wavelength then defaults to 0.000000 in the wizard with **no warning** (the
   mix=0 warning exists, the wavelength=0 one does not). With repartitioning
   enabled the user must enter λ manually. Candidate improvement: validate
   `powder_wavelength <= 0` when repartitioning is on (the validation exists in
   `_validate_run_config` for the full GUI but the wizard's run button does not
   surface it before start; the run then fails in the Jana-launched path where
   the stale wrapper crashes — see finding 1).
3. **Wizard validation of mix=0 (verified working):** repartitioning ON + mix 0
   blocks the run with an inline warning ("would be a no-op") — good guard.
4. **"use previously prepared input file" checkbox:** works in the Jana Run
   Superflip dialog (toggles, honoured; Jana still rewrites the .inflip
   deterministically — consistent with the W6 contract note).
5. **UIA row selection in the result dialog:** clicking a DataItem via UIA can
   land on the wrong row; pixel-click on the row centre (via cua-driver
   synthetic click) selects reliably. Workaround documented, not a product bug.

## Constraint compliance

- `C:\Jana2020` untouched (the wrapper there was only executed, never modified).
- No release/merge/push; work on `development/2.0.8-jana-wizard` only.
- Test install (`jana_test_install`) used for the Jana side; the wrapper swap
  (patched EXE) remains in `jana_test_install/Jana2020/SharpED` with backup.
