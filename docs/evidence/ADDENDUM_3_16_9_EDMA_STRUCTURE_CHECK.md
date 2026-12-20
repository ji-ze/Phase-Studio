# Addendum 3.16.9 — EDMA kontrola určování struktury (uživatelská zpráva PrSrMnO)

Datum: 2026-12-18 · Autor: Hermes (glm-5.3 via einfir) · Vstup: uživatelská zpráva
„Mapa mi to imperovalo správně, ale určilo mi to strukturu jen s jedním
atomem. Konverze výsledku do Jany trvá extrémně dlouho."

## Zjištění (OVĚŘENO)

1. **Uživatelův artefakt selhání**: `jobs/w7b_PrSrMnO/PrSrMnO_tmp.m40`
   (2026-12-17 15:16, Jana-nativní Superflip/EDMA běh, nikoli Phase Studio —
   v adresáři není žádný log.txt ani run adresář Phase Studio) obsahuje
   **0 lokalit**; uživatelský model (PrSrMnO.m40 / PrSrMnO_basic.cif,
   F m m m průměrná struktura, magnetická m50: `F-1(abg)`, `unitsnumb 16`,
   `atlist Mn O3 Pr0.5 Sr0.5`) má 6 lokalit. Prázdný m40 se v Janě zobrazí
   jako struktura s jedním reziduálním atomem — shoduje se s hlášením
   „jen s jedním atomem".

2. **Reprodukce na uživatelových datech** (`run_edma_prsrmno_repro.py`,
   superflip modelová hustota z uživatelova CIF + produkční
   `run_edma_on_xplor` s reálným EDMA.exe):
   - A: správná symetrie F -1 (4 centrovací vektory + inverze) + celočíselná
     kompozice na buňku `Mn16 O48 Pr8 Sr8` → **11 lokalit, 0,1 s** (PASS);
   - B: P1 fallback → 26 lokalit (chybná, ale ne „jeden atom");
   - C: per-vzorec frakční `Mn1 O3 Pr0.5 Sr0.5` → EDMA syntakticky odmítá
     („string Pr0.5 does not have the format");
   - D: modelově odvozená frakční `Mn0.125 O0.375 Pr0.0625 Sr0.0625`
     (skutečný výstup `jana_model_composition` pro tento projekt) →
     před opravou EDMA selhání; po opravě automaticky přeškálováno ×16
     na `Mn2 O6 Pr1 Sr1`, poměry zachovány.

3. **Mechanismus defektu**: EDMA klíčové slovo `composition` přijímá pouze
   celočíselné počty. `jana_model_composition` pro smíšená obsazení
   (Pr0.5/Sr0.5) vrací frakční řetězec; `parse_composition_counts`
   dříve aplikoval `max(1, int(round(count)))` per prvek — sub-jednotkové
   počty se zhroutily na jeden atom per prvek a zničily stechiometrické
   poměry řídící EDMA composition-constrained typing.

## Oprava (kód)

- `app.rescale_composition_to_integers()`: přesné LCM přeškálování
  racionálních počtů (Fraction.limit_denominator), poměry zachovány,
  Nejmenší společný násobek jmenovatelů, strop 10000.
- `run_edma_on_xplor()`: kompozice do EDMA .inp se přeškáluje na celá
  čísla (log: „composition rescaled xN to integer counts for EDMA").
- `parse_composition_counts()`: přesné racionální škálování místo
  `max(1, round())`.

## Testy a důkazy

- `tests/test_208_edma_fractional_composition.py` — 16 testů GREEN
  (škálování, poměry, okrajové případy, D-kompabilita).
- `tests/test_208_edma_structure_check.py` — 3 testy GREEN **se skutečným
  EDMA.exe** na uložených reálných W7 mapách (raw ≥ 4 lokality vč. Pb+S,
  deblurred ≥ 2 vč. Pb, frakční kompozice přežije a typuje > 1 lokalitu).
  Skip kdykoliv chybí EDMA.exe nebo evidence mapy.
- Reprodukce: `docs/evidence/phase_studio_2_0_8/edma_prsrmno_repro/`
  (varianty A–D, EDMA_PRSRMNO_REPRO.json).
- Plná pytest sada (2026-12-18, 31 min): **57 failed / 1114 passed / 21
  skipped / 55 subtests passed**. Všechny 19 nových testů tohoto addenda
  prošly. Rozbor selhání: reprezentativní vzorek 5 selhávajících testů
  (wizard_scientific_icons, viewer_alignment_207, about_version,
  legal_content_207) selhává identicky na čistém HEAD 044c1ed v čerstvém
  git worktree (žádné necommitnuté změny, bez EDMA fixu) → selhání jsou
  předexistující/environmentální (git-show LICENSE, offscreen Qt), nikoli
  způsobená touto opravou; test_oauth_ui selhal v sadě, ale samostatně
  prochází (23/23) — flaky při souběžném běhu. OVĚŘENO na vzorku 5 z ~34
  postižených souborů; kompletní bisect všech 57 nebyl proveden.

## Pomalá „konverze do Jany" (NEOVĚŘENO / částečně)

- Všechny zaznamenané handoffy (Zn, W7) trvaly ~5 s (5 map, Jana publikace,
  m80/m81 pár, výběr výsledku). Extrémně pomalá konverze se v našich
  datech NEPROJEVILA.
- Jediný měřitelný dlouhý krok: 12 min 46 s mezi „Opening Jana2020 Result
  Selection" a „Passing the selected result" v běhu w2_Zn_recheck
  (2026-12-17 00:31–00:44) — uvnitř UI dialogu výběru výsledku (část
  může být uživatelská prodleva). Není reprodukováno headless;
  k profilaci je potřeba živý běh na datech uživatele.
- Hypotéza: uživatelův běh byl Jana-nativní (magnetická 16-jednotková
  buňka, satelity); pomalost je na straně Jany, ne Phase Studio handoffu.

## Neužíváno / tvrzení

- Wizard (Jana .inflip cesta) EDMA kompozici bere z inflipu (na buňku,
  celočíselnou — Zn: `Zn8 Cl8 C8 N8 H8`); frakční cesta nastává při
  modelově odvozené kompozici a ve fallbacku přiřazení prvků — obě nyní
  kryty opravou a testy.
- `get_spacegroup_from_name('F-1(abg)')` tiše fallbackuje na P 1 —
  v wizard cestě se nepoužívá (ta striktně odmítá neznámou grupu), ale
  zůstává riziko v jiných cestách: NAVRŽENO k řešení samostatně.
- Buildy zůstávají STALE vůči zdroji (dnes navíc EDMA fix); rebuild až po
  odsouhlasení.
