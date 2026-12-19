# test_native_env_guard selhání v plné sadě — KOŘENOVÁ PŘÍČINA A OPRAVA (3.16.15)

Datum: 19. 12. 2026

## Symptom

`tests/test_native_env_guard.py::test_superflip_deterministic_hang_is_bounded_by_timeout`
selhal v plné sadě 16:17 (`DID NOT RAISE RuntimeError`), izolovaně prošel.
V předchozích plných běhech téhož dne (12:13, 13:58) prošel. Nešlo o mou
změnu testů — spouštěč je env-velikostní kumulace.

## Měření (empirické, reálný superflip.exe, timeout 6 s na velikost)

**Band není souvislý — je SKVRNITÝ a závislý na TVARU env bloku:**

| Env tvar | Celkové B → chování |
|---|---|
| session (shell) | 9000 complete; **9050–9300 HUNG**; 9500 complete |
| sanitize whitelist (2609 B základ) | 8900 complete; **9000 HUNG**; 9050 complete; **9100 HUNG**; 9150–9300 complete |

## Mechanismus selhání

1. Test paduje session env na fixní cíl 9100 B — ale POUZE když
   `current < 9100` (jinak se pad neprovede vůbec).
2. Během plné sady **os.environ roste**: testy přidávají
   `PYSIDE6_OPTION_PYTHON_ENUM`, `QT_QPA_FONTDIR` a hlavně **PATH +119 B**
   (naměřeno diffem env dumpů; 8 předchůdců = +183 B celkem).
3. S grown env (current ≈ 9090+ / ≥9100) cílový tvar 9100 B s posunutým
   layoutem proměnných **není v hang bandu** → superflip normálně doběhne
   → `pytest.raises` nedostane výjimku → DID NOT RAISE.
4. sf.log z failing i passing běhu je IDENTICKÝ (3 řádky, „...successfully
   finished." po načtení reflexí) — rozdíl je čistě v env bloku.

Produkt (`run_command` timeout guard) funguje správně ve všech scénářích —
selhání je křehkost předpokladu testu, ne regresí produktu.

## Oprava (test, produkt nedotčen)

`test_superflip_deterministic_hang_is_bounded_by_timeout` nyní:
- bere session env, odstraní vlastní pad proměnnou;
- **žebřík cílů** (9100, 9000, 9050, 9150, 9200, 9300; jen cíle > current+22,
  aby pad nebyl záporný/prázdný);
- první cíl, který REÁLNĚ vyvolá deadlock (RuntimeError „timed out") → PASS
  s původním assertem `< 60 s` (guard musí visení ohraničit rychle);
- žádný cíl nevisí → **SKIP s explicitní zprávou** (oracle na této
  kombinaci mašina/env nekonkluzivní) — nikdy ne falešný FAIL.

## Ověření

- Izolovaně: **9 passed** (13,97 s).
- Simulace failing podmínky (env-growing předchůdci + test v jednom procesu):
  **38 passed** (39,94 s) — dříve v tomto kontextu FAIL.
- Definitivní plná regrese: `build/addendum_3_16_15/pytest_final_315c.log`.
