# Adaptive EDMA threshold — diagnostic evidence (variant D, research only)

- Map: `C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\audit\new_structures\1549066\branch_B\map_B_deb.xplor`
- Map SHA-256: `b1f2ed71856a90dfb8e66373e6da867c9c149708269b3563fea452cb88dbf16e`
- Relative grid (σ): 0.5, 0.32, 0.2, 0.125, 0.08, 0.05
- EDMA calls: 8 (orientation limit 12)
- Wall time: 44.5 s

## Thresholds

| label | kind | threshold σ | absolute plimit | sites | .coo maxima | unselected |
|---|---|---|---|---|---|---|
| t0.5sigma | relative | 0.5 | 0.149379 | 16 | 106 | 85 |
| t0.32sigma | relative | 0.32 | 0.0956029 | 16 | 143 | 120 |
| t0.2sigma | relative | 0.2 | 0.0597518 | 16 | 318 | 289 |
| t0.125sigma | relative | 0.125 | 0.0373449 | 16 | 426 | 397 |
| t0.08sigma | relative | 0.08 | 0.0239007 | 16 | 438 | 409 |
| t0.05sigma | relative | 0.05 | 0.014938 | 16 | 437 | 408 |
| chlimit_audit_chlimit_0.10 | chlimit_audit | 0.5 | 0.149379 | 16 | 106 | 85 |
| chlimit_audit_chlimlist_off | chlimit_audit | 0.5 | 0.149379 | 16 | 106 | 85 |

## Site stability (identity across thresholds, §5)

- Independent sites: 16
- Stable (≥3 adjacent thresholds): 16
- Uncertain: 0

| site | element votes | present at | max drift (Å) | peak density | charge | contrast |
|---|---|---|---|---|---|---|
| #1 | I×6 | 6 thresholds | 0.000 | 12.1–12.1 | 1.68–1.68 | -0.10–-0.10 |
| #2 | Br×6 | 6 thresholds | 0.000 | 11–11 | 1.62–1.62 | 1.00–1.00 |
| #3 | Zn×6 | 6 thresholds | 0.000 | 8.99–8.99 | 1.16–1.16 | 0.71–0.71 |
| #4 | N×6 | 6 thresholds | 0.000 | 9.3–9.3 | 1.08–1.08 | 0.17–0.17 |
| #5 | N×6 | 6 thresholds | 0.000 | 9.98–9.98 | 1.05–1.05 | -0.02–-0.02 |
| #6 | N×6 | 6 thresholds | 0.000 | 10.1–10.1 | 1–1 | 0.08–0.08 |
| #7 | N×6 | 6 thresholds | 0.000 | 8.15–8.15 | 0.983–0.983 | 0.02–0.02 |
| #8 | C×6 | 6 thresholds | 0.000 | 7.64–7.64 | 0.944–0.944 | 0.01–0.01 |
| #9 | C×6 | 6 thresholds | 0.000 | 7.8–7.8 | 0.901–0.901 | 0.09–0.09 |
| #10 | C×6 | 6 thresholds | 0.000 | 6.74–6.74 | 0.885–0.885 | -0.07–-0.07 |
| #11 | C×6 | 6 thresholds | 0.000 | 9.05–9.05 | 0.871–0.871 | -0.03–-0.03 |
| #12 | C×6 | 6 thresholds | 0.000 | 6.63–6.63 | 0.851–0.851 | 0.19–0.19 |
| #13 | C×6 | 6 thresholds | 0.000 | 6.1–6.1 | 0.848–0.848 | 0.11–0.11 |
| #14 | C×6 | 6 thresholds | 0.000 | 6.58–6.58 | 0.822–0.822 | 0.09–0.09 |
| #15 | C×6 | 6 thresholds | 0.000 | 4.67–4.67 | 0.786–0.786 | -0.14–-0.14 |
| #16 | C×6 | 6 thresholds | 0.000 | 5.73–5.73 | 0.781–0.781 | -0.03–-0.03 |

## Interpretation limits (§5)

- Composition is an admissibility constraint only; no site is forced to fill it.
- A stable maximum can still be a map artefact; stability is not correctness.
- No automatic preference for Superflip or SharpED by site count is derived here.
- Production threshold, workflow and ranking are untouched by this evidence.

> Evidence hygiene: run directories each contain the byte-identical *normalized* map copy written by the production wrapper `normalize_xplor_for_edma` (sha256 `7a936d54587e25245dd66e75ae0e1cb9ccabbb47912b533a868d3f7ab9d1a579`). Only `chlimit_audit_chlimit_0.10/map_B_deb.xplor` is kept; the 7 duplicate copies were removed. The original input map sha256 is `b1f2ed71856a90dfb8e66373e6da867c9c149708269b3563fea452cb88dbf16e` (see the json).
