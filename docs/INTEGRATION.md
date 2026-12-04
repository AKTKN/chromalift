# qec-decoder-sim integration contract

## Standalone first, optional adapter

ChromaLift imports no simulator dependency in its main API. The adapter entry point is proposed as

```
chromalift.integrations.qec_decoder_sim:create_decoder
```

Verify local simulator's actual external factory, resolver, parameter schema, registry/discovery and resource-context contract before implementing. The observed revision has `DecoderDescriptorV2`, `DecodeContext`, `DecoderV2.decode_batch(detectors, context) -> DecoderBatch`, `PreparedView`, `DemMatrixModel`, `DecoderSpec`, and typed metadata. Prefer existing external protocol, not a fork of the evaluator. Source paths and revisions in SOURCES.md. No new global registry entry unless actual integration requires one. If needed, minimal change on a separate reviewed sibling branch.

## Prepared input

- Full X+Z detector data, raw DEM; in the inspected simulator the literal `prepare_view(source, "full", color_coordinates=True, ...)` is used (earlier design shorthand `xyz` means both sectors, not necessarily an accepted literal). Use the local API name and document it. A sector-restricted view may remove information needed for correlation.
- `merge_policy="none"` with raw mechanism ordering and `DemMatrixModel`/canonical model hash where supported. No decomposed or merged surrogate mislabeled as raw. If prepared view includes a raw model and original DEM, verify they agree. Coordinates and detector IDs must come from that same view; no reordering without a bijection.
- Canonical Chromobius basis/color; explicit observable labels/sector mapping from verified metadata where needed. Input width and predicted observable width/order match the view. Catalog identity, raw DEM hash, resolved parameters, projection/filtering policy and backend build identity form scientific provenance.
- Factory receives resolved configuration and resource context as supported. Report conservative/exact resource estimate with correct kind; honor maximum workspace bytes or reject with useful estimate rather than overcommitting. No simulator truth, actual observable outcomes, future samples or hidden evaluator data passed into the decoder.

## Protocol and metadata

Implement the actual `DecoderDescriptorV2` and `DecoderBatch` types using the pinned/current definitions. Use `DecodeContext.shot_ids` (int64 nonnegative global IDs), sample-set ID and the resolved RNG identity rather than sequential state. The RNG scheme must be invariant to batch splits, reorder, worker counts and resumed evaluation. Do not copy MERO-specific RNG policy string; register/version ChromaLift's own resolved RNG scheme through the actual platform extension contract. Include native backend and package dependencies in the implementation fingerprint. Check save/reload/recompile behavior. Raw/bit-packed conversion occurs once per batch; report the API's actual supported format.

Suggested typed per-shot fields (adapt to actual metadata schema and use namespace):

| Field | Type / semantics |
|---|---|
| `chromalift.syndrome_consistent` | bool, H0f=s for raw correction; bind `syndrome_consistent` role if supported |
| `chromalift.stage1_calls`, `stage2_calls` | nonnegative integer, actual native solver calls (exclude cache hits) |
| `chromalift.unique_candidates` | nonnegative integer, define distinct full supports and scope explicitly |
| `chromalift.relift_cache_hits` | nonnegative integer, exact same context keys |
| `chromalift.correlation_calls` | nonnegative integer, conditional hypotheses processed |
| `chromalift.relift_iterations` | nonnegative integer, define total vs maximum depth clearly |
| `chromalift.joint_score_calls`, `infeasible_pairs` | nonnegative integer, actual reconstructions / distinct infeasible pairs |
| `chromalift.selected_candidate_origin` | versioned integer enum or actual allowed type; publish enum mapping |
| `correction_weight` | raw prior log-odds with correct variable domain and model identity, only when valid |

Use typed failure/validity representation allowed by platform; if it cannot represent a typed failure without treating it as a valid prediction, reject the configuration or document and minimally extend the contract, never produce a false success. Do not set `native_converged` merely because a matching result exists. No soft-output, confidence or gap metadata. If using a `CorrectionWeightSpec`, use the exact formula, variable domain, probability source and model hash supported by current manager; `dem_matrix_variable` only when actual scored vector is the same raw matrix model. Distinguish evaluated raw-fault weight from quantized generation objective. Do not emit an incompatible artifact to make evaluator accept results.

## Acceptance

Verify factory creation from real `PreparedView`, current parameter resolution, descriptor/model agreement, validation for unsupported views, missing annotations, incompatible metadata, empty batches and invalid binary input. On same detector rows and explicit shot IDs, standalone and adapter outputs agree (including detailed counters), as do full/split/reordered/resumed executions. Verify paired samples are shared among baseline, perturbation, relift, correlated and full variants; evaluator truth remains outside decoder. Confirm campaign lock/provenance and metadata schema, implementation fingerprint, standard PyMatching/Chromobius coexistence and existing simulator tests. Use actual supported command lines/configs in final docs, not guessed syntax. Run local bounded worker/resume/PBS script-generation or dry-run checks; do not submit jobs. Add Sinter adapter only if its verified protocol is straightforward and doesn't delay required integration; document RNG behavior for interfaces without global shot IDs. Record actual smoke results and failures.
