# ADDENDUM 3.16.17 — GPT Astra UI consultation (authorized by user, 2026-12-19)

Mechanism: Hermes one-shot CLI (`hermes -z`, provider `openai-codex`, model
`gpt-6-astra`). The model received the nine real screenshots via its
vision tool and produced a critical report. Full text:
`docs/evidence/addendum_3_16_17/ASTRA_UI_CONSULTATION.md` (18 181 B).

Verified identity of the consulted model: `gpt-6-astra` via gateway
openai-codex OAuth (credentials never exposed; screenshots were the only
data sent — no project source, no scientific data, no credentials).

## Astra verdict (summary)

Wizard-after is a **substantial improvement but not yet the finished
compact target**. Top findings, ranked:

1. **Run Overview completed: contradictory state** — banner „Complete"
   vs „0 of 1 rounds completed" + „Validating input and preparing
   Superflip files..." visible simultaneously.
2. **Result Selection: handoff contents unclear** — charge-flipping tab vs
   „Structure prediction" export summary; „70 CIF sites" preview vs
   „1 atomic site" Jana model must be explained above the action.
3. **Run Overview pending: „Round 1 of 5" vs „0 of 1 rounds"** inconsistent
   round totals; clipped content strip looks broken.
4. **Wizard-after + powder: readiness ambiguity** —
   „Refreshing models…", „Not connected", wait-instruction and enabled-looking
   Run button do not form a coherent readiness story.
5. **Result Selection: wrong primary action** — „Save map and model" should
   be the dominant „Pass to Jana2020"; selected vs recommended round must be
   shown separately.
6. Powder expanded: wavelength missing reported 3×; keep one actionable
   inline message.
7. Error dialog: primary button label clipped; user-facing summary
   emphasizes SharpED while details show missing Superflip map; model-switch
   advice not justified for a missing-input error; „Open Superflip log"
   would be more specific than „Open native log".
8. Wizard-after: remaining empty band above footer (content-fit not fully
   tight; ~568 px capture vs 450–550 target).
9. Run Overview completed: two Fit controls + duplicated Camera labels
   inside the viewer; consolidate into one toolbar; explain +/– atoms.
10. About: malformed separator around „Authors … contacts"; build string
    should be visually secondary.

Also flagged: „1 atomic sites" grammar error (Result Selection export
summary); „Cycle 1" vs rounds terminology; PXPLOR format label questioned
by Astra — **PV rejected: PXPLOR is the correct XPLOR-format map extension
in the Jana/Superflip ecosystem** (false positive, no change needed).

These findings align with and extend the user's own §7/§8 punch list;
they are folded into the remaining-work queue in
`docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json`.

## §7 Run Overview — first fixes (Astra top findings 1 & 3)

Applied in `phase_studio/autosolve_window.py` (verified visually on
regenerated b1/b2 screenshots + 3 passed tests + 59/59 focused checks):

1. **Contradictory completed state (Astra #1)** — three coordinated fixes:
   - terminal runs never repaint the preparing text over a finished
     workflow (`terminal` guard on the preparing-detail branch);
   - the completed branch heals a stale detail row even when no cycle
     progress state exists ("Workflow complete" / "Completed");
   - "N of M rounds completed" reports the full configured total on
     COMPLETE, never a stale bar value.
   Verified on b2: banner "Workflow complete", "1 of 1 rounds completed",
   no "Validating input…" anywhere, all indicators agree.
2. **Round-total mismatch (Astra #3)** — while running, the "of N rounds"
   total now derives from the same authoritative `cycle_total` the banner
   uses, so "Round 1 of 5" and "0 of 5 rounds completed" can never disagree.
   Verified on b1.

Still open in §7 (next batch): the clipped step-label strip in the pending
state (layout height), consolidating the two Fit controls + duplicated
Camera labels into one viewer toolbar, "+/− atoms" explanation, viewer
metadata "SharpED · Cycle 1" → Round terminology.

## No-AVIF experimental distribution (user instruction #3)

- **AVIF need: NONE in user-facing paths.** The only image-export filters
  in the product are PNG/PDF/SVG (`hkl_diagnostics_ui.py:744`,
  `input_analysis_ui.py:478`); grep over `phase_studio/` finds no `avif`
  usage. The codec (`_avif.cp314-win_amd64.pyd`, ~7.9 MB) is dragged in only
  via `PIL.AvifImagePlugin`.
- `superflip.spec`: env-gated opt-in `PHASE_STUDIO_NO_AVIF=1` appends
  `PIL.AvifImagePlugin` to Analysis excludes. Default (unset) unchanged —
  packaging acceptance contract intact.
- Experimental ONEFILE build from commit 61f0675 (dirty spec):
  `dist/Phase_studio.exe`
  - SHA-256 `f11c6a47c2d23b4740f5a0eb42b8bbef956b688d28dc55f987b32ec4a2955b55`
  - size **78 290 557 B = 78.291 MB = 74.664 MiB**
    (full build 82 621 236 B → **−4 330 679 B / −5.24 %**)
  - `--version` = `2.0.8-development` ✓; `--build-id` = Build 61f0675 ✓
  - offscreen startup to run log: **1.5 s**; wizard RAM **142 229 504 B**
    (same range as full build); run log header correct ✓
  - build log TOC contains **no `_avif` entry** ✓
  - PNG/PDF/SVG savefig verified working without the plugin (17 675 /
    5 480 / 12 644 B artifacts) ✓
  - known functional loss (accepted for experiment): matplotlib
    `savefig(format='avif')` inside the exe would fail — no user-facing
    path offers it.
- Decision whether to make no-AVIF the default belongs to the user;
  the default build keeps the codec.

## Qt dependency optimization (§11 continued)

Largest remaining lever remains the qtgl experiment (68.8 MB, −16.7 %) —
pending user decision on dropping the Qt OpenGL runtime (structure viewer
rendering path must be re-verified before any adoption).
