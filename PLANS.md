# Sequential implementation plan

The parent runs all phases in order. Every phase uses the read-only research -> agreed interface -> implementation / independent test authorship -> integrated review -> independent verification -> documentation -> commit -> verified push lifecycle in `docs/AGENT_WORKFLOW.md`. Tests are written against the contract independently; code and test authors may run concurrently only after the interface is fixed. No later feature may be introduced to conceal a failed earlier gate.

| Phase | Prompt | Primary repository | Acceptance summary |
|---|---|---|---|
| 00 | [Catalog](prompts/phase-00-catalog.md) | qec-benchmark-catalog | tri-optimal recipe; exact circuit/DEM/sampling identity modulo coordinate transformation; current catalog/simulator compatibility; existing recipes unchanged |
| 01 | [Native foundation](prompts/phase-01-foundation.md) | chromalift | reproducible CMake/pybind build; pinned private PyMatching backend; license audit; native matching correctness and coexistence |
| 02 | [DEM compiler](prompts/phase-02-dem.md) | chromalift | raw provenance, basis/color annotation parsing, exact GF(2) maps, two-stage graphs with explicit support policy |
| 03 | [Baseline](prompts/phase-03-baseline.md) | chromalift | ordinary three-color cMWPM, original CSS scoring; valid corrections and matched reference fixtures |
| 04 | [Perturbation](prompts/phase-04-perturbation.md) | chromalift | per-shot native Stage 1 weights; M=1/alpha=0 identity; deterministic batching, topology reuse |
| 05 | [Relift](prompts/phase-05-relift.md) | chromalift | iterative conditional Stage 2 search, distinct candidates, monotone beam objective, cache correctness |
| 06 | [Correlation](prompts/phase-06-correlation.md) | chromalift | conditional marginal oracle; bounded bidirectional candidate generation; signed/deterministic prior support |
| 07 | [Global scoring](prompts/phase-07-joint-search.md) | chromalift | exact supported-domain reconstruction; pair search and final selection; all accepted parameters and ablations |
| 08 | [Integration](prompts/phase-08-integration.md) | chromalift; simulator only if required | protocol 2, raw full view, deterministic sample IDs, metadata, catalog smoke and paired execution |
| 09 | [Optimization](prompts/phase-09-optimization.md) | chromalift | repeatable native benchmarks, correctness-preserving improvements, build/tests/docs, measured limitations |

## Boundaries

Phase 00 is the only planned catalog code change. Phase 08 may require a minimal separately reviewed simulator change if the existing external factory and prepared view cannot express the verified contract; no broad redesign. Do not write to `color_code_softoutput` in any phase. New package code begins Phase 01. Before Phase 07, only implemented submodes may be exposed; do not advertise full defaults as runnable until the complete policy passes tests. Phase 09 does not include new research methods or large-scale cluster campaigns.

## Completion rule

A phase is complete only when the parent has independently reviewed the required artifacts, run the acceptance tests, documented actual evidence, committed the scoped changes, and verified the remote ref at the committed SHA. All changed repositories in a multi-repo phase must pass their own gates. If local status and remote evidence differ, reconcile before proceeding. Routine phase transitions are automatic under the authorization in the initial prompt.
