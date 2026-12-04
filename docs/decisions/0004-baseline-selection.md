# 0004 · Baseline candidates and selection

## Native `css_base` mode

Ordinary concatenated matching generates a candidate for red, green and blue
in each active measurement sector. Stage 1 matches the restriction syndrome.
Stage 2 matches the selected-color detector rows together with one virtual
syndrome bit for each selected Stage 1 edge. The Stage 2 edge map recovers a
sorted CSS support. Native code checks the full sector detector parity and
XORs the support's observable contributions in original observable order.
[Projection and row spaces](0003-dem-projection.md)

The ordinary selector chooses candidates independently for the X and Z
sectors. It orders each sector's feasible candidates by the floating CSS
log-odds sum, then lexicographic order of the sorted CSS source IDs, then
color ID in red, green and blue order. The score sums weights in sorted
source order. The quantized Stage 2 objective describes the solver that
generated the candidate. Each color's solver can have its own integer
scale. [Matching weight representation](0002-native-matching.md)

```python
from chromalift import Decoder

decoder = Decoder.from_dem(
    dem, observable_bases=("Z",), final_score="css_base", ensemble_size=1, relift_depth=0,
)
estimated = decoder.decode_batch(detector_samples)
```

## Lee shared-color baseline

The opt-in `color_selection="lee_shared"` uses ordinary `css_base` with
one ensemble member, zero relift depth and zero correlation rounds. It
selects one color for the complete shot. An absent sector contributes zero.
Among feasible colors, the first minimum in red, green, blue order wins.
The baseline supports representable positive stochastic CSS priors below
one half.

Lee's full CSS graph determines the scale for each stage and color. Stage 1
uses first occurrence order of restricted supports. Stage 2 uses descending
CSS prior, reversing input order among equal priors. A parallel endpoint
group keeps the minimum unrounded weight and the first column at equal
weight. Matching skips zero-incidence columns. The raw DEM still supplies
all physical fault mechanisms to sampling and evaluation. After the graph
merge, stock PyMatching sets the scale to one for integral
weights and to `(2**24 - 1) / max_weight` otherwise. The Stage 2 objective
sums integer ticks on the full graph and converts them back to log-odds
units using that color's scale. The reported `css_base` correction cost
is the sum of original-prior floating CSS log odds on the selected support.
[Lee Stage 2 solver](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/decoders/concat_matching_decoder.py) · [PyMatching weight representation](https://github.com/oscarhiggott/PyMatching/blob/6f63b2b9474ba0fa7e511fe52bffdce858a06984/src/pymatching/sparse_blossom/driver/user_graph.cc)

The installed PyPI oracle aligned independent catalog and upstream circuits
at distances 3, 5 and 7, both bases, `rounds=4*d` and `p=0.001`. It compared
384 detector rows and 1,152 single-color corrections. The corrected
supports and Stage 2 scores agreed on all rows, with maximum observed score
difference zero. All 384 ordinary selections matched stock `best_colors`
and logical predictions, including 353 rows with an exact minimum-weight
color tie. The test verified 288 unique empty or one-edge matching fibers.
It audited 150 columns merged into parallel Stage 2 edges and 50 selected
edge instances in those groups, with the same representative in every
case. It also checked Stage 1 support and costs, and can compare alternative
Stage 2 supports at the same objective in the native lifted fiber. No
alternative Stage 1 or Stage 2 optima were selected on these samples.

Stage 1 and 2 use the full detector order and the ordered virtual columns.
Projecting independent priors from a raw DEM and deriving priors from
Lee's separated circuit can differ in the last digits. A separate graph
audit found differences in the ordering of near-equal Stage 2 priors.
The tested parallel representatives, objectives and matching supports
agreed. These tests establish agreement for the matched cases and the
documented quantization rule. A different representative or traversal
within a matching tie can still affect other syndromes.
[Local verified cases and independent-shot counts](../evidence/lee-reproduction.md)

## Fixed priors and infeasibility

In the independent mode, the complemented minority representation determines whether
a prior is fixed. Minority mass zero fixes the edge bit to its complement
flag. The solver removes these variables, XORs contributions from the fixed
ones into the input syndrome, and matches the remaining finite log-odds
weights. It restores fixed-one source IDs and the active-edge IDs in
original graph order. The method preserves a fixed observable-only source
even though its graph edge has zero incidence. A tiny positive minority mass
continues to give a finite signed weight when its displayed probability
rounds to one. The fixed bits contribute zero to the normalized finite
objective after their constraints have been enforced.

Under `lee_compatible`, the compiler's per-color mask remains in force. A
color whose mask excludes a required fixed-one CSS source cannot generate a
valid lift. Any other infeasible restriction or lift also leaves that color
without a candidate. Physical detector rows with zero graph incidence still
constrain the matching problem. The decoder raises a `ValueError` identifying
the batch row and sector if its three color attempts produce no candidate.

## Matched reference comparison

Pristine Lee `ConcatMatchingDecoder` first separates the circuit-level X and
Z error channels and assigns both sectors to the same color attempt. With
ordinary decoding its winning color is shared across the complete shot.
It ranks by the rescaled quantized Stage 2 weight returned by PyMatching.
An exact tie in that reported weight uses the first color in the requested
order. The default sequence is red, green and blue. The reference orders
Stage 2 columns by descending prior, with the original source order reversed
among equal priors. [Pinned Lee decoder](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/decoders/concat_matching_decoder.py), [selection helper](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/utils.py#L81), [Stage 2 column order](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/stim_symbolic.py#L148)

A matched oracle supplies the same sector CSS support and priors to a
reference decomposition, aligns row and source maps, and compares each color
separately. Check Stage 1's optimum and returned restriction parity. If a tie
changes the restriction support, compare the lift against a reference solve
using that exact Stage 1 support. Compare the Stage 2 optimum and validate the
returned CSS syndrome, observable parity and independently summed original
score. Unique optima can be compared by source IDs. Tied optima require an
objective and observable audit.

For positive stochastic weights, the controlled integer-weight oracle can
compute the native stage scale independently from the full active weight
vector and supply the resulting undoubled integer ticks to stock PyMatching.
PyMatching's float check-matrix constructor first merges parallel columns
using its minimum-weight strategy, then computes the scale from surviving
edges. The native core scales the active weights before choosing parallel
representatives. Within its default merge strategy PyMatching keeps the
first inserted column at equal weight. Use exhaustive small models to check
fixed priors, signed offsets and zero-incidence source identities.
[PyMatching check-matrix constructor](https://github.com/oscarhiggott/PyMatching/blob/6f63b2b9474ba0fa7e511fe52bffdce858a06984/src/pymatching/matching.py#L927), [merge and quantization behavior](https://github.com/oscarhiggott/PyMatching/blob/6f63b2b9474ba0fa7e511fe52bffdce858a06984/src/pymatching/sparse_blossom/driver/user_graph.cc), [Python weight conversion](https://github.com/oscarhiggott/PyMatching/blob/6f63b2b9474ba0fa7e511fe52bffdce858a06984/src/pymatching/sparse_blossom/driver/user_graph.pybind.cc#L307)

## Reference selection probe

A bounded probe used stock PyMatching 2.4.0 and the pristine Lee `0eb3593`
source. For each X or Z memory point at `d=3,5,7`, `rounds=d` and `p=0.001`,
it drew 512 paired circuit-detector rows with Stim 1.16.0 and sampler seed
12703 from the Phase 00 catalog recipe. The same rows entered Lee's ordinary
decoder and its single-color calls. Every full-shot and per-color CSS support
reproduced the corresponding syndrome.

The probe split each single-color support into X and Z components and
recomputed its floating CSS score from the reference priors. It compared
independent sector minima with the best single shared color using those
same supports. The independent minima had strictly lower cost on two
distance-7 Z-memory rows, with maximum difference `0.26237048227412174`
in log-odds units. At row 240, red had the lowest X-sector cost
(`12.12699355744606`) and green and blue tied for the lowest Z-sector cost
(`18.17256604122624`). Observable predictions agreed across the compared
policies on these 3,072 rows.

| Distance | Memory | Lee winning colors r/g/b | Both sectors active | Distinct independent sector color IDs | Lee logical errors |
|---:|:---:|:---:|---:|---:|---:|
| 3 | X | 512 / 0 / 0 | 35 | 0 | 5 |
| 3 | Z | 512 / 0 / 0 | 36 | 0 | 5 |
| 5 | X | 501 / 8 / 3 | 173 | 7 | 1 |
| 5 | Z | 499 / 11 / 2 | 177 | 9 | 2 |
| 7 | X | 488 / 18 / 6 | 387 | 21 | 0 |
| 7 | Z | 481 / 23 / 8 | 390 | 27 | 1 |

The distinct-color column counts only rows with both sectors active.
The probe isolates selection on Lee-generated supports. The native
baseline checks use separate matched-input and validity tests.
