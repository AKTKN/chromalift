# Phase 04 — Native Stage 1 perturbation ensemble

**Parent:** Require Phase 03 gate. Read docs/ALGORITHM.md Section 3, docs/REQUIREMENTS.md, docs/SOURCES.md, docs/VALIDATION.md. Use existing native Stage 1 mode, not the older original CSS-DEM perturbation mode.

## Delegate

- Researcher: inspect exact fork native weight update, perturbation formula, RNG (`SplitMix64`, `mt19937_64` report), edge ordering, normalization/quantization, mutable solver and parallel-edge/negative limitations. Pin actual source, identify a same-law fresh-build reference and exact expected random streams. Report any difference from proposed formula and parent documents versioned law. Do not conflate fixed ensemble vs per-shot re-sampling.
- Implementer A: dynamic matching weight context, graph/SearchGraph slot updates, solver reset and reuse, explicit fresh-construction comparison hooks. Implementer B if interface fixed: per-shot/sector/color/member RNG, member-0 baseline, candidate generation loop and common CSS scoring. Use global explicit shot IDs and seed version, no cursor/global mutable RNG; Stage 2 always original fixed weights. Ensure no graph rebuild in steady-state native member loop.
- Independent tester: derive exact/same-law RNG weights using independent reference or known vectors, compare every candidate/weight against fresh build under identical inputs, test M=1, alpha=0, M=12 alpha=1, seed changes, distinct color/sector streams, same shot ID with batch split/reorder, repeated calls and restoration of base weights. Exercise boundary and invalid params; record actual solver calls and graph construction counts. Test signed cases if supported; otherwise explicit rejection.
- Docs/review: document precise law, RNG version and reproducibility, source/fork provenance, unsupported cases, effective parameters and count semantics. Record actual same-law comparison, not claims based on unrelated perturbation variants.

## Gate

Baseline exact identity for M=1 and alpha=0 under same scoring mode; Stage 2 base weights unchanged; dynamic and fresh reference match on tested cases including repeated shot reuse, exact reproducibility with explicit global IDs. Generation weights never used for final CSS ranking. Before cache <= 3M candidates/6M calls per sector. No per-member reconstruction of static topology. Run prior suites; parent commits/pushes/verifies.
