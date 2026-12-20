# FujitaMOF-B18 EDMA composition probe (3.16.19)

Direct `C:/Jana2020/SUPERFLIP/EDMA.exe` runs on the REAL cycle_003 map
(`run_0015/cycle_003/cycle_003_superflip.xplor`, 28 MB, not copied here) to
prove the composition fix without relaunching the app. The probe inputs are
the app-generated `cycle_003_superflip_edma.inp` with ONLY the `composition`
line changed; same plimit 0.0685753, same symmetry/centers, same map.

- `probe_ctrl.*` — composition `I1 Zn1 N1 C1 B1 H1` (what run_0015 used).
  Result: 1 typed site (I1). Reproduces the reported failure.
- `probe_fixed.*` — composition `I48 Zn24 N88 C392 B80` (user's framework
  spec, guest/solvent free). Result: **79 typed sites, I6 Zn3 N11 C49 B10**
  (= 1/8 of the framework; ×8 = I48 Zn24 N88 C392 B80). Guests not typed.
- `probe_pool.*` — composition `I Zn N C B H` (element pool, NO
  `numberofatoms`) — what the app now writes for the Jana-normalized
  `I1 Zn1 N1 C1 B1 H1`. Result: **70 typed sites (I6 Zn3 N12 C15 B34)** —
  unconstrained weight-based typing, no count dogma (B/C partly confused).

Run date 2026-12-20, operator Hermes agent, machine = audit workstation
(user's Jana2020 install). EDMA exit codes 0/0/0. See
`FUJITA_MOF_COMPOSITION_3_16_19.md` for the full investigation.
