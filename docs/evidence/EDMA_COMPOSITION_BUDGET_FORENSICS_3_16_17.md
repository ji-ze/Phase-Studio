# EDMA kompozice — forenzní audit jednoatomového výsledku (3.16.17 §4, část 1)

Datum: 19. 12. 2026 (večer) · větve `development/2.0.8-jana-wizard`, HEAD `56fed5f`
Nástroje: reálný `EDMA.exe` (izolovaná testovací instalace `phase_studio_test/jana_test_install`),
reálná mapa `audit/new_structures/1549066/branch_B/map_B_deb.xplor`
(SHA-256 7a936d54587e25245dd66e75ae0e1cb9ccabbb47912b533a868d3f7ab9d1a579 po normalizaci),
produkční kódová cesta `run_edma_on_xplor` (ne mock).

## Hlášený symptom (uživatel)

`fujita-B18-fullmeasurement_auto_Superflip.inflip` (monokrystal, 3 kola, UNIVERSAL,
EDMA threshold 0.50 σ) → výsledkem 1 atom jódu; Run Overview: 1 displayed site,
1 independent heavy ASU site, ASU composition I1; Result Selection: 1 CIF site,
1 native Jana model site.

## Dokumentace (EDMA manuál — ověřeno)

- `composition` = počty atomů prvků **v celé jednotkové buňce** (nikdy per-ASU/per-formula).
- **H v kompozici je vždy ignorováno** (H nejde vidět jako separátní maxima).
- `numberofatoms composition` = výsledná struktura je **vynucena do kompozice**
  (EDMA typuje maxima tak, aby výsledek odpovídal zadaným počtům).
- `numberofatoms <N>` = tolik symmetry-independent atomů, aby celkový počet v buňce = N.
- `m40forjana` exportuje vytypované pozice; **hlavička m40 = počet atomů podle
  kompozice (ASU), NIKOLI garantovaně počet řádků** — viz měření A níže.

## Empirické měření (stejná mapa, 0.50 σ, numberofatoms composition)

| Varianta | composition předaná EDMA | raw maxim | m40 (hlavička/typy) | CIF sites | Význam |
|---|---|---|---|---|---|
| A | `I4 Br4 Zn4 N16 C32` (správně per buňku, Z=4) | 106 | 16 / 16 | 16 (I1 Br1 Zn1 N4 C9) | plný model ✓ |
| B | `I1 Br1 Zn1 N4 C8` (pod-rozpočet, per-ASU styl) | 106 | 4 / 4 | 4 (I1 N1 C2) | **kolaps: Br i Zn zcela zmizely, jen nejsilnější maxima** |
| C | `I1` (jód jako jediný prvek) | 106 | 1 / 1 | **1 (I1)** | **PŘESNĚ hlášený symptom** |
| D | `I4 Br4 Zn4 N16 C32 H32` (+ H) | 106 | 16 / 16 | 16 | H ignorováno ✓ (manuál potvrzen) |

Klíčové hodnoty z run-logu varianty A/D: „raw detected 106 · independent ASU 16 ·
Jana m40 16 · composition-constrained selection".

## Závěry (OVĚŘENO)

1. **Threshold 0.50 σ NENÍ příčinou jednoatomového výsledku** — nad 0.5 σ je
   na měřené mapě 106 maxim; práh sám o sobě nikdy nezredukuje výsledek na 1 pozici.
2. **Jediný mechanismus, který z ~100 maxim udělá přesně 1 atom jódu, je
   kompoziční rozpočet `I1` (jód jediný prvek s počtem ≈ multiplicita pozice)
   + `numberofatoms composition`.** Varianta C je bitovou reprodukcí symptomu.
3. **Pod-rozpočtované počty (per-ASU/per-formula zadané jako per-cell) degradují
   výsledek tichým zahazováním prvků** (varianta B: Br a Zmizly úplně) —
   EDMA typuje jen nejsilnější maxima do rozpočtu.
4. **První číslo M40 hlavičky NENÍ automaticky počet řádků** (uživatelova výzva
   potvrzena): varianta A má hlavičku 16 při 16 typed sites podle oficiálního
   parseru, ale ruční počet fyzických řádků je 14 (formát řádků není uniformní);
   v bare-set případě (3.16.15, run_0005) EDMA napsal hlavičku 1 s 52 řádky.
   `normalize_edma_m40_header` zvyšuje hlavičku POUZE když řádků > deklarovaných
   (jednosměrná ochrana), tělo m40 nikdy nepřepisuje — směr opravy je bezpečný.
5. **H v kompozici neškodí** (B18H22 vstup tedy sám o sobě nemůže způsobit kolaps).

## NEOVĚŘENO (vyžaduje soubory uživatele)

- Skutečný obsah `composition` řádku ve fujita inflipu (per-cell vs per-ASU vs I-only).
- Které buildy byly skutečně spuštěny (run log s self-report SHA chybí na tomto stroji;
  soubory projektu nejsou k dispozici — C:/, E:/ prohledány podle názvu).
- Role 3 SharpED kol (UNIVERSAL) a totožných metrik R/CC/C3 (viz samostatný audit §5).

## Požadované soubory od uživatele (pro uzavření příčiny)

1. `fujita-B18-fullmeasurement_auto_Superflip.inflip` (originál).
2. Celý run-adresář Phase Studio z problematického výpočtu
   (`…/run_0001/…`: log.txt s „Wrapper executable SHA-256", `*_edma.inp`,
   `*_edma.m40`, `*_edma.cif`, `.coo`, EDMA logy, handoff kandidát).
3. Jana2020 projekt po importu (m40/m50/cif, co Jana skutečně načetla).
4. Případně referenční strukturu FujitaMOF·anti-B18H22 (pokud existuje).

## Dodatek (3.16.17, na výzvu uživatele): rozbor „14 řádků M40 vs 16 CIF pozic"

Žádný rozpor v datech — **14 byla chyba mého ad-hoc počítadla v analyzačním
skriptu**, ne vlastnost EDMA. Přímým čtením `A_full_cell_edma_edma.m40`:

- soubor má 37 řádků: 1 hlavička + 4 řádky transformační matice + **32 řádků
  atomů = 16 atomů × 2 řádky** (každý atom: řádek s popiskem/souřadnicemi +
  pokračovací řádek s výškou maxima);
- 16 atomů = I1+Br1+Zn1+N1–N4+C1–C9 ✓ = hlavička „16" ✓ = CIF 16 pozic ✓
  (oficiální parser aplikace hlásí 16 typed sites ze stejného souboru);
- mé počítadlo počítalo řádky s ≥7 Whitespace-tokeny začínající písmenem —
  EDMA ale u záporných souřadnic ** občas neoddělí znaménko mezerou**
  (fixed-width sloupce): `C7 … 0.174179-0.005506` a
  `C9 … 0.885645-0.010150` mají 6 tokenů → 2 atomy byly vynechány (14).
- Nativní konsekvence: jakýkoli M40 parser MUSÍ parsovat fixní šířky
  sloupců (ne jen tokenizaci) — produkční parser to dělá a proto hlásí 16.
  Původní nativní výstupy zůstávají nezměněny.

## Artefakty

- `C:/Users/GolemDev/AppData/Local/hermes/cache/scratch/edma_fujita_test2/RESULTS.json`
  (varianty A–C), `RESULTS_D.json` (varianta D), kompletní vstupy/výstupy v podadresářích.
