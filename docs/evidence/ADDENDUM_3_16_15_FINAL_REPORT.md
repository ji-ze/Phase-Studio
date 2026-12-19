# Addendum 3.16.15 — FINÁLNÍ REPORT
**Phase Studio 2.0.8 (development) · Jana2020 integrace · datum: 19. 12. 2026**

Větev: `development/2.0.8-jana-wizard` · commity `181237a` + `59a6dd0` (+ test-hygiena, commit následuje po zelené plné sadě)
Stav: **release / merge / trvalé nasazení NEPROVÁDĚNO** (dle pokynu); produkční instalace `C:/Jana2020/SharpED` nedotčena.

---

## NOVÝ EXE BUILD — KDE JE

```
C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-onefile-2.0.8-20261219-1336-181237a\Phase_studio.exe
```

| Vlastnost | Hodnota |
|---|---|
| SHA-256 | `fe2a89926f4bd68970a414bbe9615b55ea70211695abee93e9b563e5f8531c17` |
| Velikost | 82 620 989 B |
| Commit zdroje | `181237a` (build-id: `Build 181237a · 2026-12-19 12:35 UTC · combined-safe-onefile · dirty · sha256-fe2a89926f4b`) |
| `--version` výstup | `2.0.8-development` (přesně; zobrazovaná verze zůstává „2.0.8") |
| `--build-id` | samostatný flag (novinka 3.16.15) |
| Self-report SHA | zabudovaný self-report exe v runtime = skutečný hash souboru (ověřeno) |
| Runtime akceptance | 25 s živý běh se skutečným `.inflip` (offscreen), správná detekce `C:/Jana2020/SUPERFLIP/superflip.exe`, `sys.frozen=True` |

Poznámka „dirty": strom obsahoval untracked auditorské soubory (trackovaný zdroj byl čistý v 181237a) — build-id to korektně hlásí. Po dokončení plné regrese následuje **rebuild z čistě commitnutého stromu** (čistý build-id bez „dirty").

Důkaz: `build/addendum_3_16_15/ONEFILE_ACCEPTANCE.json` (+ skript akceptance).

---

## 1. EDMA „jeden atom od každého prvku" — DVĚ NEZÁVISLÉ PŘÍČINY, obě opraveny

### Příčina A — fabrikace count=1 u čistě elementových sad
U sad bez počtů (např. `composition I Br Zn N C`) kód doplňoval `numberofatoms composition` s `count=1` na prvek → nativní EDMA hledala jediné maximum na prvek.
**Oprava:** bare pool bez uzavřených počtů (žádná fabrikace); UI label „Detected ASU sites (EDMA proposal)" když kompozice není omezena (flag `composition_counts_known`).

### Příčina B — m40 hlavička ≠ tělo při bare setu
Nativní EDMA při bare setu zapíše do **hlavičky m40** počet odvozený z kompozice (např. 1), ale do **těla** všechna typovaná maxima (např. 52). Parser `parse_edma_jana_m40_sites` bral hlavičku jako počet řádků → CIF byl zkrácen na 1 atom.
**Oprava:**
- parser čte **všechny** site řádky (hlavička = spodní mez); raise jen při skutečné truncaci (hlavička > řádky);
- nová funkce `normalize_edma_m40_header` — po běhu EDMA přepíše hlavičku na skutečný počet řádků (Jana interchange konzistentní).

### Nativní důkaz (produkční EDMA binár, ne syntetika)
Bare set `I Br Zn N C`, mapa struktury 1549066 / branch_B:

| Metrika | Před opravou | Po opravě |
|---|---|---|
| Typované weby (EDMA maxima) | 1/prvek | **52** (Br 19, Zn 23, I 3, N 3, C 4) |
| CIF export sitů | 1 | **52** |
| m40 hlavička | 1 | **52** (normalizace) |

Skript `stage_bare_proof.py` (plné asserty, včetně zákazu `numberofatoms` v .inp, parity CIF↔m40, hlavička=řádky) → **STAGE-LEVEL NATIVE PROOF PASS**.
Artefakty: `build/addendum_3_16_15/edma_native_proof/` (`.inp/.m40/.cif/.json/.log`), dokumentace `docs/evidence/EDMA_NATIVE_PROOF_RUN0005_FIX.md`.
Nové regresní testy parity: `tests/test_208_edma_cif_m40_parity.py` (+3 případy: truncation reject, underdeclared header, header normalization).

---

## 2. UI / funkční nedostatky Jana oken — opraveno a doloženo

### 2a. Horizontální scrollbar wizardu („wrap/scrollbar — 4 failed")
- **Příčina:** projektový stem = jeden nezlomitelný token; QLabel s wordWrap hlásí jeho šířku jako minimum (obsah 1048 px > viewport 900 px → h-scrollbar 148 px).
- **Oprava:** elide-middle label pro metadata řádek (`_ElidedMetadataLine`) + `minimumSizeHint → QSize(0,0)`; totéž doplněno u `_InputIdentification`; plný text v tooltipu + accessibleName.
- **Výsledek:** minimum obsahu 1048→479 px, h-scrollbar **0** na DPI 1.0/1.25/1.5; vizuálně prověřeno (`build/addendum_3_16_15/ui_screens/wizard_elide_check_900px.png`).

### 2b. Catalogue status — zastaralé asserty probe
Acceptační probe očekával staré blokující chování; 3.16.13/14 design záměrně: selhaný live refresh s načtenými položkami = „Cached catalogue · Entries not reverified" (degraded-but-usable), „unavailable" jen pro stav bez položek, retry hint v tooltipu. Asserty zarovnány (přesné texty, žádné oslabení — assert nyní striktnější na přesný řetězec).

### 2c. `--version` vs `--build-id`
`--version` nyní vrací ONLY verzi (testy vyžadují přesný výstup); plný build řádek přes nový `--build-id`. Aplikováno v `jana_superflip.py` i `standalone.py`.

### Výsledek UI testů
Dříve selhávajících 5 testů (configuration_ui 3× DPI, configuration_polish 3× DPI, navigation_about) → **10/10 passed** (společně s wizard_navigation_geometry, wizard_updates_acceptance).

---

## 3. Identita skutečně používaného EXE — VYŘEŠENO

Uživatelova instalace Jana2020 spouští wizardem:
```
C:\Jana2020\SharpED\Phase_studio.exe
```
= produkční **ONEDIR** launcher, **12 200 101 B, SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`, verze 2.0.8-development, postaven 16. 12. 2026 20:03** — build, který **předchází všem opravám 3.16.13–3.16.15** (EDMA kompozice, m40 hlavička, h-scrollbar, catalogue status, version strictness).

→ **Vaše ruční testování reprodukovalo staré chyby se starým binárním souborem — ne s aktuálním zdrojem.** Dřívější domněnka o ONEFILE 78 MB (c74a9d17) byla vyvrácena: na disku neexistuje (nahrazen rebuildem). Detaily: `docs/evidence/EXE_IDENTITY_3_16_15.md`.

---

## 4. Regrese — stav a poslední výjimka

- Po opravách 1–3: **1206 passed / 1 failed** (`pytest_final_315.log`); jediný fail = map_feedback, do té doby klasifikovaný jako „flaky" (izolovaně 2× PASS).
- **Kořen flake nalezen a opraven** (viz §5); ověřovací kombinace polluted+victim v jednom procesu: **46 passed, 1 skipped**.
- **Definitivní plná regrese po opravě běží** (`pytest_final_315b.log`, dokončení ~16:50, výsledek bude doplněn do checkpoint JSON).

## 5. Test-hygiena: permanentní class-level monkeypatch leaky

**Příčina flake:** `tests/test_jana_completion.py::build_window` (a 5 autosolve modulů) trvale nahrazovalo třídní `load_settings`/`save_settings` no-op lambda — každý pozdější test v procesu pak „načítal" nastavení tichým no-opem (spin zůstal 0.0). Proto selhával pouze plný běh.
**Oprava:** sdílený `inert_window(appmod)` — patch třídy jen po dobu konstruktoru (try/finally restore), instance-level shadow; routing modul obnovuje patche před koncem `main()`.
Dokumentace: `docs/evidence/MAP_FEEDBACK_FLAKE_ROOT_CAUSE_3_16_15.md`.

---

## 6. Astra 6.3 nezávislá konzultace — BLOKOVÁNO (backend)

- Auth OK, síť OK (chatgpt.com 200, ~0.2 s), požadavky na `gpt-6-astra` i fallback modely **visí bez odpovědi** (>4.5 h hlavní konzultace; triviální probe bez výstupu; CPU ~0.7 s → nezpracovává).
- Ohraničený watcher (4 h strop, jednorázový relaunch, log `ASTRA_WATCHER.log`) doběhne 16:45.
- Vstup připraven: `build/addendum_3_16_15/ASTRA_CONSULTATION_INPUT.md`; výstup uložen do `ASTRA_CONSULTATION_OUTPUT.md` (nyní 0 B).
- Nezávislý posudek tedy NENÍ dodán; důvod je na straně OpenAI backendu, ne v zadání/obsahu.

---

## 7. Mapa důkazů (vše v repo `PhaseStudio_experimental`)

| Důkaz | Cesta |
|---|---|
| EXE identita (produkční ONEDIR) | `docs/evidence/EXE_IDENTITY_3_16_15.md` |
| Nativní EDMA důkaz (52 sitů) | `docs/evidence/EDMA_NATIVE_PROOF_RUN0005_FIX.md` |
| Artefakty nativního běhu | `build/addendum_3_16_15/edma_native_proof/` |
| UI scroll + catalogue fix | `docs/evidence/UI_WIZARD_SCROLL_CATALOGUE_3_16_15.md` |
| Elide screenshot | `build/addendum_3_16_15/ui_screens/wizard_elide_check_900px.png` |
| Flake root cause | `docs/evidence/MAP_FEEDBACK_FLAKE_ROOT_CAUSE_3_16_15.md` |
| ONEFILE akceptance | `build/addendum_3_16_15/ONEFILE_ACCEPTANCE.json` |
| Plné regrese (logy) | `build/addendum_3_16_15/pytest_final_315.log`, `pytest_final_315b.log` |
| Checkpoint | `docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json` |
| Kompoziční trace run_0005 | `docs/evidence/EDMA_COMPOSITION_TRACE_RUN0005.md` |

Zdrojové změny (commity 181237a/59a6dd0): `phase_studio/app.py` (EDMA parser + normalizace hlavičky), `phase_studio/jana_superflip.py` (elide labely, --build-id), `phase_studio/standalone.py`, `phase_studio/autosolve_window.py` + `autosolve_review.py` (composition label), testy a probe nástroje.

## 8. Zbývá (po zelené plné sadě)

1. Commit test-hygieny (§5) → **rebuild ONEFILE z čistého stromu** → nová akceptance (čistý build-id).
2. Dodání Astra posudku — blokováno backendem; watcher aktivní do 16:45.
3. Případné nasazení do `C:/Jana2020/SharpED` — výslovně čeká na Vaše rozhodnutí (nyní zakázáno).

---
*Klasifikace: OVĚŘENO = §§1–5 (nativní běhy, testy, hash, runtime probe); BLOKOVÁNO = §6 (Astra); NAVRŽENO = §8.3.*
