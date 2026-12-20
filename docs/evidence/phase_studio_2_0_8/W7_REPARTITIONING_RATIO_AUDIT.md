# W7 — nezávislý audit repartitioning poměrů

## Verdikt
**PASS v rozsahu osmi uložených cyklů run_0001 a run_0003.** Audit nezávisle potvrzuje dokumentovaný algoritmus before/map-ratio/after, ne pouze konzervaci součtů. Nebyla změněna žádná produkční ani aplikační vědecká data.

## Rozsah
- 8 repartitioning cyklů.
- 648 overlap skupin (81 v každém cyklu).
- 2 168 grupovaných reflexních hodnot.
- 904 nepřekrytých reflexních hodnot.
- `mix=0.5`, `separation_factor=1`, `wavelength=1.54187 Å` podle skutečných logů.
- Žádná skupina s nulovým map signálem/fallbackem.

## Výsledky
- Prošlé cykly: 8/8.
- Hodnoty mimo toleranci: 0/2 168.
- Změněné nepřekryté reflexe: 0/904.
- Maximum absolutní chyby after: `9.916811904986389e-08`.
- Maximum relativní chyby škálované na `max(1, |expected|)`: `4.670866488990941e-08`.
- Maximum absolutní chyby konzervace grupového součtu: `4.000012268079445e-07`.
- Fallback skupiny: 0.

Tolerance byly před reálným PASS stanoveny na `5e-4` absolutně i škálovaně relativně a `1e-3` pro grupový součet; naměřené chyby jsou řádově menší a odpovídají zaokrouhlení textových HKL souborů.

## Skutečný tok dat
- `cycle_N/cycle_N_superflip.inflip` obsahuje **before** vstup daného feedback kroku.
- `run/cycle_(N+1)_map_feedback_for_superflip.hkl` obsahuje **after** výstup daného feedback kroku.
- Cyklus 1 tedy zapisuje feedback pro Superflip cyklus 2 a cyklus 4 pro Superflip cyklus 5.
- Pět Superflip kol proto obsahuje čtyři efektivní map-feedback/repartitioning přechody.

## Nezávislý výpočet
- Vlastní parser INFLIP `fbegin/endf` a plain HKL.
- Braggovy pozice z převrácené metriky reálné buňky; tranzitivní sousední FWHM grupy.
- `|F|²` z `conj(FFT(rho))`; absolutní Fourierová normalizace se v poměrech ruší.
- `target = sum(before)`.
- `observed_ratio = before/target` a `map_ratio = |F|²/sum(|F|²)`.
- `after = target × [(1-mix) × observed_ratio + mix × map_ratio]`.
- Nepřekryté reflexe se kopírují beze změny; nulový map signal používá observed split.

## Negativní vývojový výsledek verifieru
První reálný audit označil všech 2 168 hodnot jako FAIL a 224 nepřekrytých změn. Příčinou nebyla aplikace, ale chybný předpoklad verifieru, že cyklový INFLIP obsahuje after hodnoty. Logy a externí HKL prokázaly before/after tok výše. Po opravě verifieru je nezávislá shoda na úrovni zaokrouhlení. Původní RED logy zůstávají v `build/w7_repartition_*`; tento mezivýsledek se nepočítá jako vědecká chyba aplikace.

## Analytické testy
`tests/test_w7_repartitioning_independent.py`: **4 passed**.
- Explicitní numerický mixing 20/80 a 90/10 při mix 0.25 → 37.5/62.5.
- Diracova hustota se stejnými |F|² → rovnoměrný split a neměnnost izolovaného reflexu.
- Nulový map signal → observed split fallback.
- Plain HKL parser se zachováním hodnot a FWHM.

## Meze
- Audit dokazuje shodu uložených výstupů s dokumentovaným algoritmem; neprokazuje fyzikální správnost samotné map-feedback metodiky.
- Vliv symetrizované mapy na komplexní F, absence a poměry je samostatný otevřený bod P0-B.
- Vstupní importní rozdíly před prvním repartitioning krokem nejsou tímto auditem hodnoceny.

## Důkazy
- `W7_REPARTITIONING_RATIO_AUDIT.json` — úplné hodnoty všech 648 skupin.
- `W7_REPARTITIONING_RATIO_AUDIT.log` — souhrn a skutečný výsledek CLI.
- `verify_w7_repartitioning_independent.py`.
- `w7_independent.py` a `tests/test_w7_repartitioning_independent.py`.
