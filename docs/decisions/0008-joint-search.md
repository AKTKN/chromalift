# 0008 · Joint raw-fault search

## Reconstruction and score

The nodes of the raw reconstruction graph are the CSS variables in X
order followed by Z order. Each original fault ID is an edge. A fault
with one incidence connects its CSS node to the boundary. A fault with
both incidences connects its X and Z nodes. Faults with no incidence
have independent weight choices, including forced one for `p=1` and
zero for `p=0`. Logical-only incidences are retained through the same
mapping. [Projection and source identity](0003-dem-projection.md)

For the pair `e=(x,z)`, solve a parity T-join on this graph to obtain an
original fault support `f`. A requested parity with no feasible
reconstruction yields an infeasible pair. The scorer checks `Qf=e`,
`H0f=s`, and `O0f=Ocss e`. The returned observable IDs are in original
order. [Raw scorer](../../cpp/scoring/joint_scorer.cc)

`pm24-log-odds/fixed-zero/1` uses the raw input probabilities and
`log((1−p)/p)` for stochastic bits. Fixed variables are removed from
the residual solver and fixed ones are restored with zero normalized
score. The active finite weights use scale one when all are integers.
Other vectors use `(2^24−1)/max(abs(weight))` with rounding halfway
away from zero. Negative integer weights determine a syndrome offset.
Once the offset has been applied, a parallel group uses its cheapest
absolute-cost toggle, with the lowest original edge ID breaking equal
costs. Graphically independent faults use their individual optimum
under this convention.

For a fixed pair the returned support attains the minimum integer
objective. The scorer then evaluates its floating log odds in raw
fault ID order. `global_fault_mwe` ranks distinct pairs by that
evaluated floating score, followed by the canonical X and Z supports.
For example, parallel source IDs 0 and 1 with probabilities `0.125` and
`0.1250000001` have log odds about `1.945910149055313` and
`1.9459101481410273`. Both quantize to `16777215` with
that graph's scale. The integer optimum selects ID 0 when either
edge can satisfy the parity, even though ID 1 has lower floating log
odds. Thus real-weight exactness is conditional on integerization
preserving the optimum. [Integer convention](0002-native-matching.md), [native tie witness](../../tests/cpp/test_joint.cc)

## `chromalift-joint/1`

Each sector first generates its ensemble and relift beam under the base
priors, with the same width `B` used for joint pruning. A sector with
no variables and no detector rows contributes one empty correction.
The joint initializer evaluates the Cartesian product of the two beams
and retains up to `B` feasible pairs. If none is feasible, the batch
raises `NoFeasiblePairError`, a `ValueError` subclass, with the failed
row and the shot ID in its message. The result is an error for the call
and the search performs no recovery decode.

Each sweep runs Z given X, then X given Z. In each direction the
controller takes up to `B_c` distinct opposite-sector supports in
current joint-beam order. Every context uses the same direction input
beam. Its target seeds include the members of that beam attached to
the conditioning support and every candidate in the retained initial
target beam. The generator rescores feasible seeds and adds the
three ordinary conditional color attempts and up to `K_c` relift
layers. Each returned target is paired with the precise hypothesis
used to generate it. [Conditional operator](0007-conditional-priors.md)

The direction then unions its feasible children with the parents and
keeps up to `B` distinct pairs by global rank. The next direction uses
that updated beam. A cache for the current shot maps each full pair to
its evaluated raw score and support or infeasibility. Directional
target beams depend on the current seeds and are generated afresh.

Completed sweeps are bounded by `R`. With early stopping enabled, an
unchanged full sweep has expanded all contexts selected by its beam
and direction order. Pair scores are fixed, and parent inclusion makes
the ordered frontier monotonic. Repeating an unchanged sweep therefore
offers the same seeds, contexts and pairs. `early_stopped` is true when
this rule saves at least one configured sweep.

The initial matching bound is `6M+3BK` per active sector for `M`
effective ensemble members and initial depth `K`. Conditional matching
uses at most `2 R min(B_c,B) (6+3 B K_c)` requests. Raw score calls
are bounded by `B² + 2 R min(B_c,B) B` before cache hits. Selection
optimizes over the retained candidate set under the evaluated score.
[Budget and selection contract](../ALGORITHM.md#6-pair-search-and-global-reconstruction)

## Public configuration and diagnostics

`Decoder.from_dem` defaults to `global_fault_mwe`, 12 ensemble members,
alpha one, seed zero, `B=32`, `K=2`, `R=1`, `B_c=4`, `K_c=2`, and
`early_stopping=True`. An omitted `correlation_rounds` resolves by score
mode, with one for global and zero for CSS. A positive explicit value
is rejected in `css_base`. The remaining defaults are shared and the
conditional limits have no effect at `R=0`. `alpha=0` collapses the
ensemble to one effective member.

`chromalift-css/1` selects the best supported correction separately
in each sector under `css_base`. The legacy baseline A0 uses
`ensemble_size=1`, `relift_depth=0`, and `correlation_rounds=0`. With
the same generation settings the global mode still reconstructs and
rescores the beam's CSS pairs. [Legacy selection](0004-baseline-selection.md)

`decode_batch` returns only the boolean prediction array. The private
`_decode_batch_details` trace gives the same predictions and per-shot
diagnostics. In joint mode the CSS score and selected sector origins
describe the initial per-sector selections. The top-level `score_kind`
and `score` give the final ranking domain and evaluated cost. The joint
trace reports the full pair supports, raw IDs, weights, directional
contexts and counters. `score_calls` counts raw cache misses, including
infeasible pairs. `cache_hits` counts repeated lookups, and
`infeasible_pairs` counts unique misses with no raw solution. The
reported conditional Stage 2 requests include relift misses.

## Historical reference and focused checks

The read-only AKTKN color-code-stim fork at
`7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7` aligns candidates to original
X/Z DEM source order and can score those projected mechanisms under
the physical prior. Its BP fallback restores physical projected priors
after assembling its Stage 1 posterior view. The ChromaLift scorer
uses original raw fault IDs and the paired CSS parity constraint.
[Historical candidate scorer](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/color_correlated_decoding.py#L121-L173), [historical physical-prior fallback](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/dem_utils/dem_manager.py#L404-L440).

A GNU 11.4 C++20 scratch check against the native operators exercised
the four-pair product from two two-entry sector beams. Two pairs were
infeasible and the unchanged sweep stopped with four cache hits. With
early stopping disabled both sweeps ran, the four misses stayed fixed,
and cache hits increased to eight. A second fixture gave the first
direction a lower-score Z support through conditional generation. The
immediately following direction conditioned on that Z support. These
checks also covered zero conditional work at `R=0` and an empty final
beam for an incompatible singleton product. [Phase 07 evidence](../evidence/phase-07.md)
