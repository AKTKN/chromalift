# Phase 05 · Bounded cross-color relift

ChromaLift projects each retained CSS correction into each color's Stage 2 fiber, solves uncached fibers with the same prior context, and retains the highest-ranked distinct supports from children and parents. Early stopping checks the entire support frontier after a completed layer. [Projection, beam and cache decision](../decisions/0006-cross-color-relift.md)

## Inputs and artifacts

- Base `e8657318a33d2f4580935a89a75bc8be0487196f` on clean public `main`. The historical implementation was inspected at color-code-stim `7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7` and its introduction commit `0b24677a1e1293e9f7a0fcc3c7203faf515f3e05`. [Source inventory](../SOURCES.md)
- Python 3.12.16 from Conda `qec-decoder-sim`, Stim 1.16.0, NumPy 2.5.5, GCC 11.4.0 and CMake 4.5.1 on Linux x86-64. Wheel and native builds used four and two jobs respectively.
- Installed Phase 05 wheel SHA-256 `5481399b33e3132b98ef7a15094e28ed61abb6c8875e820d421df15aca31c0c1`. Extension SHA-256 `d95cb40f7ac2bc623f17ef799d2a7fe9e1b4296943742540f478614ff44ded98`. Wheel checks ran outside source trees with `PYTHONPATH` unset.

## Acceptance on 2026-12-04 JST

The two native implementation agents owned sparse projection and caching, and the separate beam controller. The independent tester constructed and enumerated tiny CSS fibers and checked traced support frontiers, and the coordinator integrated the batch path, checked the real ensemble smoke and reran the installed and sanitized suites.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>`, offline install, `pip check` | Built and imported the native wheel | 0 |
| Installed Python and integration | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python <checkout>/tests/integration` with pinned Lee paths | 119 passed, 0 skipped, 0 failed | 0 |
| Native Release and sanitizer | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 5 passed in each build, 0 skipped, 0 failed | 0 |
| Direct sparse cache oracle | Same full syndrome and projection under two prior contexts, and a separate shot | Independent fiber supports, costs and observables matched. No cross-context cache hits | 0 |
| Equal-cost unlock | New seven-detector fixture, uniform `p=1/16`, width 8, depth 2 | Minimum support sizes 4, 4 and 3. Six new lifts and nine cache hits across the two layers | 0 |

The equal-cost fixture retains a distinct four-variable correction in the first layer and uses it to find three-variable support `(0,6,9)` in the second. All weights are `log(15)` per selected variable. The fixture came from a seeded independent search and is recorded in the regression tests. The archived distance-5 example lacked a recoverable set of inputs and supports. The earlier source implements a one-pass candidate policy and the distance-5 SWIM archive records a separate experiment. [Historical search and new witness](../decisions/0006-cross-color-relift.md)

## Paired ensemble and relift smoke

Reused the exact Phase 04 six-point circuit rows and explicit shot IDs, with `M=12`, alpha 1, seed 0, `beam_width=32`, `relift_depth=2` and early stopping enabled. Across 768 rows the native generator used 55,296 Stage 1 solves and 55,296 initial Stage 2 solves. Relift added 536 Stage 2 solves and served 6,007 requests from its shot-local cache. Each point kept six Stage 1 and six Stage 2 workspaces. All final beam supports reproduced their sectors' full syndromes and observable classes on independent recomputation. Whole and reversed calls returned identical per-row traces after reordering.

| Distance | Memory | New lifts | Cache hits | Observable errors before / after |
|---:|:---:|---:|---:|---:|
| 3 | X | 7 | 815 | 0 / 0 |
| 3 | Z | 6 | 780 | 1 / 1 |
| 5 | X | 51 | 906 | 0 / 0 |
| 5 | Z | 50 | 919 | 0 / 0 |
| 7 | X | 200 | 1,255 | 0 / 0 |
| 7 | Z | 222 | 1,332 | 0 / 0 |

The selected CSS costs were equal to the seed ensemble costs at every measured row in this bounded grid. Initial and relift counters stayed within the configured per-sector call caps. The first 128-row prediction-only calls after construction took 8.31 to 124.50 milliseconds per point on this host.
