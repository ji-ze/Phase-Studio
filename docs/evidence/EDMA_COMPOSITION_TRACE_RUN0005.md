# EDMA Composition Trace — run_0005 (Addendum 3.16.15 §3.1–3.2)

Datum: 19. 12. 2026 · Větev: development/2.0.8-jana-wizard (cc6db61 + dirty)

## Účel

Doložit skutečnou trasu „původní Jana formula/composition → parser →
normalizace → interní configuration → skutečný EDMA input" a ověřit
hypotézu uživatele, že seznam elementů bez počtů se nesprávně
transformuje na count=1 pro každý prvek.

## Trasování kódem (OVĚŘENO čtením zdroje + živým během)

### 1. Vstup: Jana metadata → reference context

`phase_studio/app.py:2390 reference_context_from_metadata(...)` staví
`ReferenceContext` z `CrystalMetadata` projektu; `ref_ctx.composition` je
text kompozice tak, jak ji dodal Jana (např. řádek `composition` v .inflip
nebo vzorec z metadat).

### 2. EDMA volání přebírá `ref_ctx.composition`

`phase_studio/app.py:~7573 run_edma_on_xplor(..., composition=ref_ctx.composition, ...)`:

```python
edma_composition, edma_notes = integerize_composition_for_edma(ref_ctx.composition)
if str(edma_composition or "").strip():
    f.write(f"composition {edma_composition}\n")
    f.write("numberofatoms composition\n")
```

Do EDMA inputu se zapisuje `composition <A<n> …>` **a současně**
`numberofatoms composition` — EDMA tím dostává příkaz typovat maxima
přesně podle počtů v buňce.

### 3. Normalizace: `integerize_composition_for_edma` (app.py:1585)

Pravidla pro tokeny:
- `Zn4` → count 4 (explicitní počet).
- `Pr6.8` → zaokrouhleno na nejbližší celé číslo (celočíselné počty v buňce).
- **Holý element bez počtu (`Zn`) → `pending_symbol`; při dalším tokenu
  i na konci: `_store(pending_symbol, 1)` — tedy count=1.**

### 4. Živý důkaz (dnes, source venv, cc6db61):

| vstupní composition | výstup pro EDMA | poznámky |
|---|---|---|
| `I Br Zn N C` | `I1 Br1 Zn1 N1 C1` | žádné varování |
| `Zn4 Cl4 N4 C4` | `Zn4 Cl4 N4 C4` | — |
| `I2 Br2 Zn2 N2 C2` | `I2 Br2 Zn2 N2 C2` | — |
| `Pr6.8 Sr0.5` | `Pr7 Sr1` + poznámky o zaokrouhlení | korektní |

## Závěr k hypotéze (OVĚŘENO na kódu; VSTUP run_0005 dosud chybí)

Pokud inflip projektu VE047 obsahuje pouze elementovou sadu bez počtů
(`I Br Zn N C` — konzistentní s hlášením „initial atomic model not
provided"), trasu je:

elementová sada → count=1 na prvek → `composition I1 Br1 Zn1 N1 C1`
→ `numberofatoms composition` → **EDMA typuje právě 5 maxim — jednu na
prvek.** To přesně odpovídá pozorování uživatele („5 sites detected",
„ASU composition I1 Br1 Zn1 N1 C1", jeden atom od každého prvku).

Nejde tedy o (jen) deduplikaci ve vieweru ani o postprocessing — omezení
vzniká již ve vstupním souboru pro EDMA.

Historie: dřívější LCM nafukování (12-16 screenshot: `Zn4 Cl4 N4 C4`,
16 sites) bylo opraveno zaokrouhlením; u čistě elementové sady ale
zaokrouhlení na 1/1/… zůstává **fabrikovanou stechiometrií**, kterou
uživatel právem odmítá.

## Chybějící vstupy (žádost uživateli — NEOVĚŘENO bez nich)

1. `ID00003630_VE047_Superflip.inflip` (skutečný soubor spuštěný v runu).
2. EDMA input soubor + EDMA výstup z run_0005 (kde je `composition` řádek
   vidět přímo).
3. SHA-256 skutečně spouštěného EXE na druhém PC + cesta Jana launcheru.

## Návrh opravy (NAVRŽENO — čeká na verdikt konzultace Astra (b))

Pokud kompozice obsahuje alespoň jeden holý element bez explicitního
počtu, počty nejsou známy → nezapisovat `composition` ani
`numberofatoms composition` do EDMA inputu (žádná fabrikace stechiometrie);
EDMA nechá typovat maxima volně (odpovídá režimu bez kompozičního
omezení), UI zobrazí „Detected ASU sites (EDMA proposal)" místo
„ASU composition", a do logu/provenance se zapíše „composition counts not
provided — typing unconstrained". Explicitní počty (včetně zaokrouhlení
zlomků) zůstávají beze změny.

Důkaz před/po: cílená reálná EDMA regrese na reálném XPLOR map souboru
(týž map, táž kola) — s elementovou sadou bez počtů EDMA navrhne víc než
5 maxim; s explicitními počty chování beze změny.
