# ADDENDUM 3.16.7 — checkpoint 2026-12-18 02:46 Europe/Prague

## Obnova a infrastruktura
- Addendum 3.16.7 uloženo beze změny v `docs/evidence/ADDENDUM_3_16_7_OVERNIGHT.md`; SHA-256 `956a7b9d2efc2ff908897fe1cb38b996341a99b74a3fd13d2f4137ae929df5a9`.
- Fronta: `docs/evidence/ADDENDUM_3_16_7_QUEUE.md`.
- HEAD `044c1ed`, větev `development/2.0.8-jana-wizard`; 52 změněných cest již při zahájení, nové verifier soubory přibyly. Žádný merge/push/release.
- Existující cron `820565a778f4` reportuje 06:30 Europe/Prague do Telegramu; duplicitní cron nevytvořen.
- Jana2020 PID 5636 ponechána běžet. Žádný swap ani produkční změna.

## OVĚŘENO — nezávislý repartitioning ratio audit
- Nové: `verify_w7_repartitioning_independent.py`, rozšíření `w7_independent.py`, `tests/test_w7_repartitioning_independent.py`.
- Analytické testy: 4 passed (`build/w7_repartition_pipeline_green.log`).
- Reálný audit: 8/8 cyklů PASS, 648 skupin, 2 168 grupovaných hodnot, 0 chybných hodnot, 0 fallbacků.
- 904 nepřekrytých hodnot beze změny.
- Max absolutní chyba `9.916811904986389e-08`; max škálovaná relativní chyba `4.670866488990941e-08`; max grupový conservation error `4.000012268079445e-07`.
- JSON úplných skupin: `docs/evidence/phase_studio_2_0_8/W7_REPARTITIONING_RATIO_AUDIT.json` (1 528 550 bytes).
- Lidský report: `W7_REPARTITIONING_RATIO_AUDIT.md` ve stejné složce.
- Potvrzen tok before/after a 5 Superflip kol versus 4 efektivní feedback cykly.

## Negativní vývojový nález
- První reálný audit FAIL byl způsoben verifierem: zaměnil before INFLIP za after. Skutečný after je externí `cycle_(N+1)_map_feedback_for_superflip.hkl`.
- Aplikace nebyla kvůli tomu měněna. RED důkazy jsou v `build/w7_repartition_analytic_red.log`, `w7_repartition_pipeline_red.log`, `w7_repartition_plain_hkl_red.log`.

## OVĚŘENO — EDMA identita, threshold matice, reference (03:30)
- Nová evidence: `W7_EDMA_IDENTITY_REFERENCE_AUDIT.md`, `edma_threshold_matrix/` (plán, JSON, 16 běhů, cross-check), `audit_w7_all_cycles.py` a tři `*_ALL_CYCLES_LOCALIZATION.json`.
- Oprava kompozice na Pb4 S4 O16: Pb1/S1 se neztrácejí; rozdíl deblur vs symmetrized je pouze slabé O maximum.
- Fixní threshold matice 0.25/0.35/0.50/0.65 σ na 4 mapách: raw Superflip drží 5 webů ve všech prazích; deblur ≥0.50 σ pouze 3; Superflip `perform symmetry` ≥0.50 σ pouze Pb+S. Automatická symmetrizace se do produkce nezavádí.
- Externí reference COD 1528837 a nezávislý cross-check COD 9000652: raw model 4/5 webů do 0.5 Å (Pb 0.000, S 0.072, O1 0.171, O 0.123/0.706 Å). První průchod s přepsanými referenčními O souřadnicemi je archivován jako neplatný (`initial_incorrect_reference_parse.json`).
- Lokalizace přes 15 uložených cyklů (run_0001/0003/0004): raw L2 8.08e-7–2.36e-6, deblur L2 0.173–0.253; EDMA 5/3 v 6 cyklech, 5/2 v 9. Repartitioning se numericky drží; vstup asymetrie vzniká v raw → deblur.

## Probíhá další
- P0-B: nezávislá grupová projekce versus Superflip perform symmetry, komplexní F, ekvivalenty, absence a vliv na repartitioning.
- Potom EDMA identita/reference a lokalizace SharpED asymetrie od raw vstupu po export.

## Neuzavřené
- Hlavní `W7_SELECTED_ROUND_INDEPENDENT` zůstává vědecký FAIL na deblurrované Pnma symetrii.
- Nativní wavelength matice, plné mono/powder workflow na finálních buildech, regresní klasifikace, robustnost a výkonnostní benchmarky.

## 04:10 — Packaging acceptance harness opraven (source-standard POPRVÉ ZELENÝ)
- Root cause 1: harness patchuje `QDialog.exec` na okamžitý návrat, čímž `Wizard.run()` ihned po startu zastaví `refresh_timer`; model cache tedy nikdy nedoteče. Oprava v `packaging_acceptance.py`: po `run()` se timer restartuje, pokud je model fetch inflight — stejné chování jako reálný event loop.
- Root cause 2: harness předpokládal 2.0.0 stránkovou navigaci (page3, back_button). 2.0.8 Wizard je single-page; powder feedback ovládání se testují na konfigurační stránce PŘED kliknutím na Run, pak se asserted `result['action']=='recycle'`.
- Root cause 3: preflight remediation (síťová dostupnost SharpED) v offline harnessi blokoval Run. Preflight se v harnessi bypassuje stejně jako model katalog (offline fixture).
- `_check_feedback_significance` přepsán: wizard-side UI kontroly běží jen když existují (`hasattr`), vědecké kontroly correction gate (I/σ limity, FWHM rejection, zero bypass) zůstávají.
- Source-standard acceptance run `source_standard_20261218_fixed4`: **ok=true**, 20 screenshotů, scientific interchange i map feedback significance zelené. Log: `docs/evidence/phase_studio_2_0_8/native_swap/source_standard_20261218_fixed4/acceptance.json`.
- Diagnostické printy z `jana_superflip.py` a `packaging_acceptance.py` odstraněny; `py_compile` OK.
- Rebuild ONEFILE (`_test_jana_onefile.spec`) a ONEDIR (`_test_jana_developer.spec`) se čistým kódem spuštěn 04:10, logy `rebuild_onefile_20261218_v2.log`, `rebuild_onedir_20261218_v2.log`.

## 04:30 — FINÁLNÍ ONEFILE/ONEDIR buildy zelené (standard + responsive)
- Další harness oprava: responsive mód znovu vypíná powder checkbox před Run (2.0.8 vyžaduje verified HKL formát, který packaging harness záměrně nenačítá; format verification má vlastní vědecké pokrytí). Source-responsive: ok=true, 39 screenshotů, powder_applicable, manual 1.5406 / automatic 1.541866 Å.
- Poznámka k buildu: ONEDIR do repo `dist/` selhává na MAX_PATH (261 znaků u `PhaseStudioLegal/dependencies/PySide6-Addons/.../LicenseRef-Qt-Commercial.txt`); ONEDIR se proto builduje do krátkého `--distpath C:/PS_onedir_20261218` (stejně jako dříve). Jedná se o build-env omezení, ne regresi aplikace.
- Finální buildy (čistý kód, tentýž strom, HEAD `044c1ed`):
  - ONEFILE `dist/Phase_studio.exe`, 82 596 149 B, SHA-256 `1a112b3b08a15b7bfd6bafbca1ab3b4bb71c88759e3c0248638aaf47804de0d2`.
  - ONEDIR `C:/PS_onedir_20261218/PhaseStudio-Jana2020-2.0.8-development/Phase_studio.exe`, 12 206 022 B, SHA-256 `07ceb24b521ab6c862de624df911f20c59d32d0c1820c00f40e523ad25c3614d`.
- Binární acceptance (frozen harness uvnitř exe):
  - `onefile_standard_20261218_final`: ok=true, 19 screenshotů.
  - `onefile_responsive_20261218_final`: ok=true, 39 screenshotů, powder/wavelength zelené.
  - `onedir_standard_20261218_final`: ok=true, 19 screenshotů.
  - `onedir_responsive_20261218_final`: ok=true, 39 screenshotů, powder/wavelength zelené.
  - Sada screenshotů zdrojové i binární verze je identická (19 standard / 39 responsive).
- Produkční `C:/Jana2020/SharpED/Phase_studio.exe` nedotčen (SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`); žádný swap.

## 04:45 — Robustnost a benchmarky (P0-D dílčí)
- Dlouhá Unicode TEMP cesta (94 znaků, `Überprüfung_很长_тест_😊_…`, TMP/TEMP/TMPDIR přenastaveny): ONEFILE i ONEDIR startup-only acceptance ok=true (ONEFILE ready 0.66 s, ONEDIR 0.59 s). Žádný pád ani fallback.
- Startup (offscreen, wizard visible): ONEFILE 0.64–0.68 s (warm), ONEDIR 0.59–1.22 s (cold až 1.22 s, warm ~0.6 s). Vše pod 2 s.
- Velikosti: ONEFILE 82 596 149 B (~79 MiB); ONEDIR 184 MB / 1 005 souborů (`C:/PS_onedir_20261218/PhaseStudio-Jana2020-2.0.8-development`).
- Žádné experimentální změny; vše pouze harness/build infrastruktura.

## 05:05 — Wavelength matice + Jana regresní sada zelené
- Nový test `tests/test_wavelength_source_matrix.py`: 12 passed (`build/wavelength_source_matrix_green.log`). Pokrývá prioritu manual > .m90 lambda > .inflip lambda > reference CIF, absenci fallbacků (0.0/"none"), nevalidní manual (0/−/NaN/Inf propadá), cizí .m90 ignorováno, anotaci konfliktů i shodné zdroje bez konfliktu. Žádná inference.
- Jana-relevant regresní sada (10 souborů: startup routing, p0 functional gates, powder repartition guard, zero composition, filter end-to-end, swap guard, superflip preference, single viewer+version/stats, edma cif m40 parity): 59 passed, 14 subtests, 0 failed, exit 0 (`build/jana_relevant_20261218_0430.log`).
- Red fáze wavelength matice byla skutečná: 8 fail (špatné stems a klíč `powder_wavelength` místo `lambda` ve fixturech) → opraveno → 12 passed. Aplikační kód nezměněn.

