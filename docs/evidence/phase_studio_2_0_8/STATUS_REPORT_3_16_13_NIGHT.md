# STATUS REPORT — noc 18./19. 12. 2026 — Addendum 3.16.13, regresní opravy, buildy

- **Relace:** Hermes autonomous night run (session `20261219_002020_8d9df0bd`), platforma Telegram, model glm-5.3/einfra
- **Repozitory:** `C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental`, branch `development/2.0.8-jana-wizard`
- **Commit:** `cc6db61` (`cc6db61ed362a4c2a55244a91241f00c8eeca0b8`), předchozí HEAD `044c1ed`
- **Deadline:** 08:30 (posunuto uživatelem z 06:30) — splněno v ~02:05, vše podstatné hotovo do 01:55
- **Autor reportu:** autonomní agent; jediný model v rolích implementace i verifikace (viz „Role a metodika")
- **Stav checkpointu:** `docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json` — head `cc6db61`, onefile i onedir `stale_vs_source: false`, `release_ready: NE`, etapa A

---

## 1. Shrnutí (executive summary)

Noc navazovala na checkpoint 2026-12-18 17:15 (Addendum 3.16.10) a na direktivu integrovat Addenda 3.16.11–3.16.13 (včetně ONEFILE UI instrukcí), opravit regresní selhání a dodat funkční ONEFILE EXE. Výsledek:

1. **OVĚŘENO — Addendum 3.16.13 (UI) implementováno a odzkoušeno** — jediná processing stránka wizardu, powder sekce v procentech 0–100 %, metadata line, skrytý map_group.
2. **OVĚŘENO — všechny regresní testy zelené**: 63 passed / 2 skipped / 18 subtests / 0 failed v šesti suitách; wizard capture PASS na DPR 1.0/1.25/1.5; baseline nesoulady 18 → 0.
3. **OVĚŘENO — ONEFILE `Phase_studio.exe`** přestavěn z `cc6db61` (sha256 `181b934b…`, 82 606 719 B), `--version` exit 0, 25s runtime probe alive.
4. **OVĚŘENO — ONEDIR** přestavěn ze stejného stromu (sha256 `6e7e8cd1…`, 1005 souborů, 190,3 MB), `--version` exit 0.
5. **NÁLEZ — MAX_PATH**: ONEDIR build v repu padá, protože cílová cesta legal souboru má 261 znaků a `LongPathsEnabled=0`. Řešeno short-distpath workaroundem bez zásahu do systémové politiky; dlouhodobé varianty NAVRŽENO.
6. **Neověřeno / otevřeno**: nativní full-workflow na nových buildech (vyžaduje řízené nativní běhy dle protokolu), serverový W7 krok blokován bez HTTP artefaktů. Produkční instalace `C:/Jana2020` beze změny.

---

## 2. Východisko a cíl

| Položka | Hodnota |
|---|---|
| Checkpoint start | 2026-12-18 17:15, Addendum 3.16.10, HEAD `044c1ed` |
| Zadání | Integrovat Addenda 3.16.11–3.16.13 (vč. ONEFILE UI instrukcí), opravit regresní selhání, funkční ONEFILE EXE |
| Deadline | Původně 06:30, uživatel posunul na 08:30; po něm dokončit zbývající úkoly |
| Prostředí | Windows 11, Python 3.14.9 (H Hermes base, venv `PhaseStudio_source/.venv`), PySide6 6.12.1, PyInstaller 6.22.3, `QT_QPA_PLATFORM=offscreen`, `QT_SCALE_FACTOR=1` (1.25/1.5 u DPI testů) |
| Ochrana | Hermes gateway procesy (2× python.exe) netouchány; produkční `C:/Jana2020/SharpED/Phase_studio.exe` beze změny (sha256 `a09728a3…`) |

---

## 3. Implementace Addenda 3.16.13 (UI)

### 3.1 Wizard — jediná processing stránka
- Dominantní **processing panel** (světle-modrý) + **metadata line vstupu** (název, dimenze, spacegroup, složení) na jediné stránce; potvrzeno vizuální kontrolou screenshotu `31613-powder-expanded.png`.
- **`map_group` demotován** pod processing panel a **defaultně skrytý** v Superflip + SharpED workflow (`setVisible(False)` v `jana_superflip.py`); asertováno v capture skriptu.
- `execution_summary` a `advanced_heading` **odstraněny** (redundantní); UI zjednodušeno na jedinou `page2`. Potvrzeno: `page1` nebyl v 2.0.8 omylem ztracen, jde o cílenou strukturu (dřívější hypotéza z diagnostiky vyvrácena).

### 3.2 Powder intensity repartitioning
- Sbalitelná sekce (QCheckBox + QSlider + QSpinBox); **map contribution 0–100 %** místo poměru 0–1.
- **Obousměrný sync** `powder_mix_spin ↔ powder_mix_slider`; **backend konverze /100** při čtení do vědecké pipeline.
- `powder_note` změněn z dynamického varování na **statický krátký popis sekce** (dynamické varování zůstává v `powder_availability_note` — nic se neztratilo).
- Katalogový status sjednocen do **jednoho formátovaného řádku s tooltipem**.

### 3.3 Wizard capture suite (`packaging/tools/capture_wizard_updates_205.py`)
- Přepsána pro 2.0.8 strukturu: `pump_models(w)` (asynchronní vyprázdnění modelové cache před `Run`), stub `_ensure_workflow_requirements`, klik na primární tlačítko.
- **Up-to-date logika**: pro vývojovou verzi `2.0.8-development` (prerelease) očekává notice `'Development version installed'`; pro "up-to-date" případ použit starší stabilní release (is_newer jinak vyhodnotí stejnou stabilní verzi jako update).
- Odstraněna reference na neexistující `summary_wide_minimum_width` (příčina nočních selhání 00:32–00:38).
- **DPI testy**: PASS při `QT_SCALE_FACTOR` 1.0 / 1.25 / 1.5 (`wizard_scale1.log`, `wizard_scale_1.25.log`, `wizard_scale_1.5.log`).

### 3.4 Vizuální kontrola powder UI (`packaging/tools/capture_powder_ui_31613.py`)
- Nový skript: asertuje kolaps/expand sekce, % slider (0–100), metadata line, backend konverzi; screenshoty `31613-powder-collapsed.png` / `31613-powder-expanded.png` (vizuálně zkontrolováno — světle-modrý panel, metadata line, slider %).
- Výstup: `PASS 3.16.13 powder UI: collapse, percent slider, metadata line, backend conversion`.

---

## 4. Regresní opravy — detail

### 4.1 `tests/test_map_feedback_applicability.py`
- `labelForField` odkazoval na neexistující `powder_form` → opraveno na `powder_parameters_layout`.
- Kontrakt `powder_note`: po odškrtnutí checkboxu zůstává statický popis viditelný v rámci skupiny; skrytá má být parametrická oblast (`assertFalse(w.powder_parameters.isVisibleTo(w.dialog))`). Test aktualizován na sémantiku 3.16.13.

### 4.2 `tests/test_split_distribution.py` — architektura whitelistu
Diagnostika (nástroje v `build/addendum_3_16_13/`, viz sekce 8):
- `collect_baseline_mismatches.py` — sběr všech nesouladných `assertEqual`: **18 mismatchů**.
- `classify_mismatches.py` — určení, zda je rozdíl v pracovním stromu, nebo až v HEAD.
- `dump_function_diffs.py` — diffy funkcí vůči v2.0.3 (`function_diffs.txt`, 245 řádků).
- `verify_5bda1dc_pins.py` + jednorázový AST check proti revizi `782059d` — ověření, že reviewed bodies jsou skutečně totožné s revizemi.

Opravy:
1. **Přesun exkluzí Addenda 3.16.12 ze špatného místa** — `edma_asu_composition_from_cif`, `parse_composition_counts`, `jana_model_composition`, `format_validation_log_line` žijí v `app.py`, ale byly uvedeny pod `jana_superflip.py` guardem → přesunuty do `app.py` bloku.
2. **Pinning reviewed bodies** na revize `5bda1dc` a `782059d` (explicitní komentáře s odůvodněním).
3. **Whitelist dokumentovaných změn** s citací pinujících suit:
   - memoisation wrapper (`edma_asu_composition_from_cif`, `clean_element_symbol`),
   - Fractional counts + rescale (`parse_composition_counts` — 20+10+8 kontrol v `test_208_*`),
   - m40 occupancy normalizace (`jana_model_composition`),
   - terminologie „Round"/„Cycle" (`format_validation_log_line`),
   - long-path handoff snapshot helpers (`_next_handoff_snapshot_dir`, `_write_handoff_snapshot` — `test_handoff_long_path_208`, `test_handoff_regressions_207`),
   - XPLOR fast path (`read_xplor_map` — `test_xplor_fast_paths.py`),
   - QSlider import surface (`_qt_imports`).
4. Výsledek: `collect_baseline_mismatches.py` → **MISMATCHES: 0**; plná sada `test_split_distribution.py` → **20 passed**.

---

## 5. Buildy a verifikace

### 5.1 ONEFILE `Phase_studio.exe`
- Spec: `_test_jana_onefile.spec` (developer_build + onefile_build; test-only verze resource s numerickým PE tuplem z 2.0.8).
- Build: `pyinstaller --clean --noconfirm --distpath dist _test_jana_onefile.spec` → **exit 0** (`build/addendum_3_16_13/onefile_build.log`).
- Artefakt: 82 606 719 B, sha256 `181b934bc92e2993f154c99559ba2b1f493075bf674ac6969be6928c90785a04`.
- Smoke: `--version` → `2.0.8-development`, exit 0.
- Runtime probe (`run_onefile_probe2.py`, JSON `onefile_runtime_probe.json`): spuštění s reálným powder inflip offscreen, **alive_after_25s: true**, bez pádu, proces tree korektně ukončen, bez leftovers.
- Kanonická kopie: `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development-onefile/Phase_studio.exe` (sha totožný).

### 5.2 ONEDIR
- Spec: `_test_jana_developer.spec`.
- **Pokus 1 selhal** (exit 1): `FileNotFoundError` při `shutil.copyfile` na `…\_internal\PhaseStudioLegal\dependencies\PySide6-Addons\pyside6_addons-6.12.1.dist-info\licenses\LicenseRef-Qt-Commercial.txt`.
- **Diagnóza (OVĚŘENO):**
  - cílová cesta = **261 znaků** (měřeno `wc -c`),
  - `LongPathsEnabled` = **0** (PowerShell `Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem`),
  - zdrojový soubor ve venv EXISTUJE → jde o destination-side MAX_PATH (260), ne o chybějící vstup,
  - ONEFILE projde, protože legal soubory balí do archivu (žádné dlouhé cesty na disk).
- **Workaround (aplikován, bez změny systémové politiky):** build na krátký `--distpath C:/Users/GolemDev/PhaseStudio-builds/_onedir_build` (nejdelší cílová cesta ≈ 220 znaků) → **exit 0**.
- Artefakt: `Phase_studio.exe` 12 215 681 B, sha256 `6e7e8cd17760a52ac198ad4d39f71b03b2e506f273edeb713f7ff44f3207ddea`; strom **1005 souborů, 190,3 MB, nejdelší cesta 208 znaků**.
- Smoke: `--version` → `2.0.8-development`, exit 0 (testováno po kopii na kanonické místo).
- Kanonická kopie: `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development/` (stará obsazena záložně přes `.old` swap, potvrzeno `--version`, záloha smazána).
- **NAVRŽENO (long-term, NEaplikováno):** (a) `LongPathsEnabled=1` (admin, celý stroj — jen se souhlasem), (b) zkrátit legal layout v `packaging/pyinstaller/legal.py` (vypustit `<name>-<version>.dist-info` segment), (c) zachovat short-distpath flow v build skriptu.

### 5.3 Závěrečná verifikace
- Dávka 6 suit (offscreen, DPR 1.0): `test_map_feedback_applicability`, `test_208_p0_functional_gates`, `test_split_distribution`, `test_wizard_updates_acceptance`, `test_gui_finish_207`, `test_jana_completion`.
- **Výsledek 1:** 63 passed / 2 skipped / 18 subtests, 387,80 s, exit 0 (`final_verification.log`).
- **Výsledek 2 (nezávislý rerun s `-rs`):** 63 passed / 2 skipped / 18 subtests, 389,61 s, exit 0.
- **Skip důvody (podmíněné prostředím, nikoli selhání):**
  - `tests/test_map_feedback_applicability.py:638` — opt-in reálný projekt,
  - `tests/test_gui_finish_207.py:213` — Saved Ochlor authority není přítomna.

---

## 6. Nálezy a poznatky mimo zadání

1. **MAX_PATH u ONEDIR buildu** — viz 5.2; plná dokumentace `docs/evidence/phase_studio_2_0_8/ONEDIR_MAX_PATH_20261219.md`. Pozn.: předchozí ONEDIR build (2026-12-18 04:12) v `dist/` byl COLLECTem smazán (`_make_clean_directory`) — byl stejně stale; kanonická kopie z 18. 12. zůstala a byla nahrazena novým buildem.
2. **SIGSEGV (exit 139) po doběhnutí pytestu** — Qt/PySide6 teardown šum PŘE výsledky (faulthandler „Windows fatal exception: access violation" během GC po dokončení). Neovlivňuje platnost výsledků; monitorováno, nebráno jako selhání. Historický výskyt v nočním jobu `proc_a52cf83e4dd6` (00:38).
3. **Opožděné notifikace pre-fix jobů** — tři background joby spuštěné 00:32–00:38 (před dokončením oprav) doběhly s exit 1/139; jejich watch-pattern notifikace dorazily až po 02:05. Po přímém rerunu konkrétních testů (01:47: `test_wizard_update_acceptance_three_dpi_scales` → 1 passed, 7,04 s) potvrzeno, že jde o historii, ne aktuální regresi. `wizard_repro.log` přepsán PASS výsledkem a archivován jako `wizard_repro_after_fix.log`.
4. **`build/` a `docs/evidence/` jsou mimo git** (konvence) — trvalá evidence kopírována do `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/`.

---

## 7. Git a projektová evidence

- **Commit `cc6db61`** — „2.0.8 Addendum 3.16.13: wizard processing page, powder percent slider, regression whitelist repair" (plná zpráva obsahuje rozpad UI/testů/verifikace). Pracovní strom po commitu čistý (mimo ignorované/ad hoc nesledované soubory).
- **Checkpoint** `docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json`: `head: cc6db61`, `last_verified_at: 2026-12-19T01:55:00+01:00`, obě sestavení `stale_vs_source: false` s sha256/bytes/built_from_commit/smoke/probe záznamy, `new_since_previous_morning_report` rozšířeno, evidence seznam doplněn.
- **Morning report preview** `docs/evidence/PROJECT_B_MORNING_REPORT_PREVIEW.md`: přepsán na stav cc6db61 (buildy, evidence, otevřená P0, „explicitně netvrdit" zachováno).
- **Fronta** `docs/evidence/ADDENDUM_3_16_7_QUEUE.md`: položka „Po relevantních opravách buildy ze stejného stromu a kompletní build/runtime manifest" **uzavřena DONE** (ONEFILE+ONEDIR z cc6db61, workaround MAX_PATH citován).

---

## 8. Ověřovací matice

| # | Co | Jak | Výsledek | Evidence |
|---|---|---|---|---|
| 1 | Baseline nesoulady | `collect_baseline_mismatches.py` | 18 → **0** | `build/addendum_3_16_13/mismatch_list2.txt` |
| 2 | Reviewed body piny | `verify_5bda1dc_pins.py` + AST check vs `782059d` | shoda (žádný výstup = PASS) | session log |
| 3 | Wizard capture | `capture_wizard_updates_205.py`, DPR 1.0/1.25/1.5 | **PASS ×3** | `wizard_scale1.log`, `wizard_scale_1.25.log`, `wizard_scale_1.5.log` |
| 4 | Powder UI | `capture_powder_ui_31613.py` | **PASS** | `powder_ui_check.log`, 2× PNG |
| 5 | Powder UI vizuálně | `vision_analyze` screenshot | potvrzen layout | `31613-powder-expanded.png` |
| 6 | Finální dávka 6 suit | pytest offscreen | **63/2/18, exit 0** | `final_verification.log` |
| 7 | Dávka rerun (`-rs`) | pytest offscreen | **63/2/18, exit 0** | session log (proc_0c63dde8ea26) |
| 8 | Wizard test izolovaně | pytest jednoho node | **1 passed, 7,04 s** | `wizard_repro_after_fix.log` |
| 9 | ONEFILE build | PyInstaller | **exit 0** | `onefile_build.log` |
| 10 | ONEFILE `--version` | přímé spuštění | **exit 0**, `2.0.8-development` | session log |
| 11 | ONEFILE runtime | 25s probe s inflip | **alive, žádný pád** | `onefile_runtime_probe.json` |
| 12 | ONEFILE kanonicky | sha256 po kopii | **shodný** `181b934b…` | PhaseStudio-builds |
| 13 | ONEDIR build (short path) | PyInstaller | **exit 0** | `onedir_build2.log` |
| 14 | ONEDIR `--version` | přímé spuštění (i po kopii) | **exit 0** | session log |
| 15 | MAX_PATH diagnóza | `wc -c` + registr + existence zdroje | 261 znaků, `LongPathsEnabled=0`, zdroj existuje | `ONEDIR_MAX_PATH_20261219.md` |
| 16 | Produkce beze změny | kontrola | sha `a09728a3…` ANO | checkpoint |

---

## 9. Role a metodika

- **Jediný model** (glm-5.3 přes einfra) vykonával implementaci, diagnostiku i verifikaci; delegace na jiné modely/codery nebyla použita (účelnost — soudržnost nočního runu a rychlá iterace fix→test).
- Metodika: RED→GREEN pro každou opravu (nejprve sběrač selhání, poté fix, poté izolovaný rerun, nakonec plná dávka); AST-level verifikace pinů proti git revizím; důkazy vždy na disk do `build/addendum_3_16_13/`, trvalé kopie do `docs/evidence/`.
- Diagnostické nástroje vytvořené této noci: `collect_baseline_mismatches.py`, `classify_mismatches.py`, `dump_function_diffs.py`, `verify_5bda1dc_pins.py`, `run_onefile_probe2.py`, `capture_powder_ui_31613.py`.

---

## 10. Časová osa (vybrané milníky)

| Čas | Událost |
|---|---|
| 00:32–00:38 | Pre-fix background joby (pozdější opožděné notifikace) |
| 01:05 | Konečný stav `capture_wizard_updates_205.py`; wizard scale 1.0 PASS |
| 01:08 | Sběr baseline nesouladů: 18 |
| 01:19–01:30 | Finální verifikační dávka 6 suit: 63/2/18, exit 0 |
| 01:21–01:22 | ONEFILE build exit 0 |
| 01:26 | ONEFILE runtime probe (alive 25 s) |
| 01:30 | ONEFILE zkopírován do PhaseStudio-builds |
| 01:32–01:33 | ONEDIR pokus 1 — selhání MAX_PATH |
| 01:35–01:36 | ONEDIR rebuild na krátké cestě — exit 0 |
| 01:38–01:44 | ONEDIR kopie na kanonické místo + `--version` PASS |
| ~01:45 | Commit `cc6db61` |
| 01:47 | Izolovaný rerun wizard testu: PASS (vyvrácení staré notifikace) |
| 01:48 | Rerun dávky s `-rs`: 63/2/18 + skip důvody |
| 01:55 | Checkpoint `last_verified_at`; morning report aktualizován |
| ~02:05 | Hlášení uživateli — vše podstatné hotovo (deadline 08:30) |

---

## 11. Neověřeno / blokováno / otevřené

**NEOVĚŘENO:**
- Nativní full-workflow (mono + powder multi-cycle) na nových ONEFILE/ONEDIR buildech — vyžaduje řízené nativní běhy dle swap protokolu; offscreen controlled fixtures (scientific_run=false) nejsou důkazem.
- Cold/warm startup, RAM/TEMP režie, Unicode TEMP lifecycle — měřitelné, ale nebyly součástí nočního rozsahu.

**BLOKOVÁNO:**
- W7 server-interní krok (preprocessing vs SEED inference) — bez uložených HTTP body a mezitensorů; příčinu nelze určit (a nesmí se vymýšlet).

**Otevřené (z fronty, mimo noční rozsah):**
- Stop/Start-after-round kontrakt v novém kontrolovaném běhu.
- Širší fault-injection/rollback matice (cílený Windows lock rollback PASS zůstává).
- Po vědeckém a nativním uzavření: final build, source diff, release readiness.

**Explicitně netvrdit:**
- Symetrie Pnma není opravena ani prokázaně lokalizována.
- Repartitioning PASS není důkaz vědecké kvality symetrizovaného vstupu.
- Release ani trvalé nasazení nebyly provedeny.

---

## 12. Rejstřík evidence (trvalé kopie)

- `docs/evidence/phase_studio_2_0_8/addendum_3_16_13/` — `final_verification.log`, `onefile_build.log`, `onefile_runtime_probe.json`, `powder_ui_check.log`, `wizard_scale1.log`, `wizard_scale_1.25.log`, `wizard_scale_1.5.log`, `wizard_repro_after_fix.log`, `onedir_build2.log`, `31613-powder-collapsed.png`, `31613-powder-expanded.png`
- `docs/evidence/phase_studio_2_0_8/ONEDIR_MAX_PATH_20261219.md`
- `docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json` (head cc6db61)
- `docs/evidence/PROJECT_B_MORNING_REPORT_PREVIEW.md`
- `docs/evidence/ADDENDUM_3_16_7_QUEUE.md` (položka buildy = DONE)
- Repo: commit `cc6db61` (zdrojové soubory, testy, `packaging/tools/capture_powder_ui_31613.py`)
- Staging: `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development-onefile/Phase_studio.exe` (sha `181b934b…`), `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development/` (exe sha `6e7e8cd1…`)
