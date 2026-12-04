# Phase 01 — Standalone package and private native matching backend

**Parent:** Require verified Phase 00 remote receipt. Read AGENTS.md, docs/ARCHITECTURE.md, docs/SOURCES.md, docs/AGENT_WORKFLOW.md, docs/VALIDATION.md. This phase establishes the independent native package; no color search yet.

## Delegate

- Researcher: locate actual PyMatching upstream and user fork native perturbation/dynamic update commits (including submodules, branch-only changes), inspect C++ targets, graph/fault ID interface, integerization, mutable state reset, licenses and transitive sources. Determine a reproducible source/patch pin and isolated link strategy; verify local Python/compiler/toolchain. Recommend build and test APIs based on actual source.
- Implementer A: CMake/scikit-build-core/pybind11 packaging, versioning, private `_chromalift` extension, strict binding and test entry points. Implementer B if independent: embed only needed sparse-blossom code at approved pin, build `MatchingEngine` wrapper returning edge/fault support, objective and feasibility. Parent owns shared build files or assigns them exclusively. No replacement of installed standard PyMatching.
- Independent tester: independent small graph enumeration for min T-join including boundary, singleton, empty syndrome, infeasible graph, multiple optima, parallel edge identity; compare native backend to pinned upstream when appropriate. Clean release install, import both modules in both orders, invalid input and repeated solver reset. Check native build and available sanitizers. The oracle may use tiny independent Python enumeration but no production Python matching loop.
- Docs/review: audited licenses, exact vendor/fork/patch manifest, upstream notices, build and tested install commands, package boundary, source pins, known unsupported cases.

## Deliverables

Initialize safe independent Git repository only now. Create real `pyproject.toml`, CMake targets, Python package and minimal native binding, native graph solver interface, native/Python test targets, source and binary distribution provenance. No fake decoder API or advertised full configuration yet. Maintain static model/mutable solver split. Design dynamic weight interface for Phase 04; implement reliable graph support and reset as needed. Handle or explicitly reject currently unsupported signed/deterministic cases until Phase 06; never silently truncate. Add licenses for new and reused code per user authorization and actual source conditions; keep notices in distributions. No dependency on old research package.

## Gate

Reproducible clean build/install and import in isolated environment; standard PyMatching and, if installed/supported, Chromobius coexist without symbol collisions; brute-force native solver tests pass, raw edge IDs reconstruct objective and parity, repeated calls don't leak state, invalid/infeasible inputs handled. Audit all third-party paths and licenses. Record actual commands, counts and source pins. Parent commits the scaffold, Phase 00 evidence and Phase 01 work; verify/create authorized private remote and push new repo normally; verify SHA before Phase 02. Stop on unverified vendor rights or unsupported necessary tooling rather than inventing backend behavior.
