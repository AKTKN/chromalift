# Phase 05 — Iterative cross-color relift and bounded beam

**Parent:** Require Phase 04 gate. Read docs/ALGORITHM.md Section 4 and docs/EXTENSIBILITY.md. Implement the bounded relift operator and search policy independently from the perturbation generator.

## Delegate

- Researcher: locate prior cross-color relift and beam experiment code, Stage 2 alignment and syndrome audit; inspect previous d=5 weight 4->4->3 example if saved (objective, syndrome, model, color sequence). Verify A_c projection/fiber derivation and restricted-domain policy; identify where equal-weight alternate candidates matter. Do not invent an old fixture.
- Implementer A: native GF(2) sparse XOR projection, `ReliftOperator`, Stage 2 context-aware cache and validity. Implementer B: dedup/pruning/beam, fixed-budget search controller, origin/counters, early termination based on unchanged frontier rather than minimum score alone. Parent freezes interfaces and assigns exclusive shared files. Include parent states; do not dedup logical class alone. K=0 exactly disables relift.
- Independent tester: generate tiny fibers by exhaustive enumeration; verify `H_sigma e=s` and `A_c e` identity for each relift, score monotonic minimum with parents, exact cache hit vs fresh solve, same projection different context not shared, equal-score distinct supports, duplicate supports, K and B caps, early stop, deterministic ties. Reproduce pinned old example if available or create and label new independently enumerated fixture. Check perturbation+relift interaction, no extra Stage 1 call for relift.
- Docs/review: mathematical and cache contracts, tie/beam policy, supported domain, actual old/new regression evidence, stopping/counters, modular extension seam review.

## Gate

Valid relift corrections across colors, parent inclusion and non-increasing beam minimum under ranking score, correct finite K/B and call budget <=6M+3BK per sector before cache, dedup by actual correction, context isolation, no weight leakage. K=0 reproduces Phase 04. Existing regressions and independent tests pass. Parent commits, pushes, verifies. No gap stopping criterion or class-conditioned search introduced.
