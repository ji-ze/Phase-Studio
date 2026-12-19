# Identita skutečně používaného EXE (Addendum 3.16.15 §3 P0) — zjištění

Datum: 19. 12. 2026 · ověřeno výčtem souborového systému + `--version`

## Závěr (OVĚŘENO)

**Jana wizard spouští `C:/Jana2020/SharpED/Phase_studio.exe`** — produkční
ONEDIR launcher:

- velikost 12 200 101 B
- SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`
- čas souboru 2026-12-16 20:03
- `--version` → `2.0.8-development` (bez Build-ID — starší schéma)
- distribuce `_internal/` (ONEDIR), nikoli ONEFILE

Tento build **předchází všem změnám 3.16.13–3.16.15**: nemá jednotnou
processing stránku wizardu (3.16.13), nemá EDMA opravy kompozice
(3.16.9/3.16.10/3.16.15), nemá dnešní korekci m40 hlavičky, nemá Build-ID
a About dialog dnešního schématu. **To vysvětluje rozpor mezi uzavřením
UI prací a uživatelovým ručním testováním: uživatel testoval build
z 16. 12., nikoli aktuální zdroj.**

## ONEFILE hypotéza z addenda (NEOVĚŘENO → VYVRÁCENO)

Addendum předpokládalo běh na ONEFILE o 78 267 671 B (build c74a9d17 z
3.16.10). Výčtem celého disku (C:/Users/GolemDev, C:/Jana2020):

- **žádný soubor o 78 267 671 B neexistuje** — build c74a9d17 byl nahrazen
  rebuildem 3.16.13 (82 606 719 B, sha `181b934b…`, postaven 2026-12-19
  01:22 z cc6db61),
- jediné reálné ONEFILE na disku: `PhaseStudio-builds/…-onefile/Phase_studio.exe`
  (82 606 719 B, `181b934b…`) + jeho kopie v `dist/`,
- všechny ostatní nálezy jsou testovací fixture (8–18 B), ONEDIR launchery
  (12,2 MB) nebo zálohy (backup_exe_2017, SharpED.2.0.4.bak 10 MB).

## Stav vývojových buildů vs zdroj (po dnešních opravách)

| build | sha256 (prefix) | postaven | stale vůči zdroji |
|---|---|---|---|
| produkční ONEDIR C:/Jana2020/SharpED | a09728a3 | 16.12. 20:03 | ANO — před 3.16.13/3.16.15 |
| ONEFILE PhaseStudio-builds | 181b934b | 19.12. 01:22 | ANO — před EDMA fixem i Build-ID |
| ONEDIR PhaseStudio-builds | 6e7e8cd1 | 19.12. 01:36 | ANO — před EDMA fixem i Build-ID |

Nový ONEFILE se staví až po dokončení UI reworku a plné regresi (viz
checkpoint). Produkční C:/Jana2020/SharpED se záměrně nemění (no-release
constraint).
