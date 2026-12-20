# Handoff beyond Windows 260-character path boundary — reproduced and fixed (2026-12-18)

## Result

**OVĚŘENO (scoped PASS):** nativní Jana handoff (skutečné EDMA + Superflip, 8 případů: deblurred/superflip × 1/3 kola × complete/partial, plus missing-context rejection) prošel na výstupním kořeni délky 154 znaků, kde cíl publikované vybrané mapy dosahuje **264 znaků**. Všech 8 případů `passed=true`, `original_files_unchanged=true`, `missing_context_rejected=true`. Před opravou stejný handoff selhal.

**Není plný důkaz:** nejde o kompletní nativní Wizard job v zabaleném ONEFILE/ONEDIR; oba buildy vznikly před touto opravou a jsou vůči zdrojovému stromu zastaralé. Nativní workflow na aktuálním EXE zůstává otevřené.

## Reprodukce před opravou

- `python -c "from phase_studio.handoff_acceptance import run; run(r'build/addendum_3_16_8/native_handoff_acceptance_20261218_0918')"` skončil exit 1.
- Chyba: `RuntimeError: Phase Studio did not publish measurement_Superflip-phase-studio-superflip-cycle_001.xplor for Jana protocol.` při kontrole snapshotu (`_write_handoff_snapshot`).
- Minimalistický opt-in test `tests/test_handoff_long_path_208.py` (cíl přesně 260 znaků) nejprve **RED**: `pytest -q tests/test_handoff_long_path_208.py` → 1 failed, chybí publikovaný `.xplor`; log `build/addendum_3_16_8/handoff_long_path_red.log` (SHA-256 `8f7e1fd3…12587281`).
- Druhé selhání po částečné opravě odhalilo ještě cestu mimo produkt: `handoff_acceptance.py` dělalo `p.stat()` na položce projektového adresáře o délce >260; opraveno `filesystem_path(p)`.

## Příčina

`jana_cwd` se prefixuje na `\\?\` jen při dosažení prahu `filesystem_path` (240 znaků). Byl-li projekt kratší (např. 200), jednotlivé cílové názvy mohly po přidání jména souboru překročit 260. Publikační seznam cílů byl zabalen, ale kontrola snapshotu a některé finální kontroly používaly neprefixované cesty; `_next_handoff_snapshot_dir` mohl navíc překročit limit až na odvozených podadresářích. Běžné `stat`/`open` pak cestu nevidí, i když soubor byl publikován přes rozšířenou cestu.

## Oprava

- `phase_studio/app.py` (SHA-256 `c2b3bed3…02049d`): `filesystem_path` aplikováno na každý odvozený adresář v `_next_handoff_snapshot_dir` (output → run → handed_to_jana), na `final`, `snapshot` a `source` ve `_write_handoff_snapshot`, a na finální kontrolované cíle v `finalize_handoff` (`m81`, `m80`, `ready`, `m40`, `m50`). Předchozí sémantika krátkých cest beze změny.
- `phase_studio/handoff_acceptance.py` (SHA-256 `8f58e5f2…f09a81`): čtení výstupů přes `filesystem_path`.
- Nový regresní test `tests/test_handoff_long_path_208.py` (SHA-256 `57e3b612…097766`): přesně 260znakový cíl, skutečný EDMA handoff, kontrola velikosti a SHA-256 publikované mapy proti kandidátovi.

## Důkazy po opravě

- `pytest -q tests/test_handoff_long_path_208.py tests/test_handoff_regressions_207.py` → **23 passed in 5.08s** (`build/addendum_3_16_8/handoff_regression_green.log`, SHA-256 `fb184ad7…19424b`).
- Nativní handoff acceptance, dlouhý kořen (`…20261218_0925`): **8/8 passed**, report `docs/evidence/phase_studio_2_0_8/HANDOFF_NATIVE_LONG_PATH_ACCEPTANCE_20261218_0925.json` SHA-256 `ca3696ff…e5be632`.
- Stejný acceptance na krátkém kořeni `C:/PS_handoff_3_16_8_0925`: **8/8 passed**, stejný report SHA-256; log `build/addendum_3_16_8/native_handoff_acceptance_short_postfix_20261218_0925.log`.
- Maximální pozorovaná cesta v dlouhém běhu: 383 znaků (interní work/run soubory), úspěšně vytvořena i přečtena.

## Otevřeno

- Znovu sestavit ONEFILE/ONEDIR ze stromu obsahujícího tuto opravu a znovu ověřit hash/build manifest.
- Nativní kompletní Wizard workflow na novém EXE (start, runs, stop/restart, handoff do reálné Jany) — dosud neověřeno.
- Dlouhá Unicode TEMP a lifecycle (samostatná položka P0-D).
