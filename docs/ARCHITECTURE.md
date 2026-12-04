# Native architecture and API contract

## Repository boundaries

`qec-benchmark-catalog` owns circuits, raw DEM artifacts, recipe metadata, source pins and provenance. `qec-decoder-sim` owns evaluation/sampling, general DEM preparation, worker scheduling, paired statistics, campaign storage and PBS. `chromalift` owns the color-code decoder algorithm. `color_code_softoutput` and its modified dependencies are read-only regression references. ChromaLift must install and run without either sibling package; only the optional simulator adapter imports qec-decoder-sim. No circuit or data source paths baked into runtime.

## Native ownership and layout

Build a private C++ extension `_chromalift` using CMake + pybind11 + scikit-build-core. Choose C++ standard/toolchain compatible with the pinned fork and document exact tested versions. Do not expose private PyMatching symbols through the extension; prefer static link/hidden visibility and symbol/namespace isolation as required by verified build. Standard `pymatching` and `chromobius` must remain importable in the same interpreter in either order. Vendoring is allowed only after verifying license, provenance, precise commit and patch set (see SOURCES.md); do not install a globally modified PyMatching in place of the normal package.

Proposed structure (filenames may change for cohesive code, not responsibilities):

```
src/chromalift/
  __init__.py, decoder.py, config.py
  integrations/qec_decoder_sim.py  # optional protocol adapter
  integrations/sinter.py           # optional, only if useful/verified
cpp/
  bindings/                         # strict Python/native conversion
  dem/                              # GlobalDem, DetectorMetadata, CssProjection,
                                    # ColorDecomposition, compiler / provenance
  matching/                         # MatchingEngine, GraphTopology, WeightContext,
                                    # signed-weight and dynamic solver operations
  search/                           # Candidate, CandidateBeam, Perturbation,
                                    # ReliftOperator, SearchPolicy, BudgetPolicy
  correlation/                      # ConditionalPriorEngine, JointScorer,
                                    # CorrelatedCandidateGenerator
  decoder/                          # CompiledModel, DecoderWorkspace, Decoder
third_party/                        # pinned backend, notices, documented patchset
 tests/{cpp,python,regression,integration,fixtures}/
 benchmarks/                        # small native/profile benchmarks
 docs/, prompts/, agents/
```

Source tree has empty placeholders in the archive; Phase 01 creates real build/config/source files. Never leave an importable fake implementation or untested illustrative code as the decoder. Keep optional reference/testing Python outside production search.

## Static versus dynamic state

`CompiledModel` immutable, shared/read-only: input fingerprint, global H0/O0/p0, original mechanism IDs, detector/observable metadata, Q and sparse inverse adjacency, canonical CSS domains, stage graph topologies for each sigma/color, source/edge alignment, base weights, graph support status. Include mapping from physical detector indices to sector rows, and from sector observables to original output indices. Validate all dimensions and identities during compilation. Preserve versioned model identity (including preprocessing, coordinate semantics, filtering policy, weights and upstream backend identity). No mutable search state hidden in static graph object.

`DecoderWorkspace` per concurrent decode worker: stage solver handles, weight slots, touched-index tracking, parity scratch buffers, candidate support storage and hash maps, context-scoped caches, raw reconstruction solver, counters. Reuse allocations safely across shots. A decoder instance may initially serialize access to one workspace; explicit thread-safe independent workspaces if adding parallelism. No data races or process-global RNG. Prefer sparse index lists and packed `uint64_t` parity bitsets; support hashing with equality checks. Stage-1 projection can XOR adjacency lists for active sources; do not allocate dense matrices per candidate. `H` and `Q` sparse by construction; use sparse validation for large models, exhaustive for small fixtures.

`MatchingEngine` consumes compiled graph/explicit parity syndrome/weight context and returns edge/fault IDs, feasibility, matched quantized objective, and counters. It knows nothing about Python, beam or logical-gap search. `WeightContext` owns immutable identity and base/conditional weights; temporary perturbation weight updates cannot leak into Stage 2 or later shots. `Candidate` stores canonical CSS support, syndrome validity, predicted observables, score with typed domain, and origin (operator, member, sector, color, depth, parent/context). Do not compare scores from different domains/contexts. `CandidateBeam` owns deterministic ranking and dedup, preserving equal-score distinct states when retained. `JointScorer` produces feasibility, reconstructed raw support and original-domain score; it does not choose search steps.

`SearchPolicy` orchestrates operators through explicit state and `BudgetPolicy`. Initial policy uses fixed parameter caps and convergence/no-new-state rule. `Decoder` validates input, dispatches per shot, collects output, and translates errors. Keep mechanism-independent observables/classification and score calculation separate from candidate generation. See EXTENSIBILITY.md for future stopping strategy seams. No class-constrained decoder/gap computation yet.

## Public API (planned)

```
import chromalift

decoder = chromalift.Decoder.from_dem(
    dem,  # stim.DetectorErrorModel
    ensemble_size=12, perturbation_alpha=1.0, perturbation_seed=0,
    beam_width=32, relift_depth=2, correlation_rounds=1,
    correlation_beam_width=4, conditional_relift_depth=2,
    final_score="global_fault_mwe", early_stopping=True,
    # observable metadata when not inferable, via documented keyword
)
predictions = decoder.decode_batch(detector_samples, shot_ids=global_ids)
```

Return contiguous boolean predictions of shape `(N,num_observables)` in original ordering. Support `(0,m)` empty batch with appropriate output. Validate binary data BEFORE narrowing/casting. Native accepts stable raw sparse arrays or canonical Stim DEM serialization plus explicit metadata. Python may flatten and marshal through Stim at construction; all scientific transformations, graph construction, candidate search, reweighting and scoring are native. Do not add a second generic DEM manager in Python. A canonical input boundary may support `DemMatrixModel` arrays (with original IDs and metadata), but standalone `from_dem` must remain independent of simulator. Prefer one native call per batch, release GIL after input lifetime/ownership checks, reacquire to create outputs. No native worker may hold borrowed Python buffers after their lifetime.

Expose a typed detailed result only when needed by integration/testing: predictions, optional original-domain corrections, validity/failure reason, per-shot counters, correction-weight information with variable domain/model hash. Standard prediction-only call must not silently return an invalid correction. For unsupported or infeasible shots, define typed exception / validity result behavior; adapter must follow actual platform failure/denominator contracts. No soft-output fields. Configuration and model identity are immutable/read-only after construction; diagnostics on demand with bounded storage. No fake default behavior before Phase 07.

## Extension interfaces

Separate (1) deterministic/stochastic candidate generators, (2) conditioning contexts, (3) correction and observable classification, (4) score evaluators, (5) search strategy and frontier, (6) budget and stopping policy, (7) telemetry. This allows a future class-aware frontier and a different stopping policy without altering DEM compiler or backend; exact details in EXTENSIBILITY.md. Avoid abstraction for unrelated hypothetical decoder families. Implement interfaces only to the extent exercised by current fixed-budget search.
