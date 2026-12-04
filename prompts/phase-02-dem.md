# Phase 02 — Native DEM, CSS projection and color decomposition

**Parent:** Require Phase 01 verified push. Read docs/ALGORITHM.md Sections 1-2, docs/ARCHITECTURE.md, docs/CATALOG.md, docs/VALIDATION.md and actual pinned references. Keep full raw-model provenance and implement native compiled representation.

## Delegate

- Researcher: inspect Stim flattened raw semantics, `GlobalDemProjection`, Lee `DemDecomp`, source/stage2 alignment and boundary rules, non-edge-like filtering, catalog observable labels and Chromobius metadata. Identify exact matrix row spaces and group/edge IDs, all supported and unsupported source cases. Compare raw DEM-level projection to previous circuit-level X/Z separation; do not assume identical. Propose independent fixture inputs and clarify observable-only assignment.
- Implementer A: native raw model ingestion/validation, detector/observable metadata, sector projection Q, parity marginals and provenance. Implementer B after stable interface: color decomposition, Stage 1/2 graph topology and source maps, supported-domain validation, static model compile. Split paths explicitly; Python only marshals input. Include strict support policy and, if necessary, an explicit named Lee-compatible policy with mask. Never silently lose raw column or observable identity.
- Independent tester: independently parse tiny DEMs and derive H0/O0/Q/Hcss/Ocss; verify identities, probability marginals by enumeration; construct valid and invalid color examples, row/permutation mapping, stage incidence equations, support masks and reverse reconstruction. Test on real normalized tri-optimal small d X/Z and catalog superdense/middle-out smoke when applicable; repeat/separators, observable-only/empty columns, duplicate supports, invalid tags and priors, boundary nodes. No test expected values from production compiler.
- Docs/review: exact domain definitions, annotation labels, input support restrictions, model fingerprints, raw vs merged score and projection differences; record any verified reference deviations.

## Deliverables

Native `GlobalDem`, `DetectorMetadata`, `CssProjection`, `ColorDecomposition`, `CompiledModel` (or cohesive equivalents), input conversion boundary, graph and provenance storage, compile-time checks. Preserve detector and observable ordering, same-fault separator semantics, source-to-edge and reverse maps; record source mask and detector-row selection. All graph objects derive from verified supported domains, with explicit unsupported errors. Expose sufficient debug/testing representation without imposing per-shot cost.

## Gate

Independent algebra and exhaustive marginal tests; exact H0=Hcss Q and O0=Ocss Q; supported-domain Stage 1/2 projection identities (aligned row spaces), graphlike validity, explicit filtering policy, observable-only behavior, source ID fidelity; normalized catalog fixture compile. Reconcile local Lee reference compatibility rather than relabeling a different noise model. Run Phase 01 regression, native/binding tests and available sanitizers. Parent commits, pushes and verifies before baseline.
