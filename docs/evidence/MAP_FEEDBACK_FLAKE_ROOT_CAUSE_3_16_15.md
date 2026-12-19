# Flake „map_feedback" — KOŘENOVÁ PŘÍČINA NALEZENA A OPRAVENA (3.16.15)

Datum: 19. 12. 2026

## Symptom

`tests/test_map_feedback_applicability.py::FeedbackTests::test_full_configuration_uses_same_intensity_significance_unit`
selhával POUZE v plné sadě (`0.0 != 3.0`), izolovaně prošel (2×). Deterministicky
reprodukovatelné v plném pořadí → ne náhoda, ale cross-module state leak.

## Diagnostika (bisekce)

1. Reprodukce zúžena bisekcí na **`tests/test_208_p0_functional_gates.py`** + victim (3 s).
2. Dále na `JanaSelectorGateTests` (oba testy, tedy společný setUpClass).
3. Samostatný skript: polluter = `fixture.build_window(engine)` samo o sobě
   láme oběť (bez close/cleanup) → příčina je V build_window, ne v QSettings
   globálních cestách ani v close.
4. Tracing: `load_settings(win)` oběti se **nikdy neprovedl** — spin zůstal
   na konstruktčním defaultu 0.0; setter nebyl zavolán ani jednou.

## Kořenová příčina

`tests/test_jana_completion.py::build_window` monkeypatchuje
**trvale na třídě**:

```python
appmod.IterativeSuperflipPipelineQtGUI.save_settings = lambda self: None
appmod.IterativeSuperflipPipelineQtGUI.load_settings = lambda self: None
```

bez obnovení. Každý pozdější test v témže procesu pak volá no-op místo
reálného `load_settings` → načítání nastavení tiché nic. Stejný leak
existoval v 5 dalších modulech (autosolve_guided/orchestration/window/
window_routing + build_window samotný).

## Oprava

- Nový sdílený helper `tests/test_jana_completion.py::inert_window(appmod)`:
  class-level no-op patch POUZE po dobu konstruktoru (try/finally restore),
  vrácené okno si nechá instance-level shadow → fixture nedotkne settings,
  ale třída zůstane čistá.
- `build_window` používá tentýž vzor.
- `test_autosolve_guided/orchestration/window`: bare class patche odstraněny,
  konstrukce přes `tjc.inert_window(appmod)` (6 míst).
- `test_autosolve_window_routing`: class patche (save/load/start_run/exec)
  uchovávají originály a obnovují se před koncem `main()`.

## Ověření

- Polluter+kombinace: p0 gates + jana_completion + celý soubor
  map_feedback v jednom procesu: **46 passed, 1 skipped** (dříve FAIL).
- Definitivní plná regrese: `build/addendum_3_16_15/pytest_final_315b.log`.

Pozn.: jde o opravu testovací hygieny (tests/), produkční kód
`phase_studio/` se nemění — ONEFILE fe2a8992 zůstává platný pro zdroj,
po závěru bude rebuild z čistého stromu.
