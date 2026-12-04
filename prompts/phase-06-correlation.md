# Phase 06 — Conditional priors and correlated candidate operators

**Parent:** Require Phase 05 gate. Read docs/ALGORITHM.md Sections 5-6 and docs/VALIDATION.md. Implement conditional prior engine and target-sector candidate generation; full joint policy waits for Phase 07.

## Delegate

- Researcher: inspect prior `GlobalDemProjection` / conditional-prior and correlated relift code, confirm degree constraints, derive parity-conditioned marginal formula, investigate numeric stability and graph-specific signed/deterministic weight handling. Examine raw source identities, disjoint conditioned groups, impossible parity, conditional support and previous fork limitations. Report exact oracles and source pins.
- Implementer A: `ConditionalPriorEngine` with exact marginals for supported Q; explicit infeasible contexts, stable parity products, context identity and full recomputation first. Implementer B: signed-weight transformation and p=0/1 handling in matching graph and scoring domains, target-sector candidate generator (ordinary 3 colors under conditional weights, no extra perturbation, conditional relift K_c using same context), explicit opposite-support association. No final global pair selection yet. If optimizing incremental updates, prove equality to full recomputation first and isolate changes.
- Independent tester: enumerate complete raw f distribution for small graphs; compare conditional marginals in both directions, multiple shared groups, empty/deterministic/half-probability, impossible events, conditional dependency. Exhaustively solve signed-weight graph objectives with boundary/parallel edges, verify offset/reconstruction, compare dynamic vs fresh conditional graphs and weights, explicit context/cache isolation, no negative clamp. Validate every returned target candidate and pairing to conditioning hypothesis. Test R=0 unchanged when full policy later calls operators.
- Docs/review: exact conditional domain vs independent-marginal approximation, signed/deterministic semantics, numerical limitations, verified formulas and fixtures, input rejection policy. No claim of global MWE yet.

## Gate

Exact supported-domain conditional marginals against independent enumeration, explicit handling of impossible events; correct signed/deterministic offsets and solver objectives, context-specific graph updates, valid target candidates and conditional relift under same context. Prior regressions pass. Only tested operator APIs available; do not advertise full default correlation mode before Phase 07. Parent commits/pushes/verifies.
