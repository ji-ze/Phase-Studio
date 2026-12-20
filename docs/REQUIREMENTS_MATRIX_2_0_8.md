# Phase Studio 2.0.8 — acceptance matrix a fix ledger (Addenda 3.15.7–3.16.19)

Aktualizace: 2026-12-20 · Větev: `development/2.0.8-jana-wizard` · HEAD: `b0fd7fa`
Stav: development review — NENÍ release.

Legenda stavů: **IMPLEMENTED** kód přítomen; **VERIFIED** doloženo testem nebo
reprodukovatelným důkazem; **PARTIAL** částečně; **NOT_IMPLEMENTED** chybí;
**BLOCKED** blokováno externí podmínkou.

## Addendum 3.16.19 §5 — aktuální acceptance a build identity

Následující tabulky jsou aktuální persistentní stav. Starší níže uvedené matice a
ledger záznamy zůstávají historickými důkazy; nepřebíjejí tyto aktuální identity.

| Build / artefakt | Cesta | SHA-256 | Velikost | Acceptance |
|---|---|---|---:|---|
| FINAL standard Jana ONEFILE (rebuilt ze 4fea282) | `dist/Phase_studio.exe` | `b3d8ce124cf65e1e9860bbb528da3d11dac2dc008adcbc5df18fa058252041e5` | 78,476,806 B | **VERIFIED (reference build):** nativní smoke (wizard, přihlášení, Round 1/5); nativní vědecká acceptance w7_PbSO4 (5/5 kol, handoff, cancel) proběhla na morning buildu 9c5c83 (stejný zdroj) |
| FINAL QtGL ONEFILE (rebuilt ze 4fea282) — PREFERRED | `dist_qtgl/Phase_studio.exe` | `61e44f05ac8133c7dd452f6faab332846f247e74df0e7c2e6ec1cacaf451a30b` | 64,693,627 B | **VERIFIED (direct launch):** w1_Zn 5/5 kol → handoff → čistý close; w7_PbSO4 5/5 kol → Result Selector |
| ORIGINAL production ONEDIR launcher | `C:/Jana2020/SharpED/Phase_studio.exe` + `_internal` | `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac` | 12,200,101 B | **VERIFIED:** restored 2026-12-20, manifest 1006/1006 souborů OK |

Oba final buildy vznikly 2026-12-20 13:31 ze stromu `4fea282` (včetně P0-2 preflight);
standardní používá entry point `jana_superflip.py` a spec
`packaging/pyinstaller/PhaseStudioJanaOnefile.spec`. Morning buildy
`9c5c8352` (91,062,454 B) a `73d49ea6` (77,347,439 B) jsou SUPERSEDED
(předcházely P0-1/P0-2; anomálně obsahovaly starý podepsaný
PhaseStudioUpdater.exe 12.77 MB proti spec). Dodej: adresář doručení
`PhaseStudio-onefile-2.0.8-20261220-1325-73d49ea6` je pojmenovaný podle
morning QtGL hashe — pojmenování je historické, obsah je final
(b3d8ce… / 61e44f…, viz `BUILD_MANIFEST.json` uvnitř). Hash `a09728…`
patří výhradně původnímu 12,200,101 B ONEDIR launcheru, nikoli žádnému ONEFILE.

### Updater — přesný dopad odstranění z QtGL ONEFILE (P1, user 3.16.19-final)

- **Fakt:** QtGL build (61e44f…, 64,693,627 B) je postaven z test-only specu
  `_test_jana_onefile.spec`, který nebalí `phase_studio/updater/PhaseStudioUpdater.exe`
  (ověřeno: 0 výskytů v Analysis-00.toc; standardní build jej obsahuje).
  Rozdíl 78,476,806 − 64,693,627 B ≈ 13.78 MB odpovídá především tomuto odstranění
  (dll/pyd sady obou buildů jsou téměř totožné: 216 vs 218 souborů).
- **Dopad za běhu:** `installation()` v `update_runtime.py` vyžaduje platné
  `distribution.json` + helper `PhaseStudioUpdater.exe` se SHA-256 shodou; bez
  updateru vyhodí `UpdateVerificationError` („no valid updater ownership
  metadata — use the one-time manual migration“) → **automatické self-update je
  v QtGL buildu neaktivní**. Zůstává: kontrola dostupnosti nové verze
  (`public_installation_status` → fetch_offer) a **manuální stažení** — degradace
  je bezpečná (graceful), aplikace funguje normálně.
- **Dopad na bezpečnost aktualizací:** ŽÁDNÝ. Bezpečnostní model aktualizací
  (podepsaný `release-manifest.sig` proti TRUSTED_KEYS, SHA-256 kontrola
  helperu v `distribution.json`, HTTPS GitHub API, striktní validace assetů
  — přesně 6 očekávaných souborů, prefixy URL, limity velikosti) zůstává v
  kódu i v distribution buildech nedotčen. QtGL build se aktualizačního kanálu
  prostě neúčastní — není co zabezpečit.
- **Rozlišení variant (user):**
  1. *Samostatný vývojový EXE pro ruční distribuci* = QtGL ONEFILE 61e44f…
     (64.69 MB). Bez automatických aktualizací — přijatelné pro ruční
     distribuci; uživatel nahrazuje soubor ručně, kontrola verze jej upozorní.
  2. *Finální distribuční varianta* = standard Jana ONEFILE b3d8ce… (78.48 MB,
     `PhaseStudioJanaOnefile.spec` s reálným updaterem) nebo produkční ONEDIR
     a09728… (launcher 12.2 MB + `_internal`) — s plně funkčním zabezpečeným
     aktualizačním řetězcem. **Nic z bezpečnostních funkcí aktualizací nebylo
     kvůli velikosti odstraněno** — odlehčená varianta je jen vývojová/direct
     launch cesta, nikoli distribuční.

### Regrese 2026-12-20

| Běh | Stav | Výsledek / log |
|---|---|---|
| Finální plná sada (nové commity) | **VERIFIED** | 1231 passed / 0 failed / 23 skipped / 55 subtests passed, `EXIT=0`, 2145.49 s; `build/addendum_3_16_19_full_regression.log` (obsahuje 16 P0-2 preflight + 10 P0-1 fault-injection testů) |
| Ranní běh (historický) | **VERIFIED** | 1211 passed / 0 failed / 23 skipped / 55 subtests passed, `EXIT=0`; `build/addendum_3_16_18_full_regression.log` |

### Rozlišení testů podle buildu (user 3.16.19-final)

| Co | Kde proběhlo | Build | Důkaz |
|---|---|---|---|
| Regresní pytest sada (1231 testů) | CLI, venv | žádný EXE (zdrojový strom `5fa3b48`) | `build/addendum_3_16_19_full_regression.log` |
| Nativní smoke + vědecká acceptance w7_PbSO4 (5/5 kol, handoff, cancel) | GUI | standard ONEFILE morning `9c5c8352…` (91,062,454 B, SUPERSEDED, stejný zdroj 4fea282) | dřívější evidence dneška; morning report |
| Zn 5/5 kol → handoff → čistý close; PbSO4 5/5 kol → Result Selector | GUI, direct launch | **QtGL ONEFILE `61e44f05…`** (64,693,627 B) | `jobs_316_19/w1_Zn/.../run_0004`, `jobs_316_19/w7_PbSO4/.../run_0005+`; screenshoty `qtgl-31619-20261220/` (01–07 z morning 73d49ea…, 08–12 hires z 61e44f…) |
| Skutečné spuštění z Jana2020 (nativní import modelu do projektu, P-D import) | Jana2020 GUI, PID-level | Jana2020 build (`C:/Jana2020`) + m40 zapisovaný app | W7 P-D import 12–17 (Pb1/S1/O1); dnešní run_0005 handoff `PbSO4_Superflip_tmp.m40` |
| Produkční ONEDIR restore | filesystem | ORIGINAL ONEDIR `a09728…` (12,200,101 B) | manifest 1006/1006 souborů OK |

### Fix ledger — Addendum 3.16.19

- **P0-2 / `3e5533d` — IMPLEMENTED + VERIFIED:** informative-reflections preflight
  odmítá zero-amplitude/placeholder sady se skutečnou příčinou; selhání subprocessu
  Superflip je připsáno Superflipu, nikoli SharpED serveru.
- **P0-1 / `b0fd7fa` — IMPLEMENTED + VERIFIED:** hardened swap guard; izolovaná
  fault-injection sada **10 passed**; doctor mode ověřen jako clean no-op na
  produkční evidenci.
- **Předchozí commit `0dd3b94`:** Addendum 3.16.18 UI.

### Otevřená acceptance / blokace

1. **INVESTIGATED + CLOSED (P0, user 3.16.19-final, 2026-12-20):** chemická
   správnost EDMA kompozic handoffu — plné šetření v
   `docs/evidence/phase_studio_2_0_8/EDMA_CHEMICAL_CORRECTNESS_3_16_19.md`.
   Verdikt: rozpočet PbSO4 správný (Pb4 S4 O16); absence O = kvalita
   deblurred/SharpED mapy (probe plimit 0.100: jen 1 slabé maximum);
   CF-mapový EDMA model odpovídá literatuře (anglesit; Pb 0.015 Å, S
   0.027 Å, 3/4 O do 0.18 Å po posunu počátku (½,½,½); 4. O = falešný pik);
   m40 layout bez posunu sloupců (validováno na Zn–Cl 2.328 Å); Zn nesoulad
   kompozice je na straně Jany (inflip), app přenáší verbatim. Handoff
   mechanismus OK; handed-off modely vědecky neúplné — evidováno.
   Následují doporučení (neprovedena): CF model pro handoff, oprava w1_Zn
   inflip, UI ukazatel pokrytí rozpočtu.
2. **INVESTIGATED + FIXED + PROVEN (2026-12-20):** FujitaMOF single-atom —
   příčina na Jana straně: Run-Superflip dialog zapíše uživatelův holý
   seznam `I Zn N C B` jako `I1 Zn1 N1 C1 B1 H1` (atlist H + jedničky);
   EDMA 85 maxim → 1 web. App-side opravy:
   m40 parser negativní-uisio continuation bug (autorita modelu vrátila
   None; nyní `I48 Zn24 N96 C416 B80 H264` vč. hostů) + přepočet
   count-1-each kompozice na prvkový pool bez `numberofatoms composition`
   (Superflip taky nebere počty jako dogma; pool → 70 webů na reálné mapě).
   Důkaz EDMA na reálné mapě: s
   `I48 Zn24 N88 C392 B80` (framework bez hostů) typuje 79 ASU webů
   I6 Zn3 N11 C49 B10. Regrese: `tests/test_jana_m40_negative_uiso.py`,
   `build/addendum_3_16_19_fujita_fix_regression.log`. Evidence:
   `docs/evidence/phase_studio_2_0_8/FUJITA_MOF_COMPOSITION_3_16_19.md`.
   Zbývá uživatel: zadat správnou kompozici v Jana dialogu (nebo opravit
   m50 P1/C2-c nekonzistenci projektu).
3. **OPEN:** otevření Jana projektu přes CLI funguje pouze interaktivně.
4. **EVIDENCED (nikoliv bezvadný stav):** oříznutí pravého okraje Result
   Selection na úzké (<640 px) obrazovce je geometrické omezení layoutu;
   horizontální scrollbar dostupný (Feedback sloupec a „Pass to Jana2020“
   dosažitelné, ověřeno); adaptivní layout/zalamování je budoucí práce —
   bez redesignu teď.

Screenshots pro historickou matici: `build/acceptance-208-development/*.png` (offline,
fixtury, žádná placená inference; generováno `packaging/tools/capture_208.py`).

| # | Požadavek (3.15.7/3.15.8) | Stav | Důkaz |
|---|---|---|---|
| 1 | Wizard se otevírá přímo na stránce konfigurace Superflip + SharpED | IMPLEMENTED + VERIFIED | `test_jana_wizard_208` 28/28; `test_jana_wizard_redesign` 14/14; screenshot 01/02 — nadpis „SUPERFLIP + SHARPED — Configure charge flipping and SharpED processing“ bez úvodní stránky |
| 2 | Odstranění úvodní volby workflow (tiles) | IMPLEMENTED + VERIFIED | redesign test (page1/tiles neexistují); screenshoty 01/02 bez dlaždic; `workflow_state` fixováno na SFSH |
| 3 | Odstranění samostatné Map Feedback stránky | IMPLEMENTED + VERIFIED | redesign test; wizard jde processing → run; screenshoty bez MF stránky |
| 4 | Skutečné vypnutí missing-reflection completion a map-supported intensity correction v Jana backendu | IMPLEMENTED + VERIFIED | `build_options` hard-disable nezávisle na uloženém nastavení (komentář „hard-disabled here regardless of any…“); `test_map_feedback_applicability` 27 (2 skip); `run()` backendové ovladače vrátily False |
| 5 | Powder repartitioning na první (jediné) obrazovce | IMPLEMENTED + VERIFIED | screenshot 02: sekce „Powder overlap repartitioning“ (checkbox, start po roundu, separační faktor, map-ratio mixing, wavelength + amber warning bez λ); single-crystal skryta (screenshot 01, assert v capture) |
| 6 | Jediný SharpED viewer; žádný druhý Superflip viewer | PARTIAL | Result Selection (screenshot 04): JEDEN viewer, taby „Charge-Flipping Solution“ vs „Structure Prediction“ ✓. Execution screen (screenshot 03): „Structure Comparison“ stále obsahuje Reference viewer s tlačítkem „Superflip“ — dvou-viewerový layout embedded execution UI zůstává |
| 7 | Odstranění všech zbývajících Superflip ovládacích prvků | PARTIAL | Wizard: jediný odkaz „Open full configuration…“ ve footeru ✓. Execution (03): „Superflip“ toggle ve vieweru + „Map feedback“ tab v levém panelu (sdílený standalone GUI) zůstávají |
| 8 | Nepřítomnost zastaralých struktur z předchozích rounds | IMPLEMENTED + VERIFIED | `test_jana_completion` 196/196 včetně „stale m40 removed / valid m50 retained“ (m40/l51 kontaminace mezi běhy) |
| 9 | Správná space-group provenance | NOT_IMPLEMENTED (GUI), data OK | Execution screen (03): žádné SG zobrazení; `result_selection.py` uchovává `candidate.space_group` — řádek v metadatech existuje, dedikovaný SG-provenance řetězec v Jana hlavičce chybí |
| 10 | Rozlišení outer rounds vs native Superflip cycles | IMPLEMENTED (wizard), PARTIAL (execution) | Wizard: „Superflip + SharpED rounds“ + tooltip „Each round is one Superflip — SharpED processing sequence“; footer dnes opraven „3 rounds · Superflip + SharpED“ (`test_ui_copy` 22/22, `test_jana_wizard_208` 28/28). Execution (03): „Cycle 3 of 3 · Finalizing round“ — smíšená terminologie v embedded progress textu |
| 11 | Jediný kompaktní SharpED account vstup | IMPLEMENTED + VERIFIED | screenshot 02: „Connected · offline fixture“ + tlačítko „Manage account…“ — jediný vstup, žádné duplicitní přihlašovací panely |
| 12 | Správné označení detekovaných atomových pozic | PARTIAL | Result Selection (04): „EDMA 0.50 σ · 2 EDMA sites“, „ASU composition: C, O₁“, „Jana model: 2 atomic sites (native EDMA selection)“ ✓; označení v execution obrazovce chybí |
| 13 | Konzistence CIF preview a Jana M40 modelu | IMPLEMENTED + VERIFIED | screenshot 04: „Preview: 2 CIF sites · Jana model: 2 atomic sites“ — souhlasí; `test_jana_completion` M40 export testy |
| 14 | View Data | IMPLEMENTED + VERIFIED | screenshot 05: „View data“ dialog — rozbor sloupců h k l · I/F · σ/FWHM |
| 15 | Advanced Analysis (Analyze data) | IMPLEMENTED + VERIFIED | screenshot 06: completeness + data-statistics (d_min, resolution-dependent completeness, mean I/σ(I)) |
| 16 | d_min / d_full | IMPLEMENTED + VERIFIED | `app.py` datafields `d_min`, `d_full_98`, `d_full_100`; zobrazeno v Analyze data (06) |
| 17 | CC1/2 | IMPLEMENTED (bezpečný gate) + VERIFIED | `hkl_diagnostics.py` Capability `merging_statistics` = False: „CC1/2, R_int, … require verified unmerged, consistently scaled repeated observations; duplicate text HKL alone is insufficient“ — CC1/2 NENÍ počítáno z mergovaných dat bez nezávislých pozorování (přesně dle požadavku addenda) |
| 18 | Resolution at mean I/σ(I) > 2 a > 3 | IMPLEMENTED + VERIFIED | `hkl_diagnostics.build_diagnostics(weak_thresholds=(1,2,3))` — significance prahy 1/2/3; `weak_fraction_below_{1,2,3}` statistiky; neplatná/chybějící σ negeneruje umělou signifikanci (`genuine_uncertainties` gate) |
| 19 | FWHM ≠ experimentální nejistota intenzity | IMPLEMENTED + VERIFIED | `reflection_mode_has_fwhm` + `genuine_uncertainties`: FWHM režim nemá genuine σ → significance nedostupná; diagnostics.data_type „Powder…“; test_map_feedback_applicability |
| 20 | Neměnnost původních reflexních souborů | IMPLEMENTED + VERIFIED | read-only vstupy; repartitioning pracuje na kopiích (viz testy integrity vstupů) |

## Nevyřízeno (native acceptance, 2.0.8)

1. **Execution screen pro Jana běhy**: odstranit dvou-viewer „Structure Comparison“
   (nechat jeden SharpED-derived viewer), odebrat „Superflip“ toggle a „Map feedback“
   tab pro Jana-origin runs, sjednotit terminologii round/cycle.
2. **Space-group provenance strip** v Jana výstupní hlavičce (řetězec
   working SG → Jana M40).
3. **Označení detekovaných pozic** v execution obrazovce (EDMA σ level + počty).
4. **Map Feedback zmínky v Result Selection** („Map Feedback after cycle 2 …
   Unavailable“) — pro Jana kontext odebrat.
5. Verze „v2.0.7“ v hlavičce UI — aktualizovat na 2.0.8-development.

## Zachování vědeckých oprav 2.0.7 (Addendum 3.15.9 §4)

Historický zdrojový základ: konsolidovaný stav potvrzený commitem `5bda1dc`
(tehdejší HEAD větve `development/2.0.8-jana-wizard`, „2.0.7 consolidated +
PS-IMP-01/02 verified state“). Aktuální HEAD je `b0fd7fa`. 2.0.8 změny jsou čistě aditivní na tomto základu (19+ upravených
souborů, `git status`). Přítomnost oprav doložena:

- env-deadlock fix, timeout guard, PS-BUG-01 (timeout i při tichém výstupu),
  PS-BUG-02 (klasifikace XPLOR tail chyb DATA_INTEGRITY_BUG / SCIENTIFIC_BUG),
  XPLOR optimalizace, PS-IMP-01/02 — součástí stromu od `5bda1dc`;
  regresní sady `test_functional_regressions_207` + `test_wizard_regressions_207`
  (33/33 PASS dnes) je ověřují.
- Vědecké/numerické opravy, integrita ASU/CIF/Jana handoff —
  `test_jana_completion` 196/196 dnes.
- Experimentální metodická vylepšení zůstávají oddělená (nejsou ve výchozím
  workflow); žádné neověřené metody nebyly začleněny.

## W6 — Nativní Jana import matice (2026-12-17, Addendum 3.16.4 §1)

Kompletní validace monokrystalických importních scénářů v distribuovaném EXE +
izolované Jana2020 instalaci. 7 scénářů, všech **PASS** (plné trojice souřadnic,
occupancy, typy, per-atom Pnma operace, SHA-256 identity modelů):

doporučené kolo · jiné než doporučené kolo · dřívější kolo po dalších kolech ·
po změně EDMA threshold (0.50→1.40 σ, přepočet prokázán) · po opakovaném
přepínání výsledků · standardní kontrolní běh · „use previously prepared input
file". Důkazy: `jana_test_install/jobs/w6_import_A/evidence/`
(W6_IMPORT_MATRIX_RESULTS.md, snapshoty importů, verifikační skript + JSON).

Otevřeno: rozdíl externí model vs. vlastní řešení Jana vs. vlastní typizace
v dalších režimech; pre-handoff kontrola artefaktů (integrita/umístění) —
kódu nelze dosud přisoudit explicitní gate (viz §Nevyřízeno).

## W7 — Prášková nativní importní matice (2026-12-17, Addendum 3.16.5 §1) — COMPLETE

PbSO4 (Pnma, 81 nativních překryvových skupin, 5 kol Superflip+SharpED),
test-install, EXE s PS-BUG-208 fix. Matice P-A…P-D **4/4 PASS**:

- **P-A/P-B** (doporučené kolo bez/za repartitioningu): handoff PASS,
  konzervace intenzit 81/81 skupin × 4 cykly, 0 violací (nezávislý
  full-HKL skript `verify_powder_repartitioning_full.py`).
- **P-C (dřívější kolo po repartitioningu):** run_0003 (mix 0.500,
  λ 1.54187), vybráno kolo 3 → manifest Cycle 3; `_tmp.m40` SHA-256 ==
  cycle_003 deblurred EDMA m40; `-deb.xplor` SHA-256 == cycle_003 xplor
  (byte-identické); density_alignment correlation 0.9999999998. Jana
  dostala mapu, model i reflexní data kola 3. PASS.
- **P-D (Jana-side nativní import):** Jana → Run Superflip → Use SharpED +
  „use previously prepared input file" (checkbox funkční, honored) →
  wrapper (5 kol) → Pass to Jana2020 (kolo 4) → **nativní publikace do
  souborů jobu** `PbSO4.m40/.m50/.m80/.m81` (SHA-256 shoda se staged
  artefakty, 4/4) → „Accept last solution" import modelu (Pb1/S1/O1). PASS.

Důkazy: `docs/evidence/W7_POWDER_IMPORT_MATRIX_RESULTS.md`
(+ `repartitioning_conservation_report.json`, manifesty run_0001–0005).

Nová zjištění (W7): (1) Jana spouští wrapper přes `HKLM\…\Jana2020\Path`
z `C:\Jana2020\SharpED` — tamní EXE je build 12-16 **bez PS-BUG-208 fixe**;
bug se projeví jen při repartitioningu v Jana-launchované cestě (short-circuit
jinak). Deployment opraveného EXE do C:\Jana2020 je release akce — záměrně
NEPROVEDENA (constraint). (2) Jana-regenerovaný .inflip postrádá `lambda` →
wizard wavelength = 0 bez varování (kandidátní validace). (3) Wizard mix=0
no-op guard funguje. (4) Pixel-click výběru řádku v result dialogu je
spolehlivější než UIA DataItem klik (workaround, nikoli produktový defekt).


Dokumentována Jana chování (ne defekty PS): „previously prepared" přepisuje
inflip na disku (obsah deterministicky identický); „Return to Phase Studio"
drží wrapper živý; default běhy nejsou seed-reprodukovatelné.

Poznámka k diagnostice PROJECT B (test_preflight_ui): původní „hang“ od 01:41
byl MSYS job-control suspend (ThreadState 5, diagnostika
`audit/diag_test_preflight_ui_hang_20261216.md`); dnešní re-run bez MSYS
suspendu progreduje a odhalil druhý, samostatný defekt — zastaralou navigaci
v TESTU (stará vícestránková flow „workflow page → SharpED settings → Map
Feedback“ neexistuje; v 2.0.8 klik na „Run phasing“ na jediné stránce spouští
preflight/run cestu). Detailní stack: `audit/preflight_ui_stackdump.log`.

### Fix ledger — W7 práškový workflow (2026-12-17)

**PS-BUG-208 (P0, opraveno + ověřeno):** `RunConfig` neměl atribut
`run_superflip` (odstraněn v 5bda1dc „2.0.7 consolidated“), ale tři místa v
`app.py` (16870–16878, 18186–18198 ×2) jej v podmínce
`if cfg.run_superflip and …` dále četla. Důsledek: povolení „Enable powder
overlap repartitioning“ v plné GUI vedlo po „Run phasing“ k okamžitému
`AttributeError` a dialogu „Superflip did not complete successfully“ —
práškový repartitioning nebyl od 2.0.7 spustitelný. Oprava: tři podmínky
přepsány na `normalize_reconstruction_mode(cfg.reconstruction_mode) != "superflip"`
(guard smí vyžadovat pouze `reconstruction_mode == "superflip"`). RED test
`tests/test_208_powder_repartition_guard.py` (3/3 PASS, offscreen
QApplication). Sestavení nového EXE (PyInstaller `_test_jana_developer.spec`,
6.22.3) a swap do test-install `…/Jana2020/SharpED/Phase_studio.exe`
(původní zálohován). OVĚŘENO end-to-end: repartitioning běžel 5 cyklů
(`cycle_001..005_powder_repartitioning.log` + `…_map_feedback_for_superflip.hkl`),
běh doběhl k výběru výsledku a handoff „Pass to Jana2020“ proběhl
(HANDED TO JANA: YES, protocol parity PASS).
