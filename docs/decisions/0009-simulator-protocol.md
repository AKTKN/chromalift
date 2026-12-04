# 0009 · Simulator protocol and correction artifacts

## External factory and full raw view

ChromaLift uses the external protocol 2 factory from the simulator's
Phase 00 prerequisite at `49453a4720eb311b76c665827cdf42bbd76dac6d`.
The normalized Lee tri-optimal source comes from catalog commit
`21c784829d33a489a3ee350652865293ab7d5b14`. The simulator resolves an
import string to the factory and reads its protocol, requirements,
metadata, parameter resolver, resource estimator and implementation
dependencies. The same resolved specification creates the decoder
locally and inside a worker. [Simulator registry source](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/decoders/registry.py#L389-L424), [source inventory](../SOURCES.md)

The prepared view uses `xyz`, the canonical full view in the simulator,
with an identity detector map and authoritative Chromobius coordinates.
The raw Stim DEM, its detector order and the declared observable order
are the shared input boundary. Observable basis labels travel in the
resolved options because `PreparedView` has no observable-annotation
field. A recorded X or Z `memory_basis` can supply the single-observable
label. The simulator's delivered-DEM preparation path leaves color
authority unset, so the catalog integration prepares its view from the
normalized circuit source. The mode-specific requirements bind the
correct preprocessing.
[Prepared view implementation](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/inputs/_prepare.py#L190-L259)

## Score identities and failure

The `global_fault_mwe` case uses the raw, unmerged matrix model with
one column per original mechanism. `matrix_correction_weight` declares
`prior_log_odds_sum` over `dem_matrix_variable` with probabilities
from `dem_matrix_original_priors`. Its model hash is the exact matrix
manifest hash. Before constructing the decoder workspace, the factory
verifies raw SHA-256 identity, identity lineage, and exact ordered
detector supports, observable supports and priors between the native
raw faults and the prepared matrix. This domain accepts zero priors and rejects any raw
probability equal to one. The standalone normalization of a required
fault to zero cost differs from the simulator's literal `−inf` at
that endpoint. [Weight validation](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/decoders/_compile.py#L59-L77), [literal matrix cost](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/dem_manager/models.py#L238-L263)

The `css_base` case uses the same raw view and an independent CSS
weight artifact of kind `chromalift_css_base_weights`, version one.
Its `prior_log_odds_sum` uses domain `chromalift_css_variable` and
source `chromalift_css_base_marginals_fixed_zero`. It identifies the
compiled model, observable bases and source support policy. Its
versioned probability source covers the CSS score's zero normalized
contribution from fixed variables, including deterministic endpoints.

The simulator hashes the canonical `weight.json` bytes for both cases.
It records the model and decoder implementation identities separately.
The correction cost sent by the adapter is the selected correction's
original-domain score. Quantized ticks remain part of the internal
reconstruction convention. [Artifact identity](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/benchmark/dataset/identity.py#L376-L449), [native score convention](0008-joint-search.md)

Both modes validate the full syndrome before returning predictions.
If native matching fails to return a valid correction, the worker
reports a failed evaluation. A global beam without a feasible pair
raises the standalone `NoFeasiblePairError`.

## RNG and batch contract

The adapter binds `chromalift-sample-set-shot-v1` to a prepared
sample-set digest and a UTF-8 stream, defaulting to `chromalift`.
It computes SHA-256 on the following byte sequence and interprets the
first eight digest bytes as an unsigned little-endian integer.

```text
ASCII("chromalift-sample-set-shot-v1") + NUL
+ requested_seed_as_le_uint64 + decoded_sample_set_digest
+ stream_utf8_length_as_le_uint64 + stream_utf8
```

The resolved `RngIdentity` records the requested and effective seeds,
stream, policy, and native version `chromalift-stage1/1`. The effective
seed is stored as resolved `perturbation_seed`. The context provides
one absolute signed-int64 ID per row. The protocol wrapper checks
both the sample-set ID and resolved RNG identity before calling the
adapter, and the native solver uses each supplied ID.
[Context wrapper](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/decoders/_compile.py#L139-L188), [native RNG law](0005-stage1-perturbation.md)

For requested seed `17`, a sample-set digest of 64 zero characters,
and stream `chromalift`, the effective seed is `6143472752771698347`.

The evaluator keeps the full raw physical sampling model and stores
actual observables in its truth buffer. It passes only the unpacked
detector rows and decode context to the adapter. One native call per
batch supplies predictions, scores and fixed-width counters. Scalar
metadata is selected by the resolved case. The Boolean
`chromalift.syndrome_consistent` field describes verification of the
full syndrome in the case's correction domain. The simulator binds
the corresponding scientific role in the global mode when selected.
[Worker sampling and dispatch](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/benchmark/serial.py#L146-L187)

All counters are scalar `uint64` values under the `chromalift.` namespace.
`relift_iterations` also binds the simulator's iteration unit `layer`.

| Field suffix | Unit | Counts |
| --- | --- | --- |
| `stage1_calls` | `solve` | Stage 1 requests across the base and conditional workspaces |
| `stage2_calls` | `solve` | Stage 2 requests across initial generation, relift and conditional generation |
| `relift_iterations` | `layer` | Completed layers across sectors and conditional contexts |
| `relift_cache_hits` | `hit` | Relift requests resolved from the cache in their context |
| `correlation_calls` | `context` | Opposite-sector conditioning hypotheses processed |
| `joint_score_calls` | `solve` | Unique CSS pairs presented to the raw reconstruction scorer |
| `joint_score_cache_hits` | `hit` | Requests resolved from the shot-local raw score cache |
| `infeasible_pairs` | `pair` | Unique CSS pairs with no feasible reconstruction |
| `retained_joint_pairs` | `pair` | Feasible pairs retained in the final joint beam |

## Admission, readback and scheduler

The estimator reports retained workspace, construction peak, output
per shot, and temporary bytes per shot. Admission keeps scientific
settings fixed. `ResourceContext.max_workspace_bytes` bounds the
retained workspace estimate. The simulator budgets construction and
per-shot scratch separately and uses batch invariance to tune
microbatches. The adapter consumes input from the prepared point with
the same parameters and identities on resume.
[Resource planning](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/benchmark/runtime/resources.py#L221-L276), [worker-local construction](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/benchmark/serial.py#L70-L104)

The conservative retained estimate includes the largest one-shot
search pool. It accounts for base stage workspaces, full CSS and raw
supports in the joint cache, and conditional relift storage. The
construction peak adds DEM and matrix conversion allowance. Output
size is one byte per observable, eight for the correction cost, and
the selected metadata's bytes per shot. The temporary batch allowance
includes the detector copy and compact score and counter buffers.

The local campaign uses one point shard for its shared physical
sample set and all selected cases. `open_dataset` verifies committed
prefixes and exposes stable shot IDs and typed batches per case. Case
artifacts and implementation receipts remain tied to the prepared lock.
The PBS dry-run path produces a script invoking the same installed
worker with the lock checksum, runtime checksum, full shard ID and
constrained thread environment. It writes an inventory and runnable
scripts without contacting the scheduler.
[Dataset reader](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/benchmark/dataset/reader.py#L469-L521), [PBS rendering and dry run](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/campaign/pbs.py#L56-L180), [integration examples](../INTEGRATION.md)
