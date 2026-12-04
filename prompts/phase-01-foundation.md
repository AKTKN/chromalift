# Phase 01 — Standalone package and private native matching backend

**Parent:** Require verified Phase 00 remote receipt. Read AGENTS.md, docs/ARCHITECTURE.md, docs/SOURCES.md, docs/AGENT_WORKFLOW.md, docs/VALIDATION.md. This phase establishes the independent native package; no color search yet.

## Delegate

- Researcher: locate actual PyMatching upstream and user fork native perturbation/dynamic update commits (including submodules, branch-only changes), inspect C++ targets, graph/fault ID interface, integerization, mutable state reset, licenses and transitive sources. Determine a reproducible source/patch pin and isolated link strategy; verify local Python/compiler/toolchain. Recommend build and test APIs based on actual source.
- Implementer A: CMake/scikit-build-core/pybind11 packaging, versioning, private `_chromalift` extension, strict binding and test entry points. Implementer B if independent: embed only needed sparse-blossom code at approved pin, build `MatchingEngine` wrapper returning edge/fault support, objective and feasibility. Parent owns shared build files or assigns them exclusively. No replacement of installed standard PyMatching.
- Independent tester: independent small graph enumeration for min T-join including boundary, singleton, empty syndrome, infeasible graph, multiple optima, parallel edge identity; compare native backend to pinned upstream when appropriate. Clean release install, import both modules in both orders, invalid input and repeated solver reset. Check native build and available sanitizers. The oracle may use tiny independent Python enumeration but no production Python matching loop.
- Docs/review: audited licenses, exact vendor/fork/patch manifest, upstream notices, build and tested install commands, package boundary, source pins, known unsupported cases.

## Deliverables

Start from the verified standalone bootstrap commit. Add `pyproject.toml`, CMake targets, a Python package with native bindings, a native graph solver interface, C++ and Python tests, and distribution provenance. Separate static graph topology from mutable solver state. Provide dynamic weights for Phase 04 and document which signed and deterministic cases the foundation accepts. Include the new-code and upstream license notices in the distributions.

## Gate

Verify clean builds and installed imports in isolation, coexistence with standard PyMatching and Chromobius, exhaustive tiny-graph parity and objective checks, repeated solves and input validation. Audit licenses and record commands, counts and source pins. The parent commits Phase 01, pushes to the authorized public repository, and verifies the exact remote SHA before Phase 02.
