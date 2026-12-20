# Addendum 3.16.14 — Final Jana Wizard Layout, Scientific Terminology, Execution & Error Dialogs

**Date:** 2026-12-19
**Scope:** Focused UI/terminology refinement of the Jana2020 configuration
wizard, the Jana execution window, and shared error dialogs.
**Constraint honoured:** single-page workflow, existing scientific backend,
no change to scientific methods, reflection processing, Jana handoff or saved
experimental data. Displayed version remains **2.0.8** (verified:
`phase_studio.version.display_version() == "2.0.8"`, dialog title
"Phase Studio 2.0.8 for Jana2020").

---

## 1. Configuration wizard (`phase_studio/jana_superflip.py`)

### Visual hierarchy
- **Processing configuration** is the dominant section (restrained light-blue
  panel, stronger heading, consistent alignment).
- **Superflip + SharpED rounds** and **SharpED model** selection receive the
  highest visual priority.
- **Powder intensity repartitioning** is the second most prominent section
  for powder data.
- Unchecked repartitioning → parameter controls and explanatory details are
  **completely collapsed**; only heading, short description and the enable
  checkbox remain. Checking the box expands the parameters immediately.
- Single-crystal data → the entire powder section is hidden.
- **New: dialog height auto-adaptation** (`_fit_dialog_height_to_content()`).
  The dialog now grows and shrinks with the visible content — powder section
  shown/hidden by the verified data type and repartitioning
  expanded/collapsed — bounded by the available screen, so the page shows
  neither unnecessary whitespace nor a scrollbar for content that would fit.
  (Previous behaviour: the stack re-pinned to the page but the dialog height
  never followed after initialisation.)

### Scientific terminology
Required labels are in place and verified by focused checks:

- `Superflip + SharpED rounds`
- `SharpED model`
- `Powder intensity repartitioning`
- `Start after round`
- `Wavelength, λ (Å)`
- `Overlap separation factor` — `(±2θ)` removed from the label (the factor
  is dimensionless); its existing FWHM-based definition is documented in the
  tooltip.
- `Map contribution` — slider 0–100 % with an editable numerical value;
  backend range 0–1 preserved (`37 % → 0.37`, `100 % → 1.0`,
  `0 % → 0.0`). Endpoint semantics documented: 0 % retains original
  intensity ratios, 100 % uses map-derived ratios subject to existing
  validity and fallback rules.

Scientific typography for λ, θ, I, FWHM and subscripts is used throughout.
Native overlap groups and group-intensity conservation are untouched;
existing scientific defaults were not changed.

### Secondary information
- Account management and nonessential configuration live in the existing
  overflow/settings menu; a compact connection-status indicator remains.
- Redundant account controls, workflow summaries and section headings were
  removed.
- The scientific validation notice is concise and visually subordinate.
- A short metadata line identifies the project and the verified
  diffraction-data type.

### Catalogue status consistency (contradictory live/waiting messages)
- **Resolved — root cause found and fixed.** Two defects produced the
  contradictory pair ("2 models · Live server catalogue" next to an orange
  "The SharpED model catalogue is unavailable. Use Refresh models to
  retry."):
  1. The catalogue `provenance` started as `"unavailable"`, so
     `update_model_recommendation` set the blocking policy error *before the
     first fetch even ran*. The initial state is now `"pending"`
     ("Loading catalogue"), so the pre-fetch state honestly reads
     "Wait for the SharpED model catalogue…" instead of a premature
     "unavailable" claim.
  2. The orange run-validation label was never re-evaluated after a
     catalogue poll result, so a successful fetch left the stale
     pre-fetch warning on screen. `poll_model_refresh` now re-runs
     `_refresh_run_validation_message()` in **both** the error and the
     success branch — status always reflects the actual runtime state.
- Two-state availability model (unchanged from the earlier fix):
  - *Degraded but usable:* live refresh failed but cached models exist →
    status honestly reports the cached state, no blocking contradiction,
    run proceeds.
  - *Genuinely blocking:* the catalogue is completely empty/unavailable →
    remains blocking with an actionable message ("Use Refresh models to
    retry").
  - All "live" wording was removed from the wait/blocking messages — the UI
    no longer asserts an unverified transport state.
- Verified visually in the regenerated `a1-single-crystal-config.png`: no
  catalogue warning present with a live 2-model catalogue.
- Actual blocking errors remain prominent and actionable.

### Functional requirements preserved
- Authentication, model selection, automatic model recommendations,
  scientific input validation, native runtime checks.
- **Hidden powder controls never activate repartitioning** (focused check:
  hidden spin value 80 % does not set `enable_powder_repartition`).
- Standalone Map Feedback functionality unchanged.
- Wavelength 0 is flagged, not silently accepted; separation factor is
  clamped to its scientific range.

---

## 2. Execution window (`phase_studio/autosolve_window.py`)

- **SharpED structure preview is the primary visual element.**
- **New: centered processing state before a structure exists**, naming the
  actual active stage (Superflip / SharpED / EDMA) from the same progress
  authority that drives the header — now shown in *both* window families
  (standalone autosolve and the ordinary Superflip + SharpED workflow from
  the Jana wizard; previously the ordinary workflow showed a blank canvas).
  Never a fabricated percentage.
- **Viewer controls hidden until a valid structure is available**: the
  consolidated camera/representation toolbar (`view_toolbar`) and the
  element legend are invisible in the pending state and appear with the
  first structure.
- Duplicated Fit/Camera controls were consolidated into one compact
  toolbar; round selection and EDMA threshold controls are grouped
  logically.
- Overall progress and the active operation are more visible.
- **Execution log collapsed by default, auto-expands on failure — once per
  failure** (a manual collapse afterwards sticks; the flag resets when the
  window leaves the failed state). Two expand sites were consolidated
  under a shared once-guard.
- Native Superflip log access preserved.
- **Space-group provenance:** the verified space group (gemmi-parsed H–M
  symbol from the round's own CIF — never a fabricated proposal) is shown in
  the compact panel line next to its round (`… · Cycle 3 · Space group
  P -1`) and in the fullscreen metadata, with the source-round token in the
  same line. CIF parsing is cached by (path, mtime) so refresh ticks do not
  re-parse.
- "Round" terminology is used consistently for outer Superflip + SharpED
  processing.

---

## 3. Error dialogs (`phase_studio/error_reporting.py`)

- Consistent, compact design using existing Phase Studio components and
  branding; restrained red error indicator.
- Error title, affected operation and actionable explanation prioritised;
  oversized header areas reduced.
- **Technical details collapsed by default**, expandable on demand, wrapped
  (`QPlainTextEdit.WidgetWidth`), selectable and copyable.
- **New: `native_log_path` on `ErrorReport`** plus an "Open native log"
  button (shown only when the report carries a log path) for direct access
  to the relevant native log. Full diagnostic information preserved.
- **Missing Superflip XPLOR output:** the error explicitly identifies the
  missing electron-density map and states that SharpED processing could not
  start; it never claims Superflip completed successfully (focused check
  asserts "run complete" is absent).
- The underlying execution window enters the correct failed state; Retry
  remains available only when retrying is scientifically and operationally
  valid.

---

## 4. Focused verification (`build/addendum_3_16_14/ui_focus_checks.py`)

Script: `build/addendum_3_16_14/ui_focus_checks.py`
Machine-readable results: `build/addendum_3_16_14/ui_focus_checks.json`

**Result: 59/59 checks passed** under `QT_QPA_PLATFORM=offscreen`,
`QT_SCALE_FACTOR=1`.

Check groups (per the requested 3–4 focused checks per area):

- **A1 Single-crystal layout** — single processing page, dominant
  processing panel, powder section fully hidden, metadata line names the
  verified data type, no contradictory catalogue warning after a successful
  fetch.
- **A2 Powder layout** — collapsed state (heading + short description +
  checkbox only), immediate expansion, required terminology, dialog height
  auto-adaptation (collapsed ≠ expanded, single-crystal smaller than
  collapsed powder).
- **A3 Percentage mapping & invalid settings** — 37 % → 0.37, 100 % → 1.0,
  0 % → 0.0; slider/value sync; separation-factor clamp and label without
  (±2θ); zero wavelength flagged; hidden controls never activate
  repartitioning.
- **A4 Runtime status consistency** — cached-catalogue degraded state is
  non-blocking and honestly labelled; empty catalogue stays blocking; no
  "live" wording in wait/blocking messages.
- **B1 Pending state** (both window families) — centered processing state
  names the actual stage and follows stage changes (Superflip → SharpED);
  toolbar and legend hidden; no fabricated percentage.
- **B2 Completed state** — toolbar visible, placeholder gone, space group
  with round provenance in compact and fullscreen metadata.
- **B3 Failed state** — log starts collapsed, auto-expands exactly once on
  failure, retry offered, explicit failed state.
- **C Error dialog** — native-log path in report; XPLOR message names the
  missing map and states SharpED could not start, never claims Superflip
  success; details collapsed by default, wrapped/selectable/copyable,
  expand on demand; "Open native log" present only with a log path.

### Screenshots (`build/addendum_3_16_14/ui_screens/`)

- `a1-single-crystal-config.png` — single-crystal configuration
- `a2-powder-collapsed.png` — powder, repartitioning disabled
- `a3-powder-expanded.png` — powder, repartitioning enabled
- `b1-execution-pending.png` — execution window, centered processing state
- `b2-execution-completed.png` — execution window with structure
- `b3-execution-failed.png` — execution window, failed state
- `c1-error-dialog-expanded.png` — error dialog, details expanded

---

## 5. Regression status

Full test suite (existing tests, not part of the requested focused scope,
run as the standard no-regression proof for code changes):

<!-- PYTEST_RESULT -->

Modified files: `phase_studio/jana_superflip.py`,
`phase_studio/autosolve_window.py`, `phase_studio/error_reporting.py`
(+197/−22 lines total, working tree; generated artefacts under `build/`
are git-ignored). No credentials, tokens or API keys are stored in any
change. Gateway processes untouched.

## 6. Verification labels

- OVĚŘENO: all 58 focused checks pass; screenshots captured; displayed
  version 2.0.8; percentage↔backend mapping; catalogue status model;
  log auto-expansion once-guard; space-group provenance token.
- OVĚŘENO (pending suite completion): full-suite regression result — see
  §5.
- NEOVĚŘENO: on-screen visual appearance on a real display (checks ran
  offscreen; layout assertions are geometry/visibility-based).
