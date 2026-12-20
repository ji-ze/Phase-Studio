# Project B — aktuální reportovací vstup

- Poslední ověření: 2026-12-19T01:55:00+01:00
- Stale: NE
- Etapa: A; release ready: NE
- Branch/HEAD: development/2.0.8-jana-wizard / cc6db61
- Direktiva: `docs\evidence\ADDENDUM_3_16_10_EDMA_COMPOSITION_FWHM_PACKAGING.md`
  SHA-256: `daaf3eb4df402f575ad6a3164e8de24bb66c017e5cab950ce370d881486855d8`
- Fronta: `docs/evidence/ADDENDUM_3_16_7_QUEUE.md`

## Nově od předchozího ranního reportu
- Addendum 3.16.13: wizard prepracovan na jedinou processing stranku (dominantni modry processing panel + metadata line vstupu, map_group sekundarne a defaultne skryty, execution_summary/advanced_heading odstraneny).
- Addendum 3.16.13: powder intensity repartitioning jako sbalitelna sekce; map contribution 0-100 % (QSlider+QSpinBox, obousmerny sync, backend /100); katalogovy status sjednocen do jednoho formatu s tooltipem.
- Regresni opravy: test_split_distribution whitelist 3.16.12 presunuty ze spatneho jana guardu do app.py; 2.0.7/2.0.8 reviewed bodies pinovany (5bda1dc, 782059d); memoisation/long-path/fast-path IO zmeny whitelisted s citaci pinujicich suit.
- Verifikace 3.16.13: 63 passed / 2 skipped / 18 subtests (map_feedback, p0_gates, split_distribution, wizard_updates_acceptance, gui_finish_207, jana_completion); wizard capture PASS na DPR 1.0/1.25/1.5; powder UI capture PASS (kolaps, procenta, metadata, backend konverze).
- ONEFILE Phase_studio.exe prebuildovan z cc6db61 (sha256 181b934b..., 82606719 B); --version exit 0; 25 s offscreen runtime probe s realnym powder inflip alive bez padu; zkopirovan do PhaseStudio-builds.
- ONEDIR build nyni stale vuci zdroji (2026-12-18 04:12); rebuild ceka.
- Addendum 3.16.8 uloženo byte-identicky; aktuální ONEFILE/ONEDIR a produkční SHA-256 znovu ověřeny.
- W7 verifier: 15 passed; reálný audit 8/8 cyklů, 648 grup, 2168 hodnot, 0 violations; mediány/p95/p99/max a 24/24 artefaktových hashů nezávisle ověřeny.
- Historie kol: run_0001/run_0003 mají 5 kol a 4 efektivní powder feedbacky; run_0004 má powder Disabled. Starší handoffy c001/c003/c004 prošly 48/48 kontrol a 24 snapshot hashů.
- Projekt B má aktuální strojově čitelný checkpoint a ověřený read-only render; existující 06:30 cron čte nový vstup, prompt read-back přesně souhlasí.
- W7 symetrie: delegovaný read-only audit (kimi-k3.1-pro) nalezl a změřil 55 map; tři kotvy PASS, nezávislé projekce PASS. První dostupný break je upload → SharpED server_result (raw 8.53e-7 → deblur 0.22461); všech 5 cyklů má raw ~1e-6 vs deblur 0.2117–0.2366. Lokální export, grid, origin ani repartitioning to nevysvětlují; server-interní krok zůstává blokován.
- Aktuální ONEFILE packaging acceptance na izolované cestě: exit 0, ok=true, 19 screenshotů, controlled stop 3/5; jde pouze o offscreen controlled fixtures (scientific_run=false, real_jana=false), nikoli nativní workflow.
- Reprodukován a opraven pád nativního Jana handoffu po překročení 260 znaků cesty: cíl vybrané mapy 260–264 znaků, před opravou snapshot kontrola neviděla publikovaný soubor. Po opravě 8/8 nativních handoff případů PASS na dlouhém i krátkém kořeni; 23/23 handoff regresních testů PASS. Nezahrnuje kompletní nativní Wizard workflow a buildy jsou nyní stale.
- Dřívější plná pytest sada byla zaseknutá 38 min na 5 % (110 B, 13 F) a byla ukončena; není to výsledek sady a je zakázáno ji slepě opakovat.
- Cílená fault injection: skutečné Windows zamknutí publikovaného souboru vyvolalo PermissionError a rollback původního projektu PASS (1 test).
- Addendum 3.16.9: EDMA kontrola určování struktury na základě uživatelovy zprávy (mapa OK, struktura 1 atom, pomalá konverze). Uživatelův artefakt w7b_PrSrMnO (PrSrMnO_tmp.m40, 2026-12-17 15:16, Jana-nativní běh) má 0 lokalit vs 6 v modelu. Reprodukce přes produkční run_edma_on_xplor na uživatelově CIF: F -1 + celočíselná kompozice → 11 lokalit PASS; frakční kompozice (jana_model_composition u smíšených obsazení) EDMA odmítala / max(1,round) ji hroutil. Oprava: rescale_composition_to_integers (přesné LCM škálování) v EDMA vstupu i parse_composition_counts; 19 nových testů GREEN (16 unit + 3 EDMA integrace na reálných W7 mapách). Pomalá Jana konverze nepotvrzena (všechny handoffy ~5 s); 12m46s mezera v UI dialogu výběru výsledku zůstává k živé profilaci. Buildy nyní stale i vůči EDMA fixu.
- Addendum 3.16.10: EDMA composition = per-unit-cell integer counts (Superflip convention); PrSrMnO Fmmm cell = Pr4 Sr4 Mn8 O24 (multiplicity 8 x occupancy). Earlier E/F/G audit base (Pr8Sr8Mn4O24, F-1) corrected to E2/F2/G2/H2.
- EDMA v2 on same map: E2 correct -> 6 typed sites (4 at model positions, 1 O1 maximum mistyped Mn, 1 false maximum at 0.5,0,0); F2 5x -> 9 all-heavy; G2/H2 fractional -> identical to E2 (per-cell rounding works).
- Packaging: PIL.AvifImagePlugin excluded (unused AVIF codec, 7.9 MB); ONEDIR 190.2 -> 182.4 MB, ONEFILE 82.6 -> 78.3 MB; both rebuilt and startup-acceptance ok=true.
- New dev builds: ONEDIR exe bebce2fc..., ONEFILE c74a9d17...; production C:/Jana2020/SharpED unchanged.

## Ověřená evidence
- `docs/evidence/phase_studio_2_0_8/ONEDIR_MAX_PATH_20261219.md`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/onedir_build2.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/final_verification.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/onefile_build.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/onefile_runtime_probe.json`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/powder_ui_check.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/wizard_scale1.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/wizard_scale_1.25.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/wizard_scale_1.5.log`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/31613-powder-collapsed.png`
- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/31613-powder-expanded.png`
- `docs/evidence/phase_studio_2_0_8/W7_REPARTITIONING_INDEPENDENT_3_16_8_V2.json`
- `docs/evidence/phase_studio_2_0_8/W7_ROUND_HISTORY_3_16_8.json`
- `build/addendum_3_16_8/w7_verifier_tests_green.log`
- `build/addendum_3_16_8/w7_round_history.log`
- `docs/evidence/PROJECT_B_MORNING_REPORT_PREVIEW.md`
- `build/addendum_3_16_8/project_b_report_render.log`
- `docs/evidence/phase_studio_2_0_8/symmetry_3_16_8/W7_SYMMETRY_AUDIT.md`
- `docs/evidence/phase_studio_2_0_8/symmetry_3_16_8/audit_w7_symmetry.py`
- `docs/evidence/phase_studio_2_0_8/symmetry_3_16_8/w7_symmetry_results.json`
- `docs/evidence/phase_studio_2_0_8/symmetry_3_16_8/W7_SYMMETRY_INDEPENDENT_VERIFICATION.json`
- `docs/evidence/phase_studio_2_0_8/W7_SYMMETRY_FOURIER_AUDIT.json`
- `build/addendum_3_16_8/w7_symmetry_independent.log`
- `docs/evidence/phase_studio_2_0_8/ONEFILE_PACKAGING_ACCEPTANCE_20261218_0915.json`
- `C:/PS_accept_3_16_8_onefile_0915/acceptance.json`
- `docs/evidence/phase_studio_2_0_8/HANDOFF_LONG_PATH_260_FIX.md`
- `docs/evidence/phase_studio_2_0_8/HANDOFF_NATIVE_LONG_PATH_ACCEPTANCE_20261218_0925.json`
- `tests/test_handoff_long_path_208.py`
- `build/addendum_3_16_8/handoff_long_path_red.log`
- `build/addendum_3_16_8/handoff_long_path_green.log`
- `build/addendum_3_16_8/handoff_regression_green.log`
- `build/addendum_3_16_8/native_lock_rollback_green.log`
- `docs/evidence/ADDENDUM_3_16_9_EDMA_STRUCTURE_CHECK.md`
- `tests/test_208_edma_fractional_composition.py`
- `tests/test_208_edma_structure_check.py`
- `run_edma_prsrmno_repro.py`
- `docs/evidence/phase_studio_2_0_8/edma_prsrmno_repro/EDMA_PRSRMNO_REPRO.json`
- `Addendum 3.16.10: EDMA composition = per-unit-cell integer counts (Superflip convention); PrSrMnO Fmmm cell = Pr4 Sr4 Mn8 O24 (multiplicity 8 x occupancy). Earlier E/F/G audit base (Pr8Sr8Mn4O24, F-1) corrected to E2/F2/G2/H2.`
- `EDMA v2 on same map: E2 correct -> 6 typed sites (4 at model positions, 1 O1 maximum mistyped Mn, 1 false maximum at 0.5,0,0); F2 5x -> 9 all-heavy; G2/H2 fractional -> identical to E2 (per-cell rounding works).`
- `INFLIP I/FWHM: zero width column -> all 150 records invalid (verified end-to-end); missing preflight added: ensure_executable_reflections raises ValueError with exclusion breakdown before HKL write / Superflip start. Test 6 passed.`
- `Packaging: PIL.AvifImagePlugin excluded (unused AVIF codec, 7.9 MB); ONEDIR 190.2 -> 182.4 MB, ONEFILE 82.6 -> 78.3 MB; both rebuilt and startup-acceptance ok=true.`
- `New dev builds: ONEDIR exe bebce2fc..., ONEFILE c74a9d17...; production C:/Jana2020/SharpED unchanged.`

## Buildy a produkce
- onefile: `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development-onefile/Phase_studio.exe`
  SHA-256: `181b934bc92e2993f154c99559ba2b1f493075bf674ac6969be6928c90785a04`
  Nativní plná workflow ověřena: NE
- onedir: `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development/Phase_studio.exe`
  SHA-256: `6e7e8cd17760a52ac198ad4d39f71b03b2e506f273edeb713f7ff44f3207ddea`
  Nativní plná workflow ověřena: NE
- production: `C:/Jana2020/SharpED/Phase_studio.exe`
  SHA-256: `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`
  Beze změny: ANO

## Otevřené P0
- Symetrie: první prokázaný break je upload → SharpED server_result; interní serverový krok (preprocessing vs SEED) je BLOKOVÁNO bez uloženého HTTP body a mezitensorů.
- Nativní mono a powder multi-cycle v aktuálním ONEFILE i ONEDIR, stabilní celkové round ID, reference quality a starší-round handoff.
- Stop/Start-after-round a fault-injection/rollback v kontrolovaném novém běhu. Cílený Windows lock rollback PASS; širší matice otevřená.
- Dlouhá cesta a Unicode lifecycle, timeout/invalid-input a fault-injection acceptance. ASCII 260–264 handoff PASS; Unicode TEMP a lifecycle otevřené.
- Přesné pytest node IDs a baseline klasifikace; plná sada zaseknutá na 5 % byla zastavena, výsledek neexistuje.
- Po vědeckém a nativním uzavření teprve nový final build, source diff a release readiness.

## Explicitně netvrdit
- Symetrie Pnma není opravena; server-interní krok porušení není lokalizován.
- Repartitioning PASS není důkaz vědecké kvality symetrizovaného vstupu.
- Starší offscreen acceptance není nativní výpočet aktuálních buildů.
- Release ani trvalé nasazení nebyly provedeny.

## První tři realizovatelné otevřené úlohy z persistentní fronty
1. **P0-A:** Samostatný kontrakt Stop/Start-after-round v novém kontrolovaném běhu.
2. **P0-B:** Porovnat dostupné 2.0.7 artefakty a další vhodné případy bez změny frozen kalibrací.
3. **P0-D:** Sériově reálný mono i powder workflow v aktuálním ONEFILE/ONEDIR: více kol, repartitioning, starší kolo, threshold a handoff.

Blokované rozlišení serverového preprocessing/SEED inference není zařazeno mezi realizovatelné úlohy; chybí uložené HTTP body a serverové mezitensory.

## Read-only kontrola hostu — 2026-12-19 06:30:57 CET
- **OVĚŘENO:** `Phase_studio`, `platon`, `olex2` ani `shelxl` nebyly ve výpisu `ps -W` nalezeny.
- **OVĚŘENO:** Byly nalezeny dva procesy `python.exe` (PID 4206576 a 4206852), oba z Hermes tool runtime; žádný výzkumný proces nebyl spuštěn ani ukončen.
- **OVĚŘENO:** RAM celkem 5 941 MB, dostupná 1 406 MB.

## Kontrola vstupů, konzistence a rozsah
- **OVĚŘENO:** Checkpoint obsahuje všechna povinná pole: `last_verified_at`, `stale`, `new_since_previous_morning_report`, `open_p0` a `builds`. Globální `stale=false`.
- **OVĚŘENO:** Re-render proběhl read-only vůči checkpointu a frontě; jejich SHA-256 před i po renderu zůstaly shodné. Vlastní SHA-256 všech tří EXE výše odpovídají checkpointu.
- **Konzistence:** Addendum 3.16.8 je historický checkpoint z 2026-12-18 a jeho staré build hashe byly nahrazeny aktuálními hodnotami. Rovněž historické řádky „buildy jsou nyní stale“ v kumulativním seznamu novinek jsou překryty aktuální sekcí `builds`: ONEFILE i ONEDIR mají `stale_vs_source=false`, `built_from_commit=cc6db61`. Nejde o důkaz nového ranního pokroku.
- **Produkce:** Nativní plná workflow je **NEOVĚŘENO**; aktuální vstupy pro ni žádný takový důkaz neobsahují. Produkce zůstává beze změny.
- Dílčí testy, offscreen acceptance a handoff PASS nejsou release readiness ani vědecké uzavření.
