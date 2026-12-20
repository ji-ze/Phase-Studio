# Addendum 3.16.11 — Diagnostika pomalého handoffu do Jany

Datum: 2026-12-18 (noční autonomní běh)
Evidence: `HANDOFF_TIMING_ANALYSIS_3_16_11.json` (13 runů: w1_Zn, w2_Zn_recheck,
w6_import_A/run_0001..0008, w7_PbSO4/run_0001..0004)
Skript: `analyze_handoff_timings.py`

## Zjištění

Rozpad celkové doby handoffu (eventové gapy z `events.jsonl` / `diagnostic.log`):

1. **OVĚŘENO — otevření result-selection je rychlé.** Dialog „Opening
   Jana2020 Result Selection…" se otevře za 0,13–0,22 s (mikroanalýza v
   3.16.11 části A). UI není blokované ani nereagující.
2. **OVĚŘENO — dominantní prodleva je čekání na potvrzení uživatelem.**
   Gap „Opening Jana2020 Result Selection…" → „Hand-off candidate · run
   run_NNNN" trvá 20 s až 12,7 min (median ≈ 5 min; extrémy 766 s ve
   w2_Zn_recheck/run_0001 a w6_import_A/run_0003). Rozptyl 20 s–766 s
   ukazuje na lidskou reakci, ne na výpočet: aplikace v tomto okně nic
   nepočítá.
3. **OVĚŘENO — EDMA site-lineage pass je druhá největší položka.**
   ~9–16 s na cykl (5 cyklů ≈ 60–80 s na handoff). Jde o vědecký workload
   (EDMA běh pro každý cykl), ne o režii.
4. **OVĚŘENO — jeden běh obsahuje dlouhou Autosolve fázi.**
   w7_PbSO4/run_0002: gap 377 s mezi EDMA lineage a „[Autosolve] Opening
   Result…" — autosolve fáze uvnitř handoffu. Ostatní běhy ji nemají.

## Verdikt

**Pomalý handoff NENÍ defekt aplikace.** Strojová část (selektor + příprava
kandidáta) je rychlá (< 0,25 s). Wall-clock čas handoffu řídí:
(a) čekání na uživatelské potvrzení — proměnné, dominující;
(b) EDMA lineage ~60–80 s — inherentní vědecký výpočet;
(c) občas Autosolve ~6 min.

## Doporučení (NEIMPLEMENTOVÁNO — rozhodnutí uživatele)

1. Volitelné auto-potvrzení handoffu (pro noční/automatické běhy) s
   explicitním záznamem do logu — odstraní dominantní (a).
2. Přeskočit EDMA lineage pro cykly, jejichž m40 nezměnil SHA-256 —
   typicky ušetří 40–60 s na handoff.
3. U Autosolve fáze přidat do logu explicitní fázi s časem, aby 6-minutová
   prodleva nebyla v diagnostice neviditelná.

Vše tři body jsou navržené změny chování — bez souhlasu uživatele
neimplementuji.
