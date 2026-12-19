# Addendum 3.16.17 — Wizard UI zhuštění (§6) + ONEFILE velikost (§11)

Datum: 19. 12. 2026 · větev `development/2.0.8-jana-wizard` · základ `56fed5f`

## §6 Wizard — změny a důkazy

Zdroj: `phase_studio/jana_superflip.py`. Ověření: offscreen render + akceptační
testy (viz níže).

| # | Požadavek | Změna | Důkaz |
|---|---|---|---|
| 1 | Odstranit obrovskou prázdnou plochu dole; výška podle obsahu | Po restoreGeometry se výška vždy sevře na potřebu obsahu (persistovaná výška staršího buildu je považována za zastaralou; šířka a pozice se zachovávají). Navíc `WIZARD_PREFERRED_HEIGHT` 720 → 540. | Simulace zastaralé geometrie 900×860 → dialog se sevře na **796×540** (spec 450–550 ✓) |
| 2 | Odstranit bílé obdélníky pod popisky v modrošedém panelu | Globální QSS maluje plain QWidget bíle; uvnitř panelu mají `QLabel`/`.QWidget` transparentní pozadí (spinbox/combo pole si ponechávají). | `wizard_after.png`: popisky přímo na modrošedém pozadí |
| 3 | Odstranit redundantní workflow summary | Breadcrumb „Configure processing → Run → …" odstraněn (3 místa). | `wizard_after.png` |
| 4 | Zkrátit doprovodné texty | Počet kol: „One Superflip → SharpED sequence per round."; validace: „…validate the selected result against the measured diffraction data." | `wizard_after.png` |
| 5 | Powder repartitioning přímo pod Processing Configuration | `insertWidget(indexOf(processing_panel)+1, powder_group)`; pro monokrystal data se sekce nezobrazuje (existující chování zachováno). | kód + pořadí v layoutu |
| 6 | Processing Configuration dominantní; rounds + model hlavní | panel zůstává prvním prvkem stránky; po odstranění breadcrumbu a dlouhých textů je poměr panelu k obsahu vyšší. | `wizard_after.png` |
| 7 | Run phasing dominantní / Open full configuration sekundární | beze změny (existující primární/sekundární styly). | `wizard_after.png` |

Před/po: `wizard_before.png` / `wizard_after.png` (offscreen, 1.0×).

### Ověřené testy po změnách

- `pytest tests/test_final_wizard_release.py` → **3 passed** (akceptance na
  DPI 1.0 / 1.25 / 1.5 — §12.K pro toto okno).
- `python tests/test_jana_completion.py` (harness, 197 checků) → **All 197 checks passed**.

## §11 ONEFILE — příčina „nárůstu" 78,27 → 82,62 MB (VYVĚTLENO)

- Ranní autonomní build (19. 12., 06:30) vyloučil `PIL.AvifImagePlugin`
  (−7,9 MB) → ONEFILE 78,3 MB (viz `PROJECT_B_MORNING_REPORT_20261219_0630.md`).
- To **porušuje akceptační kontrakt**: `tests/test_packaging_optimization.py:39`
  vyžaduje `avif` ve `FigureCanvasAgg.get_supported_filetypes()` a
  `superflip.spec` (poznámka z 2026-12-18) výslovně zakazuje trim Pillow pluginů
  (savefig .avif jinak selže). Přestavby 3.16.15 proto codec vrátily → 82,62 MB.
- Skutečný mezibuildový růst plnohodnotných buildů: 82 606 719 → 82 621 236 B
  = **+14 517 B (+0,018 %)** — zdrojové změny, ne regrese.
- Minimalizační páka (experiment, ne nasazení): `qtgl-208-onefile`
  68 819 699 B (−16,7 %; bez QtQuick/QML komponent). Další −7,9 MB by
  vyžadovalo změnu akceptačního kontraktu (drop .avif) — rozhodnutí pro
  uživatele; bez jeho souhlasu se nemění (pravidlo „neodstraňovat funkce").

## §10 Astra — stav

Codex CLI není na stroji instalován (`npx` odmítá, `~/.codex/auth.json` chybí),
delegace je konfigurací pinovaná mimo Astru; předchozí 4h watcher skončil
prázdný. Per instrukce: jeden časově omezený pokus (~2 min) proveden, Astra
nedostupná, pokračováno autonomně. Žádná data nebyla poslána třetí straně.
