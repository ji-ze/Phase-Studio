# PbSO4 per-position validation vs archived comparison model (SS6)

- Archive: `C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\manual_test_208\PbSO4_powder\PbSO4.m40` — ARCHIVAL COMPARISON MODEL, not an independent reference.
- Origin shift applied to archive: (+1/2, 0, 0) fractional.
- Match tolerance: 0.75 A, symmetry-aware (Pnma), periodic.

| threshold | kind | TP | FN | FP | precision | recall | F0.5 | F1 | RMSD (A) | elements ok |
|---|---|---|---|---|---|---|---|---|---|---|
| t0.5sigma | relative | 3 | O1,O2 | — | 1.00 | 0.60 | 0.88 | 0.75 | 0.091 | 3/3 |
| t0.32sigma | relative | 4 | O2 | — | 1.00 | 0.80 | 0.95 | 0.89 | 0.126 | 4/4 |
| t0.2sigma | relative | 4 | O2 | O3 | 0.80 | 0.80 | 0.80 | 0.80 | 0.128 | 4/4 |
| t0.125sigma | relative | 5 | — | O4,O5 | 0.71 | 1.00 | 0.76 | 0.83 | 0.293 | 5/5 |
| t0.08sigma | relative | 5 | — | O3,O5 | 0.71 | 1.00 | 0.76 | 0.83 | 0.321 | 5/5 |
| t0.05sigma | relative | 5 | — | O3,O5 | 0.71 | 1.00 | 0.76 | 0.83 | 0.321 | 5/5 |
| abs_pbso4_reproduction | absolute | 4 | O2 | O3,O4 | 0.67 | 0.80 | 0.69 | 0.73 | 0.121 | 4/4 |

## Matched pairs (per threshold)

### t0.5sigma
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O3 -> O1 · 0.146 A · element O/O · charge 0.0356 · local contrast 0.09473134751679059
- FALSE NEGATIVES (in archive, not in map): O1, O2

### t0.32sigma
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O1 -> O2 · 0.198 A · element O/O · charge 0.0251 · local contrast -0.05314550539225159
- O3 -> O1 · 0.146 A · element O/O · charge 0.0356 · local contrast 0.09473134751679059
- FALSE NEGATIVES (in archive, not in map): O2

### t0.2sigma
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O1 -> O1 · 0.198 A · element O/O · charge 0.0251 · local contrast -0.05314550539225159
- O3 -> O2 · 0.151 A · element O/O · charge 0.0157 · local contrast -0.03180618016605492
- FALSE NEGATIVES (in archive, not in map): O2
- FALSE POSITIVES (in map, not in archive): O3

### t0.125sigma
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O1 -> O2 · 0.181 A · element O/O · charge 0.0124 · local contrast -0.04166386606187111
- O2 -> O3 · 0.610 A · element O/O · charge 0.012 · local contrast -0.04715932896006611
- O3 -> O1 · 0.151 A · element O/O · charge 0.0157 · local contrast -0.03180618016605492
- FALSE POSITIVES (in map, not in archive): O4, O5

### t0.08sigma
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O1 -> O2 · 0.134 A · element O/O · charge 0.009 · local contrast -0.04146446470374174
- O2 -> O4 · 0.687 A · element O/O · charge 0.0079 · local contrast -0.05261013074535714
- O3 -> O1 · 0.151 A · element O/O · charge 0.0157 · local contrast -0.03180618016605492
- FALSE POSITIVES (in map, not in archive): O3, O5

### t0.05sigma
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O1 -> O2 · 0.134 A · element O/O · charge 0.009 · local contrast -0.04146446470374174
- O2 -> O4 · 0.687 A · element O/O · charge 0.0079 · local contrast -0.05261013074535714
- O3 -> O1 · 0.151 A · element O/O · charge 0.0157 · local contrast -0.03180618016605492
- FALSE POSITIVES (in map, not in archive): O3, O5

### abs_pbso4_reproduction
- Pb1 -> Pb1 · 0.039 A · element Pb/Pb · charge 2.0582 · local contrast 89.83711183303437
- S1 -> S1 · 0.043 A · element S/S · charge 0.2118 · local contrast 28.60124744232346
- O1 -> O2 · 0.181 A · element O/O · charge 0.0124 · local contrast -0.04166386606187111
- O3 -> O1 · 0.151 A · element O/O · charge 0.0157 · local contrast -0.03180618016605492
- FALSE NEGATIVES (in archive, not in map): O2
- FALSE POSITIVES (in map, not in archive): O3, O4
