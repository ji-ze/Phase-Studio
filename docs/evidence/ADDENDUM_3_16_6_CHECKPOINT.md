# Addendum 3.16.6 — recovery checkpoint

## Revision
- Branch: `development/2.0.8-jana-wizard`
- HEAD: `044c1ed` (`2.0.8 fix: Jana-path EDMA CIF mirrors the m40 model handed to Jana2020`)
- Version: `2.0.8-development`
- Existing uncommitted work preserved; no revert or overwrite performed.

## Verified on recovery
- Production `C:\Jana2020\SharpED\Phase_studio.exe`: SHA-256 `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`.
- Original backup `phase_studio_test\jana_test_install\backup_exe_2017\Phase_studio.exe`: identical SHA-256. No active production swap detected.
- Test-install ONEDIR `jana_test_install\Jana2020\SharpED\Phase_studio.exe`: SHA-256 `b148ef0a83156d18386d135bec3a4a3eae85fc32f433a232dbcd7dd7c7f26fc6`.
- Current ONEDIR developer build exists under `dist\PhaseStudio-Jana2020-2.0.8-development`.
- No ONEFILE EXE exists yet; `_test_jana_onefile.spec` and shared-spec changes are existing uncommitted work.
- Running relevant GUI: test Jana2020 PID 536 with `w7_PbSO4\PbSO4.m50`.
- No active Phase Studio, pytest, PyInstaller, Superflip or EDMA process detected.

## Preserved completed evidence
- W6 monocrystal import matrix 7/7 PASS in its reported scope.
- W7 powder import matrix 4/4 PASS in its reported scope.
- 648 intensity-conservation checks without a reported violation; ratio correctness remains open.
- PS-BUG-208 and prior native-handoff fixes are not being reimplemented.

## Open highest-priority work
1. Establish source/ONEDIR/ONEFILE startup-routing evidence and root cause; build and test ONEFILE without production changes.
2. Complete pre-run wavelength validation for active powder repartitioning.
3. Complete independent W7 chain verifier, repartitioning-ratio and round-provenance checks.
4. Run current native Jana tests only after safe swap/restore preconditions are rechecked.
5. Classify the recorded regression debt; profile only the basic Jana workflow.
6. Update acceptance evidence and create the consolidated reproduction bundle.

## Exact next step
Run the frozen source/ONEDIR/ONEFILE startup battery from short isolated paths, including relative/Unicode/missing/invalid arguments and process cleanup. Then complete native Jana integration and the independent W7 chain verification.

## Checkpoint 2026-12-17 — startup fix and development builds
- OVĚŘENO: historical `build_windows.ps1` offered only standalone ONEFILE (`PhaseStudio.spec`/`app.py`) and Jana ONEDIR (`jana_superflip.py`), documenting the different entry points behind the historical standalone opening.
- OVĚŘENO: first new ONEFILE build succeeded before dispatcher changes; SHA-256 was `d2d707bda402a3181ad9a4ab3adc1bdf189a78de3672ecbfe0f26a26360fa128`.
- BLOKOVÁNO a zachováno: the first isolated launch with a long Unicode TEMP path left an idle parent after incomplete extraction. Evidence: `docs/evidence/phase_studio_2_0_8/jana_onefile_runtime/failed_absolute_long_unicode_temp.json`. No application child or project log was created; the owned parent was terminated.
- OVĚŘENO: the same first build opened the Jana window from a short ASCII TEMP path and closed both parent and child, with no remaining `_MEI` directory. This isolates the failed run but does not yet establish long-path compatibility.
- RED→GREEN: `tests/test_208_startup_routing.py` initially failed for unrecognized-argument fallback and missing `freeze_support`; after the minimal dispatcher change, 8 startup/wavelength tests PASS (`build/startup_routing_green.log`). The original failed log remains `build/startup_routing_red.log`.
- OVĚŘENO build: ONEFILE `C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-Jana2020-2.0.8-development-onefile\Phase_studio.exe`, 82,592,743 bytes, SHA-256 `86e1b74a75f580f4c39476c0aa7570db83b4680fbec45cea0e9c2d3d6f63b467`.
- OVĚŘENO build: ONEDIR `C:\Users\GolemDev\PhaseStudio-builds\PhaseStudio-Jana2020-2.0.8-development\Phase_studio.exe`, distribution 190,243,894 bytes, EXE SHA-256 `de7a4cea0dff6819c9f2f6de21a9b068f41a1e35b10ec4555f9592e80ab1c982`.
- BLOKOVÁNO a zachováno: ONEDIR build in the original long dist failed on a PySide6 legal-file path; `build/onedir_208_build.log`. Short-path rebuild PASS; no Windows global setting changed.
- No Phase Studio, Superflip or EDMA process remained at this checkpoint. Test Jana2020 remains untouched. Production remains the original baseline and no swap has occurred.
- NEOVĚŘENO: native launch from Jana2020 of either new build, complete scientific workflows, wavelength-missing blocking, long-path ONEFILE behavior and all robustness cases.

## Checkpoint 2026-12-18 — native restore, wavelength and independent W7 audit
- HEAD remains `044c1ed`; all work is uncommitted and preserved. `git status --short` reports 51 changed/untracked paths, including pre-existing recovery work; no merge/push/release performed.
- OVĚŘENO: ONEFILE and ONEDIR were launched from the real Jana2020 menu via `JanaSwapGuard`, opened the PbSO4 project, and both guards restored production. Current production SHA-256 is `a09728a37690c11573b6f37394fb549c312c4f663f1d65f49d38601b032722ac`; no `.ps208-original-*` quarantine remains.
- OVĚŘENO: a full production backup at `docs/evidence/phase_studio_2_0_8/native_swap/production-baseline-a09728a3-20261217` matched 1006 source files by size/SHA-256 before those swaps.
- OVĚŘENO: wavelength guards reject non-finite values before calculation; relevant run was 42 passed, 2 skipped, 4 deselected, 14 subtests passed (`build/wavelength_relevant_green.log`). This is not a full-suite PASS.
- OVĚŘENO: side-effect-free independent verifier is in `w7_independent.py` plus `verify_w7_chain_independent.py`; parser/negative suite is 9 passed. Legacy script is preserved as `verify_w7_chain_independent_legacy.py`.
- OVĚŘENO selected round: direct-DFT self-test relative error `8.441e-16`; XPLOR mean/std trailer errors `7.463e-07`/`1.037e-06`; M81/XPLOR L2 `1.430e-07`; full M80 DFT error `5.072e-06`; strong phase error `0.002280°`; 507 Friedel pairs max error `1.011e-06`; manifest 7/7 hash/size PASS and selected candidate `run_0004:sharped:c004:t0.50:ee4f423fc7b4` matches density alignment.
- VĚDECKÝ FAIL: selected deblurred handoff map violates Pnma symmetry, max relative L2 `2.246e-01`; report `W7_SELECTED_ROUND_INDEPENDENT.json` and `.log` intentionally remain FAIL. The original Superflip map of cycle 4 instead passes all 8 operations at max `8.54e-07`.
- KONTROLOVANÝ POKUS, NE NASAZENO: existing `perform symmetry` on a copy of the deblurred map reduced symmetry L2 to `4.082e-07` (`symmetry_probe_run4/`). RETROACTIVE CORRECTION: the first EDMA probe used wrong `composition Pb8 S8 O8`; its Pb1/Pb2/S1 labels are not application chemistry. The corrected `Pb4 S4 O16` run preserves Pb1 and S1 and loses weak O1 at relative 0.50 sigma (`edma_identity_corrected/`). Automatic enabling remains unjustified pending reference/threshold/repartitioning analysis.
- Running process at checkpoint: test Jana2020 PID 5636, left untouched. No Phase Studio, Superflip, EDMA or pytest process detected.
- Exact next step: complete reference-quality and repartitioning-ratio/provenance analysis before changing the deblurring policy; keep the current symmetry failure open, then update the acceptance/fix ledgers with VERIFIED vs BLOCKED status.
