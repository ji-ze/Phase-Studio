# Project B — aktuální reportovací vstup

- Poslední ověření: 2026-12-20T14:45:00+01:00
- Stale: NE
- Etapa: A; release ready: NE
- Branch/HEAD: development/2.0.8-jana-wizard / 5fa3b48
- Direktiva: `Addendum 3.16.19 §5`
  SHA-256: `not supplied`
- Fronta: `docs/evidence/ADDENDUM_3_16_7_QUEUE.md`

## Nově od předchozího ranního reportu
- Addendum 3.16.18 UI work is commit 0dd3b94. Addendum 3.16.19 P0-2 informative-reflections preflight is commit 3e5533d: zero-amplitude/placeholder reflection sets are refused with the actual cause, and Superflip subprocess failure is attributed to Superflip rather than the SharpED server.
- Addendum 3.16.19 P0-1 hardened swap guard is HEAD b0fd7fa: isolated fault-injection suite 10 passed; doctor mode verified as a clean no-op on production evidence.
- FINAL standard Jana ONEFILE (rebuilt ze 4fea282, 2026-12-20 13:31): repo dist/Phase_studio.exe, SHA-256 b3d8ce124cf65e1e9860bbb528da3d11dac2dc008adcbc5df18fa058252041e5, 78,476,806 B; entry point jana_superflip.py. Superseded morning build 9c5c8352 (91,062,454 B; anomalně vložený starý podepsaný updater). Nativní vědecká acceptance w7_PbSO4 (5/5 kol, handoff Pb1+S1, cancel po 3/5) proběhla na morning buildu (stejný zdroj).
- FINAL QtGL ONEFILE (rebuilt ze 4fea282) — PREFERRED dev build: dist_qtgl/Phase_studio.exe, SHA-256 61e44f05ac8133c7dd452f6faab332846f247e74df0e7c2e6ec1cacaf451a30b, 64,693,627 B. Direct-launch acceptance: w1_Zn 5/5 kol → handoff → čistý close; w7_PbSO4 5/5 kol → Result Selector.
- ORIGINAL production ONEDIR launcher restored and verified 2026-12-20: C:/Jana2020/SharpED/Phase_studio.exe + _internal, SHA-256 a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac, 12,200,101 B; manifest 1006/1006 files OK.
- Full regression completed 2026-12-20: 1231 passed / 0 failed / 23 skipped / 55 subtests passed, EXIT=0, 2145.49 s (build/addendum_3_16_19_full_regression.log; includes 16 P0-2 preflight + 10 P0-1 fault-injection tests).

## Ověřená evidence
- `docs/evidence/JANA_BUILD_IDENTITY_MANIFEST.json`
- `build/addendum_3_16_18_full_regression.log`
- `build/addendum_3_16_19_full_regression.log`
- `packaging/pyinstaller/PhaseStudioJanaOnefile.spec`
- `tests/test_208_swap_guard.py`
- `docs/evidence/PROJECT_B_MORNING_REPORT_20261220_0631.md`
- `docs/evidence/PROJECT_B_MORNING_REPORT_PREVIEW.md`

## Buildy a produkce
- onefile (FINAL, reference): `C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental/dist/Phase_studio.exe`
  SHA-256: `b3d8ce124cf65e1e9860bbb528da3d11dac2dc008adcbc5df18fa058252041e5`
  Nativní plná workflow ověřena: ANO (w7_PbSO4 na morning buildu 9c5c83, stejný zdroj)
- qtgl_onefile (FINAL, PREFERRED): `C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental/dist_qtgl/Phase_studio.exe`
  SHA-256: `61e44f05ac8133c7dd452f6faab332846f247e74df0e7c2e6ec1cacaf451a30b`
  Direct-launch plná workflow ověřena: ANO (w1_Zn, w7_PbSO4)
- production: `C:/Jana2020/SharpED/Phase_studio.exe`
  SHA-256: `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`
  Beze změny: ANO

## Otevřené P0
- EDMA chemical correctness of handoff compositions is UNDER INVESTIGATION: today's PbSO4 handoff was Pb1+S1 without O (earlier W7 P-D import on 12-17 had Pb1/S1/O1); Zn1/Cl1/C1 for w1_Zn. Distinguish weak light-atom maxima from composition budget/parser/model-selection error.
- FujitaMOF single-atom result remains BLOCKED on the original data.
- Jana project open via CLI works only interactively; non-interactive CLI project opening remains open.
- Result Selection right-edge clipping on narrow screens: documented geometric limitation; essential info and primary actions reachable via horizontal scrollbar (verified); adaptive layout is future work, no redesign now.

## Explicitně netvrdit
- The standard ONEFILE native smoke (wizard, sign-in, Round 1/5) is not full native scientific acceptance.
- Chemical completeness of EDMA-derived compositions (missing O in PbSO4) is not claimed; under investigation.
- No FujitaMOF single-atom resolution is claimed without the original data.
- No release readiness or deployment of a new build to production is claimed; the ORIGINAL production ONEDIR launcher was restored and verified.
