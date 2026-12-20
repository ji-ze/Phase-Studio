# Addendum 3.16.11 — Audit symetrie elektronové hustoty po SharpED (W7 PbSO4)

Datum: 2026-12-18 (noční autonomní běh)
Větev: `development/2.0.8-jana-wizard`
Evidence: `W7_SYMMETRY_FOURIER_AUDIT_3_16_11.json` + `.log` (téhož adresáře)
Skript: `audit_w7_symmetry_fourier.py` (běh proc_857c9acb9d19, exit 0, 19:0x)

## Otázka

Zachovává SharpED (deblur) prostorovou symetrii elektronové hustoty? Mapa ze
Superflipu je symetrická z konstrukce (Fourierova syntéza v Pnma). Otázka je,
kolik symetrie zbude po reálnoprostorové dekonvoluci SharpEDem a zda
re-symmetrizace v pipeline je nutná/adekvátní.

## Data

Kandidát: `run_0004:sharped:c004:t0.50:ee4f423fc7b4` (cyklus 004, σ 0.50),
mapy 36×30×48, cell (8.4827, 5.4002, 6.9621, 90, 90, 90), 384 pozorovaných
reflexí, 2568 Friedel-párů, 8052 ekvivalentních párů v Pnma, 240
systematických absencí vs 4400 povolených.

## Výsledky

| mapa | Pnma rel. L2 | ekviv. komplexní chyby (RMS/max) | absences/allowed RMS | Fourier vs raw (L2) | fáze silného kvartilu |
|---|---|---|---|---|---|
| raw_superflip (vstup) | 8.5e-7 | 3.5e-5 / 9.2e-4 | 1.8e-7 | 0 (exaktně) | 1.7e-24 rad |
| **deblurred (výstup SharpED)** | **0.2246** | **0.535 / 2.0** | **0.1235** | 0.888 | 0.0477 rad |
| superflip_perform_symmetry | 4.1e-7 | 5.0e-7 / 3.2e-6 | 9.5e-8 | 0.887 | 4.2e-8 rad |
| independent_group_projection | 1.2e-16 | 3.9e-14 | 6.4e-17 | 0.888 | 3.7e-8 rad |

Doplňky:
- Origin search Superflipu ("perform symmetry included"): posun
  (0.9993, 0.9992, 0.9992) ≈ (−7e-4, −8e-4, −8e-4), agreement factor 1.1 %.
- Repartitioning hypotéza (run3/cycle4): deblurred mapa odpovídá vlastní
  očekávané podobě přesně (diff 0, fallback_groups 0); raw mapa i nezávislá
  projekce se od ní liší na 271 hodnotách (RMS 21.9 resp. 13.9 mapových
  jednotek, max ~106 resp. ~65).

## Závěry

1. **OVĚŘENO — výstup SharpED není grupově symetrický.** Relativní L2
   od Pnma-projekce klesá ze 7 řádů (8.5e-7) na 0.225 (≈ 22 %). Ekvivalentní
   body se v amplitudě liší až o 100 %, systematické absence nabudou 12 %
   RMS povolených amplitud. Příčina není bodová nelinearita (klamp na 0 je
   bodová a symetrii zachovává) — asymetrii zavádí až prostorově neinvariantní
   zpracování (kernel/normalizace přes mřížku).
2. **OVĚŘENO — fázové informace ve pozorovaných datech SharpED neničí.**
   Vážená chyba fáze silného kvartilu vůči raw Fourieru je 0.048 rad (2.7°)
   a re-symmetrizované varianty mají 4e-8 rad. Deblur mění především
   amplitudy, ne fáze.
3. **OVĚŘENO — re-symmetrizace je numericky konzistentní.** Superflip
   "perform symmetry" (origin search) a nezávislá aritmetická Pnma-projekce
   dávají téměř stejný výsledek (Fourier L2 k raw 0.8873 vs 0.8877; vzájemný
   rozdíl RMS 13.9, max 65 mapových jednotek). Superflipův origin search
   nalezl posun ~1e-3 od identity, tj. projekce nezávisí na volbě původu
   v rámci tolerance.
4. **NAVRŽENO — pipeline má deblurred mapu před EDMA/Jana re-symmetrizovat**
   (nebo asymetrii explicitně akceptovat jako šum). Pokud se EDMA struktura
   odvozuje z deblurred mapy bez projekce, atomové pozice nesou asymetrii
   ~22 % L2. Ověřit, zda 2.0.8 handoff do Jany předává symmetrizovanou či
   raw deblurred mapu, a zdokumentovat volbu.
5. Analytický stav: `ANALYSIS_COMPLETE_NOT_A_WORKFLOW_PASS` — audit je
   analýza, ne průchod workflow; nijak nemění běžící pipeline.

## Odkazy

- Repartitioning validace: `W7_REPARTITIONING_INDEPENDENT_3_16_11.json`
  (8/8 PASS reálná data, 10/10 oracle).
- Původní Fourier audit: `W7_SYMMETRY_FOURIER_AUDIT.md` (3.16.8).
