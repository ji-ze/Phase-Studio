# Hi-res (1.5x) UI screenshots — Addendum 3.16.19 final

Runtime build identity for ALL five images 08-12:

- Executable: `C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental/dist_qtgl/Phase_studio.exe`
- SHA-256: `61e44f05ac8133c7dd452f6faab332846f247e74df0e7c2e6ec1cacaf451a30b`
- Size: 64,693,627 B (QtGL ONEFILE, rebuilt 2026-12-20 13:31 from tree `4fea282`)
- Launch mode: DIRECT launch (not native from Jana2020)
- Render scale: `QT_SCALE_FACTOR=1.5` — genuine 1.5x re-render, not PNG upscaling
- Capture: Win32 `PrintWindow` (PW_RENDERFULLCONTENT) — native window pixels, no vision downscale

The same identity is embedded in each PNG `Comment`/`Software`/`Description` text chunk.

## Files

| File | View | Job / run |
|---|---|---|
| `08-qtgl-hires150-wizard-zn.png` | Wizard, single configuration page | `jobs_316_19/w1_Zn/Zn.inflip` |
| `09-qtgl-hires150-result-selection-zn.png` | Result Selection (scroll position 0) | w1_Zn, run_0004, recommended round 3 (R 0.332) |
| `10-qtgl-hires150-wizard-powder.png` | Wizard with POWDER INTENSITY REPARTITIONING section | `jobs_316_19/w7_PbSO4/PbSO4_Superflip.inflip` |
| `11-qtgl-hires150-result-selection-powder.png` | Result Selection (scroll position 0) | w7_PbSO4, run_0007, 5/5 rounds, recommended round 3 (R 0.236) |
| `12-qtgl-hires150-run-overview-powder.png` | Run Overview after completion | w7_PbSO4, run_0007, 5/5 rounds |

## Known capture-environment limitation (documented, not a build defect)

The RDP session has a single 600x1268 px portrait display; windows cannot
exceed ~620 px width. Result Selection and wizard content wider than the
viewport is clipped at the right edge exactly as in any narrow-screen use;
the horizontal scrollbar (Result Selection) reaches the Feedback column and
the "Pass to Jana2020" action (verified). This is the layout limitation
recorded in the acceptance matrix, not a rendering defect of this build.

`07-qtgl-rebuilt-result-selection-zn.png` (same directory) is the earlier
1.0x-scale capture of the same build for comparison.
