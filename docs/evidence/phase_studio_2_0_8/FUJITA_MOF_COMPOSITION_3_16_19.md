# FujitaMOF-B18 composition failure — investigation and fix (Addendum 3.16.19)

Date: 2026-12-20. Trigger: user report "Testoval jsem fujita mof a stále je
špatná kompozice" on run_0015 (real-data machine, QtGL ONEFILE 61e44f05).

## Verified chain (all numbers re-measured from the copied run tree)

`C:\Users\GolemDev\Documents\fujita-B18-fullmeasurement_auto_deb_Jana\
phase_studio_full_run_fujita-B18-fullmeasurement_auto_Superflip\run_0015`

1. All 15 runs of the job used EDMA `composition I1 Zn1 N1 C1 B1 H1` +
   `numberofatoms composition`. EDMA found **85 raw maxima** and kept
   **1 site (I1)** — the single-atom result.
2. Source of the composition: `fujita-B18-fullmeasurement_auto_Superflip.inflip`
   (written by Jana2020's Run-Superflip dialog on the data machine,
   2026-12-20 15:19). The dialog prefilled one atom of every element — the
   m50 `atlist I Zn N C B H` — because the Jana project carries no formula
   counts. The app reads the inflip verbatim (documented contract); it never
   writes this file.
3. The m50/m40 model authority that should have flagged the mismatch returned
   `None`: `jana_model_composition` stopped scanning the m40 at site 36 of
   116 because atom C16's continuation line starts with a negative refined
   value (`-0.004270`), and `raw.startswith("-")` treated it as the section
   separator. Every w1/w7 test m40 had non-negative continuation values, so
   the latent bug never fired in tests.
4. The Jana project model (m40, written 2026-12-20 15:02 by a Jana import,
   P1 m50, atlist I Zn N C B H, unitsnumb 1): 116 sites = one formula unit
   (framework I6 Zn3 N11 C49 B10 + H24 + one N(CH3)3 guest N1 C3 H9).
   With the inflip space group C2/c the app's authority rule (point
   operations × SOF / unitsnumb) yields **I48 Zn24 N96 C416 B80 H264** =
   8 × framework + 8 TMA guests.
5. User's ground truth: framework without guests/solvents =
   **I48 Zn24 N88 C392 B80** (= model − N8 C24 H72 guests). The app cannot
   derive "framework vs guest" from the model file (all SOF = 1.0, no labels
   distinguish solvent); this split is a scientific decision made in Jana.

## Fixes (commit on development/2.0.8-jana-wizard)

- `phase_studio/app.py` `jana_model_composition`: atom-block termination is
  now `raw.startswith("--")` (long dash-run separators) instead of
  `raw.startswith("-")`. Negative-value continuation lines no longer abort
  the scan. Verified on the real project: authority now returns
  `I48 Zn24 N96 C416 B80 H264` (semantic_type jana_model, authoritative).
- `phase_studio/app.py` `_integerize_composition_edma` /
  `edma_composition_intel`: a composition of exactly 1 for every element
  with >= 3 elements is now treated as the Jana2020 Run-Superflip dialog
  normalization of a user-entered BARE ELEMENT LIST (user report 2026-12-20:
  entered `I Zn N C B` in the dialog; Jana wrote `I1 Zn1 N1 C1 B1 H1` to the
  .inflip, merging the m50 atlist H and inventing counts of 1 — verified in
  the Jana-written inflip at 15:19:10, before the app copied it). Superflip
  ignores those counts; the app no longer treats them as dogma either: the
  element pool goes to EDMA WITHOUT `numberofatoms composition`, so typing is
  not capped at one site per element. Real per-cell counts still constrain
  typing; two-element count-1-each cells (Cs1 Cl1) stay legal; partly-counted
  formulas (Pb1 S1 O4) keep their counts.
- `tests/test_jana_m40_negative_uiso.py`: 6 regression tests (negative-uisio
  continuation survival, dash-separator still terminates, count-1-each ->
  element pool, CsCl legality, partly-counted stays constrained, real
  composition passes clean). Targeted run 54/54 passed; full suites:
  `build/addendum_3_16_19_fujita_fix_regression.log` (parser-fix version,
  1236 passed / 0 failed) and
  `build/addendum_3_16_19_fujita_pool_regression.log` (final pool version).

## EDMA proof on the real cycle_003 map (scratch probe, EDMA.exe direct)

| Composition | maxima | Typed sites | Outcome |
|---|---|---|---|
| `I1 Zn1 N1 C1 B1 H1` + numberofatoms (run_0015 input) | 85 | **1** (I1) | the reported failure |
| `I Zn N C B H` pool, no numberofatoms (new default for the Jana-normalized list) | 85 | **70** (I6 Zn3 N12 C15 B34) | Superflip-like: no count dogma; B/C partly confused by weight typing |
| `I48 Zn24 N88 C392 B80` + numberofatoms (user's framework spec) | 85 | **79** (I6 Zn3 N11 C49 B10) | best: exact framework ASU, guests not typed |

79 ASU sites x 8 point operations = I48 Zn24 N88 C392 B80 — the framework,
guests not typed. Probe inputs/outputs:
`docs/evidence/phase_studio_2_0_8/fujita_edma_probe_3_16_19/`
(probe_ctrl.*, probe_pool.*, probe_fixed.*).

## User instructions (Jana side)

Nothing is REQUIRED for the Superflip-like behaviour: entering a bare list
(`I Zn N C B`) now yields unconstrained EDMA typing (70 sites on this map)
instead of the single-atom collapse. For the best model, enter the real
per-unit-cell framework composition `I48 Zn24 N88 C392 B80` in the Jana2020
Run-Superflip dialog — EDMA then types the 79-site framework ASU exactly,
guests excluded. The Jana project itself still carries an m50 that declares
P1 while the inflip is C2/c and holds no formula counts; fixing the project
symmetry/Z would also fix the dialog prefill.

## Status

- P0 chain: UNDERSTOOD + FIXED (parser), WARNED (placeholder guard), PROVEN
  (EDMA probe). VERIFIED.
- Guest/solvent exclusion remains a Jana-side scientific input — the app
  cannot identify guests from the model file (SOF 1.0, unlabeled).
- No release, merge or production deployment.
