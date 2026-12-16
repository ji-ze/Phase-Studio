# Phase Studio 2.0.8 — Development Notes (Jana Wizard Simplification)

Branch: `development/2.0.8-jana-wizard` (local, unpublished)

## Production vs. test-only execution

Two fundamentally different launch paths exist. They must not be conflated:

### Production (supported workflow)

- Jana2020 launches Phase Studio through its **installed integration**
  (`<Jana2020>\SharpED`, legacy `<Jana2020>\SUPERFLIP`).
- Superflip and EDMA are resolved **from the actual Jana2020 installation
  root**: `resolve_jana_installation_root()` maps the integration location to
  the sibling `SUPERFLIP` directory holding the authoritative
  `superflip.exe` and `EDMA.exe`.
- Native execution and the result handoff to Jana2020 are unchanged.
- Missing required binaries raise a clear `FileNotFoundError` with repair
  guidance; they are never silently skipped.
- The wrapper cannot recursively launch itself (`resolve_active_jana_superflip`
  refuses a resolution that points back at the Phase Studio launcher).
- Standalone executable settings (full GUI preferences) remain independent of
  the Jana integration.

### Development / test-only

- `python -m phase_studio.jana_superflip <file.inflip>` executed from the
  **exported source directory** is a development/testing scenario only.
- Its failure to locate Superflip next to the sources is **not a production
  defect** and must not be reported as one; the error message says exactly
  that.
- For development testing an **explicit, isolated** test-only Jana
  installation root can be provided:
  `PHASE_STUDIO_TEST_JANA_ROOT=<path to a real Jana2020 installation>`
  - Honored only in non-frozen (development) launches; production builds
    ignore the variable entirely.
  - No implicit discovery or search is added; executable validation is not
    weakened — the binaries must exist under the given root exactly as in
    production.
- Opening the GUI for development preview never starts native calculations.

## 2.0.8 changes (Jana Wizard)

1. **First Wizard page removed.** The Input Summary / Reference / Initial
   Model page is gone from the navigation flow. The Wizard opens directly on
   the SharpED processing configuration page. All required parameters are
   imported automatically from Jana's `.inflip` and project context; the
   scientific input validation and model/reference handling are preserved
   internally in a hidden input context (`_build_input_context`), including
   HKL parsing/validation (`hkl_load_result`) and the files form.
2. **Single workflow.** The workflow selection tiles (Superflip only /
   Superflip + SharpED / Autosolve / Professional mode) are removed; the
   workflow state is fixed to `WORKFLOW_SUPERFLIP_SHARPED`. The full
   Phase Studio configuration entry survives as a compact footer button
   ("Open full configuration…") so the established integration path is not
   lost.
3. **Map Feedback removed from the Jana Wizard.** Missing-reflection
   completion and map-supported intensity correction (with their thresholds
   and damping) are no longer offered for Jana runs. `build_options`
   **hard-disables** both (`enable_missing_completion=False`,
   `enable_intensity_correction=False`) regardless of stale enabled settings
   inherited from earlier versions. The standalone application keeps both
   mechanisms with unchanged algorithms, defaults and saved preferences.
4. **Powder repartitioning stays on the first screen.** A compact
   "Powder overlap repartitioning" section on the processing page (below the
   required calculation settings) reuses the validated implementation and
   parameter semantics: enable/disable, start-after-round, separation
   factor, map-ratio mixing, wavelength (with validated automatic
   detection). It is hidden for single-crystal data, rejected for ambiguous
   formats (never guessed), and disabled with a specific reason when
   scientific prerequisites are unmet (one round, no valid wavelength, …).
   The input `.hkl`/`.inflip` files are never modified.
5. **Rounds terminology.** "Number of cycles" is now "Superflip + SharpED
   rounds" (label + tooltip). One round = one outer Superflip → SharpED
   sequence with its applicable EDMA steps. The internal Superflip
   parameters `maxcycles`/`repeatmode` keep their backend meaning and values.
6. **Compact SharpED account entry.** One account row with a small
   connection-status indicator; the "SHARPED CONNECTION" heading and the
   advanced disclosure were removed from the visible page. Credential
   storage, OAuth/token authentication and account switching are unchanged.
   Authentication problems surface before execution through the pre-run
   preflight, never behind a generic "Credentials available" message.

## Regression tests

- `tests/test_jana_wizard_208.py` — single-page Wizard, hard-disabled Map
  Feedback, powder section gating, rounds terminology, hidden input
  context, compact account entry.
- `tests/test_jana_native_resolution_208.py` — production Jana-root
  resolution (both layouts), EDMA resolution, missing-binary failure,
  test-only root override, development-launch failure classification.

Updated to the 2.0.8 flow: `test_jana_wizard_redesign.py`,
`test_map_feedback_applicability.py`, `test_jana_completion.py` (CSV header
pin moved to the 2.0.7 contract), `test_configuration_ui.py`,
`test_functional_regressions_207.py`, `test_wizard_regressions_207.py`,
`test_wizard_models.py`, `test_ui_copy.py`, `test_jana_startup_isolation.py`,
`test_preflight_ui.py`. Retired (subject removed):
`test_jana_wizard_hierarchy.py`, `test_jana_wizard_tile_icons.py`,
`test_wizard_final_ui.py`, `test_wizard_layout_polish.py`,
`test_wizard_text_clipping.py`.

## Verification status

- `test_jana_wizard_208.py`: 28 checks PASS.
- `test_jana_native_resolution_208.py`: 8 checks PASS.
- `test_jana_completion.py`: 196 checks PASS.
- `test_map_feedback_applicability.py`: 27 tests OK (2 skipped).
- Remaining native acceptance: a run from the actual Jana2020 integration
  (installed Superflip/EDMA) — not executed here by instruction.

The branch and any PR stay unpublished; no merge, signing or release.
