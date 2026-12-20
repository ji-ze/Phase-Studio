# ADDENDUM 3.16.8 — checkpoint

**Poslední ověření:** 2026-12-18 08:42 Europe/Prague  
**HEAD:** `044c1ed` (necommitované změny zachovány)  
**Stav etapy A:** IN PROGRESS; hlavní symmetry FAIL a nativní plná workflow nejsou uzavřená.

## OVĚŘENO — uložení a identita

- Addendum 3.16.8: `docs/evidence/ADDENDUM_3_16_8_JANA_FINAL_STABILIZATION.md`, SHA-256 `6753c0bcf55915122398b046bd88a027311902a720fa45dcbd8693aa774e4bfe`; byte-identické s dodaným dokumentem.
- Report 04 existuje, SHA-256 `9bcb0fadab8c15d1c95036cdaf9a06956fd1a523685dc377aa9ad3480115c2e3`.
- ONEFILE `dist/Phase_studio.exe`: 82 596 149 B, SHA-256 `1a112b3b08a15b7bfd6bafbca1ab3b4bb71c88759e3c0248638aaf47804de0d2`.
- ONEDIR `C:/PS_onedir_20261218/PhaseStudio-Jana2020-2.0.8-development/Phase_studio.exe`: 12 206 022 B, SHA-256 `07ceb24b521ab6c862de624df911f20c59d32d0c1820c00f40e523ad25c3614d`.
- Produkce `C:/Jana2020/SharpED/Phase_studio.exe`: SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`; žádný swap.

## OVĚŘENO — W7 verifier a distribuce chyb

- `w7_independent.py` po dřívější neúspěšné patch operaci: společná sada parser/projection/repartitioning testů **15 passed**, `build/addendum_3_16_8/w7_verifier_tests_green.log`.
- Nový `error_distribution` byl vyvíjen RED→GREEN: RED ImportError v `build/addendum_3_16_8/w7_error_distribution_red.log`; GREEN 15 passed.
- Nezávislý reálný audit v2: `docs/evidence/phase_studio_2_0_8/W7_REPARTITIONING_INDEPENDENT_3_16_8_V2.json`, log `build/addendum_3_16_8/w7_repartitioning_v2_green.log`.
- 8/8 cyklů PASS, 648 grup, 2168 grupovaných hodnot, 0 violations, 0 fallbacků, 0 nepřekrytých změn.
- Absolutní chyba: medián `2.758409323178057e-08`, p95 `6.054263508303848e-08`, p99 `7.572485174023299e-08`, max `9.916811904986389e-08`.
- Scaled relative: medián `7.086298765891134e-11`, p95 `2.215966933988331e-09`, p99 `1.95265205344449e-08`, max `4.670866488990941e-08`.
- Nezávislé přepočtení standard library potvrdilo všechny mediány/percentily/maxima a **24/24 SHA-256** vstupních before/after/map artefaktů.
- Tento PASS dokazuje implementované before/map-ratio/mixing/after v uložených cyklech; neuzavírá Stop/Start-after-round ani vliv asymetrické mapy. Historie staršího handoffu je doložena samostatnou sekcí níže.

## OVĚŘENO — historie kol a starší handoff (08:48)

- Nový read-only verifier `verify_w7_round_history.py`; výstup `docs/evidence/phase_studio_2_0_8/W7_ROUND_HISTORY_3_16_8.json`, log `build/addendum_3_16_8/w7_round_history.log`.
- `run_0001` a `run_0003`: 5 dokončených kol, přesně 4 cykly s powder `Applied` a next-cycle input; páté kolo je `Not eligible` bez dalšího feedbacku.
- `run_0004`: powder ve všech kolech `Disabled`, 0 efektivních powder feedbacků; nelze jej použít jako důkaz aktivního repartitioningu.
- Skutečně zvolené starší rundy: run_0001→cycle 1, run_0003→cycle 3, run_0004→cycle 4; všechny před dokončeným pátým kolem.
- Nezávislá kontrola: **48/48 PASS**, 24 handoff snapshotů; všechny řetězce previous-feedback→next-actual-input a retained-source/snapshot SHA-256 souhlasí.
- Technická provenance staršího kola je PASS; vědecká kvalita tím není posouzena a symmetry FAIL zůstává.

## OVĚŘENO — reportovací vstup a cron (08:55)

- `PROJECT_B_CURRENT_CHECKPOINT.json` + deterministický `render_project_b_report.py`; preview `PROJECT_B_MORNING_REPORT_PREVIEW.md` vygenerován a zkontrolován, `stale=false`, 6 otevřených P0.
- Existující cron `820565a778f4` byl přepnut z `audit/` na Project B přes `hermes cron edit`; přesný read-back promptu PASS (SHA-256 `36b26ab5c113809185d5c47ee05896f8cb374483fc3881d4203a877b1224c7d8`).
- Zachováno: 06:30, Europe/Prague, Telegram 8730336646; další běh 2026-12-19 06:30. Skutečné doručení po změně zatím NEOVĚŘENO.

## OVĚŘENO — lokalizace prvního symmetry-breaku (09:08)

- Existují a jsou na disku: `docs/evidence/phase_studio_2_0_8/symmetry_3_16_8/W7_SYMMETRY_AUDIT.md` (SHA-256 `20de3269b2d80f3e017432fd174bd551d2bb2b537e3933e1b91180363951a8cf`), `w7_symmetry_results.json` (`99f27e6333746935ac738eee501d897a9ace198cbf227fd1d9f93294e110dac2`), 55 map (54 měřitelných).
- **OVĚŘENO nezávislým novým čtenářem bez importu `w7_independent.py`** (`verify_w7_symmetry_independent.py`, vlastní XPLOR parser a explicitní 8 Pnma operací): run_0004/cycle 4 raw `8.530295580087955e-07`, server_result/deblurred `0.22461158540489864`, perform-symmetry `4.0817721535541656e-07`; shoda s publikovanými kotvami ~1e-15.
- Systematicky také run_0001/cycle 1 raw `1.195503936458904e-06` → deblur `0.18123345202800287`; run_0003/cycle 4 raw `1.176598373819892e-06` → deblur `0.25295468031623686`. Výstup `symmetry_3_16_8/W7_SYMMETRY_INDEPENDENT_VERIFICATION.json`.
- Upload `multipart_prepared` SHA-256 je byte-shodný s raw XPLOR; lokální exponent je 1.0, symmetrizace vypnutá; grid/cell shodné; export/handoff L2 ~1.63e-5. Grid/origin shift ani lokální normalizace rozdíl nevysvětlují.
- **První dostupný prokázaný break je hranice upload → SharpED server_result.** Přesný interní krok serveru (dekódování/normalizace vs SEED inference) NEOVĚŘEN, protože mezitensory a tělo HTTP nejsou uložené. Editu aplikace tím není lokalizována žádná prokázaná chyba.
- Doplňkové `W7_SYMMETRY_FOURIER_AUDIT.json`: deblur complex equivalent RMS `0.5346409555`, absenční poměr `0.1235125` vs raw `1.8193e-7`, vliv na 271 repartitioning hodnot. Automatická symmetrizace nebyla nasazena.

## OVĚŘENO — aktuální ONEFILE packaging acceptance (09:13)

- Příkaz na aktuální ONEFILE (`SHA-256 1a112b3b…de0d2`) s izolovaným cílem `C:/PS_accept_3_16_8_onefile_0915` skončil exit 0; `acceptance.json` `ok=true`, 19 screenshotů, `wizard_navigation=true`, `controlled_stop` 3/5 se statusem stopped a výsledky dostupnými.
- Report je uložen v `docs/evidence/phase_studio_2_0_8/ONEFILE_PACKAGING_ACCEPTANCE_20261218_0915.json`, SHA-256 `b7d46016…dafbf8`.
- **Rozsah:** pouze offscreen packaging/controlled fixtures (`scientific_run=false`, `real_jana=false`, `platform=offscreen`). Není to důkaz nativního plného workflow na aktuálním EXE; tento P0 zůstává otevřený.

## OVĚŘENO — handoff na hranici 260 znaků (09:25)

- Nativní Jana handoff (skutečné EDMA + Superflip) **před opravou selhával** při cíli vybrané mapy 260–264 znaků: snapshot kontrola neviděla soubor publikovaný přes rozšířenou cestu. Přesně 260znakový regresní test byl RED.
- Oprava: `filesystem_path` na odvozené cesty snapshotu a finálních kontrol v `phase_studio/app.py`; čtení výstupů v `handoff_acceptance.py`. Nový test `tests/test_handoff_long_path_208.py`.
- **GREEN:** 23/23 handoff regresních testů (`build/addendum_3_16_8/handoff_regression_green.log`); nativní handoff acceptance **8/8 PASS** na dlouhém kořeni (cíl 264 znaků, max interní cesta 383) i krátkém kořeni. Report `docs/evidence/phase_studio_2_0_8/HANDOFF_NATIVE_LONG_PATH_ACCEPTANCE_20261218_0925.json` SHA-256 `ca3696ff…e5be632`.
- **Rozsah:** pouze handoff, ne kompletní nativní Wizard workflow. Buildy jsou vůči této opravě **STALE**; rebuild nutný. Unicode TEMP neověřeno.
- **Ukončený proces:** plná pytest sada byla po 38 min zaseknutá na 5 % (110 B, 13 F); ukončena bez výsledku. Není to PASS ani FAIL sady.

## PROBÍHÁ / NEOVĚŘENO

- Server-interní příčina raw→deblur rozdílu (preprocessing vs SEED inference): BLOKOVÁNO bez HTTP body a serverových mezitensorů.
- Běžící plná aktuální pytest sada: přesné node IDs a srovnání s baseline.
- Hlavní deblurred Pnma max rel. L2 `0.2246115854` zůstává vědecký FAIL.
- Nativní mono/powder vícekolové workflow, Stop/Start-after-round, fault-injection/rollback a release readiness: NEOVĚŘENO.

## Přesný další krok

Přijmout pouze nezávisle reprodukovatelnou lokalizaci prvního dostupného symmetry-break kroku; potom zásah omezit na prokázaný implementační defekt. Paralelně nedochází k produkčnímu swapu ani release.
