# ONEDIR rebuild on 2026-12-19 — MAX_PATH failure and workaround

## Symptom

`_test_jana_developer.spec` ONEDIR build from the repo working tree failed in
PyInstaller 6.22.3 `COLLECT.assemble()`:

```
FileNotFoundError: [Errno 2] No such file or directory:
'C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\PhaseStudio_experimental\dist\PhaseStudio-Jana2020-2.0.8-development\_internal\PhaseStudioLegal\dependencies\PySide6-Addons\pyside6_addons-6.12.1.dist-info\licenses\LicenseRef-Qt-Commercial.txt'
  File "...PyInstaller\building\api.py", line 1227, in assemble
    shutil.copyfile(src_name, dest_path)
```

## Root cause (VERIFIED)

- Destination path length: **261 characters** (counted with `wc -c`).
- `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled` = **0**
  (queried via PowerShell `Get-ItemProperty`).
- The source license file EXISTS in the venv
  (`.../.venv/Lib/site-packages/PySide6_Addons-6.12.1.dist-info/licenses/LicenseRef-Qt-Commercial.txt`),
  so this is a destination-side MAX_PATH (260) failure, not a missing input.
- PyInstaller creates parent dirs (`os.makedirs(..., exist_ok=True)`) before the
  copy; with the registry policy off, the deep `open(dst,'wb')` still fails
  once the full path exceeds the legacy limit.
- The ONEFILE build succeeds because legal files are packed INTO the archive —
  no long destination paths are written to disk.

## Workaround applied (no system policy change)

ONEDIR built with a short `--distpath`:

```
C:/Users/GolemDev/PhaseStudio-builds/_onedir_build
```

longest destination ≈ 220 characters — comfortably below MAX_PATH.
The result is then copied to the canonical
`PhaseStudio-builds/PhaseStudio-Jana2020-2.0.8-development/` location, whose
own tree stays short enough for runtime use.

## Long-term options (PROPOSED, not applied)

1. Enable `LongPathsEnabled=1` system policy (requires admin; affects whole
   machine — needs explicit user consent).
2. Shorten the legal-file destination layout in
   `packaging/pyinstaller/legal.py` (e.g. drop the per-package
   `<name>-<version>.dist-info` segment from the destination path).
3. Keep the short-distpath flow in the build script and document it.

## Note

The 2026-12-18 04:12 ONEDIR build in `dist/` predates this failure; the
repo working tree path length plus the PySide6 6.12.1 dist-info segment makes
the deep legal path exceed 260 chars. The failed run also cleaned the stale
`dist/PhaseStudio-Jana2020-2.0.8-development/` directory (COLLECT starts with
`_make_clean_directory`), which was outdated anyway.
