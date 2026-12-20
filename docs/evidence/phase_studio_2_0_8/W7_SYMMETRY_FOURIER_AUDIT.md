# W7 — symetrie, komplexní F, absence a feedback poměry

## Status
**ANALÝZA DOKONČENA; standardní workflow zůstává nezměněné a hlavní vědecký FAIL se neuzavírá.** Porovnání používá identické uložené mapy kandidáta `run_0004:sharped:c004:t0.50:ee4f423fc7b4`, 8 Pnma operací, 2 568 reflexí Friedel/symetrického uzávěru a 8 052 ekvivalentních párů. Systematické absence byly nezávisle odvozeny z operací a translací; v boxu uložených dat jich je 240.

## Hustota a symetrie
- Raw Superflip: Pnma max relativní L2 `8.530295580087958e-07`; suma `-0.01540539000006902`; std `3.8700714599832757`.
- Deblurred: Pnma `0.22461158540489873`; suma `1607.6919841213798`; std `0.5587445793758631`.
- Superflip `perform symmetry`: Pnma `4.0817721535541667e-07`; suma `1607.6874048466998`; std `0.5577560812138755`.
- Nezávislá aritmetická grupová projekce: Pnma `1.208949289719619e-16`; suma `1607.6919841213798`; std `0.5543406763897716`.

Grupová projekce je analyticky symetrická, idempotentní a zachovává sumu. Její vzájemná pointwise relativní L2 vůči Superflip symmetrizaci je **`0.04779355479489515`**. Superflip log dokumentuje origin search `(0.9993, 0.9992, 0.9992)` a agreement `1.10 %`; jeho výstup proto není totéž co fixed-origin aritmetická projekce. Projekce je pouze komparator, nikoli nasazená náhrada.

## Ekvivalentní komplexní strukturální faktory
RMS relativní chyby komplexních ekvivalentů včetně translační fáze:
- raw: `3.5334294159166634e-05`;
- deblurred: `0.5346409555343689`;
- Superflip symmetry: `5.005426956243585e-07`;
- grupová projekce: `3.914621762228408e-14`.

RMS relativních rozdílů intenzit ekvivalentů:
- raw: `4.689592674218797e-05`;
- deblurred: `0.26632110786049923`;
- Superflip symmetry: `7.537277931396561e-07`;
- projekce: `6.356474489131738e-14`.

Deblur je tedy zdroj výrazného narušení ekvivalence amplitud i fází; obě symmetrizace ekvivalenci obnoví.

## Systematické absence
Poměr RMS amplitudy 240 odvozených absencí k RMS amplitudě povolených reflexí ve stejném HKL boxu:
- raw: `1.819341431441153e-07`;
- deblurred: `0.12351251059233327`;
- Superflip symmetry: `9.520478705262434e-08`;
- projekce: `6.406176084433899e-17`.

Deblur vytváří v systematických absencích signál o RMS přibližně 12.35 % povolených reflexí. To je nezávislý důkaz, že odchylka není jen kosmetická pointwise metrika.

## Vztah k raw Fourier faktorům
Komplexní relativní L2 na uložených měřených HKL vůči raw:
- deblurred: `0.8881429505206405`;
- Superflip symmetry: `0.8872919018479009`;
- projekce: `0.8876749719863053`.

Symmetrizace tedy nevrací deblurrovanou mapu k raw mapě. Zároveň vážená absolutní fázová chyba silného horního kvartilu vůči raw klesne z `0.04772563224212799 rad` u deblur na `4.2212273615539424e-08 rad` po Superflip symmetrizaci. Hlavní rozdíl po symmetrizaci proto zůstává zejména v amplitudách/hustotě, nikoli v těchto silných fázích.

## Vliv na skutečný repartitioning cyklus
Na run_0003/cycle_004 byly při neměnných HKL, mix=0.5 a separation=1 dopočteny hypotetické výstupy. Ve skupinách je 271 hodnot:
- Raw mapa místo deblur by změnila všech 271 hodnot nad `5e-4`; max rozdíl `105.76003511173303`, RMS `21.9087958592215`; max rozdíl map poměru `0.09573048352814817`.
- Grupová projekce místo deblur by změnila všech 271 hodnot; max rozdíl `65.1009261805236`, RMS `13.902142538524185`; max rozdíl map poměru `0.42020655443574984`, RMS `0.05434749412837954`.
- Skutečný deblur after souhlasí s nezávislým výpočtem s max chybou `9.625779284760938e-08`.

Symetrie feedback mapy má proto velký vliv na repartitioning. Není vědecky neutrální postprocessing a nesmí být zapnuta jen proto, že zlepší symetrickou metriku.

## Rozhodnutí
- **NAVRZENO, NE NASAZENO:** ponechat symmetrizaci jako izolovaný experimentální komparator.
- Žádná změna vah, thresholdů, frozen kalibrace ani standardního Jana workflow.
- Hlavní otázka se zužuje na raw → deblur transformaci, validitu deblur amplitud/absencí a následnou EDMA citlivost; Superflip raw výstup samotný vykazuje symetrii a absence na úrovni zaokrouhlení.

## Důkazy
- `audit_w7_symmetry_fourier.py`.
- `W7_SYMMETRY_FOURIER_AUDIT.json` a `.log`.
- `symmetry_probe_run4/superflip_symmetrized_deblur/w7_deblur_symmetrized.superflip.log`.
- `tests/test_w7_independent_verifier.py`: 10 passed (`build/w7_group_projection_green.log`).
