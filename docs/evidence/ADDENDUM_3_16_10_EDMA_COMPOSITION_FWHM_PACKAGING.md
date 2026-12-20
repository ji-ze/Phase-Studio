# Addendum 3.16.10 — nezávislé ověření EDMA kompozice, FWHM preflight, inventura distribucí

Datum: 2026-12-18 (Europe/Prague) · HEAD `044c1ed` + necommitované změny pracovního stromu
· větev `development/2.0.8-jana-wizard` · **žádný release, merge, publikace ani nasazení**.

Legenda: **OVĚŘENO** / **NEOVĚŘENO** / **BLOKOVÁNO** / **NAVRŽENO**.

## 1. Význam kompozice očekávané EDMA (OVĚŘENO)

EDMA `composition` keyword (Superflip/EDMA konvence) = **počty atomů v celé
jednotkové buňce, celá čísla**. Není to stechiometrický poměr, není to Z,
není to obsah ASU ani samotná multiplicita:

- ASU (atom_site v CIF) → orbita: multiplicita = počet symetricky
  unikátních pozic v buňce (CIF `_atom_site_symmetry_multiplicity` nebo
  expanze symetrií).
- **Per-cell počet prvku = Σ pozic (multiplicita × occupancy)**;
  u mixed occupancy přispívá každá složka svou occupancy.
- Z = počet formulek na buňku: per-cell = Z × atomy na formuli (s occupancy).
- Vztah: per-cell = ASU × multiplicita × occupancy (součet přes orbity).

**Ověřeno na PrSrMnO_basic.cif** (Fmmm, IT 69, multiplicita 8 u všech pozic):

| pozice | typ | mult | occ | příspěvek/buňku |
|---|---|---|---|---|
| (0, 0.2506, 0) | Pr / Sr (mixed) | 8 | 0.5 / 0.5 | 4 Pr + 4 Sr |
| (0.25, 0, 0.25) | Mn | 8 | 1 | 8 Mn |
| (0.213, 0, 0) | O1 | 8 | 1 | 8 O |
| (0, 0, 0.2884) | O2 | 8 | 1 | 8 O |
| (0.25, 0.25, 0.25) | O3 | 8 | 1 | 8 O |

→ **Pr4 Sr4 Mn8 O24** (40 atomů/buňku; Z = 8 vůči ABO3; 5 nezávislých ASU
pozic, z toho 1 mixed Pr/Sr).

Aplikace počítá správně: `composition_from_full_cell_atoms()` na tomto CIF
vrací `Pr4 Sr4 Mn8 O24`; `integerize_composition_for_edma()` ho nechá beze
změny (ověřeno spuštěním).

**Chyba v předchozím auditu (opraveno):** experimenty E/F/G v 3.16.9
používaly ručně odvozené `Pr8 Sr8 Mn4 O24` a `SpaceGroup("F -1")` — obojí
špatně (ignorovalo occupancy 0.5 a multiplicitu 8). Předchozí „7 / 11 pozic"
srovnání proto nebylo validní proti referenci. Opravené experimenty E2/F2/G2/H2
jsou v `run_edma_scale_experiments_v2.py`; výstup
`edma_prsrmno_repro/EDMA_SCALE_EXPERIMENTS_V2.json`.

## 2. LCM inflace vs. per-cell zaokrouhlení (OVĚŘENO)

- `rescale_composition_to_integers()` (LCM) uměle nafukuje rozpočet:
  `Mn0.12345679` (10/81, `limit_denominator(10000)`) → LCM → **Mn10**, tedy
  81× nafouknutý počet atomů jedné pozice. LCM je proto ponechán jen pro
  poměrové přiřazení prvků (`parse_composition_counts`), **ne pro EDMA**.
- `integerize_composition_for_edma()`: zaokrouhlí na nejbližší celé (půl
  od nuly), prvky < 0.5/buňku vypustí s poznámkou, varuje při součtu < 1 atom
  na prvek (text „per formula/ASU").
- Testy: `test_208_edma_fractional_composition` 20 passed,
  `test_208_edma_structure_check` 4 passed (včetně 10/81), nový
  `test_208_inflip_fwhm_zero_valid_preflight` 6 passed.
- Zelený unit test s upravenou assertnou **není** vědecký důkaz; tím je běh
  EDMA na téže mapě (níže).

EDMA běh na uložené mapě (`EDMA.exe` z C:\Jana2020\SUPERFLIP), stejná mapa,
mění se jen kompozice:

| experiment | kompozice | pozic | typy |
|---|---|---|---|
| **E2** správná per-cell | Pr4 Sr4 Mn8 O24 | **6** | Pr, Mn, Mn, O, O, O |
| F2 5× nafouknutá | Pr20 Sr20 Mn40 O120 | 9 | Pr, Pr, Pr, Sr, Sr, Sr, Mn, Mn, Mn (žádný O) |
| G2 zlomková per-cell | Pr3.96 Sr3.96 Mn8.04 O23.5 | 6 | shodné s E2 |
| H2 hraniční (7.877) | Pr4 Sr4 Mn7.877 O24 | 6 | shodné s E2 |

→ Per-cell zaokrouhlení reprodukuje E2 (žádná inflace); 5× nafouknutý
rozpočet zaplní falešná těžká maxima a ztratí kyslíky — přesně škoda, kterou
LCM způsoboval. G2/H2 shodné s E2 = rounding end-to-end funguje.

## 3. EDMA výsledek vs. validovaná reference (OVĚŘENO; oddělení chyb)

Model = 5 nezávislých pozic: mixed A (0,0.2506,0), Mn (0.25,0,0.25), O1
(0.213,0,0), O2 (0,0,0.2884), O3 (0.25,0.25,0.25).

| E2 pozice (typ) | nejbližší model | d / Å | verdikt |
|---|---|---|---|
| Pr (0, 0.2507, 0) | Pr/Sr mixed A | 0.001 | ✓ pozice, ✓ typ (jen jedna složka mixed) |
| Mn (0.25, 0, 0.25) | Mn | 0.000 | ✓ |
| Mn (0.2348, 0, 0.0027) | O1 | 0.165 | ✓ pozice maxima, **✗ typ** (má být O) |
| O (0.0026, 0, 0.266) | O2 | 0.173 | ✓ |
| O (0.25, 0.2472, 0.25) | O3 | 0.022 | ✓ |
| O (0.5, 0, 0) | — (O1 2.155) | ≥2.155 | **✗ falešné maximum** |

- **Počet pozic:** 6 typovaných vs. 5 nezávislých modelových → 1 falešné max.
- **Duplicity:** minimální separace dvou typovaných pozic 1.862 Å (Mn–O) —
  žádné duplicitní/překrývající pozice.
- **Symetrie:** výstupní CIF nese `F m m m`, `_space_group_IT_number 69` —
  symetrie zachována (žádný pád do P1).
- **Obsazení:** EDMA neumí mixed occupancy; mixed (Pr,Sr) je reprezentován
  jedním typem (Pr) a Sr se ve výstupu neobjeví, přebývající Sr rozpočet
  spotřebuje typování. Souřadnice A-pozice zůstává správná (0.001 Å).
- **Oddělení chyb:**
  - **Phase Studio (opraveno):** chybná škála kompozice pro EDMA (LCM inflace;
    sub-buňkové texty → „1 atom"), nyní per-cell rounding.
  - **Nativní Jana/EDMA (neopravujeme, reportujeme):** typování mixed
    occupancy (Pr/Sr → jediný typ), záměna O1→Mn podle náboje, 1 falešné
    maximum při nízkém prahu (0.5 σ). Historické „0 sites" z nativního Jana
    běhu (`PrSrMnO_tmp.m40`, 3.16.9) zůstává nativní chyba, ne PS.
  - Starší W7 audit (`W7_EDMA_IDENTITY_REFERENCE_AUDIT.md`) uzavřel srovnání
    na referenčních COD strukturách; beze změny.

## 4. INFLIP I/FWHM parser a preflight při nule validních reflexí (OVĚŘENO + opraveno)

- **Příčinná osa „150 z 150 neplatných":** FWHM je šířka píku; filtr
  `filtered_reflections()` vyřadí každý záznam s chybějící/nekladnou šířkou.
  Inflip s `dataformat intensity fwhm` a sloupcem šířky 0.0 (nebo chybějícím)
  → všechny záznamy neplatné. Ověřeno syntetickým inflip (150 záznamů,
  width 0.0) end-to-end: mód se rozpozná jako INTENSITY_FWHM, extrakce
  zachová 5 sloupců, `read_hkl` dá sigma=0.0, filtr → 0, breakdown
  „150 x missing or nonpositive FWHM width".
- **Parser:** `_verified_embedded_reflection_data_mode_from_inflip` pro FWHM
  vyžaduje přesnou šířku 5 sloupců (h k l I width); extrakce nepřidává dummy
  sloupce, když je `fwhm` deklarován; dataitemwidths inference ověřena.
- **BUG (opraveno):** po filtru se jen zalogoval počet a běh pokračoval —
  prázdný reflexní set šel do zápisu HKL a spuštění Superflipu, který nemá
  co dělat a nevytvoří výstup. Nyní `ensure_executable_reflections(refl,
  current, data_mode)` před zápisem HKL vyhodí `ValueError` s rozpisem
  důvodů vyloučení (non-finite / negative value / missing or nonpositive
  FWHM width / excluded by active filters) a s návodem (FWHM: kladná šířka
  nebo dataformat/dataitemwidths; jinak sloupec hodnoty, threshold, d_min).
  Napojeno v místě input policy (app.py, `current_reflections`).
- **NEOVĚŘENO:** originální soubory/log z onoho PC nejsou v repu (hledáno:
  „150", „invalid reflex", „I/FWHM") — nelze potvrdit, zda jejich příčinou
  byly nulové šířky nebo significance threshold. Počet 150/150 přesně
  odpovídá ose nulové šířky FWHM; preflight nyní každý z těchto případů
  zastaví s čitelnou příčinou místo tichého běhu Superflipu.

## 5. Inventura a bezpečná minimalizace ONEFILE / ONEDIR (OVĚŘENO)

Před: ONEDIR 190,243,894 B (1005 souborů), ONEFILE 82,596,149 B.
Rozpad ONEDIR: PySide6 85.3 MB (z toho plugins 5.8), numpy.libs 21.2
(OpenBLAS), matplotlib 13.9 (mpl-data 9.1), PIL 11.2, cryptography 10.3,
numpy 6.4, gemmi 5.0, phase_studio 2.8.

Provedeno (jediná změna specu): `excludes += "PIL.AvifImagePlugin"`.
PIL není v kódu Phase Studio importován vůbec; AVIF se nikdy neotvírá;
`_avif.pyd` (7.9 MB) je mrtvá váha z Pillow registrace pluginů.
Výsledek: **ONEDIR 182,354,271 B (1004 souborů, −7.9 MB)**, `_avif` pryč,
PIL složka 11.2 → 3.36 MB. ONEFILE přebuildován ze stejného specu:
**78,267,671 B (−4.3 MB)**.

NAVRŽENO (neužito, každé vyžaduje samostatný acceptance běh):
- Qt Quick/Qml stack (~12+ MB; kód Phase Studio je QWidgets, žádná reference
  na QtQuick/Qml) — existující experimentální varianta
  `without-qt-quick-experimental` se nepromuje.
- `opengl32sw.dll` 20.6 MB (softwarový GL fallback; žádný QOpenGLWidget).
- imageformats qwebp/qtiff ~1.5 MB.

NEOVĚŘENO: startup benchmark dle 3.16.8.1 (OS spawn → interaktivní Wizard,
warm/cold, 2–3 opakování, TEMP peak, RAM stromu, shutdown) v tomto průchodu
neměřen — startup-only acceptance dal jen orientačně ready 1.95 s (ONEDIR) /
0.88 s (ONEFILE), což není benchmark.

## 6. Buildy (OVĚŘENO)

Oba ze stejného snapshotu (HEAD 044c1ed + working-tree změny včetně
`integerize_composition_for_edma`, preflight guardu, handoff long-path
opravy a packaging trimu), vývojový build, bez release:

- **ONEDIR:** `C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-Jana2020-2.0.8-development\`
  · EXE 12,203,526 B · SHA-256 `bebce2fca99acdd4111188d067c7a7db2837ed7b3be3f32922dbf7680e3f0b64`
  · distribuce 182,354,271 B / 1004 souborů.
- **ONEFILE:** `C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-Jana2020-2.0.8-development-onefile\Phase_studio.exe`
  · 78,267,671 B · SHA-256 `c74a9d173e056edb133074e65e0c87b9dbf3aa45f3940dcb39ae7787a6dfc521`.

Smoke (startup-only `--packaging-acceptance`, offline, kontrolované fixtury):
ONEDIR `ok=true, visible=true, title "Phase Studio 2.0.8 for Jana2020",
version 2.0.8-development` (ready 1.95 s); ONEFILE stejně (0.88 s).
Reporty: `build/addendum_3_16_10/startup_onedir/acceptance.json`,
`build/addendum_3_16_10/startup_onefile/acceptance.json`.

NEOVĚŘENO na nových buildech: plný workflow (inference, multi-round, Result
Selection, Pass to Jana2020) a nativní Jana spuštění — určeno pro ruční
testování uživatele. Produkcní `C:\Jana2020\SharpED\Phase_studio.exe`
nedotčena (hash `a09728a3…22ac`).

## 7. Registr a otevřené položky

- Původních 57 selhávajících testů ponecháno v registru; předexistující stav
  ověřen pouze u vzorku 5 testů (ne u všech 57) — dle zadání.
- Otevřeno: externí PC 150/150 (bez originálních logů), plný acceptance
  nových buildů, startup benchmark, repartitioning/symmetry/performance
  položky z fronty (beze změny v tomto průchodu).
