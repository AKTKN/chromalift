# 0010 · Graph construction profiling

## Measured workload

The construction probe used the normalized Lee tri-optimal distance-7,
seven-round Z-memory point at `p=0.001`. Its 32 paired detector rows
used the full default policy on a graph with 252 detectors and 7,584
raw faults. Stim sampler seed `5601`, shot IDs `4500..4531` and
standalone perturbation seed zero fix the replay. The installed Phase 08
release took a median `873.759 ms` per warmed batch over four timed
batches. This is a 32-row measurement
with metrics enabled. It includes the native decode and binding path
and excludes sampling and decoder construction.

The separate native replay captured the 109 conditioning contexts from
those rows. Each component was timed in five passes over those contexts.
The median conditional prior pass took `274.824 ms`. Candidate generation
took `570.197 ms`, and constructing and destroying the conditional
`SectorDecoder` workspaces in isolation took `556.504 ms`. Workspace
construction is part of candidate generation. The timings are from
independent passes and give component costs at their measurement scope.
Under this point and policy there were 327 conditional Stage 1 and 516
conditional Stage 2 requests, with 9 empty hypotheses among 109.

On the analogous distance-7 X-memory point, the instrumented `gprof`
run used one 32-row warmup and four timed batches totaling 128 rows.
Warmup and timed decode took about `4.35 s` wall time together. The
flat profile sampled `1.32 s` in the executable. Matching and search
graph `add_edge` took `21.97%` and `12.88%` of that sampled self time.
`ConditionalPriorEngine::condition` took `9.09%`. Each batch processed
98 contexts. The instrumented samples locate the constructor costs.
The release measurements give the timing comparisons.

## Selected implementation

`MatchingEngine::Impl::rebuild_workspace` reserves the matching and
search node adjacency vectors from the already-compiled per-node slot
counts, including the boundary slot. Edge insertion then uses the
same ordered groups and pinned vendor methods. After insertion the
wrapper drops the matching graph's staging map of empty implied-weight
rules. The pinned matching graph move constructor copies that staging
map. The reallocation and copying costs occur when constructing
base or conditional workspaces and when recreating an interrupted
workspace. [Matching wrapper](../../cpp/matching/matching.cc), [embedded source](../../third_party/pymatching/README.md)

This allocation change retains the pinned vendor bytes, graph topology,
adjacency order, stable source IDs, boundary offsets and integerized
weight updates. The signed and deterministic transformations, candidate
order, RNG, stop rules and work counters follow the existing code paths.
Each conditional context still uses the prior probabilities derived for
its exact opposite support.

The isolated single-core native comparison replayed the same 32 Z-memory
rows for baseline, clearing the staging map alone, and the selected
reservation plus clearing. Component timings use the recorded contexts.

| `d=7` Z profile | Warm batch median (ms) | Conditional workspace median (ms) |
| --- | ---: | ---: |
| Phase 08 baseline | 868.744 | 543.256 |
| Clear staging map | 775.745 | 456.011 |
| Reserve adjacency and clear staging map | 607.116 | 337.753 |

All three runs produced trace fingerprint `12594977490443645236` and
the same conditional context and matching counts. The staged comparison
supports the constructor change on this fixture. The earlier distance-3
replay found many repeated Stage 2 requests but supplied no timing
evidence for avoiding them. The selected change targets graph
construction costs measured in both the isolated replay and the profile.

The broader paired grid times constructor, first one-shot prediction,
and warmed single-shot and batch decoding separately. Its per-point
resource estimates and timing data have their own run boundary. The
32-row probe isolates a bottleneck and the observed result applies to
that input, configuration, and machine.
[Paired benchmark program](../../benchmarks/paired_smoke.py) · [Phase 09 evidence](../evidence/phase-09.md)
