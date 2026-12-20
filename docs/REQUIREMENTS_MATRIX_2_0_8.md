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
| NEW standard Jana ONEFILE | `dist/Phase_studio.exe` | `9c5c835237ee8d6b2737b4aca6dfbf831ccb34f9fe39aa0094742fcae93bd990` | 91,062,454 B | **PARTIAL:** nativně v Jana spuštěn wizard, SharpED přihlášení a Round 1/5; plná vědecká acceptance PENDING |
| QtGL ONEFILE | `dist_qtgl/Phase_studio.exe` | `73d49ea67f1b940db02b4405c91d92088a5a0481b1177a3018c597cb8bfed055` | 77,347,439 B | **PENDING:** functional acceptance nebyla provedena |
| ORIGINAL production ONEDIR launcher | `C:/Jana2020/SharpED/Phase_studio.exe` + `_internal` | `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac` | 12,200,101 B | **VERIFIED:** restored 2026-12-20, manifest 1006/1006 souborů OK |

Standardní ONEFILE používá entry point `jana_superflip.py` a spec
`packaging/pyinstaller/PhaseStudioJanaOnefile.spec`; build 2026-12-20 09:47.
Hash `a09728…` patří výhradně původnímu 12,200,101 B ONEDIR launcheru, nikoli
91,062,454 B standardnímu ONEFILE.

### Regrese 2026-12-20

| Běh | Stav | Výsledek / log |
|---|---|---|
| Dokončená plná sada | **VERIFIED** | 1211 passed / 0 failed / 23 skipped / 55 subtests passed, `EXIT=0`; `build/addendum_3_16_18_full_regression.log` |
| Nový běh na commitech `0dd3b94`, `3e5533d`, `b0fd7fa` | **IN PROGRESS** | `build/addendum_3_16_19_full_regression.log`; výsledek zatím netvrdit |

### Fix ledger — Addendum 3.16.19

- **P0-2 / `3e5533d` — IMPLEMENTED + VERIFIED:** informative-reflections preflight
  odmítá zero-amplitude/placeholder sady se skutečnou příčinou; selhání subprocessu
  Superflip je připsáno Superflipu, nikoli SharpED serveru.
- **P0-1 / `b0fd7fa` — IMPLEMENTED + VERIFIED:** hardened swap guard; izolovaná
  fault-injection sada **10 passed**; doctor mode ověřen jako clean no-op na
  produkční evidenci.
- **Předchozí commit `0dd3b94`:** Addendum 3.16.18 UI.

### Otevřená acceptance / blokace

1. **PENDING:** QtGL ONEFILE functional acceptance.
2. **PENDING:** nativní vědecká acceptance `w1_Zn` monocrystal a `w7_PbSO4` powder,
   včetně Pass to Jana2020, EDMA threshold a stop/cancel.
3. **BLOCKED:** FujitaMOF single-atom výsledek — chybí původní data.
4. **OPEN:** otevření Jana projektu přes CLI funguje pouze interaktivně.
5. **IN PROGRESS:** nový plný regresní běh; dokončených 1211 PASS nepřenášet na nové commity.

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
