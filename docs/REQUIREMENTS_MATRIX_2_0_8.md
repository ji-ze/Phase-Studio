# Phase Studio 2.0.8 — matice splnění požadavků (Addendum 3.15.7 / 3.15.8)

Datum: 2026-12-16 · Větev: `development/2.0.8-jana-wizard` (lokální, nezveřejněná) ·
Stav: development review — NENÍ release

Legenda stavů: **IMPLEMENTED** kód přítomen; **VERIFIED** doloženo testem nebo
reprodukovatelným důkazem; **PARTIAL** částečně; **NOT_IMPLEMENTED** chybí;
**BLOCKED** blokováno externí podmínkou.

Screenshots: `build/acceptance-208-development/*.png` (offline, fixtury,
žádná placená inference; generováno `packaging/tools/capture_208.py`).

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

Zdrojová verze: konsolidovaný stav potvrzený commitem `5bda1dc` (HEAD větvе
`development/2.0.8-jana-wizard`, „2.0.7 consolidated + PS-IMP-01/02 verified
state“). 2.0.8 změny jsou čistě aditivní na tomto základu (19+ upravených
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

Poznámka k diagnostice PROJECT B (test_preflight_ui): původní „hang“ od 01:41
byl MSYS job-control suspend (ThreadState 5, diagnostika
`audit/diag_test_preflight_ui_hang_20261216.md`); dnešní re-run bez MSYS
suspendu progreduje a odhalil druhý, samostatný defekt — zastaralou navigaci
v TESTU (stará vícestránková flow „workflow page → SharpED settings → Map
Feedback“ neexistuje; v 2.0.8 klik na „Run phasing“ na jediné stránce spouští
preflight/run cestu). Detailní stack: `audit/preflight_ui_stackdump.log`.
