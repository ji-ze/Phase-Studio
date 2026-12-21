# PbSO4 archival match tolerance sensitivity (diagnostic-only)

One-to-one, symmetry-aware, maximum-cardinality matching. Archive is a **comparison model**, not independently verified truth. Origin shift (+1/2, 0, 0) was chosen using t0.2sigma, so these rows are not independent validation.

| threshold | tolerance Å | TP | FN | FP | precision | recall | RMSD Å |
|---|---:|---:|---|---|---:|---:|---:|
| t0.5sigma | 0.25 | 3 | O1,O2 | — | 1.00 | 0.60 | 0.0908 |
| t0.5sigma | 0.50 | 3 | O1,O2 | — | 1.00 | 0.60 | 0.0908 |
| t0.5sigma | 0.75 | 3 | O1,O2 | — | 1.00 | 0.60 | 0.0908 |
| t0.5sigma | 1.00 | 3 | O1,O2 | — | 1.00 | 0.60 | 0.0908 |
| t0.32sigma | 0.25 | 4 | O2 | — | 1.00 | 0.80 | 0.1265 |
| t0.32sigma | 0.50 | 4 | O2 | — | 1.00 | 0.80 | 0.1265 |
| t0.32sigma | 0.75 | 4 | O2 | — | 1.00 | 0.80 | 0.1265 |
| t0.32sigma | 1.00 | 4 | O2 | — | 1.00 | 0.80 | 0.1265 |
| t0.2sigma | 0.25 | 4 | O2 | O3 | 0.80 | 0.80 | 0.1279 |
| t0.2sigma | 0.50 | 4 | O2 | O3 | 0.80 | 0.80 | 0.1279 |
| t0.2sigma | 0.75 | 4 | O2 | O3 | 0.80 | 0.80 | 0.1279 |
| t0.2sigma | 1.00 | 4 | O2 | O3 | 0.80 | 0.80 | 0.1279 |
| t0.125sigma | 0.25 | 4 | O2 | O3,O4,O5 | 0.57 | 0.80 | 0.1213 |
| t0.125sigma | 0.50 | 4 | O2 | O3,O4,O5 | 0.57 | 0.80 | 0.1213 |
| t0.125sigma | 0.75 | 5 | — | O4,O5 | 0.71 | 1.00 | 0.2934 |
| t0.125sigma | 1.00 | 5 | — | O4,O5 | 0.71 | 1.00 | 0.2934 |
| t0.08sigma | 0.25 | 4 | O2 | O3,O4,O5 | 0.57 | 0.80 | 0.105 |
| t0.08sigma | 0.50 | 4 | O2 | O3,O4,O5 | 0.57 | 0.80 | 0.105 |
| t0.08sigma | 0.75 | 5 | — | O3,O5 | 0.71 | 1.00 | 0.3214 |
| t0.08sigma | 1.00 | 5 | — | O3,O5 | 0.71 | 1.00 | 0.3214 |
| t0.05sigma | 0.25 | 4 | O2 | O3,O4,O5 | 0.57 | 0.80 | 0.105 |
| t0.05sigma | 0.50 | 4 | O2 | O3,O4,O5 | 0.57 | 0.80 | 0.105 |
| t0.05sigma | 0.75 | 5 | — | O3,O5 | 0.71 | 1.00 | 0.3214 |
| t0.05sigma | 1.00 | 5 | — | O3,O5 | 0.71 | 1.00 | 0.3214 |
| abs_pbso4_reproduction | 0.25 | 4 | O2 | O3,O4 | 0.67 | 0.80 | 0.1213 |
| abs_pbso4_reproduction | 0.50 | 4 | O2 | O3,O4 | 0.67 | 0.80 | 0.1213 |
| abs_pbso4_reproduction | 0.75 | 4 | O2 | O3,O4 | 0.67 | 0.80 | 0.1213 |
| abs_pbso4_reproduction | 1.00 | 4 | O2 | O3,O4 | 0.67 | 0.80 | 0.1213 |
