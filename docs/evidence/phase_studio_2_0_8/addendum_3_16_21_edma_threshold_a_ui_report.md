# Addendum 3.16.21 — EDMA práh na deblurred mapách (root cause w7_PbSO4) a stav úprav 2.0.8

**Datum:** 2026-12-20
**Autor:** Hermes Agent (audit Phase Studio 2.0.8)
**Větvě:** `development/2.0.8-jana-wizard` (HEAD ≈ `dfd5b44` + ne-commitnuté úpravy UI)
**Status štítky:** OVĚŘENO / NEOVĚŘENO / NAVRŽENO dle trvalých pravidel uživatele
**Revize 3.16.22 §3 (vědecká korekce):** původní znění bylo příliš kategorické; korekce
jsou vyznačené přímo v textu. Experiment PbSO4 prokázal **citlivost detekce některých
kyslíkových pozic na threshold EDMA**. Dosud NEPROKÁZAL: správnost všech pěti atomových
pozic, úplnou obnovu původní struktury, výhradní příčinu zvýšené hodnoty sigma ani
univerzální přenositelnost nového prahu.

---

## 1. Shrnutí

Ukázkový projekt `w7_PbSO4` předával do Jany chybnou kompozici `Pb1 S1 O1` (3 atomové
pozice) místo plného modelu `Pb S O O O` (5 atomových pozic ASU). **Příčinou není
kompozice ani pool-fix ani build.** Empiricky bylo ověřeno, že:

1. Kompoziční budget do EDMA je **správný** (`composition Pb4 S4 O16`, `numberofatoms composition`)
   ve všech bězích včetně nočních — oprava poolu z předchozího addenda funguje a na tomto
   příkladu nikdy nebyla příčinou.
2. **Atomy v deblurred mapě jsou** — kyslíky jen leží pod defaultním prahem `0.5σ`.
   Tentýž soubor mapy přetypovaný EDMA s absolutním `plimit` 0.279 → 0.08 vytypuje
   **5 atomových pozic** `Pb1 S1 O1 O2 O3`, přičemž 4 z 5 pozic odpovídají archivnímu
   srovnávacímu modelu do 0.04–0.09 Å. To prokazuje **citlivost detekce kyslíkových
   pozic na práh**; správnost všech pěti pozic ani úplnou obnovu původní struktury
   to neprokazuje (pátá pozice nemá v srovnávacím modelu protějšek, viz §2.3).
3. Proč práh zabíjí O právě na deblurred mapách: σ deblurred mapy je ~24× větší než σ
   superflip mapy téže struktury, takže relativní práh `0.5σ` je absolutně ~20× výš
   nad úrovní O-píků. Na superflip mapách tutéž relativní hodnotu O-píky překonávají
   s obrovskou rezervou (44–56σ). *(Korekce 3.16.22 §3: „reziduální šum z deblurring"
   jako výhradní příčina zvýšené σ je pracovní hypotéza, nikoli prokázaný závěr —
   σ zahrnuje i amplitudové měřítko, ostrost píků a ringing. Přenositelnost závěru
   mezi rodinami map byla prokázána na jediném příkladu, nikoli univerzálně.)*

Uživatel potvrdil směr: **práh automatizovat per mapa, minimalizovat zásah uživatele**;
stará auto-kalibrace (2.0.0) nefungovala uspokojivě. Konzultace na nový postup proběhla
s modelem **Astra (gpt-6-astra)** — viz §5.

---

## 2. Root cause w7_PbSO4 — důkazy (OVĚŘENO)

### 2.1 Co uživatel viděl

Noční běhy 18:32 (run_0008, starý exe `4fea282`) a 18:40 (run_0009, nový exe `507160f`,
SHA-256 `8b8f9c17…`) — oba z reálného SharpED serveru spuštěného z Jany2020 (events.jsonl:
„SharpED server HTTP timeout: 600 seconds", job 3199). Předaný kandidát
`run_0009:sharped:c003:t0.50` → model 3 atomové pozice → handoff manifest „EDMA asymmetric-unit
composition: Pb1 S1 O1".

### 2.2 Co příčinou NEBYLO

- **Kompozice do EDMA:** `*_edma.inp` obsahuje v obou nočních bězích správně
  `composition Pb4 S4 O16` + `numberofatoms composition` (plný budget). Pool-fix
  (count-1-each seznam už není interpretován jako element pool) funguje.
- **Build/exe:** starý i nový exe produkují stejný symptom (run_0008 vs run_0009).
- **SharpED server/fixture:** oba běhy šly na reálný server (upload `cycle_001_superflip.xplor`,
  0.6 MiB, job 3199/3102); žádný offline fixture.

### 2.3 Empirický test prahu (klíčový důkaz)

EDMA spuštěno na **nezměněné** mapě `run_0009/cycle_003/edma_deblurred/cycle_003_deblurred.xplor`
(včetně původní normalizace, symetrie Pnma, `chlimit 0.25`, `composition Pb4 S4 O16`):

| nastavení | plimit (absolutní) | vytypované ASU atomové pozice (m40) |
|---|---|---|
| původní (0.5σ) | 0.279006 | Pb1, S1, O1 — **3 pozice** |
| snížený (~0.14σ) | 0.08 | Pb1, S1, O1, O2, O3 — **5 pozic** |

**Rozlišení jednotek (korekce 3.16.22 §3):** `plimit` v EDMA inp je **absolutní** hodnota
v jednotkách hustoty mapy; `threshold` v mřížce pro diagnostiku (§6.4, Addendum 3.16.22 §4)
je **relativní** násobek σ téže mapy (`plimit = threshold × σ`). Hodnota `0.08` v tabulce
výše je absolutní plimit (na této mapě ≈ 0.14σ plné mapy, σ = 0.569); práh `0.08 σ` z
průzkumné mřížky je jiné nastavení, jemuž na této mapě odpovídá absolutní plimit
≈ 0.08 × σ (s wrapperovým robustním tail σ ≈ 0.558, resp. full-map σ = 0.569, tedy
plimit ≈ 0.045). **Tyto dvě hodnoty 0.08 (absolutní plimit) a 0.08 σ (relativní
práh) si nesmí být zaměněny.** Pro reprodukci PbSO4 se proto do scanu zahrnuje obě:
relativní mřížka i přesný absolutní plimit 0.08.

Shoda pozic s **archivním srovnávacím modelem** (12:43, `_archive_PA_run/run_0001/cycle_002`):

| pozice (nízký práh) | nejbližší pozice archivního srovnávacího modelu | vzdálenost |
|---|---|---|
| Pb1 (0.6895, 0.7500, 0.1630) | Pb1 | **0.032 Å** |
| S1 (0.9291, 0.2507, 0.1841) | S1 | **0.088 Å** |
| O1 (0.0916, 0.2477, 0.1092) | O1 | **0.056 Å** |
| O3 (0.9190, 0.0463, 0.3021) | O2 | **0.043 Å** |
| O2 (0.6969, 0.7462, 0.4439) | — (nejbližší Pb1 1.93 Å) | bez protějšku |

*(Korekce 3.16.22 §3: model z `_archive_PA_run` je **archivní srovnávací model**.
Za nezávislou referenci jej lze považovat až po ověření jeho původu — shoda 4 pozic
do 0.09 Å je silná empirická indikace, nikoli nezávislá validace. Pátá pozice je
hraniční: u archivního srovnávacího modelu je analogický hraniční extrém jinde —
každá mapa má jiný noise-pík jako „pátou" pozici.)*

Poznámky: 4/5 pozic sedí na 0.04–0.09 Å — kyslíky v mapě reálně jsou. Pátý slabý extrém je
hraniční. Integrované náboje slabých píků jsou drobné (0.013–0.025
vůči 2.1 u Pb) — mapa z deblurring není na absolutní elektronové škále, proto EDMA
nábojové typování/hraniční pozice kolísají mezi běhy.

### 2.4 Proč 0.5σ ořeže O na deb mapách (statistiky map)

| mapa | mean | σ | max | O-píky | plimit @0.5σ |
|---|---|---|---|---|---|
| deb c003 (18:40) | 0.035 | **0.569** | 28.0 | 0.12–0.30 | 0.279 |
| superflip c003 | ~0.0004 | **0.024** | 2.05 | ~1.0–1.4 (44–56σ) | 0.012 |

σ deblurred mapy dominuje reziduální šum/vlny z deblurring → relativní práh 0.5σ je
absolutně vysoko nad O-píky. Na superflip mapě je mapa „čistá" a 0.5σ leží hluboko pod
všemi atomovými píky. **Tentýž relativní práh se na tomto příkladu mezi rodinami map
neukázal přenositelný** *(korekce 3.16.22 §3: závěr je z jednoho srovnání jedné
struktury; obecná přenositelnost prahu mezi rodinami map dosud nebyla prokázána
a zůstává ověřovací hypotézou diagnostické fáze).*

### 2.5 Historie běhů (proč to v noci zradilo a 12:43 ne)

| běh | deb: počet vytypovaných atomových pozic po cyklech |
|---|---|
| 12:43 archiv (run_0001) | 4 → 5 → 4 (O-píky 0.44–0.50, těsně nad prahem) |
| 18:32 run_0008 | 3 → 3 (O-píky slabší) |
| 18:40 run_0009 | 2 → 2 → 3 (O-píky 0.35–0.38 nebo pod prahem) |

O-píky v deb mapách leží **na hraně** prahu — malá změna mapy (jiný CF seed, jiný stav
recyklace) posune je pod práh. Superflip kandidáti téhož běhu run_0009 typovali
**5/5/5 ASU atomových pozic ve všech cyklech** (raw 32/24/26) — plná struktura v superflip mapě
je vždy. Map-quality assessment přitom jako primární doporučil „Superflip cycle 2",
předán byl ale „SharpED cycle 3".

### 2.6 Stávající ovládání prahu

- `phase_studio/edma_defaults.py`: `NORMAL_EDMA_THRESHOLD_SIGMA = 0.5` (authoritative
  default pro „normal" extrakci).
- Wizard UI (app.py ~10160): spinboxy „Superflip threshold" a „SharpED threshold (σ)",
  oba default 0.5; reset vrací 0.5.
- `phase_studio/edma_threshold.py` — **experimentální auto-kalibrace, záměrně MANUAL
  od 2.0.0**: sken prahů + agreement Fcalc (gemmi IT92, X-ray form faktory) s
  plateau/knee selekcí. Důvody vypnutí: (a) na jediném reálném validátoru koala2 (3D ED,
  6 map) volil prahy sice s lepším referenčním F0.5, ale za **+70 % času cyklu**;
  (b) Fcalc-agreement je **X-ray-only** (IT92) — pro elektronové amplitudy nepoužitelný.

---

## 3. Závěr diagnózy

**NEJDE o ztrátu atomů v mapě, ani o chybnou kompozici — jde o kalibraci EDMA prahu
na deblurred mapách** (děděný σ-relativní default 0.5 z obou rodin). Dřívější formulace
„deblurring ztrácí kyslíky" byla nepřesná a je opravena: kyslíky v mapě jsou, pouze
pod prahem. Uživatelova hypotéza („jen otázka thresholdu EDMA?") potvrzena experimentem
v §2.3.

---

## 4. Poslední úpravy (přehled stavu 2.0.8)

### 4.1 UI cleanup — sjednocená verze 2.0.8 (Addendum 3.16.20) — OVĚŘENO

Cíl: skrýt interní build-profilové informace z UI; jednotná verze 2.0.8 ve všech
dialogech; provenance zůstává v logu / `--build-id` / sklopném panelu.

- `about_ui.py`: badge = `display_version()` („2.0.8"); build identita
  (`Runtime version: {VERSION}\nBuild {build_id()}`) v labelu `buildIdentity`,
  **skrytá defaultně**, odkrytá tlačítkem „Diagnostics ▾/▴" (accessibleName
  „Build diagnostics"); full provenance tedy zachována, jen mimo hlavní plochu.
- `jana_installer.py`: titulek `Phase Studio {display_version()} - Jana2020 Integration`.
- `citation_ui.py`: `references(display_version())`.
- `update_ui.py`: notice titulek neutrální — `A new Phase Studio version is available`
  / `Unable to check for updates` / `Phase Studio is up to date`; zpráva pro stav
  „ahead": `The installed version is newer than the latest published release.`
  (žádné „Development version installed").
- `ui_branding.py`: badge tooltip pouze `display_version()`.
- Testy: nový `tests/test_3_16_20_ui_version_cleanup.py`; aktualizovány
  `test_update_ui.py`, `test_208_single_viewer_and_version.py` — v době úprav
  16/16 passed (1 skip). Offscreen screenshoty (collapsed/expanded About) i
  screenshoty z exe (`--packaging-acceptance`) vizuálně ověřeny: badge „2.0.8",
  žádná build-identita v hlavním UI.
- Commit: „UI clean-up: hide build-profile, unify version badge" (`dfd5b44`), na něj
  navazují ne-commitnuté patche `jana_installer.py` + `citation_ui.py` + testy.

### 4.2 ONEFILE build (variant `without-qt-gl-experimental`) — OVĚŘENO

- Cesta: `C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\PhaseStudio_experimental\dist_qtgl\Phase_studio.exe`
- SHA-256: `8b8f9c17633fd304e1454538cea63e7828463ce40281b1d39b68cad291010642`
  (originál `61e44f05…` se nemění; jde o nový build z `507160f` dirty).
- `--version` → `2.0.8-development` (CLI si drží provenance), `--build-id` → plná
  provenance; v UI všude `2.0.8`.
- Neobsahuje `PhaseStudioUpdater.exe`. Packaging-acceptance proběhl (About-driver,
  screenshoty + acceptance.json); jediné známé selhání: Pillow AVIF (Pillow < 11.3,
  externí omezení, neblokuje).

### 4.3 Kompoziční pool-fix (FujitaMOF) — OVĚŘENO

Parser/routing: seznam prvků s počtem 1 už není brán jako „pool signature";
kompozice se bere z reálných počtů (inflif). Ověřeno testy FujitaMOF; u w7_PbSO4
byla kompozice do EDMA správná vždy (§2.2).

### 4.4 Plná regrese po úpravách — 10 selhání, všechna očekávaná (stará smlouva)

`pytest tests/ -q` (35 min): **10 failed, 1229 passed, 23 skipped, 55 subtests passed.**
Všech 10 selhání jsou aserce na STAROU UI smlouvu (před Addendum 3.16.20), nikoli
funkční regrese:

| test | místo | stará smlouva |
|---|---|---|
| `test_application_menu[1/1.25/1.5]` | capture_application_menu_205.py:208 | `VERSION in dialog.citation` |
| `test_navigation_about[1/1.25/1.5]` | capture_navigation_about_205.py:201 | build-label začíná `'Build  '` a je viditelný |
| `test_release_ui_diagnostic[standalone/jana]` | release_diagnostics.py:85 | `VERSION in about.version_label.text()` |
| `test_installer_dialog_drives_lifecycle` | test_split_distribution.py:211 | `VERSION in dialog.windowTitle()` |
| `test_wizard_update_acceptance_three_dpi_scales` | capture_wizard_updates_205.py:166 | titulek `Development version installed` |

Oprava = aktualizace těchto 5 souborů na novou smlouvu (citation/title →
`display_version()`; build-label → skrytý `buildIdentity` s 2řádkovým textem;
notice title → neutrální). **Stav: ROZPRACOVÁNO, přerušeno uživatelským požadavkem —
oprava ještě NEPROBĚHLA.** (V jednom výstupu se objevila i env záležitost
„GitHub release check failed: network TimeoutError" — neprimární.)

---

## 5. Návrh řešení prahu (per mapa, minimum zásahů uživatele) — NAVRŽENO

Požadavek uživatele: práh je pro každou mapu a příklad jiný → automatizovat;
minimalizovat přenastavování uživatelem; stará auto-kalibrace (§2.6) neuspokojivá.

Zvažované opce:

- **A. Kompozičně ukotvený scan** — žebřík prahů, na každém EDMA typování, vybrat
  nejnižší práh, jehož vytypovaná buněčná kompozice odpovídá deklarovanému budgetu
  (Pb4 S4 O16) bez fyzikálních porušení (krátké kontakty, přelidnění). Kritérium
  zastavení = kompozice; levné (EDMA ~1–2 s), deterministické, nezávislé na
  X-ray form faktorech.
- **B. Statistický** — robustní noise floor (MAD) + knee/Otsu separace atom-píků
  od noise-píků ve spektru výšek.
- **C. Frakce maxima** — `plimit = c·Rho(max)` s konstantou c per rodina.
- **D. Hybrid + fallback** — auto volba s fallbackem na současný default při
  neprůkaznosti + confidence indikátor + pokročilý override v UI.

Rizika k řešení: noise-píky konzumující budget (EDMA typuje elementy pořadím náboje),
hraniční atomová pozice (§2.3 pátý O), kolísání mezi běhy, nesmí se zhoršit typování superflip map,
případ nespolehlivé/neznámé kompozice.

**Konzultace s Astrou (gpt-6-astra):** proběhla — doporučený postup, algoritmus,
rizika a testovací plán jsou uvedeny v příloze §6.

---

## 6. Konzultace s Astrou (gpt-6-astra)

**Konzultant:** gpt-6-astra (delegace openai-codex, 14 API volání, 316 s). Konzultant
přečetl EDMA User Manual (Palatinus & van Smaalen, 2006 — oddíly 4.3.6, 4.3.8–10,
4.3.16–19, 4.3.25), dokumentaci Gemmi (IT92 vs C4322) a IUCrJ článek o dynamickém
rozptylu v 3D ED. Zdrojové kódy a mapy Phase Studio k dispozici neměl — jde o
návrh postupu, nikoli implementaci.

### 6.1 Doporučení (per Astra)

**Varianta D (hybrid) postavená na upravené A + B podpůrně; C nepoužívat jako hlavní
pravidlo.** Klíčové korekce naší opce A:

- **Kompozice je podmínkou přípustnosti, ne důkazem správnosti.** Kruhovost: s
  `numberofatoms composition` už samotné EDMA-typování usiluje o předepsanou
  kompozici — její naplnění není nezávislá validace.
- **Nevybírat nejnižší práh, který naplní budget, ale práh uvnitř stabilního
  intervalu** (≥3 sousední vyzkoušené prahy se stejnými přijatými místy a typy),
  ideálně střed intervalu s rezervou vůči změně výběru.
- Plimit není jediný filtr: **chlimit / chlimlist** mohou místo odfiltrovat — při
  scanu držet ostatní parametry konstantní.
- **Páté hraniční místo musí zůstat označené jako nejisté** (u PbSO4: 4 podpořené
  atomové pozice + 1 předběžná, ne 5 potvrzených).
- První nasazení **jen pro deblurred větev**; superflip produkční cesta beze změny
  (nový selektor tam nejprve jen diagnosticky).

### 6.2 Algoritmus (podle Astry, zhuštěno)

1. **Ověřit kontrakt EDMA binárky/wrapperu** (jednotky, plimit absolute vs σ,
   způsob výpočtu σ, chlimit/chlimlist, symetrie, export). Pozn. auditu: ověřeno —
   app počítá σ robustně z tail oblasti mapy (`xplor_tail_mean_sigma`), proto
   plimit 0.279 při full-map σ 0.569 (Aštřina poznámka 0.2845 vysvětlena, nejde
   o nesoulad).
2. **Baseline + cache** (klíč: obsah mapy, kompozice, buňka, symetrie, nastavení
   EDMA, verze binárky a selektoru).
3. **Kompozice → počty v celé buňce** (násobnosti ASU míst, případně obsazenosti);
   oddělit chemický budget od detekovatelného atomového budgetu (H se ignoruje).
4. **Diagnostický běh s `maxima all`** — získat i NEVYBRANÉ kandidáty (souřadnice,
   výšku, náboj, násobnost); bez nich nelze odhalit, že šumový pík vytlačil
   skutečný atom.
5. **Robustní pozadí:** medián/MAD globálně i lokálně u kandidátů; atomová jádra
   maskovat fyzicky (ne procentem voxelů); MAD neinterpretovat jako kalibrované σ
   šumu bez ověření.
6. **Mřížka prahů (sestupně):** 0.50, 0.32, 0.20, 0.125, 0.08, 0.05 × σ mapy
   (výchozí průzkum; při potřebě zahustit u přechodů a doplnit o skutečné výšky
   kandidátních maxim). Pevný limit ~**12 EDMA běhů na mapu** (≈12–24 s na malé
   mapy; end-to-end režii změřit).
7. **Sledovat identitu míst mezi prahy** (periodické vzdálenosti + symetrie,
   tolerance ~0.2 Å k validaci dle rozlišení), ne jen počty — „shodná kompozice
   se střídavými kyslíky není stabilní výsledek".
8. **Fyzikální kontroly:** duplicity přes symetrické obrazy, krátké kontakty
   (elementově závislé meze), překročení elementového budgetu; lokální prominence,
   kompaktnost basinu, posun maximum–centrum náboje jako podpůrné důkazy.
   Izolovanost sama o sobě atom nevyřadí (MOF, ionty, solvent).
9. **Konkurence o budget:** pokud šumový kandidát má vyšší výšku i prioritu v
   pořadí náboje než skutečný slabý atom, skalární plimit to nevyřeší → označit
   jako nejednoznačné (konzervativní v1); později možná dvoufázová selekce
   (věrohodná podmnožina → re-run EDMA přes `maxima atoms`/`edmaatoms`).
10. **Deterministické řazení kandidátů:** tvrdá porušení → minimální důkaz pro
    každé přijímané místo → teprve pak minimalizace kompozičního deficitu;
    preferovat stabilnější nejslabší místo a širší interval neměnnosti. **Žádný
    jediný vážený součet**, kde bonus za úplnost zaplatí za špatný atom.
11. **Stabilita finalisty:** 2 levné deterministické perturbace (slabé vyhlazení
    ~0.15 a 0.25 × d_min) — sledovat zachování maxima, polohy, pořadí; finální
    souřadnice a náboje vždy z původní mapy. Shoda se superflip větví = podpůrný,
    ale korelovaný signál.
12. **Dva oddělené fallbacky:** technická chyba → nezměněný baseline + důvod;
    vědecká neprůkaznost → baseline dostupný + lépe podložený částečný model +
    oddělené nejisté kandidáty. Neznámá kompozice vypíná kompoziční stopping
    criterion; nejistá kompozice = interval/měkká preference bez nuceného vyplnění.
13. **UI:** výchozí Auto bez povinného dialogu; samostatné indikátory úplnosti a
    spolehlivosti („neúplný/stabilní", „úplný/nejisté místo", „selhání/původní
    výsledek"); detail ukáže absolutní práh + přepočet na σ, buněčnou kompozici,
    počet nejistých kandidátů, důvody; pokročilý override (absolutní/σ jednotky,
    návrat 0.5σ, zámek per mapa); **nejistá místa se při exportu nesmí tiše změnit
    na potvrzená**; výpočet mimo Qt UI vlákno, se zrušením.

### 6.3 Rizika (per Astra)

- Naplnění budgetu šumem — kompozice nevytváří důkaz pro atom; nutné nevybrané
  kandidáty + možnost ponechat deficit.
- Pátý kandidát 1.9 Å od reference je validační problém, ne úspěch z počtu atomových pozic.
- σ není čistý šumový parametr (amplitudové měřítko, ostrost píků, ringing) —
  příčinu ~24násobného rozdílu σ nelze určit z globální σ; vhodná diagnostika
  pozadí po maskování jader.
- MAD/Otsu/knee nezaručí separaci atom/šum; stabilita může patřit i strukturovanému
  artefaktu — bez kalibrace z toho nedělat pravděpodobnosti.
- Násobnosti a podobné elementy (MOF lehké prvky) — oddělit důvěru v existenci
  místa, polohu a element.
- Skrytý vliv chlimlist/symetrie; regrese a cena (původních +70 % času je relevantní
  varování); elektronové Fcalc (C4322) samo o sobě neřeší dynamický rozptyl
  (IUCrJ 2023) — případné skóre držet odděleně a validovat.

### 6.4 Testovací plán (per Astra, zhuštěno)

- Zmrazit baseline/mapy/binárku; oddělit vývojovou a validační sadu po strukturách
  (koala2 = cenná regresní sada, ne 6 nezávislých validací).
- **w7_PbSO4:** reprodukovat přesně původní absolutní prahy vč. 0.08; vyhodnotit
  správnost každého místa (ne 3 vs 5); přijatelné chování = obnova podpořených O
  + označení pátého kandidáta jako nejistého/odmítnutého.
- **Referenční matching:** sjednotit setting buňky, posuny počátku, symetrické
  ekivalence; reportovat precision/recall/F0.5/chyby poloh/správnost elementů
  zvlášť ASU a po násobnostech.
- **FujitaMOF:** všech 70 ASU míst jednotlivě (světlé prvky, blízké píky, solvent,
  disorder); změřit velikost poolu, paměť, čas.
- **koala2:** všech 6 map — default vs scan vs statistický návrh vs hybrid;
  reportovat per mapa i agregaci (zlepšený průměr nesmí skrýt zhoršení jednoho
  případu); pokud se na koala2 ladí parametry, je vývojová, ne validační.
- **Syntetika:** pozitivní přeškálování mapy (výběr se nemění, práh ano); korelované
  vlnění; lokální artefakty kolem těžkých atomů; selektivní zeslabení jen O píků
  (pouhé násobení mapy problém deblurring nemodeluje).
- **Adverzariální budget:** fyzikálně přijatelný stabilní falešný pík s vyšší
  výškou i nábojem než skutečný slabý atom → správná volba přes důkazy, nebo
  přiznaná nejednoznačnost — nikdy zelený indikátor jen díky plné kompozici.
- **Ablace** jednotlivých složek (stabilita, lokální kontrast, geometrie,
  perturbace); confidence indikátor hodnotit dle chyb per kategorie.
- **Integrační:** determinismus při opakování, cache invalidace, paralelní běhy,
  zrušení, poškozená/konstantní mapa, NaN, export nejistých míst, obnova baseline;
  superflip větev = nulová věcná regrese.
- **Nasazení ve dvou krocích:** (1) diagnostický režim bez změny výsledků,
  (2) automatika jen pro deblurred větev s možností návratu; release gate předem
  stanoví nulovou regresi superflip cesty, mez falešně potvrzených míst a časový
  rozpočet.

### 6.5 Otevřené otázky (per Astra)

1. Konkrétní verze EDMA a hodnoty, které wrapper skutečně zapisuje (manuál 2006
   není důkaz chování současné binárky). *(Audit: inp soubory běhů odpovídají
   wrapperu — `maxima all`, `fullcell no`, `numberofatoms composition`,
   `centerofcharge yes`, `chlimit 0.2500`, `chlimlist 0.0057 relative`.)*
2. Jsou dostupné nevybrané píky s násobnostmi a náboji? Lze část scanů nahradit
   ekvivalentním filtrováním cache?
3. Normalizace SharpED vstupu/výstupu, rozlišení, voxel size; kolísání běhů =
   model, data, resampling, nebo nedeterministická inference?
4. Zahrnuje deklarovaný budget H, solvent, částečné obsazenosti, disorder?
   (U FujitaMOF předem určit, co je „očekávaný úplný model".)
5. Je k deb mapě vždy dostupná původní superflip mapa + transformace? (Lze ji
   použít jako podpůrné kandidáty, ne referenční pravdu.)
6. Jak zacházet s předběžnými místy při refinementu/exportu — bez toho nelze
   uzavřít confidence indikátor ani automatické přijímání částečných modelů.

---

## 7. Otevřené položky

1. Opravit 5 souborů se starou UI smlouvou (§4.4) + pustit dotčené testy (NEVYŘEŠENO).
2. Rozhodnout přístup automatizace prahu dle §5/§6 a implementovat s testy
   (regrese: w7_PbSO4 deb mapa musí **obnovit podpořené kyslíkové pozice a pátou
   pozici označit jako nejistou** — kritériem úspěchu je podloženost jednotlivých
   pozic vůči archivnímu srovnávacímu modelu, nikoli pouhý počet 5 pozic;
   FujitaMOF; koala2 fixtury; superflip mapy se nesmí zhoršit).
3. Volitelně: UI — u deblurred kandidátů varovat neutrální informativní zprávou při
   výrazně menším počtu atomových pozic než u superflip kandidáta téhož cyklu
   („Fewer atomic sites were detected in the SharpED map than in the corresponding
   Superflip map. Review the selected model before refinement."). Počet pozic
   neuvádět jako „N of M sites" — N of M není vědecká úplnost, dokud M není
   nezávisle a jednoznačně stanoveno (korekce 3.16.22 §7).
4. Commit ne-commitnutých úprav (jana_installer, citation_ui, testy) po opravě §7.1.

---

*Report generován v rámci auditu Phase Studio 2.0.8; všechna tvrzení štítku OVĚŘENO
jsou podložena výstupy nástrojů uvedenými v session logu.*
