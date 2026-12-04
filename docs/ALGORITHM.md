# Decoder algorithm and mathematical contracts

This document fixes the scientific meaning of the production algorithm. Reference behaviors that depend on specific upstream commits (including stage-1 perturbation's precise random law, boundary constructions and tie-breaking) are to be verified during the indicated phases, not reconstructed from memory. All matrices and vector identities involving parities are over GF(2). Log-odds and scores are real or explicitly identified quantized weights.

## 1. Raw DEM and CSS projection

For a flattened raw Stim DEM with independent Bernoulli fault variables `f_a`, retain the matrices and priors

```
H0 : m x n0 detector incidence
O0 : k x n0 observable incidence
p0 : n0 independent fault probabilities
s = H0 f,   ell = O0 f
w0[a] = log((1-p0[a])/p0[a])
```

The raw domain is not an arbitrary circuit Pauli fault domain: its variables are the independent mechanisms represented by the actual input DEM (including any approximation flags recorded by its producer). Keep source ordering, multiplicity, detector and observable IDs, and model hash. A separator `^` inside a single Stim error instruction indicates suggested decomposition, not independent Bernoulli faults; XOR its targets for the raw column. Flatten repeat/shift instructions correctly; retain source provenance and declared dimensions, including unused detectors/observables. Validate priors and dimensions. No arbitrary merging in raw reconstruction; `merge_policy=none` for simulator ingestion.

Use sector labels X and Z for **detector/stabilizer measurement basis**, not Pauli error type. Chromobius fourth detector coordinate is 0/1/2 for red/green/blue X and 3/4/5 for red/green/blue Z. Explicitly record observable sector assignment in the compiler; e.g. a logical-Z observable flip is aligned with the Z-measurement sector, not the Pauli-Z error label. Determine from verified circuit/catalog metadata or a validated explicit argument; a bare DEM may not determine the sector of an observable-only error. Never infer it from detector support alone when ambiguous. Reject unknown or unsupported annotations (including -1/ignored or Y until explicit support exists). Preserve the physical detector and observable output ordering.

Build the projected variable domains by canonical sector-specific detector AND observable support. For each raw fault column, split its contributions into X and Z sector supports, map each nonempty sector component to a projected variable, retain the sparse map `Q = [Q_X; Q_Z]` and inverse adjacency. Represent an observable-only component even if its detector support is empty. A completely trivial component has no projected variable; track the corresponding raw fault if needed for scoring and deterministic offsets. Then

```
e = (x,z) = Q f
H0 = Hcss Q,     O0 = Ocss Q
Hcss = block diagonal of H_X and H_Z (with row permutations)
q_i = (1 - product_{a:Q[i,a]=1}(1-2*p0[a])) / 2
w_i = log((1-q_i)/q_i)
```

`q_i` is an exact marginal under the raw DEM model. Treating the two sectors independently discards cross-sector correlations, which are later used by conditional generation. In the supported construction, each column of Q contains at most one X and at most one Z entry; hence distinct variables in one sector have disjoint raw fault groups and are mutually independent. Check this property, rather than assuming it. Verify both identities including observable-only faults and all originally declared observables. Reconstruct and verify any returned `f` and its score independently. No unspecified clipping of base priors: handle p=0/1 as deterministic bits and record the objective offset; unsupported nonfinite/negative cases must fail explicitly until implemented. Use numerically stable parity probability products/log odds (especially near 0 and 1); clipping, if needed for perturbation law, is explicit and versioned.

## 2. Color decomposition and ordinary concatenated matching

For sector sigma and color c in {r,g,b}, construct the Lee-style restriction/concatenation graphs, using the pinned reference implementation and paper for the precise boundary and decomposition rules. Let `D_c` select the detectors of color c, and `A_c` project a CSS-domain correction to the parity vector of Stage 1 restriction edges. Let `H1_c` be the incidence matrix of the Stage 1 graph and `H2_c` that of the Stage 2 lifting graph, with a source-to-lift-edge mapping `P_c`. A convenient row convention is:

```
H1_c A_c = (I-D_c) H_sigma
H2_c P_c = [D_c H_sigma; A_c]
```

These identities are expressed in aligned row spaces; if the reference deletes rows or uses permutation/injection maps, record the precise equivalent identity with those maps. The second identity applies on the supported source domain; preserve a reverse map from stage-2 edge IDs to actual CSS correction variables and prove the recovered candidate satisfies the original syndrome. Every effective restriction edge must have valid graphlike incidence (at most two non-boundary endpoints), or an explicitly validated decomposition. Record real/virtual boundary endpoints, empty supports, parallel edges, mechanism and observable provenance. Do not force a general hyperedge to be graphlike by discarding detectors or treating split pieces as independent raw faults.

If a Lee-compatible policy drops non-edge-like mechanisms, record the precise mask and excluded probabilities, restrict relift to the domain where the identities hold, and validate all returned corrections against the *full* input syndrome. Keep the full raw model intact. Strict unsupported-input rejection is preferable to silent deletion; a compatibility mode may be necessary for exact upstream reproduction, and must be named and scientifically identified. A syndrome unsolvable on the restricted domain is an explicit no-candidate/unsupported outcome, never a fabricated all-zero correction.

For each color, first solve restriction syndrome `(I-D_c)s_sigma` with Stage 1 edge weights induced by the sector priors. If `y_c` is the parity support of the selected restriction edges, solve Stage 2 with syndrome `[D_c s_sigma; y_c]` under the appropriate sector weights, then map the result to CSS domain. This is the standard two-stage cMWPM candidate. Run all three colors and rank the valid candidates using the same base CSS-domain score

```
W_sigma(e_sigma; q) = sum_i e_sigma[i] * log((1-q_i)/q_i).
```

Stage 1 restriction edge probabilities are parity marginals over the source groups (when disjoint/valid); weights must be computed according to verified decomposition, not by naively summing probabilities. Stage 2 must have a consistent candidate reconstruction and objective; parallel edges and grouping require explicit rules. Do not confuse parity marginal aggregation with minimum raw-fault configuration scoring. If multiple graph edges have identical endpoints but different observable/source identities, preserve alternatives or use a documented minimum-weight edge representative only for the specific unconstrained MWE subproblem, with a deterministic tie rule and reversible source ID. Never destroy raw or CSS provenance. Every generated sector candidate must satisfy `H_sigma e_sigma=s_sigma` and its observable prediction must equal `O_sigma e_sigma`.

## 3. Native Stage 1 perturbation

`M = ensemble_size` includes the unperturbed member 0. For each sector, color, shot and member independently perturb the **already decomposed Stage 1 edge probabilities**, not the global raw DEM and not one shared CSS vector. Use the pinned native Stage 1 law; the intended probability-scale perturbation is `q_edge' = clip(q_edge*(1+alpha*xi), eps, 1-eps)` with `xi` uniform on [-1,1]. Confirm exact clipping/endpoints, per-edge ordering, probability-to-weight conversion, integerization, RNG scheme, and whether the pinned native law differs before finalizing implementation. Preserve the law and tests for the chosen reference, rather than silently switching to the older common CSS-DEM perturbation in Prompt 03 of the reference repo. Base deterministic faults are not turned into stochastic faults by numerical clipping. If the existing native implementation excludes a signed/deterministic weight case, implement a correct extension and test it separately, or reject that domain explicitly.

```
for sigma in X,Z:
  for c in r,g,b:
    for j in 0..M-1:
      y = stage1(sigma,c,s_sigma,weights(j,shot_id,c,sigma))
      e = stage2(sigma,c,s_sigma,y,base_weights)
      add valid e to initial sector candidate pool
```

Stage 2 is unperturbed (always the original/current conditional weight context). The initial unpruned pool has at most 3M candidates and uses at most 6M solver calls per sector before caching/zero-work shortcuts. Generation weights are diagnostic only. Rank under common unperturbed CSS weights. `M=1` reproduces ordinary generation; `alpha=0` reproduces the same candidate(s) and deterministic baseline tie behavior. Exact same syndrome, global shot ID, seed, RNG version, model and config => identical candidates independent of process, batch ordering, partition and execution order. Seed using stable integer encodings and a versioned hash/counter scheme; never use process-dependent Python hash or mutable shot cursor. `DecodeContext` carries the simulator's actual IDs. Standalone calls accept explicit shot IDs; documented default row IDs 0..B-1 are local only and do not promise split-batch equivalence without IDs. Seed derivation includes sample-set/stream identity where applicable and is saved in metadata.

Reuse graph topology, update only mutable edge weights and associated search graph weight slots, reset solver state between calls, and restore or explicitly set the correct weight context. Verify dynamic reweighting against fresh construction under identical weights, not just aggregate LER. Baseline and same-law reference are different from the older full-DEM perturbation law.

## 4. Iterative cross-color relift

For a valid parent CSS correction e in sector sigma, for target color c, compute `y=A_c e` in the full compatible source domain. Solve Stage 2 only under the **same** active prior context:

```
R_{sigma,c}(e; w) = lift(s_sigma, A_c e; w)
B_{t+1} = TopB_w( unique(B_t union { R_c(e;w) for e in B_t, c=r,g,b }) )
```

`TopB` sorts by the common score and deterministic tie rule. Include parent candidates. Use the full correction support for deduplication (not logical class or score alone). A different correction with the same logical class can generate different projections. Expand same-color projections too if not previously solved under this context; cache removes redundant solves. Under exact Stage 2 minimization, with e feasible in that fiber and consistent score domain, `W(R_c(e)) <= W(e)`; with quantization this statement is about the matched integer objective. Parent inclusion guarantees non-increasing beam minimum under the actual ranking score even if a quantized solver returns a slightly worse candidate. Do not assert global optimum or all-logical-class coverage. Relift preserves syndrome by the identities in Section 2; verify explicitly.

Use at most K expansion layers in the initial sector, K_c inside a conditional context. Early stop when beam is unchanged and all its expansion keys are already resolved, or no new expandable state exists. Equal-weight but different supports remain eligible if retained by the tie rule. Do not terminate solely because best score did not strictly improve. Cache is shot-local with key `(sector, color, target_stage2_syndrome_or_projection, weight_context_id)`; equal syndrome in different shots/contexts is not implicitly reusable. If budget stops a search, record counters. Include actual cache hits and matching calls in metadata. Before cache, initial sector solve calls <= 6M + 3BK.

## 5. Conditional X/Z prior

When Q has at most one X and one Z incidence per column, conditioning on the entire opposite-sector correction fixes disjoint raw-fault parity groups. For X context x, each X variable u has incident independent raw fault set G_u with parity x_u. For a target Z variable v let S_{uv}=G_u intersect G_v, with product `a_uv = product_{j in S}(1-2p_j)` and `b_uv = product_{j in G_u\\S}(1-2p_j)`. Then

```
E[(-1)^(XOR_{j in S} f_j) | XOR_{j in G_u} f_j=x_u]
    = (a_uv + (-1)^x_u b_uv) / (1 + (-1)^x_u a_uv b_uv).
```

Derive from indicator `(1+(-1)^(parity+x_u))/2`. Empty intersection contributes 1. Multiply these conditional parity expectations across independent X groups and multiply by the unconditioned parity expectation of Z-only faults in G_v. The conditional Z marginal equals `(1-product)/2`. Reverse X|Z analogously. Handle empty/zero-probability conditioning events explicitly; impossible contexts are infeasible. Test against exhaustive enumeration, including p near 0, p=0.5, deterministic p=0/1, zero denominator, multiple shared faults and multiple groups. Use stable zero-factor and cancellation handling (do not divide product by a potentially zero factor). Reject Q outside the supported structure instead of presenting this factorization as general.

Conditional marginals are exact in this domain. Using their product as a matching model is an approximation: different Z variables may become dependent when conditioned on X. Recompute the Stage 1 induced marginal weights and Stage 2 CSS weights for the conditional context. Prefer adjacency-based updates when the context changes by sparse XOR; first verify full recomputation, then optimize. Each fixed context has a distinct identity derived from base model, direction, opposite-sector support, and scoring/weight scheme. Conditional matching generates candidates; final global scoring still uses p0, not the conditional weights.

Conditional probabilities can exceed 1/2. A signed log-odds weight cannot be silently truncated to zero. For a binary graph problem with negative weights, choose deterministic offset vector b with b_i=1 where w_i<0, substitute e=b xor g, solve shifted syndrome s xor H b with weights |w_i|, recover e, and add constant sum_i w_i b_i to cost. Fix/remove p=0 or p=1 variables with parity and score bookkeeping. Validate against exhaustive binary optimization; include boundaries, parallel edges, zero weight and restored contexts. Apply a consistent transformation to each graph/fault domain; do not use CSS offset as a substitute for a graph-specific offset if aggregation changes it.

## 6. Pair search and global reconstruction

Define feasible raw reconstruction and final score for a CSS pair e=(x,z):

```
J(e) = min_{f: Q f = e} w0^T f,   J(e)=+infinity if infeasible.
ell = O0 f = Ocss e
```

Since Q is an incidence matrix when columns have at most two entries, the constrained problem is a minimum-weight T-join / boundary matching problem on projected-variable nodes: a raw mechanism with two entries is an edge between X and Z nodes; a singleton connects to a boundary; zero-support mechanisms are independent constants/deterministic choices. Use the isolated sparse-blossom backend, return the raw support, validate Qf=e and H0f=s, recompute w0^T f in original fault order. Exactness follows for the graph-structured MWE problem with exactly represented weights, not for arbitrary Q nor for logical-class probability summation. PyMatching quantizes floating weights internally; audit the pinned conversion, expose the weight convention in the implementation fingerprint, test the integer-objective optimum and independently recompute the floating raw log-odds. If quantization changes the true floating optimum, report the distinction (or use a justified exact representation); do not claim exact real-weight minimization without evidence. Retain parallel raw mechanism IDs (signed/deterministic offsets handled first, reversible min representative permitted when algebraically exact for this T-join). If no feasible pair exists, return a typed failure, not a fake logical prediction.

The following bounded search policy is the initial specification for Phase 07; it makes previously implicit pair retention/conditioning choices reproducible:

1. Run Sections 3-4 separately under base weights. Retain up to B distinct candidates in each sector. For an absent sector use the unique empty correction if the model allows it; do not introduce fictitious observables.
2. Form the Cartesian product of the two retained beams (at most B^2 pairs), evaluate distinct pairs under J, discard infeasible pairs explicitly, and retain up to B distinct feasible pairs in a joint beam. Keep initial sector beams for subsequent candidate generation. If there is no feasible pair, Phase 07 must document and test a bounded recovery policy or report a typed failure; no invented global decoder fallback. Track number of score calls and infeasible pairs.
3. For each of R sweeps, perform Z|X then X|Z in that order. Select up to B_c distinct opposite-sector hypotheses in joint-beam score order (deterministic ties). For each hypothesis, compute conditional weights, run ordinary 3-color cMWPM for the target sector (at most 6 matching calls; **no additional perturbation** in this first conditional policy), then union valid target seed candidates from existing pairs of this context and optionally the retained initial target sector beam, rescored under this fixed conditional prior. Retain up to B candidates and apply K_c cross-color relift layers. A seed not representable under a deterministic conditional constraint is infeasible, not eligible. Each generated candidate forms a pair with exactly the opposite hypothesis used in its conditioning. Do not pair it with a different conditioning hypothesis by accident. The contract chooses to include the initial target beam as additional seeds; implement this deterministically and record it in the policy version.
4. Union all valid generated pairs with the parent joint beam, deduplicate by (x,z), evaluate J using the original raw model, prune to B using deterministic global score. The next direction uses the updated beam. Cache J by full pair and model identity within the shot. Never compare conditional scores from different contexts as if they were globally normalized scores. Keep context-specific target beams separate from the joint beam.
5. Return the best joint candidate by J. Stop after R full sweeps, or earlier only when a full sweep yields an unchanged beam and no newly expandable context/state under the deterministic policy (not merely equal minimum weight). Return ell in original observable ID order and optional correction/diagnostic metadata. Parent joint beam inclusion ensures non-increasing selected evaluated J during joint expansion.

Phase 06 implements and tests conditional priors and conditional candidate generation as independent operators. Phase 07 integrates the global scorer before enabling the full default policy. Legacy baseline generation/selection is also available as an explicitly named reference mode; see REQUIREMENTS.md.

For fixed dimensions and fixed M,B,K,R,B_c,K_c, initial matching calls per sector <= 6M+3BK. Conditional directional solve calls are bounded by `2 R B_c (6+3 B K_c)` across both directions, plus bounded J evaluations (initial <= B^2; <= B pairs per context/direction after target pruning; cache may reduce calls). Construction, projection, pruning and supported T-join scoring are polynomial in explicit graph size for fixed bounds; no guarantee of finding a global exact MWE over the full color-code search space. Record actual call counts, score calls, and memory. No unbounded exponential fallback.

## 7. Correctness, ties and scientific identity

Canonical correction IDs are sorted source supports or canonical packed GF(2) vectors with deterministic ordering. Dedup exact support; hash collision must be checked by equality. Choose a stable documented total order (score under specified domain, canonical support, then stable origin/member/color if necessary). For equal/near-equal weights, report backend integerization and tie effects; don't require identical upstream correction support if tied, but require equivalent objective and verify observable differences explicitly. Ensure an ablation only changes its named mechanism. Preserve a separate legacy CSS scoring mode for reference comparisons; global rescoring alone may improve or worsen LER. No output of logical class gap, confidence or soft-output is requested; optional debug correction and counters are not confidence metrics.
