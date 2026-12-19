# EDMA Native Before/After Proof — bare element set fix (Addendum 3.16.15 §3.4–3.5)

Datum: 19. 12. 2026 · Větev: development/2.0.8-jana-wizard (cc6db61 + dirty)

## Účel

Doložit opravu „one atom per element" (run_0005) **skutečným nativním EDMA
výpočtem** na reálné mapě — ne syntetickým screenshotem ani změněným testem.

## Podklady (ověřené SHA-256)

- Mapa: `audit/new_structures/1549066/branch_B/map_B_deb.xplor`
  (sha256 `b1f2ed71856a90dfb8e66373e6da867c9c149708269b3563fea452cb88dbf16e`)
  — reálná deblur mapa z původního auditu, struktura 1549066,
  skutečná kompozice per cell `C15 H21 N3 O2 S`.
- EDMA exe: `phase_studio_test/jana_test_install/Jana2020/SUPERFLIP/EDMA.exe`
  (sha256 `ea648b36d048102bee3bd56ab02069b054cebc3ec287f4762fe17cb989dbf59b`).
- Společné parametry obou běhů: tatáž buňka/symetrie (P2₁/c, 8 operací),
  `plimit 0.149379`, `maxima all`, `fullcell no`, `centerofcharge yes`,
  `chlimit 0.2500`, `chlimlist 0.0057 relative`.

## Nativní běhy (všechny exit 0, reálný EDMA.exe)

### BEFORE — fabrikované počty (staré chování, příčina run_0005)

`before_fabricated.inp`: `composition C1 H1 N1 O1 S1` +
`numberofatoms composition` (přesně to, co starý kód vyrobil z elementové
sady `C H N O S`).

**Výsledek `before_fabricated.m40`: JEDEN atom (S1).**
Fabrikovaná stechiometrie 1/1/1/1/1 s `numberofatoms composition` zlikvidovala
typing téměř úplně. V run_0005 (I Br Zn N C) se projevilo jako přesně
„5 sites detected / jeden atom od každého prvku".

### AFTER — holá elementová sada (nové chování)

`v1_bare_elements.inp`: `composition C H N O S` (bez počtů),
`numberofatoms` VYNECHÁNO.

**Výsledek `v1_bare.m40`: 37 typovaných sitů (20 S, 12 C, 3 O, 2 N).**
EDMA přijímá elementovou sadu jako compulsory composition pro m40 export
a typuje VŠECHNA významná maxima. Nejvyšší maximum S1 (0.649790 0.540550
0.193850) sedí na referenční S1 z původního auditu (1549066_B_t0p5_edma.cif).

### Kontrola: původní kontrakt s explicitními počty nezměněn

Originální audit vstup (`composition C15 H21 N3 O2 S` + `numberofatoms
composition`, soubor `1549066_B_t0p5_edma.inp`) nadále produkuje 57 typovaných
atomů — chování pro kompozice SE známými počty není dotčeno (viz také
`test_edma_composition_intel_exposes_bare_element_pool`).

## Zjištění o EDMA kontraktu (nativně ověřeno)

1. `composition` je **compulsory** při `m40forjana yes` — bez něj EDMA
   odmítne vstup („Error, the compulsory keyword composition is missing"),
   i když vrátí exit 0 (nekontrolovatelné tiché selhání!).
2. EDMA **přijímá** `composition` jako čistou elementovou sadu bez počtů.
3. `numberofatoms composition` bez známých počtů omezuje typing na
   fabrikovaný rozpočet (příčina „one atom per element").

## Implementovaná oprava (souhrn)

Dvě nezávislé příčiny, obě opraveny:

1. **Fabrikace počtů** (`integerize_composition_for_edma`): čistě elementová
   sada dostala count=1 → `numberofatoms composition` uzavřel typing na
   1 sit/element (run_0005: „I Br Zn N C" → 5 sitů, jeden od každého prvku).
2. **m40 hlavička vs tělo** (`parse_edma_jana_m40_sites` + nová
   `normalize_edma_m40_header`): nativní EDMA při bare setu zapíše do
   hlavičky m40 počet z kompozice (1), ale do těla VŠECHNY typované maxima
   (52). Parser bral hlavičku jako počet sitů → CIF model byl zkrácen na
   JEDEN atom. Nyní: parser čte všechny site řádky (hlavička je jen dolní
   mez); `normalize_edma_m40_header` po běhu EDMA opraví hlavičku na
   skutečný počet řádků (řádky nedotčeny), aby Jana interchange byl
   konzistentní.

- `edma_composition_intel()` (nové, app.py): vrací
  `(integer_text, bare_element_text, notes)`. Čistě elementová sada →
  `("", "I Br Zn N C", [poznámka o neznámých počtech])`; smíšená/úplná
  formule → původní sémantika (holý element ve formuli = 1, hlasitě v
  poznámce).
- `run_edma_on_xplor()`: holá elementová sada → `composition <prvky>` bez
  počtů (jen pro m40 export), `numberofatoms` se nezapisuje; explicitní
  počty → beze změny; po běhu EDMA se m40 hlavička normalizuje.
- `autosolve_window` / `ReviewPanel`: label „Detected ASU sites (EDMA
  proposal)" místo „ASU composition", když běh neměl známé počty
  (§3.6).
- Run log: „[EDMA] composition counts not provided for: I, Br, Zn, N, C
  (bare element set); EDMA typing left unconstrained …" + „[EDMA] m40
  header corrected: declared 1 atoms, 52 typed site rows …".

## Stage-level nativní důkaz (produkční kód, ne ruční .inp)

`run_edma_on_xplor` nad `map_B_deb.xplor` s `ReferenceContext(composition="I
Br Zn N C")`, write_m40=True, plimit 3σ (2026-12-19):

- vstup `.inp`: `composition I Br Zn N C`, BEZ `numberofatoms`, `m40forjana yes`
- nativní EDMA: 52 typovaných maxim (Br 19, Zn 23, I 3, N 3, C 4)
- m40 hlavička opravena 1 → 52 (řádky nedotčeny)
- **CIF: 52 sitů** (před opravou: 1) · site_counts.json: cif_sites 52 =
  raw 52 = jana_m40 52 · independent ASU 52

## Regrese

`tests/test_208_edma_fractional_composition.py`:
- `test_integerize_never_fabricates_bare_element_sets` (run_0005),
- `test_edma_composition_intel_exposes_bare_element_pool`,
- `test_edma_writer_bare_element_set_routes` (m40 i ne-m40 cesta writeru).

`tests/test_208_edma_cif_m40_parity.py`:
- `test_parse_edma_jana_m40_sites_reads_all_rows_when_header_underdeclares`,
- `test_normalize_edma_m40_header_corrects_underdeclared_count`,
- `test_normalize_edma_m40_header_leaves_consistent_file_alone`.

Výsledek cílených suit: 38 passed (fractional_composition, cif_m40_parity,
edma_threshold, review_edma, structure_check).

## Soubory

Vše v `build/addendum_3_16_15/edma_native_proof/`: vstupy obou běhů
(`before_fabricated.inp`, `v1_bare_elements.inp`, `after_unconstrained.inp`),
výstupy (`.coo`, `.m40`) a `PROOF_INPUT_SHA256.txt`.

## NEOVĚŘENO

Aplikace na skutečný projekt VE047 (run_0005) — inflip a EDMA artefakty
nejsou na tomto PC; po dodání uživatelem lze tentýž before/after spustit
na reálné mapě VE047.
