# Phase 00 — Add Lee tri-optimal to the benchmark catalog

**Parent instruction:** Execute this phase, do not merely produce a plan. Read AGENTS.md, PLANS.md, STATUS.md, docs/REQUIREMENTS.md, docs/CATALOG.md, docs/SOURCES.md, docs/AGENT_WORKFLOW.md, and the applicable catalog/simulator instructions. Resolve actual local paths, Git ownership, source pins and multi-agent availability. This is a prerequisite; no ChromaLift source/build implementation yet.

## Delegate

- Researcher (read-only): locate Lee facade and vendored builder/schedule, noise/round/perfect flags, detector-coordinate creation and shifts, catalog schema/provider registry/build/lock/validation machinery, upstream license, simulator catalog `PreparedView` metadata parsing and Chromobius coordinate requirements. Verify actual upstream arguments. Report exact source revisions and path/line references.
- Implementer: after parent approves the annotation contract and recipe schema, modify only assigned catalog provider, transformation module, source recipe inputs and generated outputs. No change to physical circuit or unrelated recipes; no decoder code. If current simulator integration cannot recognize the canonical annotation, propose a minimal prerequisite patch to parent rather than editing it unilaterally.
- Independent tester: independently generate upstream reference circuits and construct expected metadata, raw DEM support and probability equality, sampling identity and backward-compatible catalog tests. Do not call the new provider to generate the expected reference. Test current simulator full view and attempt Chromobius compile separately.
- Documentation/reviewer: update recipe inventory, provenance and user-facing build/usage docs using actual commands; record exact base/pin, transformation version and observed equivalence. Prepare ChromaLift phase evidence/receipt in the scaffold. Audit old recipe identity and upstream license notices.

## Deliverables

Add `color/666/color-code-stim-tri-optimal` (or documented schema-required equivalent) with uniform circuit noise, triangular geometry, X/Z memory and full-cycle rounds. Use pinned Lee builder, `tri_optimal` CNOT schedule and non-superdense extraction; verify against upstream. Convert only detector annotations to Chromobius coordinate convention before DEM creation. Preserve source metadata, measurement targets, time coordinates, repeat and shift semantics, logical labels and detector ordering. Do not normalize old superdense recipe silently. Follow catalog generation/validation pipeline and exact metadata schema.

## Gate

Run all Phase 00 acceptance tests in docs/CATALOG.md: independent reference for small distances/bases/rounds and noise; physical circuit/noise identity modulo annotations; absolute coordinate mapping; raw DEM flattened columns/probabilities/observable equality; paired samples; catalog resolution/lock/export/verify and existing regression tests; simulator `full` view recognized with correct semantics. Test Chromobius separately: structural rejection (if any) must not motivate changing physical circuit, and is explicitly documented. A coordinate or simulator-view failure blocks progress. If required simulator patch exists, test and publish both branches before decoder work. Parent checks clean scoped diff, commits and pushes catalog branch (and minimal prerequisite branch only if needed), verifies exact remote refs, records Phase 00 evidence and local receipt in chromalift. Start Phase 01 only then. No work on old reference repo.
