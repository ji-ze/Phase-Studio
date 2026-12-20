# ADDENDUM 3.16.17 — PROGRESS REPORT
## Phase Studio 2.0.8 — Critical EDMA Repair, UI Refinement, Astra Consultation, No-AVIF Experiment

**Datum:** 2026-12-19 (večer) · **Větev:** `development/2.0.8-jana-wizard` · **Poslední commit:** `5aa9b34`
**Stav:** práce pokračuje — NEJDE o závěrečný report addenda (zbývá §7 zbytek, §8, §9, §12, §13).

---

## 1. Přehled commitů tohoto addenda

| Commit | Obsah |
|---|---|
| `c2cdf9c` | EDMA kompoziční forenzní audit (4 varianty), wizard §6 (kompakce 540 px, breadcrumb pryč, transparentní panel), evidence + screenshoty |
| `61f0675` | Checkpoint 3.16.17 (první várka) |
| `c4403c8` | Astra konzultace (9 screenshotů, 18 kB report), no-AVIF experimentální build (−4,33 MB) + akceptační sondy, M40 14/16 vysvětlení, regenerované screenshoty |
| `5aa9b34` | §7 Run Overview: konzistence stavů (Astra #1 + #3) |

---

## 2. P0 — EDMA forenzní audit jednoatomového výsledku

### 2.1 Co bylo ověřeno (empiricky, na reálné mapě)

Test na reálné XPLOR mapě (1549066/branch_B, produkční cestou `run_edma_on_xplor`, skutečný EDMA.exe, threshold 0.50 σ):

- `composition I1` + `numberofatoms composition` → **přesná reprodukce symptomu** (1 m40 řádek, 1 CIF site, ASU I1)
- pod-rozpočtované počty per-ASU (`I1 Br1 Zn1 N4 C8`) → **tichá ztráta celých prvků** (Br, Zn zmizely)
- správné celobuněčné počty (Z=4) → plný model, 16 pozic ✓
- **H v kompozici ignorováno** (B18H22 tedy neškodí samo o sobě)
- nad 0.5 σ je ~106 maxim → **threshold NENÍ příčinou**; jediný mechanismus kolapsu na 1 atom je kompoziční rozpočet
- **M40 hlavička = ASU počet dle kompozice, ne počet řádků** (varianta A: hlavička 16, soubor 16 atomů × 2 řádky) — `normalize_edma_m40_header` je jednosměrná ochrana, tělo nepřepisuje

Evid.: `docs/evidence/EDMA_COMPOSITION_BUDGET_FORENSICS_3_16_17.md` + JSON výsledky v `docs/evidence/addendum_3_16_17/`.

### 2.2 Rozbor „14 řádků M40 vs 16 CIF pozic" (na výzvu uživatele)

Žádný rozpor v datech — **14 byla chyba ad-hoc počítadla v analyzačním skriptu**:
- m40 má 37 řádků = 1 hlavička + 4 řádky matice + **32 řádků = 16 atomů × 2 řádky**
- EDMA u záporných souřadnic občas **slepí znaménko bez mezery** (fixed-width): `C7 … 0.174179-0.005506` a `C9 … 0.885645-0.010150` mají 6 tokenů → počítadlo (≥7 tokenů) je vynechalo
- oficiální parser aplikace hlásí ze stejného souboru 16 typed sites ✓; CIF 16 ✓
- konsekvence: M40 parser musí parsovat fixní šířky sloupců — produkční parser to dělá

### 2.3 Postavení závěru

Kompoziční rozpočet je **ověřený mechanismus, nikoliv definitivní příčina Fujita běhu** (trvám na rozlišení — dle pokynu uživatele). Kandidátní viník: produkční EXE `a09728a3…`, jehož starý kód pro bare seznamy prvků fabrykoval počet 1 (`I` → `I1`) — **bez run-logu neprávěňeno**.

**BLOKOVÁNO:** přiřazení příčiny k reálnému běhu vyžaduje od uživatele: `fujita-B18-fullmeasurement_auto_Superflip.inflip` + celý run-adresář (log.txt s „Wrapper executable SHA-256", `*_edma.inp/m40/cif/coo`) + Jana2020 projekt po importu.

---

## 3. GPT Astra konzultace (výslovně povolena uživatelem)

- **Mechanismus:** Hermes one-shot CLI (`hermes -z`, provider `openai-codex`, model `gpt-6-astra`); gateway OAuth; model viděl skutečné screenshoty přes vision nástroj
- **Odesláno:** pouze 9 PNG screenshotů — žádný zdrojový kód, žádná vědecká data, žádné přístupové údaje
- **Výstup:** 18 181 B kritická zpráva → `docs/evidence/addendum_3_16_17/ASTRA_UI_CONSULTATION.md`

### Verdikt Astry
Wizard-after je **výrazné zlepšení, ale ne hotový kompaktní cíl**. Top 10 nálezů (zkráceno):
1. Run Overview completed: protichúdné stavy (Complete vs 0 of 1 rounds vs Validating input) — **OPRAVENO (5aa9b34)**
2. Result Selection: nejasný obsah handoffu; 70 CIF sites vs 1 atomic site needs explanation
3. Run Overview pending: „Round 1 of 5" vs „0 of 1 rounds" — **OPRAVENO (5aa9b34)**
4. Wizard + powder: readiness story (Refreshing models + Not connected + Run) nejednoznačná
5. Result Selection: špatná primární akce („Save map and model" místo „Pass to Jana2020")
6. Powder: wavelength zpráva 3× → jedna akční inline zpráva
7. Error dialog: oříznuté tlačítko; shrnutí zdůrazňuje SharpED, detaily ukazují chybějící Superflip mapu
8. Wizard-after: zbývající prázdný pás nad patičkou (~568 px vs cíl 450–550)
9. Run Overview: dvě Fit ovládání + duplicitní Camera popisky uvnitř vieweru
10. About: deformovaný separator kolem „Authors … contacts"

Vyvráceno (false positive): PXPLOR je správná přípona XPLOR formátu map.

---

## 4. UI práce

### §6 Wizard (commit `c2cdf9c`) — HOTOVO
- clamp zastaralé persistované geometrie na výšku obsahu; `WIZARD_PREFERRED_HEIGHT` 720 → **540**
- breadcrumb odstraněn; transparentní pozadí v processing panelu (bílé obdélníky pryč)
- powder sekce přímo pod Processing Configuration (pro monokrystal skrytá)
- ověřeno: DPI akceptance 1.0/1.25/1.5 → 3 passed; harness 197/197 checks; 59/59 focused checks

### §7 Run Overview (commit `5aa9b34`) — první opravy
- terminální stavy (COMPLETE/ERROR/CANCELLED/STOPPED) už nikdy nepřemalují preparing text přes hotový workflow
- větev COMPLETE léčí zastaralý detail i bez progress-state („Workflow complete" / „Completed")
- „N of M rounds completed": při COMPLETE plný nakonfigurovaný total; při běhu autoritativní `cycle_total` ze stejného zdroje jako banner
- vizuální ověření b1 („0 of 5 rounds completed" ✓ konsistentní) a b2 („1 of 1", žádný „Validating input…" ✓)
- testy: 3 passed; ui_focus_checks 59/59

**Zbývá §7:** ořezaný pruh step-labelů v pending (layout), jeden Fit toolbar + Camera popisky mimo viewer, „+/− atoms" vysvětlení, „Cycle 1" → „Round" v metadatech vieweru.

### §8 Result Selection, §9 About/error dialogy — ve frontě (detaily v Astra nálezech 2, 5, 6, 7, 10)

---

## 5. ONEFILE distribuce

### 5.1 Poslední plný ověřený build (kontrakt včetně AVIF)
```
C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-onefile-2.0.8-20261219-1742-ad1e229\Phase_studio.exe
SHA-256: b1fc88fbb23fe8f6d2544c3032f5fe4c03a6c17f4fb110fe1e6da26064d3150e
Velikost: 82 621 236 B = 82,621 MB = 78,792 MiB
```

### 5.2 Experimentální no-AVIF build (commit `61f0675`, dirty spec)
```
C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-onefile-noavif-2.0.8-20261219-2115-61f0675\Phase_studio.exe
SHA-256: f11c6a47c2d23b4740f5a0eb42b8bbef956b688d28dc55f987b32ec4a2955b55
Velikost: 78 290 557 B = 78,291 MB = 74,664 MiB
Rozdíl proti plnému buildu: −4 330 679 B = −4,331 MB = −4,132 MiB (−5,24 %)
```

Akceptační sondy (vše PROŠLO):
- `--version` = 2.0.8-development ✓; `--build-id` = Build 61f0675 ✓
- offscreen startup do run logu: **1,5 s** ✓; wizard RAM **142 229 504 B** (stejná úroveň jako plný build) ✓
- run log header korektní ✓; TOC buildu neobsahuje `_avif` ✓
- PNG/PDF/SVG savefig funkční bez Avif pluginu (17 675 / 5 480 / 12 644 B vzorky) ✓

Zdůvodnění bezpečnosti: **AVIF není v UI nikde nabízen** (jediné exportní filtry: PNG/PDF/SVG — `hkl_diagnostics_ui.py:744`, `input_analysis_ui.py:478`); žádná uživatelská cesta nemůže vyrobit .avif. Známá ztráta: matplotlib `savefig(format='avif')` v EXE by selhal — nepoužitelné z UI. Implementace: env-gated `PHASE_STUDIO_NO_AVIF=1` v `superflip.spec`; **výchozí build beze změny** (kontrakt zachován). Rozhodnutí o defaultu patří uživateli.

**Pozn. k identitě buildů:** ani jeden z výše uvedených EXE neobsahuje §7 opravy z `5aa9b34` (Astra #1/#3). Finální build s kompletními opravami přijde po dokončení §7/§8/§9 (§13) včetně plné regresní sady.

Další páka optimalizace: qtgl experiment 68,8 MB (−16,7 %) — vyžaduje ověření OpenGL cesty vieweru; rozhodnutí uživatele.

---

## 6. Testy

- **Finální plná regrese po všech změnách 3.16.17-B (commit 1f27c21,
  2026-12-20, bez maskování exit codu): 1207 passed, 0 failed, 23 skipped,
  55 subtests passed (34:26).** První běh na B-stromu měl 3 selhání
  (legacy harnessy + growth-watcher) — opravy a analýza v B.8.
- Cílené sady po B: test_wizard_navigation_geometry + test_wizard_scientific_icons
  + test_gui_finish_207 12 passed; test_configuration_polish + navigation_about
  + map_feedback 32 passed; test_autosolve_window 250/250; ui_B_focus_checks
  59/59 (finální `ui_B_final2.log`); powder clip sonda 880×841 scrollbar 0.
- Historická poznámka: tvrzení „plná regrese PASS" z období c2cdf9c–B.6 jsou
  spolehlivá jen do c2cdf9c; mezi c2cdf9c a B.8 existovala skrytá selhání
  (test_wizard_navigation_geometry 'user-resized', test_gui_finish_207 v Jana
  profilu) maskovaná rourou `| tail` v exit codu.

---

## 7. Fronta (checkpoint `docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json`)

1. P0: Fujita-B18 soubory od uživatele → přiřazení příčiny na reálných datech (BLOKOVÁNO dodáním)
2. §7 zbytek (pruh kroků, toolbar vieweru, Cycle→Round, +/− atoms)
3. §8 Result Selection rework; §9 About + error dialogy
4. §12 EXE akceptace se screenshoty z distribuce; §13 finální ONEFILE + plná regrese
5. Rozhodnutí uživatele: no-AVIF jako default? qtgl?

---

## 8. Omezení a pravidla

- Produkční instalace `C:/Jana2020/SharpED` nedotčena; žádný release/merge
- Přihlašovací údaje nikdy neexponovány (Astra: gateway OAuth, pouze screenshoty)
- Původní nativní EDMA výstupy zachovány nezměněné; chemické složení nevymýšleno
- Rozlišení: OVĚŘENO (testy/vision) vs. NAVRŽENO (rozhodnutí uživatele) vs. BLOKOVÁNO (Fujita data)

---

# DOPNĚK 3.16.17-B — FINAL VISUAL REFINEMENT (2026-12-20)

## B.1 Jana Wizard — finální kompaktní layout (§1)

- **Šířka:** `WIZARD_MIN_WIDTH=720`, `WIZARD_PREFERRED_WIDTH=880`, `WIZARD_MAX_WIDTH=960`
  (logická šířka 800–950 px; offscreen 736 px = 92 % úzké obrazovky 800 px).
- **Výška:** dvě podlahy 520 px sníženy na 450 px; rezerva +24 px → +8 px.
  Monokrystal: 540 px při obsahu ~336 px (uvnitř pásma 450–550 px), mrtvá plocha
  nad patičkou ~30–40 px (dříve ~180–200 px).
- **Powder sekce:** kompaktní karta `QFrame#powderPanel` (modrošedý podklad,
  header řádek s přepínačem Enabled), jediné inline varování per pole
  (`_refresh_powder_field_warnings`), žádné duplicitní bannery ani
  `Verified input type` / `Input column format` řádky.
- **Katalog:** stav katalogu + account-state v kompaktním řádku pod model
  selectorem (ne izolovaný na pravém okraji); text rozlišuje „Not signed in"
  (veřejná diskuse modelů) vs. ověřenou autentizaci (workflow preflight).
- **Projektová informace:** název souboru jednou (tooltip = plná cesta);
  typ vstupu + formát reflexí v jednom sekundárním řádku.
- Pořadí kol: doporučení zkráceno na „One Superflip → SharpED sequence per round."

## B.2 Result Selection — rework (§2)

- **§2.1:** Jana režim = žádný source selector (pouze SharpED kandidáti,
  primární akce Pass to Jana2020, titul Jana2020 Result Selection; fallback
  na charge-flipping řešení funguje dál tichou cestou). Standalone = kompaktní
  jednořádkový selector (Source: Charge-flipping / SharpED) místo vysokého
  full-width bloku HANDOFF OUTPUT.
- **§2.2:** splitter 33 % / 67 % (perzistentní), poslední sloupec tabulky
  Stretch (žádná mrtvá plocha vpravo), metriky bez jediné hodnoty u kandidátů
  (Amplitude CC, C3 u referenčně-volných dat) skryty — zůstávají v detailech.
  ★ rationale + legenda („★ recommended round — highlighted row is your
  selection") přímo nad tabulkou; dlouhá vysvětlení v tooltipu/detailech.
- **§2.3:** jediný FlowLayout toolbar (cyklus ◀ ▶ Latest, Fit, Fullscreen,
  Camera, EDMA threshold +/− atoms, Complete molecules / Full cell /
  Auto rotate) — dříve 3 samostatné řádky; instrukce myši přesunuty do
  tooltipu plátna (CAMERA_HELP_TEXT). Auto-Fit po změně kandidáta zachován,
  ruční kamera u stejného kandidáta zachována.
- **§2.4:** metadata: „Preview: N detected maxima (visualization) · Handoff:
  native EDMA Jana model with M sites" jako samostatný řádek — rozdíl
  70 vs 1 už není schovaný v dlouhé technické lince. Rozdíl je legitimní:
  CIF preview = všechny detekované maximy ≥ threshold; Jana model =
  nativní EDMA kompoziční výběr (viz forenzní audit §2.1 tohoto addenda).
  V controlled fixture je 70 vs 1 artefakt fixture (70-site CIF párovaná
  se 1-site m40 záměrně).
- **§2.5:** Map Feedback provenance zcela skryta, když nebyla použita
  (Jana režim 2.0.8); žádné „Unavailable" stringy v layoutu; mrtvé
  tlačítko details skryto spolu s labelem.
- **§2.6:** patička = jediná kompaktní řada: souhrn
  „Jana2020 handoff · Structure prediction · Round 3 · EDMA 1.00 σ ·
  70 CIF preview sites → native Jana model 1 sites · original reflections"
  přímo vedle primárního tlačítka; plná provenance v tooltipu; warning
  callout zkrácen na jeden řádek.

## B.3 Evidence (build/addendum_3_16_17/ui_B/)

- `wizard_B_mono.png`, `wizard_B_powder_collapsed.png`,
  `wizard_B_powder_expanded.png`, `wizard_B_powder_expanded_ok.png`
- `selection_B_jana.png`, `selection_B_standalone.png` (1280×840, scale 1.0)
- `a1–a3`, `b1–b3`, `c1` regenerovány harnessem `ui_B_focus_checks.py`
  (**59/59 PASS**; výstup `ui_focus_checks_B.json`)

## B.4 Ověření

- Cílené sady: `test_map_feedback_applicability` + `test_configuration_ui`
  (30 passed), `test_result_selection_redesign` + `test_result_selection_viewer`
  + `test_feedback_selection_207` (33 passed), `test_handoff_regressions_207`
  + `test_feedback_diagnostics_ui_207` + `test_map_feedback_applicability`
  (36 passed, 15 skipped).
- Plná regrese po změnách B: viz sekce 6 (aktuální běh).

## B.5 Zbývá

- Astra vizuální audit nové sady screenshotů (autorizováno uživatelem).
- §12 EXE akceptace; §13 finální ONEFILE z čistého stromu po B-změnách.
- Fujita-B18: P0 příčina nadále BLOKOVÁNA dodáním dat.

## B.6 Astra round 2 — nezávislý vizuální audit a opravy

Nezávislý audit (`build/addendum_3_16_17/astra_B_reply.md`, model GPT Astra,
9 screenshotů): PASS pro B2 Run Overview i wizard celkově; 4 akční defekty:

1. **Ořez posledního řádku powder sekce** (dialog 736 px = cap 92 % výšky
   offscreen obrazovky; na reálném 1080p desktopu dialog roste). OPRAVENO:
   - nová metoda `_grow_dialog_for_content()` (grow-only re-fit bez
     visibility-signature gate) volaná z `_PageGrowthWatcher._refit()` —
     pozdní obsah (varování polí, katalog) nyní dialog zvětší místo
     scrollbaru s půl řádku;
   - rezerva výšky +8 → +16 px (sizeHint podceňuje wrap o ~6 px);
   - screenshot harness emuluje reálnou geometrii 1920×1040 (dřívější
     800 px vysoká offscreen obrazovka uměle capla dialog).
   OVĚŘENO: `wizard_B_powder_expanded.png` 880×866, poslední řádek plný,
   bez scrollbaru (vision_analyze).
2. **Account řádek izoloval akční odkaz u pravého okraje.** OPRAVENO:
   status bez stretch, odkaz ihned za textem, zkrácený text
   „Not signed in · model discovery is public" (vysvětlení preflightu
   v tooltipu). OVĚŘENO vision_analyze.
3. **b3 (failed) ukazoval „Idle" + „Preparing Autosolve…"** — artefakt
   fixture (čerstvé okno + injektovaná chyba). OPRAVENO v harnessu
   `ui_B_focus_checks.py`: B3 fixture nyní simuluje skutečný běh (kolo 3/5,
   Superflip) před chybou. 59/59 PASS.
4. **„Open native log" oříznuté na „pen native lo".** OPRAVENO:
   `setMinimumWidth(sizeHint)` v `error_reporting.py`.

Souběžně opraveny legacy capture harnessy, jejichž aserce zastaraly po
kompakci wizardu (3.16.17): `capture_configuration_polish_205.py`
(connection_status text, cycles_recommendation, warning_text) a
`capture_navigation_about_205.py` (processing_progress → context_subtitle).
Tyto testy pravděpodobně selhávaly již od commitu c2cdf9c — dřívější
„plná regrese PASS" z tohoto období je proto NEOVĚŘITELNÁ; autoritativní
je až plná regrese po B.6 (viz sekce 6).

Testy po opravách: configuration_polish + navigation_about + map_feedback
(32 passed, 1 skipped); final_wizard_release + jana_wizard_208 + redesign
(3 passed). Plná regrese: běží (finální strom).

## B.7 Astra round 3 — verifikace oprav + závěrečné konzistence fixy

Astra (`astra_B3_reply.md`): **4/4 PASS** (ořez powder, account řádek,
b3 failed state, Open native log). Reziduum MEDIUM: ve failed stavu zůstávalo
„Running" v titulku a „Idle" v Overall workflow.

**Produktové opravy (poslední změny kódu před finální regresí):**
1. `app.py _autosolve_on_prediction_error`: doplněno
   `_set_overall_progress_text("Error")` + `_set_terminal_cycle_state("Error")`
   — failed prediction nyní používá stejnou terminální prezentaci jako
   chyby pipeline (dříve Overall zůstával „Idle").
2. `autosolve_window.py` headline: terminální běh (Error/Stopped/Cancelled/
   Complete) cituje terminální detail („Round 2 of 5 · Superflip error")
   místo posledního živého progress textu („… · Running").
3. B3 fixture v `ui_B_focus_checks.py` zrcadlí reálnou sekvenci
   (`_set_terminal_cycle_state` + `_set_overall_progress_text`).

OVĚŘENO: b3 screenshot — „SharpED Autosolve — Failed · Round 2 of 5 ·
Superflip error", Overall workflow „Error", „Error at stage 1 of 5",
Retry aktivní, log auto-expanded, žádné „Running"/„Idle"/„Preparing
Autosolve" (vision_analyze). Autosolve suite 250/250 PASS.
ui_B_focus_checks 59/59 PASS (finální běh `ui_B_final.log`).
Finální plná regrese: běží (sekce 6).

Astra LOW reziduum (rozbalený log obsahuje jen 1 řádek, bez chyby samotné):
přijato jako známé omezení fixture — reálný běh zapisuje chybový záznam
přes `_append_execution_log` (ERROR level) před otevřením reportu.

## B.8 Plná regrese po B — odhalená skrytá selhání a opravy

První plná regrese na B-stromu: **3 failed, 1204 passed, 23 skipped**.
Pozn.: dřívější „plné regrese PASS" s `| tail` rouhou byly nespolehlivé —
roura maskuje exit code (pytest selhání hlásí exit 1, ale `tail` vrací 0).
Odhalená selhání:

1. **test_gui_finish_207** — `functional_ui_acceptance.capture()` klikal na
   `_superflip_btn` i v Jana režimu, kde R1 selektor záměrně neexistuje.
   OPRAVENO: přepínač zdrojů se cvičí jen ve standalone profilu.
2. **test_wizard_navigation_geometry** — dvě příčiny:
   a) legacy `capture_wizard_geometry_204.py` aseroval staré geometrie
      (šířka 960–1040, podlaha 520). OPRAVENO na konstanty B
      (WIZARD_MIN_WIDTH–WIZARD_MAX_WIDTH, podlaha 450).
   b) substance: growth-watcher z B.6 porušoval kontrakt stabilní geometrie
      okna při textových změnách („long-model-status" narostl dialog na cap
      obrazovky). PŘEPRACOVÁNO: watcher opět jen re-pnuje stack; růst dialogu
      řeší signatura fitu rozšířená o délky powder varování (model-status a
      jiný volný text v signatuře ZŮSTÁVÁ VENKU) + fit na konci
      `_refresh_powder_field_warnings`; po prvním fitu je růst grow-only
      (nemenší pod aktuální výšku). OVĚŘENO sondou: powder-expanded 880×841,
      scrollbar max 0.
   c) při ladění odhaleno: blok „3.16.17 §6 shrink stale tall heights"
      rozbíjel persistenci user-resize (920×700 → 540) a selhával
      SKRYTĚ od commitu c2cdf9c (pipe-masked exit code). BLOK ODSTRANĚN —
      user výška se obnovuje verbatim; legacy 690/760 řeší existující
      contentGeometryV2 gate.
3. **test_wizard_scientific_icons** — legacy `capture_wizard_icons_204.py`
   aseroval šířku 960–1040. OPRAVENO na konstanty B.

Testy po opravách: navigation_geometry + scientific_icons + gui_finish_207
12 passed, 1 skipped. Powder clip sonda: 880×841, scrollbar 0.
Finální plná regrese (bez maskování exit codu, kontrola textu výstupu): běží.

## B.9 Finální ONEFILE build (§13)

- Plná regrese na finálním stromu: 1207 passed / 0 failed (sekce 6).
- Commit 1f27c21 (B změny) + 65dfe99 (build infra: version_resource parsuje
  „2.0.8-development“ do numerických VS polí; PhaseStudioUpdater.spec
  obnoven z větve signed-updater-2.0.6, aby byl ONEFILE build reprodukovatelný
  na této větvi — updater se musí stavět PŘED hlavním specem).
- Produkční spec (combined-safe, přímé ONEFILE stahování) vyžaduje
  build/updater/PhaseStudioUpdater.exe — bez něj FileNotFoundError.
- Výstup: viz sekce 5.3 (hash, velikost, sondy).

### 5.3 Finální ONEFILE build 3.16.17-B (produkční spec, commit b0f800e)
```
C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-onefile-2.0.8-20261220-0330-b0f800e\PhaseStudio-2.0.8-development-x64.exe
SHA-256: 8e2b48a00431dee11fe732cfbe13fad1bfb7d70ac4403daa572a99c0e6cdee09
Velikost: 98 630 881 B = 98,631 MB = 94,062 MiB
```
- Vytvořeno z čistého stromu (žádné nemodifikované trackované soubory;
  untracked analytické artefakty stejné jako u všech předešlých buildů —
  proto „dirty" příznak v build-id je u všech buildů této větve včetně
  referenčního b1fc88fb).
- `--version` = 2.0.8-development; `--build-id` = Build b0f800e · 2026-12-20
  02:20 UTC · combined-safe (s předpostaveným updaterem PhaseStudioUpdater.exe).
- Rozdíl proti §5.1: produkční spec (combined-safe) místo testovacího
  `_test_jana_onefile.spec` — o 15,9 MB větší, obsahuje updater a plnou
  distribuci; plná frozen akceptance viz níže.
- **Frozen acceptance harness (`--packaging-acceptance`, offscreen): PROŠEL,
  exit 0** — `ok: true`, ready 0,74 s, offline, wizard_navigation: true,
  superflip_resolution: true, plots: true, hkl_records: 42, controlled
  fixtures, export identity, 17 screenshotů; kompletní JSON + artefakty v
  `build/addendum_3_16_17/onefile_b_frozen_acceptance/`. AVIF v obraze
  formátů přítomen (kontrakt plného buildu).
- Pozn.: starý wrapper-log probe (sekce 5.2) na produkční exe nelze použít
  (jiný vstupní bod standalone.py bez automatického wrapper logu) — proto
  náhrada plnou frozen akceptancí, která je přísnější.
