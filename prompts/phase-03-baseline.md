# Phase 03 — Native baseline concatenated matching

**Parent:** Require Phase 02 gate. Read docs/ALGORITHM.md Sections 2 and 7, docs/REQUIREMENTS.md, docs/ARCHITECTURE.md, docs/VALIDATION.md. Only ordinary three-color two-stage matching and reference CSS-domain selection here.

## Delegate

- Researcher: pin actual Lee baseline and prior experiment setup; inspect tie/weight quantization, Stage 2 syndrome construction, lifting and original-domain candidate ranking. Determine whether a Lee-compatible filter or circuit-level CSS model differs from native projected raw model. Identify exact comparison inputs and any unavoidable differences. Do not assert baseline equality from LER alone.
- Implementer: native Stage 1 and Stage 2 solve, candidate reconstruction, validity, `Candidate`, immutable weight context, per-worker workspace, deterministic beam/order and common original CSS score. Execute all three colors per active sector and map output observable order correctly. Public baseline-only entry is allowed, clearly identified as CSS-score mode. No perturbation, relift, correlation or global scoring yet. No Python per-shot loops.
- Independent tester: run direct reference on identical sector DEM/graph/prior; compare all color candidates, projections, weights and logical predictions (unique optima exact, ties audited). Enumerate tiny Stage 2 fibers, inspect valid/invalid lifts, full syndrome/observable checks, all-zero and absent sectors, empty batch, input dtype errors. Paired bounded tri-optimal memory smoke. Test deterministic repeated calls.
- Docs/review: reference-mode API and score semantics, reference SHAs/fixtures, exact unsupported conditions, build instructions, evidence.

## Gate

Ordinary generation at M=1,K=0,R=0 in reference CSS selection agrees with Lee reference where models/ties match, or documented and independently verified differences attributable to explicit model semantics. All returned candidates are syndrome valid, observables and score reproducible, no invalid all-zero fallback. Native backend/candidate test regressions pass. Parent reviews, commits, pushes, verifies. Do not expose global-scored defaults as implemented before Phase 07.
