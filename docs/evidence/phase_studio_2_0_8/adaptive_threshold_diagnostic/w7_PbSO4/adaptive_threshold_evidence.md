# Adaptive EDMA threshold — diagnostic evidence (variant D, research only)

- Map: `docs\evidence\phase_studio_2_0_8\edma_identity_corrected\before\deblurred.xplor`
- Map SHA-256: `d59d714117d0a575b9b5f6d3097e956497c4dd57d35b43257dc61bcf3f90a5d2`
- Relative grid (σ): 0.5, 0.32, 0.2, 0.125, 0.08, 0.05
- Absolute plimit points: {'pbso4_reproduction': 0.08}
- EDMA calls: 9 (orientation limit 12)
- Wall time: 5.4 s

## Thresholds

| label | kind | threshold σ | absolute plimit | sites | .coo maxima | unselected |
|---|---|---|---|---|---|---|
| t0.5sigma | relative | 0.5 | 0.279372 | 3 | 3 | 0 |
| t0.32sigma | relative | 0.32 | 0.178798 | 4 | 4 | 0 |
| t0.2sigma | relative | 0.2 | 0.111749 | 5 | 4 | 0 |
| t0.125sigma | relative | 0.125 | 0.069843 | 7 | 5 | 0 |
| t0.08sigma | relative | 0.08 | 0.0446995 | 7 | 3 | 0 |
| t0.05sigma | relative | 0.05 | 0.0279372 | 7 | 3 | 0 |
| abs_pbso4_reproduction | absolute | 0.143178 | 0.08 | 6 | 4 | 0 |
| chlimit_audit_chlimit_0.10 | chlimit_audit | 0.5 | 0.279372 | 3 | 3 | 0 |
| chlimit_audit_chlimlist_off | chlimit_audit | 0.5 | 0.279372 | 3 | 3 | 0 |

## Site stability (identity across thresholds, §5)

- Independent sites: 8
- Stable (≥3 adjacent thresholds): 7
- Uncertain: 1

| site | element votes | present at | max drift (Å) | peak density | charge | contrast |
|---|---|---|---|---|---|---|
| #1 | Pb×7 | 7 thresholds | 0.000 | 26.4–26.4 | 2.06–2.06 | 89.84–89.84 |
| #2 | S×7 | 7 thresholds | 0.000 | 2.92–2.92 | 0.212–0.212 | 28.60–28.60 |
| #3 | O×7 | 7 thresholds | 0.056 | 0.19–0.48 | 0.0157–0.0356 | -0.03–0.09 |
| #4 | O×6 | 6 thresholds | 0.122 | 0.0554–0.262 | 0.009–0.0251 | -0.05–-0.04 |
| #5 | O×4 | 4 thresholds | 0.000 | 0.166–0.166 | 0.005–0.005 | 2.74–2.74 |
| #6 | O×4 | 4 thresholds | 0.000 | 0.0966–0.0966 | 0.0082–0.0082 | -0.06–-0.06 |
| #7 | O×3 | 3 thresholds | 0.127 | 0.0642–0.0793 | 0.0079–0.012 | -0.05–-0.05 |
| #8 | O×1 | 1 thresholds | 0.000 | 0.0307–0.0307 | 0.0058–0.0058 | -0.05–-0.05 |

## Interpretation limits (§5)

- Composition is an admissibility constraint only; no site is forced to fill it.
- A stable maximum can still be a map artefact; stability is not correctness.
- No automatic preference for Superflip or SharpED by site count is derived here.
- Production threshold, workflow and ranking are untouched by this evidence.

> Evidence hygiene: run directories each contain the byte-identical *normalized* map copy written by the production wrapper `normalize_xplor_for_edma` (sha256 `4e14f5a4a8ebbb4530c224bf29a4fe2637e4c68f305570448a491d393aae1d57`). Only `abs_pbso4_reproduction/deblurred.xplor` is kept; the 8 duplicate copies were removed. The original input map sha256 is `d59d714117d0a575b9b5f6d3097e956497c4dd57d35b43257dc61bcf3f90a5d2` (see the json).
