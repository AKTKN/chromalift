# Phase 06 · Opposite-sector conditional priors

The native prior engine derives each target CSS marginal from its raw fault intersections with the full opposite-sector support. Candidate generation uses the resulting independent marginal model for all three restrictions and lifts, rescoring retained seeds and reusing one context for every relift. [Conditional model and historical sources](../decisions/0007-conditional-priors.md)

## Inputs and artifacts

- Base `d7db97a5410dfe12d9a786b6feabed05e5c7956d` on clean public `main`. The historical projection and reweighting were inspected at color-code-stim `7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7`. [Source inventory](../SOURCES.md)
- Python 3.12.16 from Conda `qec-decoder-sim`, Stim 1.16.0, NumPy 2.5.5, GCC 11.4.0 and CMake 4.5.1 on Linux x86-64. Wheel and native builds used four and two jobs respectively.
- Installed wheel SHA-256 `7fac41294c17915a8ce40fb51c55dabd5d35d1fd3c754fdb79b0008179b54e3b`. Installed extension SHA-256 `1ae67c0ca8459a65e4c3c6ba56b2bc6a796f0f56bdd5b1242a51452ce6a9508e`. Checks ran from an artifact directory with `PYTHONPATH` unset and verified the installed import paths.

## Acceptance on 2026-12-04 JST

Two native authors implemented the prior and candidate operators. The independent tester enumerated raw fault states with exact rational arithmetic and checked a separate native fixture. The coordinator integrated both operators, inspected the prior and graph changes, and ran the installed and circuit tests. The private operator diagnostics identify the conditioning basis, exact support, model and prior scheme.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>`, offline install, `pip check` | Built and imported the native wheel | 0 |
| Installed Python and integration | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python <checkout>/tests/integration` with pinned Lee paths | 133 passed, 0 skipped, 0 failed. The independent conditional run also passed all 14 tests | 0 |
| Native Release and sanitizer | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 6 passed in each build, 0 skipped, 0 failed | 0 |
| Exact rational oracle | All 24 opposite-support hypotheses of an 11-fault model in X and Z | 12 feasible and 12 impossible as independently enumerated. Rare and dependent distributions also checked | 0 |
| Conditional match/replay | Forced parallel choices and negative log odds, seed rescoring, fresh graphs and repeated contexts | Supports, finite scores, observable parities and context identities agree | 0 |
| Independent stress enumeration | 64 tiny models and 323 raw faults with seed 81193 | All 630 hypotheses match, including 107 impossible contexts | 0 |
| Native supplemental oracle | 240 seeded tiny models, 29,018 enumerated raw outcomes | 3,917 contexts, 2,488 feasible. 7,707 marginal comparisons in Release and ASan/UBSan | 0 |

The marginal fixtures include deterministic zero and one, exactly one half, signed finite log odds, target-free conditioned groups, and a feasible conjunction whose probability would underflow binary64. The numeric limit fixture checks explicit rejection when a final nonzero marginal falls below the supported representable range.

## Real circuit operator smoke

Loaded the pinned tri-optimal Lee recipe from the offline catalog for distances 3, 5 and 7, rounds equal to distance, physical probability 0.001, and both memory bases. Sampled 16 raw DEM rows per point with Stim seed 5601. For each of 96 rows, conditioned in both directions on the selected base support and seeded the target beam with that target's feasible ordinary color candidates. Used beam width 4, conditional relift depth 2 and early stopping.

| Distance | Memory | Contexts | Retained candidates | New lifts | Cache hits | Seconds |
|---:|:---:|---:|---:|---:|---:|---:|
| 3 | X | 32 | 32 | 0 | 96 | 0.016 |
| 3 | Z | 32 | 32 | 0 | 96 | 0.016 |
| 5 | X | 32 | 32 | 0 | 96 | 0.150 |
| 5 | Z | 32 | 38 | 10 | 110 | 0.134 |
| 7 | X | 32 | 33 | 2 | 97 | 0.400 |
| 7 | Z | 32 | 33 | 2 | 97 | 0.367 |

All 192 contexts were feasible and returned nonempty beams. Independent recomputation verified all 200 candidate syndromes, observable parities, costs and context identities. There were 576 Stage 1 calls, 590 Stage 2 calls and 592 relift cache hits. This circuit probe generated neither signed nor deterministic conditioned marginals, which the exact tiny fixtures cover. Timings include the diagnostic and recomputation overhead. The gate exercises conditional operators before joint pair selection.
