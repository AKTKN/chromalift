# Native architecture and API

## Repository boundaries

`qec-benchmark-catalog` owns circuits, raw DEM artifacts, recipe metadata,
and provenance. `qec-decoder-sim` owns shared DEM preparation, physical
sampling, evaluation, worker scheduling, campaign storage and PBS.
ChromaLift owns color-model compilation and decoding. The standalone package uses
NumPy and Stim. The optional simulator adapter imports
`qec_decoder_sim`. The old `color_code_softoutput` workflow supplies
read-only references. [Source inventory](SOURCES.md) · [Simulator integration](INTEGRATION.md)

## Native modules

`_chromalift` is a C++20 extension built with CMake, pybind11 and
scikit-build-core. The bundled Sparse Blossom translation units are
compiled into a private static library with hidden symbols and a private
namespace. The Linux extension exports its Python initialization symbol.
Stock PyMatching and Chromobius coexist with it in the same interpreter.
[Backend and quantization](decisions/0002-native-matching.md) · [Third-party notices](../THIRD_PARTY_NOTICES.md)

| Module | Responsibility |
| --- | --- |
| `src/chromalift/_model.py` and `cpp/bindings/model.cc` | Transport the annotated Stim DEM, original fault ordering and explicit observable bases to the native compiler. |
| `cpp/dem` | Build the raw model, sparse CSS projection and static color topologies. Validate detector and observable identities over GF(2). |
| `cpp/matching` | Solve a generic parity T-join. Return stable edge IDs, feasibility, quantized objective and floating cost. Handle fixed bits and signed offsets. |
| `cpp/decoder/baseline.cc` | Generate and rescore CSS candidates in an explicit sector and prior context. Own each color's restriction and lift workspaces. |
| `cpp/decoder/lee_shared.cc` | Match full CSS restriction and lift graphs and select a color using the rescaled Stage 2 objective. |
| `cpp/search` | Derive Stage 1 weights, project and cache relifts, deduplicate canonical supports, prune beams and run the fixed-budget search. |
| `cpp/correlation` | Derive target-sector priors from an exact opposite support and generate candidates with that context. |
| `cpp/scoring/joint_scorer.cc` | Reconstruct raw faults for a fixed pair, verify parity, and return the original-domain score and selected observables. |
| `cpp/decoder/decoder.cc` and `cpp/bindings/decoder.cc` | Validate inputs, dispatch native shots and return predictions and optional telemetry. |

## Model, workspace and score identities

The native `CompiledModel` is immutable. It holds original fault IDs,
probabilities and detector and observable supports, the CSS projection
and its bidirectional lineage, the ordered color stage graphs, and the
provenance of each graph edge. The model hash binds the normalized raw
DEM digest, observable bases and support policy. The implementation
receipt identifies the native extension, backend build and runtime
dependencies separately. A simulator matrix model also has its own
manifest hash. [Projection](decisions/0003-dem-projection.md) · [Protocol artifacts](decisions/0009-simulator-protocol.md)

The independent selector owns two base sector workspaces and, in global mode,
a raw reconstruction workspace. The Lee selector owns one full CSS
restriction and lift workspace per color. A mutex serializes use of the mutable
solvers within one decoder instance. Prepared workers construct separate
instances. Stage 1 perturbations use explicit shot and stream IDs; the
next base member restores the original weights. Conditional generation
uses the fixed priors of its target context and the model's immutable
graphs and source maps. Relift and joint reconstruction caches live
within the current shot or its active context.
[Stage 1 RNG](decisions/0005-stage1-perturbation.md) · [Relift cache](decisions/0006-cross-color-relift.md)

A CSS `Candidate` carries sorted source IDs, observable parity, a finite
CSS ranking score, generation color and member, relift depth, and
generation or rescore status. `ConditionalCandidates` associates its
beam with the immutable conditioning support and prior identity. The
`JointScorer` evaluates one pair under the original raw model and
returns its raw fault support and score. The joint search only compares
scores from that model, and keeps pair identity as both sector supports.
The integer matching objective and the floating score of the returned
support are both available to diagnostics.
[Conditional priors](decisions/0007-conditional-priors.md) · [Joint search and score](decisions/0008-joint-search.md)

## Public API and batch execution

```python
from chromalift import Decoder

decoder = Decoder.from_dem(
    dem,
    observable_bases=("Z",),
    ensemble_size=12,
    perturbation_alpha=1.0,
    perturbation_seed=0,
    beam_width=32,
    relift_depth=2,
    correlation_rounds=1,
    correlation_beam_width=4,
    conditional_relift_depth=2,
    final_score="global_fault_mwe",
    early_stopping=True,
)
predictions = decoder.decode_batch(detector_samples, shot_ids=global_ids)
```

This example uses the full defaults and one Z-memory observable.
`decode_batch` accepts binary Boolean or integer arrays in original
detector order. It validates values before narrowing and returns a
contiguous Boolean array in observable order, including the correct
shape for an empty batch. Absolute nonnegative int64 shot IDs preserve
perturbation replay across batch boundaries. Omitted IDs restart at zero
in each call. A global shot whose initial beam contains no feasible
pair raises `NoFeasiblePairError`.

Bindings copy the input into native-owned buffers before releasing the
GIL and reacquire it to construct the result. The standard interface
returns predictions. The private detailed trace gives the retained
supports and decisions for debugging. The compact metrics path supplies
scalar score and work columns to the simulator. Both diagnostic paths
run the same fixed search as prediction-only decoding.
[Public scoring modes](../README.md#css-baseline-selection) · [Search extension boundary](EXTENSIBILITY.md)
