# Adaptive EDMA threshold — diagnostic evidence (variant D, research only)

- Map: `C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\jobs_316_19\w1_Zn\phase_studio_full_run_Zn\run_0001\cycle_001\cycle_001_deblurred.xplor`
- Map SHA-256: `0cc86d47ea9ff5780f33628d87772696091c605026533e3c43f76bf6a06d2c04`
- Relative grid (σ): 0.5, 0.32, 0.2, 0.125, 0.08, 0.05
- EDMA calls: 8 (orientation limit 12)
- Wall time: 6.4 s

## Thresholds

| label | kind | threshold σ | absolute plimit | sites | .coo maxima | unselected |
|---|---|---|---|---|---|---|
| t0.5sigma | relative | 0.5 | 0.223307 | 3 | 12 | 8 |
| t0.32sigma | relative | 0.32 | 0.142917 | 3 | 13 | 9 |
| t0.2sigma | relative | 0.2 | 0.089323 | 3 | 14 | 10 |
| t0.125sigma | relative | 0.125 | 0.0558269 | 3 | 13 | 9 |
| t0.08sigma | relative | 0.08 | 0.0357292 | 3 | 12 | 8 |
| t0.05sigma | relative | 0.05 | 0.0223307 | 3 | 12 | 8 |
| chlimit_audit_chlimit_0.10 | chlimit_audit | 0.5 | 0.223307 | 3 | 12 | 8 |
| chlimit_audit_chlimlist_off | chlimit_audit | 0.5 | 0.223307 | 3 | 12 | 8 |

## Site stability (identity across thresholds, §5)

- Independent sites: 3
- Stable (≥3 adjacent thresholds): 3
- Uncertain: 0

| site | element votes | present at | max drift (Å) | peak density | charge | contrast |
|---|---|---|---|---|---|---|
| #1 | Zn×6 | 6 thresholds | 0.000 | 18.2–18.2 | 1.83–1.83 | 0.80–0.80 |
| #2 | Cl×6 | 6 thresholds | 0.000 | 18.1–18.1 | 1.77–1.77 | 0.68–0.68 |
| #3 | C×6 | 6 thresholds | 0.000 | 17.6–17.6 | 1.21–1.21 | 1.52–1.52 |

## Interpretation limits (§5)

- Composition is an admissibility constraint only; no site is forced to fill it.
- A stable maximum can still be a map artefact; stability is not correctness.
- No automatic preference for Superflip or SharpED by site count is derived here.
- Production threshold, workflow and ranking are untouched by this evidence.

> Evidence hygiene: run directories each contain the byte-identical *normalized* map copy written by the production wrapper `normalize_xplor_for_edma` (sha256 `6824a8c74189dac7834f573966fa307c827bf420591a6a7481391c2e8eed957e`). Only `chlimit_audit_chlimit_0.10/cycle_001_deblurred.xplor` is kept; the 7 duplicate copies were removed. The original input map sha256 is `0cc86d47ea9ff5780f33628d87772696091c605026533e3c43f76bf6a06d2c04` (see the json).
