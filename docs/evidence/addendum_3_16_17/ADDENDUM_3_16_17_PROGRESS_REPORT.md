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

- Plná regresní sada (poslední ověřený běh): **1207 passed, 0 failed, 23 skipped**
- Po změnách 3.16.17 byly spouštěny cílené sady: `test_final_wizard_release` (DPI matice) 3 passed; `test_autosolve_window` + routing 3 passed; `ui_focus_checks` 59/59; `gui_polish_acceptance` passed=True (83 artefaktů)
- **NEOVĚŘENO:** plná sada po commitech c4403c8/5aa9b34 — naplánována před finálním buildem (§13)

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
