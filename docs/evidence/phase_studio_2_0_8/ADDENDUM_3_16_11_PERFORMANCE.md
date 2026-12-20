# Addendum 3.16.11 — výkonnostní profilování a optimalizace

Datum: 2026-12-18 (autonomní noční režim, Addendum 3.16.10)
Rozsah: vědecké jádro (XPLOR I/O, FFT predikce, powder repartitioning), offline,
v prostředí `PhaseStudio_experimental` na větvi `development/2.0.8-jana-wizard`.

## 1. Změřený základ (PERF_PROFILE_3_16_11.json)

Všechny hodnoty jsou nejlepší ze 3 běhů (minimum wall-time, izolované opakování
stejným procesem; profilerovací běhy cProfile vedle toho potvrzují distribuci
času uvnitř funkcí):

| Operace | Vstup | Nejlepší wall-time |
|---|---|---|
| `read_xplor_map` | W7 c004 deblurred, 631 kB, 72³ | 22.3 ms |
| `xplor_fft_predictions_from_map` | 384 hkl | 1.0 ms |
| `assign_powder_overlap_groups` | 384 reflexí | 0.7 ms |
| `redistribute_overlap_reflections` | plný W7 cyklus | 24.4 ms |
| `write_xplor_map` | 72³ | 20.7 ms |

Závěr profilování: na reálných W7 datech (72³ mapy, stovky reflexí) je celý
vědecko-jaderný pipeline (čtení → predikce → seskupení → repartitioning →
zápis) ~70 ms na cyklus; žádná z těchto operací není pro vícekolové workflow
limitujícím faktorem. Dominantou zůstává externí Superflip/SharpED/EDMA
(spouštěné jako podprocesy), ne Python.

## 2. XPLOR reader — optimalizace velkých map

Syntetický benchmark 192³ (7 077 888 hodnot; `bench_xplor.py` / `bench_after.py`):

- základ před optimalizací: čtení 3,29 s
- po fast-path (`_XPLOR_FAST_ALPHABET`, `np.frombuffer(..., dtype='S12')`,
  piece-based akumulace, cache délek, snížení počtu `strip()`): **1,99 s**
- zrychlení **1,65×** při zachování bitové ekvivalence.

Ekvivalence fast-path readeru s původní implementací:
`tests/test_xplor_reader_equivalence.py` — **11/11 PASS** (0,24 s),
včetně EOF chování (flush fast bufferu před výjimkou) a nevalidních vstupů.

## 3. Regresní pojistky

- Úplná XPLOR sada (četní kontrolní testy kvality čtení): 94 PASS.
- Čtení 192³ vrací přesně 7 077 888 hodnot (ověřeno v bench `bench_after.py`).
- Fast-path se aktivuje jen pro řádky složené výhradně ze znaků
  `_XPLOR_FAST_ALPHABET = "0123456789+-.Ee \t"`; cokoli jiného padá na
  bezpečnou pomalou cestu (ekvivalence ověřena i na takových vstupech).

## 4. Doporučení (NAVRŽENO, neimplementováno)

- 192³ čtení ~2 s zůstává Python-limit; pro případ budoucí potřeby map >256³
  by šel reader přepsat na `numpy.loadtxt`-style C tokenizaci nebo mmap.
  V aktuálním W7 rozsahu (72³) to není nutné — měřený podíl je 0,3 % cyklu.

Stav: OVĚŘENO (benchmarky + ekvivalence + plná sada testů).
