# Project B — aktuální reportovací vstup

- Poslední ověření: 2026-12-19T17:55:00+01:00
- Stale: NE
- Etapa: A; release ready: NE
- Branch/HEAD: development/2.0.8-jana-wizard / cc6db61
- Direktiva: `C:/Users/GolemDev/AppData/Local/hermes/cache/documents/native-inputs/61e99c604277549701a14fe41b9f19836e70023ce5f7d211af41585ef4496dfc/doc_bdeac44a8a1a_ADDENDUM_3_16_15_ASTRA_UI_EDMA_ONEFILE.md`
  SHA-256: `61e99c604277549701a14fe41b9f19836e70023ce5f7d211af41585ef4496dfc`
- Fronta: `docs/evidence/ADDENDUM_3_16_7_QUEUE.md`

## Nově od předchozího ranního reportu
- Addendum 3.16.15 (uzivatel 19.12. ~11:00): uzavreni UI 3.16.14 i EDMA opravy ODMITNUTO na zaklade skutecneho rucniho testovani. Nove P0: Astra konzultace, EDMA one-atom-per-element pricina, UI/UX rework Jana oken, identita skutecne beziciho EXE + novy ONEFILE, nativni dokaz.
- Astra 6.3 konzultace: sanitizovany vstup ASTRA_CONSULTATION_INPUT.md (~10k znaku, bez klicu); gpt-6-astra spustena 11:34 (hermes --safe-mode); vystup BT (JSON out + err 0 B po 40+ min).
- EDMA pricina one-atom-per-element NALEZENA a OPRAVENA: integerize_composition_for_edma fabrikovala count=1 pro kazdy element bare setu; run_0005 'I Br Zn N C' -> 'I1 Br1 Zn1 N1 C1' -> numberofatoms composition uzavrel typing na 1 sit/element. Nove: edma_composition_intel vraci (int_text, bare_pool, notes); cisty elementovy set -> zadna fabrikace, composition <prvky> jen pro m40 export, numberofatoms vynechano; formule s explicitnimi pocty nezmenena (trailing bare = 1 hlasite v note).
- Nativni before/after dukaz (EDMA.exe sha256 ea648b36..., mapa 1549066/branch_B b1f2ed71...): BEFORE fabricated 'C1 H1 N1 O1 S1'+numberofatoms composition -> m40 = 1 atom; AFTER bare 'C H N O S' bez numberofatoms -> 37 typovanych situ (20 S/12 C/3 O/2 N), S1 sedi na referenci. Dokumentace: docs/evidence/EDMA_NATIVE_PROOF_RUN0005_FIX.md + build/addendum_3_16_15/edma_native_proof/.
- EDMA kontrakt nativne overen: composition je compulsory pro m40forjana (bez nej tiche selhani exit 0); EDMA prijima elementovy set bez poctu; numberofatoms composition bez poctu = pricina kolapsu.
- UI label honesty (3.16.15 sek.3.6): ReviewPanel.composition_counts_known flag (backend._last_edma_composition_counts_known z ref_ctx), 'Detected ASU sites (EDMA proposal)' kdyz pocty nejsou zname; 25 testu autosolve_window/result_selection PASS.
- Regrese EDMA: test_208_edma_fractional_composition 23 passed (novy bare-set test, bare-pool test, writer routing test m40/ne-m40); review_edma+execution_redesign+wizard_navigation+final_wizard_release 23 passed.
- Build-ID identita: phase_studio/build_identity.py (commit+dirty+variant); About dialog label, --version CLI (jana_superflip, standalone), run log; superflip.spec pise _build_meta.py pri buildu; 2.0.8 display nezmenen.
- Uzivatelovo bezici EXE: VYRESENO (viz docs/evidence/EXE_IDENTITY_3_16_15.md). Jana wizard (Jana2020.exe obsahuje launch path) spousti C:/Jana2020/SharpED/Phase_studio.exe = produk ONEDIR launcher 12 200 101 B, sha256 a09728a3..., postaven 2026-12-16 20:03, --version 2.0.8-development. Tento build PREDECUJE vsem zmenam 3.16.13-3.16.15 (jednotna processing stranka, EDMA opravy, Build-ID) - vysvetluje rozpor uzivatelova rucniho testovani vs zdroj. ONEFILE 78 267 671 B (c74a9d17) na disku NEEXISTUJE (nahrazen rebuildem 3.16.13).
- DRUHA EDMA pricina NALEZENA a OPRAVENA (stage-level proof): nativni EDMA pri bare setu zapise m40 hlavicku z kompozicni interpretace (1) ale do tela VSECHNY typovane maxima (52 na mape 1549066/branch_B). parse_edma_jana_m40_sites bral hlavicku jako pocet -> CIF model zkracen na 1 ATOM (druha cast one-atom symptomu). Fix: parser cte vsechny site radky (hlavicka jen dolni mez, body<header -> RuntimeError nezmenen); nova normalize_edma_m40_header opravi hlavicku na skutecny pocet radku (radky byte-for-byte nedotceny) pro Jana interchange konzistenci.
- Stage-level nativni dukaz produkcnim kodem (run_edma_on_xplor, ne rucni .inp): bare 'I Br Zn N C' -> .inp bez numberofatoms; nativni EDMA 52 typu (Br19 Zn23 I3 N3 C4); m40 header corrected 1->52; CIF 52 situ (pred opravou 1); site_counts.json cif=raw=jana_m40=52. STAGE-LEVEL NATIVE PROOF PASS. Dukaz: build/addendum_3_16_15/edma_native_proof/.
- Regrese obech EDMA oprav: 38 passed (fractional_composition, cif_m40_parity, edma_threshold, review_edma, structure_check); nove testy m40 header underdeclare + normalize.
- Plna pytest sada po opravach restartovana 12:13 (puvodni 11:24 beh selhal na presmerovani - adresar neexistoval; beh 10:25 dava 16 failed/1185 passed ale behel behem patchovani -> nespolehlivy).
- Astra endpoint test: PROBE (trivialni prompt, gpt-6-astra) bez odpovedi 4 min; 10-minutovy probe bez na pozadi. Hlavni konzultace (pid 9868/11400/1424, 55+ min, 0.7 s CPU) ceka na siti.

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
- `docs/evidence/EDMA_NATIVE_PROOF_RUN0005_FIX.md`
- `build/addendum_3_16_15/edma_native_proof/PROOF_INPUT_SHA256.txt`
- `docs/evidence/EDMA_COMPOSITION_TRACE_RUN0005.md`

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
- Astra 6.3 konzultace vystup (behici, JSON out 0 B po 40+ min); UI/EDMA/functional verdikty cekaji.
- UI/UX rework Jana oken podle 3.16.15 sek.4 (wizard konfiguracni, execution window state terminology, rounds note tooltip, catalogue wrapping, error dialog, result selection) - ceka na Astra verdikt (a)+(f).
- Identita skutecne beziciho EXE uzivatele (78 267 671 B nenalezen; Jana wizard launch path neoveren) + novy ONEFILE po vsech opravach.
- Nativni end-to-end dokaz po UI opravach (ne synteticke screenshoty).
- Symetrie: prvni overeny break upload -> SharpED server_result; interni serverovy krok BLOKOVANO bez ulozeneho HTTP body.
- Nativni mono a powder multi-cycle v aktualnim ONEFILE i ONEDIR, stabilni celkove round ID, reference quality a starsi-round handoff.
- Stop/Start-after-round a fault-injection/rollback v kontrolovanem novem behu.
- Dlouha cesta a Unicode lifecycle, timeout/invalid-input acceptance.
- Po vedecem a nativnim uzavreni teprve novy final build, source diff a release readiness.

## Explicitně netvrdit
- UI vzhledove zavery 3.16.14 NEJSOU uzavrene; uzivatel je odmitl.
- EDMA oprava je overena na mape 1549066 + unit testy; aplikace na realny projekt VE047/run_0005 neni overena (artefakty nejsou na tomto PC).
- Astra konzultace jeste nema vystup; zadne jeji verdikty nejsou znamy.
- Nove ONEFILE nebylo postaveno (cekaji UI opravy).
- Release ani trvale nasazeni nebyly provedeny.

## Doplněk ranní kontroly — 2026-12-20 06:31 CET

### Kontrola vstupů a konzistence
- **OVĚŘENO:** Checkpoint obsahuje všechna povinná pole `last_verified_at`, `stale`, `new_since_previous_morning_report`, `open_p0` a `builds` s očekávanými typy. Hodnota posledního ověření je `2026-12-19T17:55:00+01:00`; deklarovaný příznak je `stale=false`.
- **STALE/BLOKOVÁNO — konzistence vstupů:** Přes `stale=false` je aktuální checkpoint vnitřně rozporný. Hlavní `head=cc6db61` předchází `ad1e229` v `novy_onefile_3_16_15` a `c2cdf9c` v `addendum_3_16_17`. Starší `open_p0`/`explicitly_not_claimed` tvrdí, že Astra nemá výstup, launch path není ověřen a nový ONEFILE nebyl postaven; novější sekce stejného checkpointu uvádějí opak s důkazy. Tyto starší řádky proto nejsou použity jako aktuální stav a žádný další pokrok se z nich neodvozuje.
- **OVĚŘENO:** Addendum 3.16.8 je historický checkpoint z 2026-12-18; jeho staré build hashe nejsou aktuální build manifest. Persistentní fronta byla naposledy aktualizována 2026-12-18 09:33.
- **OVĚŘENO:** Renderer skončil exit 0 (`input_sha256=e09fdd81…1550`, `open_p0=9`). SHA-256 checkpointu, fronty i Addenda 3.16.8 před i po renderu zůstaly shodné; renderer změnil pouze tento vlastní report.

### Skutečně nové ověřené výsledky od předchozího ranního reportu
- **OVĚŘENO dle nových důkazů v checkpointu:** Byly nalezeny a opraveny dvě EDMA příčiny jednoatomového symptomu: fabrikace `count=1` pro holý elementový set a použití podhodnocené m40 hlavičky jako počtu řádků. Nativní stage-level důkaz produkčním `run_edma_on_xplor` na mapě 1549066/branch_B dal 52 typovaných sitů (`Br19 Zn23 I3 N3 C4`), opravu hlavičky `1→52` a CIF se 52 sity místo 1. Cílená regrese obou oprav: 38 passed.
- **OVĚŘENO dle checkpointu:** Samostatný nativní before/after důkaz na jiné kompozici dal po přechodu na holý set bez `numberofatoms composition` 37 typovaných sitů; S1 odpovídá referenci. Toto je důkaz na uvedených mapách, nikoli vědecké uzavření EDMA pro reálný projekt VE047/run_0005.
- **OVĚŘENO:** Identita uživatelova EXE byla v nové evidenci vyřešena jako produkční ONEDIR launcher `C:/Jana2020/SharpED/Phase_studio.exe`; skutečný soubor má stále SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`.
- **OVĚŘENO:** Novější ONEFILE `ad1e229` z 2026-12-19 17:42 existuje a jeho skutečný SHA-256 souhlasí s checkpointem. Checkpoint pro něj uvádí startup/runtime acceptance a plnou regresi **1207 passed / 0 failed / 23 skipped**. Nativní plná workflow tím není ověřena.
- **OVĚŘENO dle novější sekce Addendum 3.16.17:** Doložena je Astra UI konzultace (`docs/evidence/addendum_3_16_17/ASTRA_UI_CONSULTATION.md`), forenzní EDMA audit, další UI opravy, `ui_focus_checks 59/59` a `gui_polish_acceptance passed=True`. Starší řádky o stále prázdném Astra výstupu jsou tedy STALE.

### Aktuální otevřené P0 a blokace
- **BLOKOVÁNO:** Reálný případ Fujita-B18/VE047 — chybí `.inflip`, run adresář s `log.txt` a Jana projekt; bez nich nelze ověřit skutečnou EDMA kompozici ani identitu buildu z run logu.
- **BLOKOVÁNO:** Interní serverový symmetry-break upload → SharpED `server_result`; chybí uložené HTTP body a serverové mezitensory. Hlavní symmetry FAIL zůstává otevřený.
- **NEOVĚŘENO:** Nativní end-to-end důkaz po UI opravách; sériový mono i powder multi-cycle, reference quality, stabilní round ID a starší-round handoff v aktuálních distribucích.
- **NEOVĚŘENO:** Stop/Start-after-round, širší fault-injection/rollback, Unicode lifecycle, timeout/invalid-input acceptance.
- **OTEVŘENO:** Zbylé UI/UX úpravy podle Astra (execution window, Result Selection, About/dialogy, powder readiness), potom teprve finální ONEFILE, plná regrese, source diff a případné release-readiness posouzení.

### Doplnění buildů a produkce — skutečné soubory a SHA-256
- **ONEFILE v `builds` (starší, `stale_vs_source=true`):** `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development-onefile/Phase_studio.exe`; SHA-256 `181b934bc92e2993f154c99559ba2b1f493075bf674ac6969be6928c90785a04`; nativní plná workflow **NEOVĚŘENO**.
- **Novější ONEFILE 3.16.15:** `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-onefile-2.0.8-20261219-1742-ad1e229/Phase_studio.exe`; SHA-256 `b1fc88fbb23fe8f6d2544c3032f5fe4c03a6c17f4fb110fe1e6da26064d3150e`; nativní plná workflow **NEOVĚŘENO**. Není to finální build po všech otevřených UI opravách.
- **ONEDIR (`stale_vs_source=true`):** `C:/Users/GolemDev/PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development/Phase_studio.exe`; SHA-256 `6e7e8cd17760a52ac198ad4d39f71b03b2e506f273edeb713f7ff44f3207ddea`; nativní plná workflow **NEOVĚŘENO**.
- **Produkce:** `C:/Jana2020/SharpED/Phase_studio.exe`; SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`; beze změny, nativní plná workflow **NEOVĚŘENO** v aktuálních vstupech.
- Všechny čtyři uvedené soubory byly v tomto běhu pouze přečteny; jejich skutečné SHA-256 odpovídají checkpointu.

### První tři realizovatelné otevřené úlohy z persistentní fronty
1. **P0-A:** Samostatný kontrakt Stop/Start-after-round v novém kontrolovaném běhu.
2. **P0-B:** Porovnat dostupné 2.0.7 artefakty a další vhodné případy bez změny frozen kalibrací.
3. **P0-D:** Sériově reálný mono i powder workflow v aktuálním ONEFILE/ONEDIR: více kol, repartitioning, starší kolo, threshold a handoff.

Blokované rozlišení serverového preprocessing/SEED inference není zařazeno mezi realizovatelné úlohy; chybí uložené HTTP body a serverové mezitensory.

### Read-only kontrola hostu — 2026-12-20 06:31 CET
- **OVĚŘENO:** Běží `Phase_studio.exe` PID 1244 z `C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental/dist/Phase_studio.exe`; proces nebyl spuštěn, ukončen ani jinak změněn.
- **OVĚŘENO:** Běží dva `python.exe` procesy (PID 12644 a 11468), oba z Hermes tool runtime. `platon`, `olex2` ani `shelxl` nebyly v systémovém výpisu nalezeny.
- **OVĚŘENO:** RAM celkem 6 971 MiB (6,81 GiB), dostupná 2 658 MiB (2,60 GiB), využitá přibližně 4 313 MiB.

Dílčí testy, nativní EDMA stage-level PASS, UI acceptance a startup/runtime acceptance **nejsou release readiness ani vědecké uzavření**.
