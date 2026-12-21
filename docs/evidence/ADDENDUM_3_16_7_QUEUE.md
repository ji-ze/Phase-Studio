# ADDENDUM 3.16.7–3.16.19 — persistentní P0/P1 fronta

Aktualizace: 2026-12-21 (3.16.23) · branch `development/2.0.8-jana-wizard`.
Addendum 3.16.19 uzavřeno uživatelem; žádný merge/push/release.

## Addendum 3.16.23 — identita instalací (sjednoceno 2026-12-21)

- **Produkce `C:/Jana2020/SharpED/Phase_studio.exe`** (znovu ověřeno
  2026-12-21): ONEFILE, 64 694 352 B, SHA-256
  `8b8f9c17633fd304e1454538cea63e7828463ce40281b1d39b68cad291010642`,
  mtime 2026-12-20 18:34, bez `_internal` sibling. `--build-id` znovu
  potvrzen: `Build 507160f · 2026-12-20 17:33 UTC ·
  without-qt-gl-experimental-onefile · dirty · sha256-8b8f9c17633f`.
- **Shoda potvrzena:** produkční hash = dirty vývojový build z Addenda
  3.16.21 (build 507160f), jak uvádí matice 3.16.22. Dřívější ONEDIR
  `a09728a3…` (12,2 MB, restored 2026-12-20 ráno) **není** aktuální
  instalace; `jana_test_install/Jana2020/SharpED/Phase_studio.exe`
  (12,2 MB, `b148ef0a…`) je nezávislá testovací kopie.
- **Záznam o způsobu instalace: NEEXISTUJE.** Jediný dostupný log
  (`AppData/Local/PhaseStudio/updates.log`) obsahuje pouze jednu položku —
  network SSLError z 2026-12-18 23:41 UTC; žádný úspěšný update/install
  záznam. Současný EXE byl do produkce umístěn 2026-12-20 18:33–18:34
  způsobem bez dokumentace (pravděpodobně ruční kopie mimo updater);
  provenance NE OVĚŘENO.
- **Rozhodnutí:** bez výslovného pokynu produkci neměnit, nenahrazovat,
  neobnovovat (platí i po vydání nového 2.0.8 buildu; nový ONEFILE jde
  pouze do izolované test instalace).


## Addendum 3.16.19 — aktuální fronta (final)

### Dokončeno / ověřeno

- **P0-2 / `3e5533d`:** informative-reflections preflight odmítá
  zero-amplitude/placeholder sady se skutečnou příčinou; Superflip failure je
  správně připsáno Superflipu, ne SharpED serveru.
- **P0-1 / `b0fd7fa`:** hardened swap guard; fault-injection **10 passed**;
  doctor mode ověřen.
- **FINAL standard Jana ONEFILE** `dist/Phase_studio.exe`, SHA-256
  `b3d8ce124cf65e1e9860bbb528da3d11dac2dc008adcbc5df18fa058252041e5`,
  78,476,806 B, rebuilt 2026-12-20 13:31 ze stromu `4fea282`; entry point
  `jana_superflip.py`; spec
  `packaging/pyinstaller/PhaseStudioJanaOnefile.spec`. Reference build.
- **FINAL QtGL ONEFILE** `dist_qtgl/Phase_studio.exe`, SHA-256
  `61e44f05ac8133c7dd452f6faab332846f247e74df0e7c2e6ec1cacaf451a30b`,
  64,693,627 B, rebuilt 2026-12-20 13:31 ze stromu `4fea282` — PREFERRED dev
  build; direct-launch acceptance w1_Zn i w7_PbSO4 (5/5 kol, handoff, close).
- **Morning buildy SUPERSEDED:** standard `9c5c8352…` (91,062,454 B) a QtGL
  `73d49ea6…` (77,347,439 B) — předcházely P0-1/P0-2, anomálně obsahovaly
  starý podepsaný PhaseStudioUpdater.exe (12.77 MB) proti spec.
- **Produkce:** ORIGINAL ONEDIR launcher
  `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`,
  12,200,101 B, restored+verified 2026-12-20; manifest 1006/1006 files OK.
  Tento hash není identita žádného ONEFILE.
- **Regrese:** `build/addendum_3_16_19_full_regression.log` =
  1231 passed / 0 failed / 23 skipped / 55 subtests passed (EXIT=0);
  ranný běh 1211 je historický.
- **Nativní acceptance:** w7_PbSO4 powder 5/5 kol + handoff Pb1+S1 + cancel
  po 3/5 (nativní Jana launch, morning build 9c5c83, stejný zdroj);
  w1_Zn monocrystal 5/5 kol + handoff (QtGL direct launch).

### Otevřené P0/P1 (pořadí realizace)

1. **EDMA chemická správnost (P0, user 3.16.19-final): ŘEŠENO 2026-12-20** —
   plné šetření v
   `docs/evidence/phase_studio_2_0_8/EDMA_CHEMICAL_CORRECTNESS_3_16_19.md`.
   Verdikt: (a) kompoziční rozpočet PbSO4 je správný (Pb4 S4 O16 = anglesit,
   Z=4); absence O v handoffu je **kvalita deblurred/SharpED mapy** — při
   plimit 0.100 se objeví jen 1 slabé maximum (0.173), O hustota v mapě
   prakticky chybí (probe: `edma_deblurred_probe_31619/`). (b) CF/Superflip
   mapa obsahuje O: EDMA model odpovídá literatuře po legálním posunu
   počátku (½,½,½) — Pb 0.015 Å, S 0.027 Å, 3 ze 4 O do 0.18 Å; 4. „O" je
   falešný pik 1.20 Å od Pb. (c) m40 layout `label ityp iad SOF x y z`
   ověřen (souřadnice = CIF = .coo; žádný posun sloupců; samostatně
   validováno na rafinovaném Zn m40: Zn–Cl 2.328 Å). (d) Zn kompoziční
   nesoulad `Zn4 Cl4 C4 N4 H4` vs 19-site rafinovaný m40 je **na straně
   Jany/inflip** — app přenáší inflip verbatim (korektně). Handoff mechanismus
   OK, handed-off modely vědecky neúplné — dokumentováno jako očekávané
   chování kvality SharpED mapy. Doporučení (neprovedeno): preferovat CF
   model pro handoff; opravit w1_Zn inflip; UI ukazatel pokrytí rozpočtu.
2. **FujitaMOF single-atom** — ŘEŠENO 2026-12-20 (run_0015 na originálním stroji,
   QtGL 61e44f05). Příčina doložena: Jana Run-Superflip dialog předvyplnil
   kompozici `I1 Zn1 N1 C1 B1 H1` z m50 atlist (1 atom každého prvku); EDMA
   našla 85 maxim, `numberofatoms composition` propustil 1 web. App-side fix:
   m40 parser (negativní uiso continuation řádek lámal scan na 36/116 webů →
   autorita modelu None) + přepočet count-1-each kompozice na prvkový pool:
   Jana dialog zapisuje uživatelův holý seznam `I Zn N C B` jako
   `I1 Zn1 N1 C1 B1 H1` (atlist H + vynalezené jedničky, ověřeno v
   Jana inflifu 15:19:10); app ho nyní chápe jako pool bez
   `numberofatoms composition` (jako Superflip — počty nejsou dogma).
   EDMA důkaz na
   reálné mapě: s `I48 Zn24 N88 C392 B80` EDMA typuje 79 ASU webů
   (I6 Zn3 N11 C49 B10 = framework, hosté netypováni). Detaily:
   `docs/evidence/phase_studio_2_0_8/FUJITA_MOF_COMPOSITION_3_16_19.md`.
   Uživatel zadá správnou kompozici v Jana dialogu; vyloučení hostů zůstává
   vědecké rozhodnutí na straně Jany (app je z m40 nepozná).
3. **Jana project open přes CLI** — funguje pouze interaktivně; neinteraktivní
   otevření projektu zůstává otevřené.
4. **Result Selection úzká obrazovka (P1)** — oříznutí pravého okraje je
   geometrické omezení layoutu, evidované (scrollbar řeší dosažitelnost
   Feedback sloupce a „Pass to Jana2020“); adaptivní layout/zalamování jako
   budoucí práce, bez širokého redesignu.

Nižší oddíly Addenda 3.16.7–3.16.8 jsou historická evidence; tento oddíl je
aktuální persistentní stav. Původní Addendum 3.16.8 uloženo jako
`docs/evidence/ADDENDUM_3_16_8_JANA_FINAL_STABILIZATION.md`, SHA-256
`6753c0bcf55915122398b046bd88a027311902a720fa45dcbd8693aa774e4bfe`.

## Stav infrastruktury (historický záznam 2026-12-18)
- Addendum uloženo jako `docs/evidence/ADDENDUM_3_16_7_OVERNIGHT.md`, SHA-256 `956a7b9d2efc2ff908897fe1cb38b996341a99b74a3fd13d2f4137ae929df5a9`.
- Existující reportovací cron `820565a778f4` je aktivní, 06:30 Europe/Prague, Telegram `8730336646`; nový duplicitní cron se nevytváří.
- Jana2020 PID 5636 běží a zůstává nedotčená. Žádný aktivní swap, build, Superflip ani EDMA proces. Dřívější plná pytest sada (`proc_c318bda66720`) byla po 38 min na 5 % (110 B, 13 F) zaseknutá a byla ukončena; **není to výsledek sady** a neopakovat bez per-test watchdogu.

## Historické P0 — Addendum 3.16.8
### P0-A Nezávislý repartitioning verifier
- [x] Analytické testy HKL parseru, Bragg grup, mixing ratio a nepřekrytých reflexí. (3.16.8: společně s parser/projection testy 15 passed, `build/addendum_3_16_8/w7_verifier_tests_green.log`)
- [x] Reálné before/map-ratio/after audity všech dostupných repartitioning cyklů. (`W7_REPARTITIONING_INDEPENDENT_3_16_8_V2.json`: 8/8 cyklů, 648 grup, 2168 hodnot, 24/24 hashů nezávisle ověřeno)
- [x] Absolutní/relativní chyby, degenerace, mixing a konkrétní violation indexy. (v2: medián/p95/p99/max, 0 violations, 0 fallbacků)
- [x] Pět kol versus efektivní feedbacky a historie zvoleného staršího kola. (`W7_ROUND_HISTORY_3_16_8.json`: run_0001/run_0003 5 kol, 4 Applied feedbacky; run_0004 powder Disabled/0; starší volby c001/c003/c004; 48/48 nezávislých kontrol, 24 snapshotů)
- [ ] Samostatný kontrakt Stop/Start-after-round v novém kontrolovaném běhu.
- [x] Vliv symetrizované/nesymetrizované mapy na F, absence, ekvivalenty a poměry. (`W7_SYMMETRY_FOURIER_AUDIT.json`: 8052 párů; deblur complex RMS 0.5346, absenční poměr 0.1235 vs raw 1.82e-7; vliv na 271 poměrů; bez nasazení)

### P0-B Symetrie SharpED a EDMA reference quality
- [x] Ověřit aktuální `w7_independent.py` po dřívější neúspěšné patch operaci. (3.16.8: 15 passed včetně repartitioning testů; žádná syntaktická/parser regrese)
- [x] Trasovat raw Superflip → SharpED input → raw API output → postprocessing → EDMA/export. (delegovaný read-only audit `audit_w7_symmetry.py`: 55 map, tři kotvy PASS; raw L2 8.5303e-7, byte-shodný upload, server_result 0.2246115854; export ~1.63e-5; první dostupný break upload→server_result. Systematicky všech 5 cyklů raw ~1e-6 vs deblur 0.2117–0.2366; interní příčina serveru NEOVĚŘENO)
- [ ] Rozlišit serverové dekódování/preprocessing vs SEED inference; chybí uložené HTTP body a serverové mezitensory. (BLOKOVÁNO bez těchto artifactů; nevymýšlet příčinu)
- [ ] Porovnat dostupné 2.0.7 artefakty a další vhodné případy bez změny frozen kalibrací.
- [ ] EDMA identita map, ASU, maxima, absolute density, předem omezený threshold sweep, TP/FP/F0.5/RMSD proti validované referenci.
- [ ] Vědecky nejednoznačnou změnu nenasazovat; ponechat hlavní symmetry FAIL.

### P0-C Wavelength a Wizard kontrakt
- [x] Malá nativní matice zdrojů/priority wavelength bez inference. (`tests/test_wavelength_source_matrix.py`, 12 passed — `build/wavelength_source_matrix_green.log`; priorita manual > .m90 lambda > .inflip lambda > reference CIF; nevalidní manual propadá; cizí .m90 se ignoruje; konflikty se anotují)
- [x] NaN/Inf/0/negativní blokace před procesem; mix=0 zachován; PS-BUG-208 tři podmínky. (wavelength_nonfinite_green; dřívější evidence)
- [x] GUI → efektivní konfigurace → výsledek, auth/live catalogue/model/rounds/stop/cancel. (source + ONEFILE + ONEDIR, standard i responsive acceptance ok=true; powder manual 1.5406 / automatic 1.541866 Å)

### P0-D Finální nativní ONEFILE/ONEDIR
- [x] Po relevantních opravách buildy ze stejného stromu a kompletní build/runtime manifest. **DONE 2026-12-19:** ONEFILE sha256 181b934b… (82 606 719 B, --version exit 0, 25 s offscreen runtime probe alive) a ONEDIR sha256 6e7e8cd1… (12 215 681 B + _internal, --version exit 0), oba z commitu cc6db61; ONEDIR vyžadoval short-distpath workaround (MAX_PATH 261 znaků, LongPathsEnabled=0 — docs/evidence/phase_studio_2_0_8/ONEDIR_MAX_PATH_20261219.md). **STALE:** ONEFILE `1a112b3b…de0d2` a ONEDIR `07ceb24b…614d` obsahují kód před opravou handoffu při 260 znacích; standard+responsive acceptance na nich platí jen pro starší strom, rebuild je nutný.
- [x] Aktuální ONEFILE packaging acceptance znovu proveden na izolované cestě `C:/PS_accept_3_16_8_onefile_0915`: exit 0, `acceptance.json` ok=true, 19 screenshotů, controlled stop 3/5. Výslovně pouze offscreen/controlled fixtures; `scientific_run=false`, `real_jana=false`; není nativní workflow důkaz.
- [ ] Sériově reálný mono i powder workflow, více kol, repartitioning, starší kolo, threshold, handoff.
- [ ] Dlouhá Unicode TEMP, lifecycle, externí programy, worker routing, certifikáty. Dílčí **ASCII** pokrok: nativní Jana handoff prošel na 264znakovém cíli (8/8); Unicode TEMP a lifecycle neověřeno. Fix `docs/evidence/phase_studio_2_0_8/HANDOFF_LONG_PATH_260_FIX.md`.
- [ ] Velikost, cold/warm startup, RAM/TEMP/režie; vědecký FAIL nezaměňovat za integrační FAIL.

### P0-E Regresní dluh a robustnost
- [x] Klasifikovat původních 57 selhání podle ID/příčiny; čtyři lambda-camera axes[1] zvlášť. (`_audit_branch_test_debt.md`: 56 stabilních, 1 flaky; kategorie About/Wizard DPI/packaging pins/legal/scientific UI contracts; v2.0.3 AST pin nemůže na 2.0.8 větvi projít konstruktivně)
- [x] Relevantní Jana sada a integrovaný běh se skutečnými exit kódy. (`build/jana_relevant_20261218_0430.log`: 59 passed, 14 subtests, 0 failed, exit 0 — 10 Jana-relevant test souborů na aktuálním stromu)
- [x] Cílená izolovaná fault injection: skutečné Windows zamknutí cílového souboru při publikaci → `PermissionError`, původní projekt beze změny, bez temp/backup zbytků (`test_native_publication_permission_failure_rolls_back_existing_project`, 1 passed in 0.94s, `build/addendum_3_16_8/native_lock_rollback_green.log`).
- [x] Izolovaná fault injection a rollback; žádný falešný SUCCESS. Addendum 3.16.19 P0-1: hardened swap guard, 10 passed, doctor mode; aktuální stav viz horní fronta.
- [x] ORIGINAL production ONEDIR launcher restored+verified 2026-12-20; celý manifest 1006/1006 files OK, žádný aktivní swap. Při každém budoucím swapu znovu ověřit celý manifest.

## P0-G — reportovací vstup a 06:30 cron
- [x] Jeden aktuální strojově čitelný checkpoint `PROJECT_B_CURRENT_CHECKPOINT.json` + deterministický `render_project_b_report.py`; read-only preview `PROJECT_B_MORNING_REPORT_PREVIEW.md` ověřen.
- [x] Existující cron `820565a778f4` přepnut ze starého `audit/` na Project B; read-back promptu přesná shoda, schedule 06:30 Europe/Prague a Telegram 8730336646 zachovány. Nejnovější historický output: `PROJECT_B_MORNING_REPORT_20261220_0631.md`; aktuální stav je v checkpointu a preview.
- [ ] Po dalším skutečném běhu ověřit obsah a doručení; ruční render není důkaz cron delivery.

## Addendum 3.16.10 — uzavřené položky (2026-12-18 17:15, aktualizováno)
- [x] Kompozice EDMA: per-cell semantika ověřena (Fmmm multi 8, occ 0.5 → Pr4 Sr4 Mn8 O24); dřívější E/F/G báze (Pr8Sr8Mn4O24, F-1) opravena na E2/F2/G2/H2; LCM inflace (10/81 → Mn10) doložena.
- [x] EDMA vs validovaná reference: 6 typovaných vs 5 modelových pozic; 4 shody ≤0.022 Å + O1 maximum 0.165 Å špatně typované Mn; 1 falešné maximum (0.5,0,0); žádné duplicity (min 1.862 Å); Fmmm/69 zachováno.
- [x] INFLIP FWHM parser + preflight při nule validních reflexí: guard `ensure_executable_reflections` s rozpadem důvodů; 6 testů passed.
- [x] Inventura distribucí + trim: PIL.AvifImagePlugin (7.9 MB) → ONEDIR 182,354,271 B / 1004 souborů, ONEFILE 78,267,671 B.
- [x] Nové vývojové buildy (startup-only acceptance ok=true): ONEDIR `bebce2fc…3f0b64`, ONEFILE `c74a9d17…6dfc521`; produkce nedotčena.
- [ ] Externí PC 150/150: originální logy nejsou v repu → příčina potvrzena jen jako osa nulové FWHM šířky (NEOVĚŘENO na onom PC).
- [ ] Plný workflow acceptance nových buildů + nativní Jana (ruční test uživatele); startup benchmark dle 3.16.8.1 (NEOVĚŘENO).
- [ ] 57 selhávajících testů: ponecháno v registru; předexistující stav ověřen jen u vzorku 5 testů.

## P1 — PENDING
- [ ] Dohledat PS-IMP-01/02 a původní XPLOR optimalizaci; profil před změnou.
- [ ] Optimalizace pouze s before/after časem, RAM, počty operací a vědeckou ekvivalencí.
- [ ] Schválené drobné Jana GUI položky bez nového redesignu.

## Evidence a pravidla
- Checkpoint po každém milníku; blokace zaznamenat a přejít na nezávislou úlohu.
- Neopakovat již přijaté W6/W7/648/startup/routing/parser kontroly bez nového důvodu.
- Každá změna kódu: RED → GREEN → relevantní regrese a trvalý log.
- Produkce a původní vědecká data jsou read-only; experimenty pouze na kopiích.
- Report v 06:30 není stop; po něm pokračovat další realizovatelnou prioritou.
