# Addendum 3.16.22 §8 — Astra consultation after diagnostic prototype

**Model/role:** GPT-6 Astra (`hermes -z … -m gpt-6-astra --provider openai-codex -t vision`), critical external reviewer. Full verbatim output: `build/addendum_3_16_22/ASTRA_CONSULTATION_OUTPUT.md` (local build evidence, not committed). Consultation input: `build/addendum_3_16_22/ASTRA_CONSULTATION_INPUT.md`. Astra reviewed the supplied narrative and four images only; it **did not verify implementation, isolation or numerical results against files**. Exit status: 0.

## Verdict

- **Accept as a diagnostic threshold-response experiment, not as evidence of a validated adaptive selector.** Production default 0.50 and handoff remain untouched.
- The wrapper's so-called “sigma” is half the input map's range, `0.5*(max-min)`; it is **not a statistical standard deviation**. Rename to *wrapper half-range scale* and show the absolute `plimit` beside each threshold. This terminological correction is needed in the prototype documentation and UI before scientific presentation.
- Cross-threshold persistence on one map is **not independent confirmation**: nested threshold selections may preserve a map artifact. Rename “stable” to “threshold-persistent” and do not collapse persistence, density support and crystallographic validation into a reassuring status.
- The PbSO4 lower-threshold sites are suspect: at 0.125 wrapper units the archive matching finds five matches but also two unmatched maxima, lower precision and worse RMSD. Negative local shell contrast requires investigation, not automatic rejection; report shell geometry, interpolation, peak prominence and sensitivity to shell choices.
- The 0.75 Å tolerance and origin shift require independent justification, sensitivity tests with tighter tolerances, and explicit RMSD denominators. Unmatched sites are false positives **relative to the archival comparison protocol**, not proven non-atoms.
- Constant selected-site counts in w1_Zn and FujitaMOF can result from composition/filter bottlenecks; audit maxima before and after each filtering stage. These are threshold-insensitive comparison cases, not signal-free negative controls.
- Before claiming transferability: realistic known-truth simulations across noise/resolution/heavy-light contrast, structure-level held-out splits, a preregistered adaptive rule, fixed baselines and ablations; compare per-element precision/recall, false selections, positional error and downstream refinement under the same protocol. The koala2 dataset remains unvalidated.

## UI review and action

Astra saw the experimental preview's amber research banner and found it insufficient: the values (0.14, 5 sites) are illustrative and 0.14 is absent from the real grid; the card does not visibly say that **nothing was applied**. “Auto threshold”, “stable”, “Model assessment”, and ±Atoms may suggest a validated automatic model/count-driven selection. Proposed correction: unmistakable *illustrative mock-up* label, explicit non-applying banner, neutral site-candidate wording, and navy title band plus separate amber caution strip. The fewer-sites notice should refer to *candidate* sites only and state that count alone cannot establish completeness or model quality.

Astra identified an input-evidence limitation: the supplied Wizard image appears collapsed and the Run Overview image says “Workflow complete”; neither proves active powder processing or expanded-section behavior. This consultation therefore **does not independently verify those UI states**.

**Decision:** retain the diagnostic module and preview separate from production. Do not select or adopt an automatic threshold. The next increment must first improve scientific terminology, validation and presentation; a favorable site count alone does not meet the criterion.
