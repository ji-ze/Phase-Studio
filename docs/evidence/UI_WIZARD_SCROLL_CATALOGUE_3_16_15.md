# Wizard UI opravy 3.16.15 (§4A) — horizontální přetečení a catalogue status

Datum: 19. 12. 2026 · vše ověřeno reálným Qt (offscreen, 3 DPI měřítka)

## Příčina 1: horizontální scrollbar („wrap/scrollbar — 4 failed“)

Reprodukce: `tests/test_configuration_ui.py` (scale 1/1.25/1.5) +
`tests/test_configuration_polish.py` selhávaly na
`w.scroll_area.horizontalScrollBar().maximum() == 0`.

Diagnostika (skutečný Qt layout, dialog 900 px, dlouhé jméno vstupu
`long_input_name_…`):

- obsah scroll area `minimumSizeHint` = **1048 px** > viewport 900 px →
  h-scrollbar 148 px
- pinač: `input_metadata_line` (QLabel, wordWrap) — projektový stem
  `long_input_name_long_…` je JEDEN nezlomitelný token; QLabel s
  wordWrap hlásí šířku tokenu jako minimum (1020 px)
- sekundárně `_InputIdentification` (Jana2020 input) bez přepsaného
  `minimumSizeHint`

### Oprava

- `input_metadata_line`: nový `_ElidedMetadataLine` — elide-middle
  (`QFontMetrics.elidedText`), `minimumSizeHint → QSize(0,0)`,
  sizePolicy Ignored; plný text zůstává v tooltipu + accessibleName
  (set v `_refresh_input_metadata_line`).
- `_InputIdentification`: doplněn `minimumSizeHint → QSize(0,0)`.
- wordWrap z metadata řádku odstraněn (elide jej nahrazuje).

Výsledek (stejná diagnostika): minimumSizeHint obsahu **479 px**,
h-scrollbar **0**; label zobrazí elidované `long_input_na…name.inflip`
s plnou hodnotou v tooltipu.

## Příčina 2: zastaralé asserty acceptačního probe (catalogue)

`packaging/tools/capture_configuration_polish_205.py` (commit cc6db61,
nikdy zelený po 3.16.13) očekával staré blokující chování katalogu:

- assert `'unavailable' in model_status.text()` — ale 3.16.13/3.16.14
  záměrně: selhaný live refresh S dříve načtenými položkami =
  degraded-but-usable → viditelný řádek
  `3 models · Cached catalogue · Entries not reverified`, informace o
  nedostupnosti live katalogu + retry v tooltipu; blokující „Catalogue
  unavailable“ jen pro stav bez položek.
- assert `w.model_policy_error` po selhání — 3.16.14: selhání s položkami
  NENí run blocker (preflight validuje model server-side).

Oba asserty zarovnány se zdokumentovanou sémantikou (odkaz na addendum v
komentáři u každého). Žádné oslabení: assert nyní požaduje PŘESNÝ
očekávaný viditelný text + tooltip.

## Ověření

- `tests/test_configuration_ui.py` (3 scales) — PASS
- `tests/test_configuration_polish.py` (3 scales) — PASS
- `tests/test_wizard_navigation_geometry.py`,
  `tests/test_wizard_updates_acceptance.py`,
  `tests/test_navigation_about.py` — PASS
- společně: **10 passed** (dříve 5 failed z 15/16 celkových)

Kontext: uživatel testoval build z 16. 12. (viz
`docs/evidence/EXE_IDENTITY_3_16_15.md`), který těmto opravám
předchází; nový ONEFILE je dodá.
