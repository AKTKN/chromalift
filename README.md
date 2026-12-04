# ChromaLift

The public bootstrap contains the specification and catalog compatibility evidence. Decoder implementation starts with the native matching foundation. [Implementation status](STATUS.md) · [Phase plan](PLANS.md)

ChromaLift is intended to be a standalone C++/Python color-code decoder using a private PyMatching sparse-blossom backend. It explores concatenated matching candidates via native Stage 1 perturbations, iterative cross-color relifting, and conditional X/Z-sector decoding, then ranks candidates in the original DEM fault domain.

It will accept Stim detector error models annotated with Chromobius basis/color coordinates and integrate with `qec-decoder-sim` through its external decoder protocol. Circuit generation belongs to `qec-benchmark-catalog`. No soft-output or comparative decoding is in scope.

## Development

Read the repository instructions and the Phase 00 evidence for the catalog and simulator prerequisites. [Repository instructions](AGENTS.md) · [Phase 00 evidence](docs/evidence/phase-00.md)

Design documents: [requirements](docs/REQUIREMENTS.md), [algorithm](docs/ALGORITHM.md), [architecture](docs/ARCHITECTURE.md), [catalog contract](docs/CATALOG.md), [simulator integration](docs/INTEGRATION.md), [validation](docs/VALIDATION.md), [future extensions](docs/EXTENSIBILITY.md), [agent workflow](docs/AGENT_WORKFLOW.md), and [sources](docs/SOURCES.md).

Build/install instructions, actual API examples, supported-model details, licenses, citations, and measured performance will be completed and tested during the specified phases. Do not treat planned interfaces as existing functionality.
