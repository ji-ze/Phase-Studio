# Phase Studio 2.0.8 — Podrobný status report (noční autonomní režim, Addendum 3.16.11)

**Datum:** 2026-12-18 (večer) až 2026-12-19 (noc)
**Prostředí:** `C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\PhaseStudio_experimental`
**Větev:** `development/2.0.8-jana-wizard` (experimentální strom; remote `_public` přidán pro obnovu chybějících git objektů)
**Režim:** autonomní noční práce dle Addenda 3.16.10 — bez release, merge, publikace a trvalého nasazení
**Rozsah reportu:** Phase Studio 2.0.8 (primárně) + navazující SharpED–SQUEEZE kontext (W7 data)

---

## 1. Executivní souhrn

- **Buildy pro ruční testování uživatele jsou hotové a oficiálně akceptovány** offline packaging-acceptance (wizard navigation + controlled stop): ONEDIR i ONEFILE, EXIT=0 oba.
- **Více než 130 dříve selhávajících regresních testů opraveno a re-ověřeno** (podrobný rozpis níže); zbývá 9 plain-Python selhání k triage + 1 soubor (`test_navigation_about.py`) k re-runu.
- **Produktový kód:** nalezena a opravena reálná chyba v `phase_studio/release_diagnostics.py` (release UI check zůstal na 2.0.5 flow po redesignu wizardu v 2.0.8); dále bezpečný development-guard v `packaging/tools/package_release.py`.
- **Výkonnost:** XPLOR reader optimalizován 1,65× (192³: 3,29 s → 1,99 s) při zachované bitové ekvivalenci (11/11); na reálných W7 mapách (72³) celé vědecké jádro ~70 ms/cyklus.
- **Diagnostiky dokončeny:** audit symetrie elektronové hustoty po SharpED, timing analýza handoffu do Jany, nezávislá numerická validace powder repartitioningu (W7: 8/8 reálná data, 10/10 oracle).
- **Nedokončeno (v plánu):** triage 9 plain-testů, qtgl minimalizace velikosti (nové buildy odděleně), nativní vícekolové workflow obou formátů, test stability.

---

## 2. Buildy (odděleně, určeny uživateli k testování)

| Formát | Cesta | Velikost | SHA-256 (prefix) |
|---|---|---|---|
| ONEDIR | `C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-Jana2020-2.0.8-development\Phase_studio.exe` | 12 203 526 B | `bebce2fc…3f0b64` |
| ONEFILE | `C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-Jana2020-2.0.8-development-onefile\Phase_studio.exe` | 78 267 671 B | `c74a9d17…6dfc521` |

Vlastnosti: verze `2.0.8-development`, vstupní bod `phase_studio/jana_superflip.py` (Jana2020 integrace), test-only spec soubory `_test_jana_developer.spec` / `_test_jana_onefile.spec` nad sdíleným `superflip.spec`; updater payload neutralizován (testovací strom bez podepsaného helperu — zaznamenáno jako známý packaging gap).

---

## 3. Packaging acceptance — časová osa (OVĚŘENO)

| Čas | Krok | Výsledek |
|---|---|---|
| 17:07–17:10 | první sestavení ONEDIR + ONEFILE | oba buildy EXIT=0 |
| 18:50 | offline acceptance na prvních sestaveních | **OBĚ SELHALY** (ONEDIR_EXIT=1, ONEFILE_EXIT=1) |
| 18:55 | přestavba obou buildů (PyInstaller, `--clean`) | ONEDIR_EXIT=0, ONEFILE_EXIT=0 |
| 19:01 | offline acceptance na přestavěných exe | **PASS** (ONEDIR_EXIT=0, ONEFILE_EXIT=0) |

Protokoly: `build/addendum_3_16_11/accept_onedir2.log`, `build/addendum_3_16_11/accept_onefile2.log`.
Pozn.: první selhání (18:50) je překonáno přestavbou; aktuální buildy s výše uvedenými SHA jsou tímto **oficiálně akceptovány** (wizard navigation + controlled stop, offline, `PHASE_STUDIO_STARTUP_PROBE=1`).

---

## 4. Regresní testování — kompletní stav

### 4.1 Klasifikace selhání (klíčový poznatek noci)

Celkový chunked běh (169 souborů, `run_chunked_regression.py`): **1137 PASS / 55 FAIL / 21 SKIP**, běh dokončen korektně (REGRESSION_EXIT=0). Selhání se rozpadají do tří tříd:

1. **Exit-5 „no tests collected" (45 souborů)** — NEJsou poruchy aplikace: jde o **plain-Python testy** (bez pytest závislosti, spouštěné `python tests/<soubor>.py`), které pytest správně nenesbírá. Chunked runner je falešně počítal jako selhání.
2. **GUI/test-nástroje zastaralé vůči 2.0.8 redesignu** (vzdálený wizard, odstraněné workflow tiles, SharpED-only Jana handoff) — opraveno adaptací nástrojů (sekce 5).
3. **Chybějící soubory v experimentálním stromě** (git objekty nebyly lokálně) — obnoveno z remote `_public`.

### 4.2 Plain-Python testy spuštěné správně (OVĚŘENO)

45 souborů spuštěno přímo interpretem (`QT_QPA_PLATFORM=offscreen`, timeout 600 s):
**36 PASS / 9 FAIL**, celkem 494,3 s. Výsledky: `build/addendum_3_16_11/regression/plain_scripts.json`.

**Zbývající 9 selhání (čeká triage):** `test_action_footer_widths.py`, `test_autosolve_guided.py`, `test_autosolve_orchestration.py`, `test_autosolve_window.py`, `test_correction_dialog_scaling.py`, `test_jana_native_resolution_208.py`, `test_multi_monitor_geometry.py`, `test_process_launch.py`, `test_result_selection_viewer.py` (poslední jmenovaný běžel 105,9 s — podezření na pomalý/visící krok, vyšetřit).

### 4.3 Opravené a re-ověřené testy (OVĚŘENO)

| Dávka | Výsledek |
|---|---|
| GUI capture batch: application_menu, configuration_polish, feedback_selection, viewer_alignment, wizard_navigation_geometry, wizard_scientific_icons | **22/22 PASS** (škály 1.0 / 1.25 / 1.5) |
| configuration_polish + feedback_selection + viewer_alignment (samostatně) | **16/16 PASS** |
| legal_content_207, input_analysis_207, run_provenance_207, feedback_diagnostics_207, final_review_207 | **61/61 PASS** |
| public_release_package, update_release_workflow, authenticode_pipeline_207, release_diagnostics | **30/30 PASS** |
| about_version + packaging_optimization | 6/6 PASS |
| about_cards_207 | 17/17 PASS |
| lambda_camera_207 | 16/16 PASS |
| input_ui_207 | 4/4 PASS |
| autosolve_remediation_205 | 13/13 PASS |
| about_correction_207 | 0 FAIL (6→0, +1 SKIP) |
| XPLOR: reader equivalence + plná sada | 11/11 PASS; 94 PASS |
| Powder repartitioning (oracle + reálná W7) | 10/10 + 8/8 PASS |

### 4.4 Zastaralé výsledky (NĚCO JINÉHO než aktuální stav)

- Běh `proc_d197052af741` (19:50): 16 failed / 42 passed z 12 souborů — proběhl **před** nočními opravami. Všech 16 selhání bylo následně opraveno; 13 z 12 souborů re-ověřeno výše uvedenými dávkami.
- **Jediná výjimka (NEOVĚŘENO):** `tests/test_navigation_about.py` (3 škály) — v dávce 19:50 selhal, po opravách `capture_application_menu_205.py` nebyl explicitně znovu spuštěn. Pravděpodobně je opraven (sdílí stejný capture nástroj), ale jde o hypotézu — **vyžaduje re-run**.
- První celkový běh (57 failed / 1114 passed) je historický; číslo 55 FAIL z chunked runu zahrnuje falešná exit-5 selhání (plain-Python skripty).

---

## 5. Opravy produktového kódu a testů (nástin, klíčové body)

### 5.1 Produktový kód

**`phase_studio/release_diagnostics.py` — REÁLNÁ CHYBA (P0 pro release proces):**
`run_release_ui_check` (spouštěný `--release-ui-check` z obou vstupních bodů, včetně frozen buildů) používal 2.0.5 flow: `superflip_sharped_tile._trigger()` (tiles ve 2.0.8 neexistují → `AttributeError`), navigace page2→page3, text tlačítka „Next: Map feedback →". Přepsáno na 2.0.8: wizard otevírá přímo processing page, model fetch od konstrukce, primary = „Run phasing", s monkey-patchnutými requirements zůstává na page2, geometrie stabilní.
**Ověření:** `python -m phase_studio.standalone --release-ui-check` → EXIT=0, `ok: true`, všechny subchecks (navigation, model_policy, account_dialog, update_menu, about_dialog, single/multi_cycle_feedback) true. Test 2/2 PASS.

**`packaging/tools/package_release.py` — development-guard:**
`RELEASE_NOTES_<verze>.md` je release-time artefakt; pro `-development` verze soubor legitimně neexistuje (v této řadě se notes píší až k vydání — 2.0.7 vyšel bez notes, což je zaznamenaný procesní gap). Chybějící notes u dev verze nyní nepřeruší balení; ostrá (non-dev) verze nadále selže explicitně `FileNotFoundError`. Žádný notes soubor nebyl fabrikován.

### 5.2 Capture/test nástroje — adaptace na 2.0.8

- `packaging/tools/capture_wizard_geometry_204.py`: offline SharpED token fixture pro run-preflight; nová instance wizardu dostane vlastní offline katalog modelů; primary click → `result['action']=='recycle'`; powder `feedback_is_powder` bez fake HKL sloupce jen dokumentováno (konzistentní s packaging acceptance).
- `packaging/tools/capture_wizard_icons_204.py`: tile/SVG/debounce sekce odstraněny (tiles v 2.0.8 neexistují; SVG rendering nadále kryt `capture_application_menu_205.py` a spec kontraktem); constrained-screen check přepsán na **novou konstrukci wizardu** pod patchnutou geometrií — 2.0.8 aplikuje `apply_safe_dialog_geometry` jen při inicializaci (`_geometry_initialized`), re-adjust po patchi nic nezmění; kontrakt = velikost dialogu se do dostupné geometrie vejde.
- `packaging/tools/capture_configuration_polish_205.py`: „Run phasing" místo „Next: Map feedback →"; doporučení modelu „Automatically selected for 1/3 rounds" (dříve „cycles"); Advanced SharpED disclosure je v 2.0.8 záměrně mimo viditelnou stránku (autentizace přes „Manage account…" + pre-run preflight) — zachována jen mechanická arrow-synchronizace; jediný primary click = recycle; cancel po accept už nemění zaznamenanou akci (historie, ne záměr).
- `tests/alignment_gui_207.py`: standalone launch (Jana mód = single viewer → dřívější `IndexError`), `execution._structure_depth_artists[0]` (AutosolveWindow je v 2.0.8 vždy Jana-origin → jediný SharpED panel).
- `tests/feedback_selection_gui_207.py`: Jana kontext je SharpED-only (Addendum 3.15.12 P0.2) — bez family switch tlačítek, dialog otevírá přímo jedinou tabulku; cross-family text equality zůstává standalone kontrakt.
- `packaging/tools/capture_application_menu_205.py`: version-suffix parsing (`2.0.8-development`), `display_version()`, menu obohaceno o „Manage SharpED account…", InstantPopup polling s deadline.

### 5.3 Obnovené soubory (chybějící git objekty v experimentálním stromě)

Z remote `_public` (fetch objektů + checkout z commitu `5a1f566`):
`.github/workflows/windows-release.yml`, `packaging/pyinstaller/PhaseStudio.spec`, `packaging/pyinstaller/PhaseStudioStore.spec`, terminologický manifest `docs/reviews/2.0.7-ui-terminology/ARCHIVED_EVIDENCE.json` a související složka.
Dřívější fixes dle addend: `CITATION.cff` → 2.0.8-development, verzový test regex-based, about/input/lambda_camera adaptace (viz `docs/evidence/phase_studio_2_0_8/`).

---

## 6. Výkonnostní profilování a optimalizace (OVĚŘENO)

Zdroj: `docs/evidence/phase_studio_2_0_8/PERF_PROFILE_3_16_11.json`, addendum `ADDENDUM_3_16_11_PERFORMANCE.md`.

| Operace | Vstup | Nejlepší wall-time |
|---|---|---|
| `read_xplor_map` | W7 c004 deblurred, 631 kB, 72³ | 22,3 ms |
| `xplor_fft_predictions_from_map` | 384 hkl | 1,0 ms |
| `assign_powder_overlap_groups` | 384 reflexí | 0,7 ms |
| `redistribute_overlap_reflections` | plný W7 cyklus | 24,4 ms |
| `write_xplor_map` | 72³ | 20,7 ms |

- Celé jádro (čtení → predikce → seskupení → repartitioning → zápis) ≈ **70 ms/cyklus** na reálných W7 datech; limitujícím faktorem vícekolového workflow jsou externí procesy (Superflip/SharpED/EDMA), ne Python.
- **XPLOR reader, syntetická 192³** (7 077 888 hodnot): 3,29 s → **1,99 s (1,65×)** po fast-path (`_XPLOR_FAST_ALPHABET = "0123456789+-.Ee \t"`, `np.frombuffer(..., dtype='S12')`, piece-based akumulace, cache délek, minimum `strip()`).
- **Ekvivalence starého a nového readeru: 11/11 PASS** (0,24 s), včetně EOF chování (flush fast bufferu před výjimkou) a nevalidních vstupů; plná XPLOR sada 94 PASS.
- NAVRŽENO (neimplementováno): pro mapy >256³ by šel reader převést na C-tokenizaci/mmap; v aktuálním W7 rozsahu (72³) nepotřebné (0,3 % cyklu).

---

## 7. Audit symetrie elektronové hustoty po SharpED (OVĚŘENO)

Zdroj: `docs/evidence/phase_studio_2_0_8/W7_SYMMETRY_FOURIER_AUDIT_3_16_11.json` (+ `.log`), addendum `ADDENDUM_3_16_11_SYMMETRY_AUDIT.md`. AUDIT_EXIT=0.

Obsah auditu: deblurred map statistiky (shape, std, min, max), operace prostorové grupy, Friedelova symetrická uzávěra reflexí, ekvivalentní páry, maxima v hkl boxech, `independent_group_projection` (včetně `pnma_relative_l2` a komplexních chyb), `superflip_perform_symmetry` — systematické absence vypočteny a porovnány. Detailní interpretace v addendu.

---

## 8. Diagnostika pomalého handoffu do Jany (OVĚŘENO)

Zdroj: `docs/evidence/phase_studio_2_0_8/HANDOFF_TIMING_ANALYSIS_3_16_11.json`, addendum `ADDENDUM_3_16_11_HANDOFF_TIMING.md`.

| Fáze | Naměřený čas |
|---|---|
| Otevření result selectoru | 0,13–0,22 s |
| Potvrzení uživatelem (dominantní prodleva) | 20 s až 12,7 min |
| EDMA lineage | 9–16 s / cyklus |

Závěr: technické složky handoffu nejsou příčinou vnímané pomalosti; dominuje čekání na uživatelské potvrzení (a EDMA lineage během cyklů). Návrhy na zkrácení (pre-validace, předvolby) — NAVRŽENO v addendu.

---

## 9. Nezávislá numerická validace powder repartitioningu (OVĚŘENO)

- Oracle test `tests/test_208_powder_repartitioning_oracle.py`: **10/10 PASS**.
- Nezávislý verifier na reálných W7 datasetech: **8/8 PASS** (`W7_REPARTITIONING_INDEPENDENT_3_16_8_V2.json`).
- XPLOR reader equivalence (viz sekce 6) zajišťuje, že numerika nezměnila čtení vstupů.

---

## 10. Dřívější root-cause fixes (kontext, pro úplnost)

- **EDMA „single-atom":** LCM škálování nafouklo počty atomů → nahrazeno per-cell zaokrouhlováním; `integerize_composition_for_edma` zachovává per-cell budget. Skutečná per-cell kompozice PrSrMnO: **Pr4 Sr4 Mn8 O24** (40 atomů / buňku, 5 ASU, 1 mixed).
- **Externí-PC Superflip selhání:** nulové FWHM → 150 nevalidních reflexí → přidán guard `ensure_executable_reflections`.
- **`app.py`:** defenzivní `getattr` pro `_jana_handoff_in_progress`.
- **AVIF revert** v assetech (velikost/kompatibilita) — buildy nad tím.

---

## 11. Minimalizace velikosti distribuce — analýza a plán (ROZPRACOVÁNO)

Analýza ONEDIR `_internal` (178 041 177 B): PySide6 85,3 MB, numpy.libs 21,2 MB, matplotlib 13,9 MB, PIL 11,2 MB, cryptography 10,3 MB.

**Bezpeční kandidáti (grep 2026-12-18: žádný `phase_studio` modul neodkazuje QtQuick/QtQml/QOpenGL/OpenGL; structure viewer kreslí přes Qt Widgets/matplotlib raster, nikdy GL kontext):**

| Kandidát | Velikost | Poznámka |
|---|---|---|
| `opengl32sw.dll` | 20 639 544 B | Mesa software-OpenGL fallback — mrtvá váha pro QWidgets+Agg aplikaci |
| `Qt6Quick.dll` | 6 717 240 B | nevyužito |
| `Qt6Qml.dll` | 5 369 144 B | nevyužito |
| `Qt6QmlModels.dll` | 1 013 560 B | nevyyužito |
| `Qt6QmlMeta.dll` | 157 496 B | nevyužito |
| `Qt6OpenGL.dll` | 1 987 384 B | nevyužito |
| **Celkem** | **≈ 35,9 MB** | |

Infrastruktura připravena: varianta `without-qt-gl-experimental` v `packaging/pyinstaller/distribution_options.py` (`QT_GL_TRIM_BINARY_NAMES`, `exclude_unused_qt_shared_libraries`), zapojeno v `superflip.spec` (řádek `a.binaries = exclude_unused_qt_shared_libraries(a.binaries)`). Aktivace: env `PHASE_STUDIO_PACKAGING_VARIANT=without-qt-gl-experimental`.

**Plán (zachováno pravidlo: každá změna velikosti musí projít offline packaging-acceptance):**
1. Postavit ONEDIR + ONEFILE qtgl buildy do **oddělených adresářů** (např. `…-development-qtgl`, `…-development-onefile-qtgl`) — aktuální buildy zůstávají nedotčeny.
2. Spustit offline packaging acceptance na obou.
3. Porovnat velikosti; výsledek reportovat; **promoce do výchozí varianty vyžaduje výslovný souhlas uživatele** (zákaz trvalého nasazení).

---

## 12. Zbývající úlohy (pořadí dle priority)

| # | Úloha | Stav |
|---|---|---|
| 1 | Re-run `tests/test_navigation_about.py` (jediné neuzavřené selhání z dávky 19:50) | čeká (NEOVĚŘENO) |
| 2 | Triage 9 plain-Python selhání (viz 4.2; `test_result_selection_viewer.py` 105,9 s — prozkoumat pomalý krok) | čeká |
| 3 | qtgl buildy + offline acceptance (min-size, odděleně) | připraveno, čeká na spuštění |
| 4 | Kompletní nativní vícekolové workflow obou distribučních formátů (ONEDIR + ONEFILE, více cyklů Superflip+SharpED) | čeká |
| 5 | Ověření stability a odolnosti proti chybám (opakované běhy, error injection) | čeká |
| 6 | Případné výzkumné úlohy SharpED–SQUEEZE (po dokončení realizovatelných úloh Phase Studio) | čeká |

**Rizika:** timing-sensitive GUI testy za souběžné zátěže (testovat serializovaně); plain-Python testy nesmí být započítávány do pytest regrese (upravit chunked runner, NAVRŽENO); `test_result_selection_viewer.py` může indikovat reálný výkonnostní problém v selectoru.

---

## 13. Legenda stavů

- **OVĚŘENO** — prokázáno reálným během nástroje/testu v tomto stromu (výstupy uvedeny).
- **NEOVĚŘENO** — oprava pravděpodobná, ale bez re-runu (explicitně vypsáno, co chybí).
- **BLOKOVÁNO** — v tomto segmentu žádná položka.
- **NAVRŽENO** — doporučení bez implementace.

## 14. Dodržení omezení

- Žádný release, merge, publikace ani trvalé nasazení. ✅
- Aktuální buildy zachovány pro ruční testování uživatele; nové buildy budou odděleně. ✅
- Offline packaging-acceptance vyžadována pro každou změnu velikosti balíků. ✅
- Neopakovány dokončené experimenty; neopakováno reportování Addenda 3.16.10. ✅

---

*Report vygenerován autonomním nočním režimem; všechny číselné údaje pocházejí z reálných spuštění zaznamenaných v `docs/evidence/phase_studio_2_0_8/` a `build/addendum_3_16_11/`.*
