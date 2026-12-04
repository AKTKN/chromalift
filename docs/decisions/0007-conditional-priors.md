# 0007 · Conditional parity priors

## Supported model and exact marginal

The raw model is a set of independent Bernoulli mechanisms and the compiled
CSS projection has at most one X incidence and one Z incidence per raw
column. Each sector's source groups therefore partition the raw mechanisms
with an incidence in that sector. Logical-only variables participate through
their source incidence. Raw mechanisms outside both sectors leave the
conditioning event and the target marginals unchanged.
[Raw projection identities](0003-dem-projection.md)

Conditioning on a sorted support in one sector fixes the odd parity of
exactly those CSS sources and the even parity of all others in that sector.
For a conditioned group `G_u` with parity bit `x_u` and a target group
`G_v`, let `S = G_u ∩ G_v` and `C = G_u \ S`. The independent raw
mechanisms on `S` and `C` give two nonnegative masses.

```text
m_even = Pr(parity(S) = 0) Pr(parity(C) = x_u)
m_odd  = Pr(parity(S) = 1) Pr(parity(C) = x_u xor 1)
Pr(parity(S) = 1 | parity(G_u) = x_u) = m_odd / (m_even + m_odd)
```

The parity priors for shared groups and their complements are computed from
the raw fault IDs. Prefix and suffix XOR aggregation form the complement
from disjoint groups, including any raw mechanisms exclusive to the
conditioned sector. An empty intersection has even parity. The algorithm
combines the conditional intersection parities by XOR and includes the
unconditioned parity of target-only mechanisms. Different conditioned groups
are independent under the fixed per-group constraints. The calculation uses
the same construction in either direction. [Conditional derivation](../ALGORITHM.md#5-conditional-xz-prior)

Every conditioned group is checked for a zero-mass parity event, including
groups that share no raw mechanism with the target. This check avoids
multiplying the probabilities of the whole conditioning vector. A physically
impossible hypothesis yields an infeasible context with zero matching calls.
The model compiler verifies the source-incidence structure used by this
factorization. [Conditional prior implementation](../../cpp/correlation/conditional_prior.cc)

## Finite representation and matching score

Both masses are formed directly from minority probabilities and complement
bits. Normalization stores the less likely mass divided by the sum, with a
separate bit indicating that odd parity is more likely. The intersection
products, normalization and XOR composition use `long double` until the
final minority is converted to `double`. A positive mass below the
intermediate range, or a positive final minority that rounds to zero,
raises an underflow error. A near-certain prior can display probability
one while its stored minority stays positive and its log odds remain
finite. A genuine deterministic parity has zero minority.

The conditional marginals are exact for the stated model up to numerical
representation. The matching graphs use these marginals as independent CSS
Bernoulli priors. For example, two independent raw mechanisms at prior
`1/8` that share one conditioned source and have distinct target sources
are anticorrelated given odd parity in that conditioned source. Each
target marginal is `1/2` and exactly one target bit is set in every
compatible raw configuration. The matching surrogate can propose target
supports outside that joint conditional distribution.

Each Stage 1 edge receives the XOR parity prior over its existing CSS
source group under the independent-marginal surrogate. Each Stage 2 edge
uses its own conditional CSS prior. The native graph first removes fixed
edges and applies the parity of fixed ones to the syndrome. Integerization
uses the signed stochastic weights on a shared graph scale, where small
nonzero weights can round to zero. Negative integer weights select a
graph-specific parity offset before matching on the residual magnitudes.
Support reconstruction restores the fixed and offset choices and evaluates
the original signed objective of the returned correction. The
`css_conditional` score ranks target candidates
by their finite conditional CSS log-odds sum. Forced bits contribute zero
to that normalized score. [Native integer objective](0002-native-matching.md), [fixed-prior convention](0004-baseline-selection.md)

## Candidate generation and context ownership

`opposite-parity/v1` identifies the conditional weight scheme. A context
binds the compiled model hash, direction and exact conditioning support.
The native generator creates a fresh target-sector workspace for each
context. It reuses the model's immutable color topology, row maps and
source IDs, and creates one residual matcher for each stage and color.
The signed and fixed offsets belong to those matchers. This gives both
stages the same immutable prior context, with independent workspaces when
the conditioning hypothesis changes.

The generator runs the ordinary three-color attempts without introducing
Stage 1 perturbations. Supplied seed supports are rescored against the
target syndrome and conditional priors. A missing fixed-one source, a
selected fixed-zero source, or a syndrome mismatch makes that seed
ineligible. Source indices must be sorted, unique and in range. Seed
observables and scores are recomputed from the source support. A rescored
seed retains its generation provenance and its diagnostic lift weight is
`None`.

The initial target beam is the union of feasible ordinary attempts and
rescored seeds, ranked and deduplicated by the standard support policy in
this context. Conditional relift retains parents and uses the same Stage 2
solvers, with a fresh cache scoped to this context and target syndrome.
A CSS source masked for a color by `lee_compatible` keeps that mask across
prior updates.
The call ceiling per context is `6 + 3 B K_c` for beam width `B` and
conditional relift depth `K_c`. Returned candidates stay associated with
the conditioning support they used. [Beam and cache contract](0006-cross-color-relift.md)

The extension's `_ConditionalPriorEngine` and `_conditional_candidates`
interfaces expose these operators for verification. The public batch
decoder retains its existing base-prior options. Global pair scoring and
selection are defined separately. [Pair search contract](../ALGORITHM.md#6-pair-search-and-global-reconstruction)

## Historical source comparison

The AKTKN `color-code-stim` fork's `GlobalDemProjection` landed at
`65ef2ad7514a3d67f5f286ef02a3abd5824cad97`. At
`7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7`, it retains original raw
source IDs and independently XOR-aggregates supplied mechanism
probabilities in the X/Z groups. Its optional negative-log encoding
from `bd2ed2adc3eaf333b1c10803737a32f4c2da843c` maps the projected
probability `p` to `p/(1+p)` for BP-driven matching costs.
[Introducing commit](https://github.com/AKTKN/color-code-stim/commit/65ef2ad7514a3d67f5f286ef02a3abd5824cad97), [pinned BP projection](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/dem_utils/global_dem.py#L20-L96), [negative-log change](https://github.com/AKTKN/color-code-stim/commit/bd2ed2adc3eaf333b1c10803737a32f4c2da843c).

The old color-guided operator uses a different conditioning event. At
`57a61556c3f555a045eeadf4bcc200e36219abb7` it takes the maximum
of each stage edge's base prior and the priors from conditioning on one
selected guide source at a time, then clips the result. At
`7a1eff063eaf39196399ce5e9a79824b43bd29b8` it sets selected X/Z DEM
source probabilities to `1−epsilon` and rebuilds the decomposition. The
`7eef18bc` implementation uses the `q^(1/b)` guide rule, updates only
Stage 1, and keeps Stage 2 on the base prior. Its source guides are a
Boolean union of selected baseline corrections. The new operator takes
the entire opposite CSS parity vector as evidence.
[Original guide rule](https://github.com/AKTKN/color-code-stim/blob/57a61556c3f555a045eeadf4bcc200e36219abb7/src/color_code_stim/decoders/color_correlated_decoding.py#L46-L102), [fixed-source rule](https://github.com/AKTKN/color-code-stim/blob/7a1eff063eaf39196399ce5e9a79824b43bd29b8/src/color_code_stim/decoders/color_correlated_decoding.py#L64-L113), [power-guide reweighter](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/color_correlated_decoding.py#L177-L238), [fixed Stage 2 call](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/concat_matching_decoder.py#L569-L608).

## Focused checks

An exact rational scratch check enumerated all 128 raw states in each of
36 seven-fault models, using seed 12289, both directions and all eight
conditioning vectors per direction. It found 362 feasible and 214 infeasible
contexts and matched all 1,086 feasible target marginals. It also checked
two minimum-binary64-subnormal faults whose even-conditioned minority
rounds to zero in binary64, and the same contribution XORed with an
independent positive minority that makes the final probability representable.

A native GNU 11.4 C++20 release check exercised marginal probabilities
`7/10` and `1/22` on different hypotheses of one graph. The conditional
winner changed support and observable parity. A signed `log(3/7)` term,
fixed-one and fixed-zero constraints, seed rescoring, exact cache hits, and
replay under the same hypothesis were checked. The versioned validation
fixtures separately check exhaustive raw enumeration and conditional target
matching. [Independent Python tests](../../tests/python/test_conditional.py), [native tests](../../tests/cpp/test_conditional.cc).
