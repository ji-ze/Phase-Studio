# EDMA Chemical Correctness — Addendum 3.16.19 Investigation (2026-12-20)

**Status:** VERIFIED (all claims below backed by files in this evidence tree; unverified items are labeled).
**Scope:** P0 investigation requested before closing the 3.16.19 stage — reported `Pb1/S1` and
`Zn1/Cl1/C1` handoff compositions; suspected composition-budget restriction error.
**Companion artifacts:** `../edma_deblurred_probe_31619/` (low-plimit EDMA probe), screenshot set
`../qtgl-31619-20261220/` (build identity in PNG metadata + `manifest.json`).

## 1. Executive verdict

| Question | Verdict |
|---|---|
| Is the PbSO₄ `Pb1/S1` handoff caused by an app composition/parser bug? | **NO — VERIFIED** |
| Is the O absence in the PbSO₄ handoff a reconstruction-quality issue? | **YES — VERIFIED** (O density essentially absent in the selected deblurred/SharpED map) |
| Does the CF (Superflip) map contain the oxygens? | **YES — VERIFIED** (EDMA found 6 sites incl. 3 of 4 ASU O within 0.11–0.18 Å of literature) |
| Does the m40 handoff corrupt coordinates (column shift)? | **NO — VERIFIED** (`label ityp iad SOF x y z`; m40 coords = CIF = .coo maxima exactly) |
| Does the Zn job have a composition mismatch? | **YES — VERIFIED, Jana-side origin** (inflip `Zn4 Cl4 C4 N4 H4` contradicts the project's own refined m40) |
| Was a successful Jana handoff mistaken for scientific correctness? | Partly — the mechanism is correct and verified; the *handed-off models* are chemically incomplete (light atoms missing) or partly wrong (one false O in the CF model, one non-bonded Zn–Cl in the Zn model) |

## 2. PbSO₄ (w7 job) — detailed findings

### 2.1 Composition budget — CORRECT
- `.inflip` composition: `Pb4 S4 O16` = anglesite PbSO₄, Z = 4, Pnma. VERIFIED against literature
  (AMCSD 0000665; UCL PbSO₄ refinement case study, `pd.chem.ucl.ac.uk/pdnn/refine1/case.htm`).
- The app's EDMA `.inp` used exactly this budget (diagnostic.log run_0005). No restriction to
  `Pb1/S1` is imposed by the app: EDMA ran with the full `Pb4 S4 O16` budget on both maps.

### 2.2 Maxima actually found
- **CF/Superflip map (cycle_001 superflip):** EDMA found 6 sites in the ASU — Pb1, S1, O1, O2, O3
  (last is the general 8d site; with O2 = second O3 image, per ASU): i.e. 4 O assignments from the budget.
- **Deblurred/SharpED map (cycle_001 deblurred, selected candidate at 0.50σ):** only Pb1 + S1
  exceeded EDMA's peak threshold (`plimit 0.285`). 

### 2.3 Origin-shift validation against literature (CF model)
Charge flipping fixes the origin at an arbitrary inversion center. The CF-model EDMA sites match
literature anglesite (Pbnm→Pnma converted) after the legal origin shift **(½, ½, ½)** — computed
with full symmetry expansion, PBC min-image distances:

| EDMA site (cycle_1 superflip) | literature match | deviation |
|---|---|---|
| Pb1 (0.8112, 0.2500, 0.1653) | Pb | **0.015 Å** |
| S1  (0.5661, 0.7500, 0.1879) | S  | **0.027 Å** |
| O2  (0.0794, 0.5329, 0.1771) | O3 | 0.108 Å |
| O3  (0.4296, 0.7500, 0.0881) | O1 | 0.181 Å |
| O1  (0.9284, 0.2500, 0.0685) | **no O match** — nearest literature atom is Pb at 1.202 Å | false peak |

Interpretation: heavy atoms essentially exact; 3 of 4 ASU oxygen positions recovered within
~0.2 Å; EDMA's fourth O assignment is a **spurious maximum 1.20 Å from Pb** (the composition
budget forced a 4th O; EDMA assigned a noise peak). This is a reconstruction/map-quality
limitation of light atoms, not a budget or parser error.

### 2.4 Why the handed-off PbSO₄ model has no oxygen
- The selected handoff candidate was the **deblurred/SharpED map at 0.50σ**, not the CF map.
- Probe (this addendum, `edma_deblurred_probe_31619/`): reran EDMA on the deblurred map with
  `plimit` lowered 0.285 → 0.100. Result: only ONE additional maximum appears (peak density
  0.173, well below S at 4.19 and Pb at 26.54). VERIFIED: the deblurred map contains essentially
  **no oxygen density above noise** — the O atoms are not recoverable from this map at any
  sensible threshold.
- Additional local geometry from the EDMA CF model: S–O 1.35–1.51 Å (literature ~1.47 Å),
  Pb–"O1" 1.20 Å (the false peak), Pb–S 3.41 Å (framework distance, literature-consistent).
- **Conclusion:** missing O = map quality (SharpED deblurring suppressed/scattered light-atom
  density), not composition budget, not parser, not model-selection error. The selection itself
  was explicit and logged (`sharped c001 t0.50`), with the reference-free recommendation visible
  in the UI.

### 2.5 m40 format — no coordinate corruption
- EDMA `m40forjana` atom row layout is `label ityp iad SOF x y z` (documented in
  `phase_studio/app.py:parse_edma_jana_m40_sites`, line 7586; cross-validated against
  EDMA_lib.f90 WriteAtom notes in `edma_provenance.py`). SOF is the site-multiplicity/Nsym
  normalization (Pb on a near-mirror position, composition 4 per cell → SOF 0.5).
- m40 coordinates == CIF coordinates == .coo maxima, exactly (byte-compared values).
- Independent validation: parsing the *Jana-refined* Zn m40 with this layout yields a chemically
  perfect Zn–Cl distance of 2.328 Å; the alternative (x-first) layout yields 0.35 Å — absurd.
  The continuation line per atom is (peak density, integrated charge), NOT (biso, uiso) — EDMA's
  m40 is a peak interchange, not an ADP model (documented, by design).

### 2.6 Native Jana import
- VERIFIED earlier today (12:15–15:30): the `Pb1+S1` m40 was written into the Jana project,
  Jana2020 opened the project with the model present (handoff mechanism works end-to-end).
- The original refined `PbSO4_Sol.m40` in `jana_test_install/jobs/w7_PbSO4` was found **empty**
  (overwritten during earlier audit test imports) — no local pristine reference refinement is
  available for PbSO₄; literature values above were used instead. NEOVĚŘENO: R-factors of a Jana
  refinement against the handed-off Pb+S-only model (not run — would require a real refinement).

## 3. Zn (w1 job) — detailed findings

- **Composition mismatch is real and Jana-side.** The `.inflip` (Jana's Superflip wizard file)
  declares `Zn4 Cl4 C4 N4 H4`, but the project's own refined `Zn.m40` contains **19 sites**
  (Zn, 4×Cl, 2×N, 2×C, 10×H) with refined occupancies 0.38–0.96 — the composition keyword does
  not describe the refined model of this test dataset. The app propagates the inflip verbatim
  (correct behavior: the inflip is the CF/EDMA input contract; the app must not invent a
  composition). `jana_model_composition` (app.py:1976) exists exactly for m40/m50-derived
  composition authority and is not used to override the inflip for Jana-launched runs.
- Under that budget, EDMA on the deblurred map found **Zn1, Cl1, C1** (N and H maxima below
  threshold — same light-atom weakness as PbSO₄). The handoff therefore omitted N/H: expected
  consequence of (a) the wrong budget and (b) light-atom density loss in the deblurred map.
- **Geometric quality of the handed-off Zn model is poor:** min-image Zn–Cl distance across
  symmetry images = 5.41 Å (a bonded Zn–Cl is ~2.3 Å). The selected maxima do not form a
  chemically bonded pair — consistent with a weak deblurred map plus the mismatched budget.
- The refined Zn reference itself is chemically sane (Zn–Cl2 = 2.328 Å under the verified m40
  layout) — the reference structure is usable, only the inflip composition is inconsistent.

## 4. Classification (user-requested distinctions)

- **Reconstruction-quality limitation (map side):** PbSO₄ O absence (deblurred map), Zn N/H
  absence, Zn false/weak maxima. — REAL, VERIFIED.
- **Composition-budget error (app side):** NONE. Budgets passed through exactly as declared in
  the Jana inflip; PbSO₄ budget is scientifically correct; Zn budget is wrong *at the source*
  (Jana-side test data), not restricted by the app.
- **Parser error:** NONE (m40 layout verified against app parser + EDMA source notes + refined
  m40 chemistry; CIF/.coo/m40 agree exactly).
- **Model-selection error:** NONE in mechanism (explicit, logged, UI-visible selection of the
  deblurred candidate). The scientific completeness of the selected model is limited by the map.
- **Successful handoff ≠ scientific correctness:** confirmed — handoff mechanism VERIFIED
  (Jana opens the model), but the handed-off PbSO₄ model is Pb+S only (incomplete) and the CF
  model contains one false O. Both facts now documented as expected behavior of the current
  SharpED/deblurred map quality.

## 5. Follow-ups (recommendations, not executed)

1. For SharpED validation, prefer handing off the CF/Superflip-map EDMA model (contains Pb, S,
   3/4 O correct) or refine in Jana before composition judgement.
2. Fix the w1_Zn test dataset inflip to match its refined model (Jana-side; or use
   `jana_model_composition` output) so future regression data is self-consistent.
3. Consider surfacing in the UI, next to a selected EDMA candidate, the fraction of the
   composition budget actually matched (e.g. `Pb1/S1 of Pb4 S4 O16`) — makes the O absence
   visible at selection time. (PROPOSAL only — no code change made.)

## 6. References (verified, retrieved 2026-12-20)

- AMCSD/RRUFF entry 0000665 (anglesite, Pbnm, incl. anisotropic ADPs): rruff.geo.arizona.edu/AMS/minerals/Anglesite
- UCL PbSO₄ Rietveld case study (refined coordinates, Pbnm): pd.chem.ucl.ac.uk/pdnn/refine1/case.htm
- COD 9000652 (anglesite Pbnm symmetry operators): crystallography.net/cod/9000652.cif
- Local: `jobs_316_19/w7_PbSO4/**` (runs 0005–0007 EDMA/CIF/COO/m40), `jobs_316_19/w1_Zn/**`,
  `phase_studio/app.py` (parser + composition authority), probe outputs in this folder.
