# Verification and benchmark contract

## Independent correctness oracles

Tests must not generate their expected answers using the production decoder. Use exhaustive enumeration of tiny independent Bernoulli models, GF(2) matrix identities evaluated by a separate simple implementation, exact tiny binary optimization and pinned upstream Lee/PyMatching reference outputs. Test seeds and configurations are fixed and recorded. Include fixtures whose minimum-weight correction is non-unique; verify objective and syndrome, compare exact supports when optimum/tie policy is unique. Never change comparison tolerances after seeing failures without a documented mathematical/quantization reason. Tests should exercise failures, not only happy paths.

| Area | Required checks |
|---|---|
| Catalog | annotation-only transformation, physical circuit/DEM equality, paired samples, old recipe IDs, metadata and full view |
| Raw DEM | repeats/shifts, separators in one fault, detector/observable order, duplicate support, empty/observable-only columns, p=0,0.5,1, bad metadata, invalid input |
| Projection | H0=Hcss Q, O0=Ocss Q, parity marginal enumeration, Q column-degree constraint, opposite-sector labels and provenance |
| Stage graphs | boundary and bulk graphlike mappings; sparse parity identities, restricted-domain mask, parallel/source identity, unsupported input rejection |
| Native backend | exhaustive tiny min T-join, edge reconstruction, signed/deterministic offsets, integerization, dynamic/fresh equality, repeated reset, two modules import in both orders |
| Baseline | all 3 colors, source-domain score, matched reference DEM/decomposition; valid corrections, objective and tie/observable audit; one-sector/empty syndrome handling |
| Perturbation | M=1/alpha=0, RNG law, independent color streams, unperturbed Stage 2, explicit shot IDs and reordered split batch, no weight leakage, no graph rebuild per solve |
| Relift | project valid e, exact conditional fiber on small problem, syndrome preservation, dedup by full support, parent retention, equal-score path exploration, context cache separation, early stop |
| Conditional | exact marginal enumeration for multiple shared/disjoint fault groups, impossible conditions, negative weights, signed graph objective, context update vs full rebuild |
| Global score | exhaustive min over Qf=e, infeasible pairs, raw support/objective/observable validation, quantization distinction, parallel/singleton/zero support, signed cases |
| Full policy | deterministic ordering, parent beam retention, budgets/counters, correct context pairing, no invalid predictions, all ablations, global versus legacy CSS selection distinguished |
| Integration | full/raw view, adapter vs standalone, output shape/binary validation, provenance/descriptor, RNG resume/batch/worker invariance, workspace cap, paired sample identity |

For the previous d=5 weight 4 -> 4 -> 3 relift example, search local saved evidence/fixture and reconstruct the precise circuit, syndrome, weights, objective and color sequence. If found, add as a regression with source SHA and actual support. Do not invent a fixture or force every search policy to generate the same sequence if its beam differs. If unavailable, use a newly enumerated, explicitly labeled tiny example demonstrating nontrivial repeated relift and report that the previous example could not be reproduced from available records.

## Validation stages

- Unit native tests (C++ test framework compatible with dependencies) and Python binding/API tests (pytest or existing verified runner). Add separate algebra/oracle tests, not only integration LER.
- Pinned regression fixtures for reference baseline, native same-law perturbation and prior experiment cases. Match exact raw/sector DEM, geometry, prior law, output domain, tie policy and parameter values. The legacy implementation may differ in priors/decomposition; diagnose rather than conflate. Where identical inputs cannot be obtained, explicitly report non-equivalence and run independent tests on comparable configurations.
- Sanitizers (ASan/UBSan or available platform equivalents) on native unit tests where supported; repeat dynamic weight update and solver reuse; check for leaks/data races if parallelism added. Release build also tested. No required test skip hidden.
- Clean installation/wheel import in isolated env, with standard PyMatching/Chromobius coexistence. If network/restricted tools prevent setup, record blocker.
- Reproducible small paired circuit-level smoke and timing; use qec-decoder-sim for campaigns and common samples. Do not rely on LER equality alone for correctness. Do not submit PBS jobs or large Monte Carlo runs.

## Initial bounded benchmark plan (Phase 09)

Primary circuit: normalized Lee `tri_optimal` triangular memory, full detectors, raw DEM, uniform circuit noise p=0.001, rounds=d, d=3,5,7 (9/13/17 optional only within local budget). Both X and Z memory supported; include at least one X and Z point and representative p=0.0005 if available. Catalog superdense and middle-out: bounded cross-circuit smoke only for actually validated supported domains; report structural rejection where applicable. Use same exact sampled detector/observable rows across modes and report actual n, failure count and validity count; small sample LER is only smoke evidence, not a threshold/scaling claim. If using confidence intervals, record method and denominators (e.g. Wilson 95%).

Compare ordinary Lee-compatible cMWPM (legacy CSS score), same candidate generation + global rescoring, perturbed cMWPM, relift, ensemble relift, correlated and full policy. Also compare old reference/native same-law when available with pinned revision, identical DEM and candidate generation weights. Standard PyMatching / Chromobius / Tesseract can be comparator only through evaluator if installed and applicable, not a production fallback. Record unsupported results rather than forcing one family of decoders to consume a different model without disclosure.

Measure constructor and first decode separately from steady-state, warmed release build. Include latency (median/p95/p99 when adequate sample size; report sample count and uncertainty), mean ns/us/ms per shot, throughput, memory estimate and peak if measured, actual Stage 1/2 and reconstruction calls, unique supports, cache hits, conditional contexts, infeasible pairs. Report CPU, cores/threads, compiler, flags, package and dependency versions, batch sizes (at least 1 and a bounded batch), warmup, repeats, seed and timing boundary (exclude sample generation and serialization for native decode timing; end-to-end separate). Limit CPU/time by actual environment; start with 1000 or fewer paired smoke shots per point, reduce explicitly for expensive configurations, then increase only if affordable. Do not extrapolate performance claims to cluster workloads. Save compact structured CSV/JSON plus exact reproduction commands, not bulky per-shot trajectories. Compare optimizations before/after on identical input/configuration and ensure bitwise or scientifically justified objective/observable equivalence. Never optimize based on evaluator truth.
