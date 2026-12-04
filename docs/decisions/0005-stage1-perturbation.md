# 0005 · Native Stage 1 perturbation

## Configuration and shot identity

`ensemble_size` counts the base member and all stochastic members for each
color and sector. The current default is one member, with
`perturbation_alpha=1.0` and `perturbation_seed=0`. Alpha is finite and lies
in `[0, 1]`. The seed is an unsigned 64-bit integer. Member zero uses the
base matching context. Alpha zero collapses any requested ensemble size to
one effective member. Both requests run the ordinary baseline with its
original priors, including any signed and deterministic cases it supports.
[Baseline selection](0004-baseline-selection.md)

```python
from chromalift import Decoder

decoder = Decoder.from_dem(
    dem, observable_bases=("Z",), ensemble_size=12,
    perturbation_alpha=1.0, perturbation_seed=0,
)
estimated = decoder.decode_batch(detector_samples, shot_ids=global_shot_ids)
```

`chromalift-stage1/1` uses the supplied nonnegative int64 shot ID to seed
each row independently. Explicit IDs support repeated, split, reordered and
resumed calls with identical detector rows and configuration. With omitted
IDs, the rows of each call receive local IDs `0..N-1`. The decoder derives
the stream anew from each row and keeps its random identity independent of
earlier calls. The research fork defaults to an advancing shot cursor and
offers explicit offset replay.

## Draw and weight law

The source law is AKTKN/PyMatching commit
`40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5`. For each sector and color, set
`stream_id = 3*basis + color`, with X as zero and Z as one. Color IDs are
red, green and blue in that order. X uses streams `0, 1, 2` and Z uses
`3, 4, 5`. The original research decoder assigned one stream to each color.
[Pinned perturbation source](https://github.com/AKTKN/PyMatching/blob/40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5/src/pymatching/sparse_blossom/driver/perturbation.cc)

All seed arithmetic wraps modulo `2^64`. The helper `mix` is SplitMix64
with its initial addition. Its intermediate operations and the shot key are
defined as follows.

```text
mix(x):
    x = x + 0x9E3779B97F4A7C15
    x = (x xor (x >> 30)) * 0xBF58476D1CE4E5B9
    x = (x xor (x >> 27)) * 0x94D049BB133111EB
    return x xor (x >> 31)

generator_seed = mix(seed xor mix(shot_id) xor mix(stream_id + 0xD1B54A32D192ED03))
```

Seed one `std::mt19937_64` per shot and stream. Its first draw belongs to
member one. Traverse members in order and visit their Stage 1 edges in the
compiler's stable first-occurrence edge order. For each edge, take the upper
53 bits and multiply by `2^-53` to obtain `u` in `[0, 1)`. With base Stage 1
edge probability `p`, the stochastic update evaluates the following formula.

```text
factor = 1 + alpha * (2*u - 1)
p_new = clamp(p * factor, 1e-14, 1 - 1e-14)
weight_new = log((1 - p_new) / p_new)
```

The multiplication in `p * factor` precedes clipping. The final log uses
the ratio of the clipped complement to the clipped probability. Base priors
are the parity marginals of the eligible Stage 1 source groups. Fixed edges
reserve their draw positions and keep their fixed parity in every member.
A stochastic Stage 1 edge requires `p*(1+alpha) <= 0.5` whenever a
stochastic member is requested. The resulting supported generation domain
has finite nonnegative stochastic weights, with the floor bounding tiny
draws. The later research fork's
optional BP-specific cap at `0.5` has its own scheme. [Pinned BP clipping change](https://github.com/AKTKN/PyMatching/commit/0f143d6f9bb2683de5e8872fd6586f56065d0d22)

## Matching context and counts

Each color and sector owns separate Stage 1 and Stage 2 solver workspaces.
Stage 1 replaces the active weight vector, including both directed slots
in MatchingGraph and SearchGraph. It reuses the topology through a
successful sequence of members and restores the base weights before the
next member-zero attempt. Stage 2 uses the base CSS priors for each lift.
Ranking uses the original finite `css_base` score, with sorted source,
color and member IDs as tie keys. [Native matching context](0002-native-matching.md), [baseline score](0004-baseline-selection.md)

An active sector makes three Stage 1 attempts per effective member and up
to three Stage 2 attempts. One ensemble of size `M` therefore has up to
`3M` candidate supports and `6M` matching requests per active sector. The
debug call counters count requests to each stage's matcher, including a
request resolved at its feasibility check. Workspace build counts track
native graph constructions across both sectors. A half-mutated workspace
can be recreated on a later solve after an unexpected native exception.

## Reference evidence

The matched-input gate uses independent draw vectors, fresh stock PyMatching
2.4.0 solves at controlled integer weights, and repeated calls through the
installed package. Positive stochastic graphs let the reference compare the
candidate objective and its support when the optimum is unique. Stable
tie handling and zero-incidence/deterministic cases are checked on the
appropriate graph domain.

### Optional research-fork reproduction

The installed `color_code_so` interpreter loaded the research `pymatching`
2.2.dev2 extension from its existing editable checkout. Its versions were
Python 3.12.14, NumPy 1.26.4 and Stim 1.16.0. The loaded native binary had
SHA-256 `510b6b1ec1232f09db451b0dc078fb3e9ad6bb7ecc5039e18faf83231f6934e1`
at the research checkout `ed05dab890fd498fb3461dbde037edac9b130efa`.
The default mode reported scheme version 1. The September 29 report records
the earlier binary SHA-256
`aa766a8c5f390f4dc086543c7cc8d862846e07acbcaf21852d8d1eb3cd037ce8`.
[Archived run environment](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/notes/support/native_stage1_perturbation_20260929/environment.json)

The verification command ran from a disk-backed scratch directory using the
`color_code_so` interpreter.

```sh
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  "$color_code_so_python" verify_legacy.py
```

The scratch verifier imported the pure-Python MT19937-64 oracle from the
exact `40ef9296` commit. It compared the native diagnostic weights and
fresh-graph corrections on a seven-node graph with 14 edges, including
singletons and a cycle, and all priors spaced between `0.02` and `0.2`.
The grid used alpha one, 12 members, seeds `0`, `17`, `2^64-1`, shot IDs
`0`, `1`, `123`, `2^63-1`, streams `0..5`, and fault-ID widths 14 and 72.
Each graph used two underlying workspace builds for the base and mutable
solvers. The process exited zero with 24,192 bitwise matching weight entries
including member zero, 22,176 stochastic draws, and 1,728 exact correction
and reported-weight comparisons against rebuilt reference graphs.
[Pinned independent RNG oracle](https://github.com/AKTKN/PyMatching/blob/40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5/tests/matching/perturbation_reference.py)

For seed 17, shot ID 123 and stream 2, the first six raw generator outputs
were `11320084719857816330`, `1026223927121106600`, `5993205729979150149`,
`3717031571864709055`, `10061931029466675952` and `16255161860228522537`.
A separate native helper check compiled the current ChromaLift draw code
with GNU 11.4.0 in C++20 release mode and matched 3,960 weights bitwise
against the pinned oracle. It used the same seed, shot, stream and member
grid with prior vector `[0, .02, 1, .2, .1, 0, .25, 1e-200]`, testing fixed
draw positions and the clamp floor.
