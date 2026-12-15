# Phase Studio ? zdrojov? export pro lad?n?

Archiv obsahuje aktu?ln? Python zdroje v?etn? necommitnut?ch zm?n, testy,
konfiguraci bal??ku, zdrojov? n?stroje packaging, nezbytn? grafick?/fontov?
prost?edky a p?vodn? pr?vn? dokumenty. SOURCE_MANIFEST.json uv?d? v?choz?
commit a SHA-256 jednotliv?ch soubor?. Jde o snapshot pracovn? kopie.

## Spu?t?n? na jin?m PC

Rozbalte ZIP, otev?ete PowerShell ve slo?ce PhaseStudio_source a spus?te:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m phase_studio
```

Vy?adov?n Python 3.10+; doporu?en 64bitov? Python 3.12. Z?vislosti st?hne pip.
Pro lad?n? nastavte v IDE toto prost?ed? a modul phase_studio jako vstup.
Pro samostatnou aplikaci je vstup tak? phase_studio/standalone.py;
python -m phase_studio zachov? spr?vn? chov?n? bal??kov?ch import?.

Extern? Superflip/EDMA a Jana2020 nejsou p?ibaleny. Jejich cesty nastavte
podle instalace na c?lov?m PC. SharpED vy?aduje s?? a vlastn? p?ihl??en?/kl??.
N?kter? integra?n? testy vy?aduj? extern? programy nebo lok?ln? fixtures,
kter? nejsou sou??st? tohoto exportu. Export nen? hotov? EXE ani kompletn?
sada release a v?deck?ch akcepta?n?ch podklad?.

Vynech?no: .git, build, dist, virtu?ln? prost?ed?, cache, screenshoty,
workshop, PDF manu?ly, experiment?ln? mapy/projekty, kl??e a p?ihla?ovac? ?daje.
Zdroj cel? aplikace s testy a fontem m? p?irozen? MB; n?kolik kB by nesta?ilo.
