# Phase 07 · Raw fault reconstruction and complete search

The standalone decoder now runs the approved full policy by default. It ranks retained X/Z pairs by the original raw log-odds of their reconstructed fault support and returns the corresponding observable parity. The private matching backend minimizes its signed integer objective over the supported incidence graph. [Global score, quantization and search policy](../decisions/0008-joint-search.md)

## Inputs and artifacts

- Base `d5898f41d24ed8749722152e5c8c16209bcdc001` on clean public `main`. The private solver is the pinned PyMatching 2.4.0 core plus the wrapped-radius patch. The source review found historical scores in the projected CSS domain. [Native solver decision](../decisions/0002-native-matching.md), [source inventory](../SOURCES.md)
- Python 3.12.16 from Conda `qec-decoder-sim`, Stim 1.16.0, NumPy 2.5.5, GCC 11.4.0 and CMake 4.5.1 on Linux x86-64. The final incremental wheel and native builds used three and two jobs respectively.
- Installed wheel SHA-256 `40785592a70a1c69bbca9911762955829ef5b6b7034e765a0618e1975ca4b1c0`. Installed extension SHA-256 `f4dc4bfe6a1e4fa561b9c6ceea852b496a8260e86b4af8111476b154b7ab5147`. The package and extension imported from the wheel environment in a separate working directory with `PYTHONPATH` unset.

## Acceptance on 2026-12-04 JST

Two native authors owned the raw scorer and joint policy respectively. An independent tester enumerated raw allocations and checked the recovered support, then compared search frontiers with a separate policy oracle using Phase 06 conditional operators. The coordinator integrated the native decoder and Python API and reran the circuit and installed suites.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>`, offline install, `pip check` | Built and imported the native wheel | 0 |
| Installed Python and integration | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python <checkout>/tests/integration` with pinned Lee paths | 154 passed, 0 skipped, 0 failed. Independent Phase 07 run passed all 21 tests | 0 |
| Native Release and sanitizer | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 7 passed in each build, 0 skipped, 0 failed | 0 |
| Native supplemental exhaustive scorer | 200 tiny seeded models (671840) and 3,232 allowed raw allocations | 12,476 pairs checked, 2,391 feasible reconstructions, 818 fixed ID inclusions. Same results in Release and ASan/UBSan | 0 |
| Joint policy supplemental oracle | Tiny incidence models and a progressive two-direction example | Correct initial Cartesian pruning and cache calls, explicit empty initial beam, valid early stopping, and the second direction conditions on the updated first-direction beam | 0 |

A quantized parallel-edge tie selects the first raw ID even when the second edge has a slightly lower floating log-odds. The reported score is recomputed on the selected original raw IDs. A separate tiny fixture demonstrates a changed observable from global rescoring alone while holding initial candidate generation fixed. In the independent progressive fixture, a complete sweep reduced the initial best cost from 7.3620845917414 to 6.053900164247594. It evaluated seven unique pairs, three of which were infeasible, and served seven cache hits. Legacy Lee comparison tests explicitly request `css_base` with one member and zero relift depth.

## Paired circuit smoke

Used the offline catalog's pinned Lee tri-optimal recipe for distances 3, 5 and 7, rounds equal to distance, physical probability 0.001, and both memory bases. At each point, shared the same 32 raw DEM rows sampled with Stim seed 5601 and shot IDs 4500–4531 across CSS baseline, the same initial search with global rescoring alone, and the full default. Each mode returned 192 predictions with zero logical errors. The three modes agreed on every row in this probe.

| Distance | Memory | Rows | Full global score calls | Full score cache hits | Full conditional contexts |
|---:|:---:|---:|---:|---:|---:|
| 3 | X | 32 | 76 | 86 | 70 |
| 3 | Z | 32 | 33 | 66 | 65 |
| 5 | X | 32 | 38 | 73 | 69 |
| 5 | Z | 32 | 46 | 83 | 73 |
| 7 | X | 32 | 187 | 167 | 98 |
| 7 | Z | 32 | 134 | 176 | 109 |

Recompute checks reproduced the full raw detector syndrome, projected X/Z supports, original observable order and raw score on all retained pairs. The full configuration retained 433 candidates across the 192 rows, made 514 raw score calls, resolved 651 pair lookups from the shot-local cache and used 484 conditional contexts. It made 15,276 total Stage 1 calls, 15,915 total Stage 2 calls and 537 Stage 2 calls specifically from conditional relift. All full pairs presented to the raw solver were feasible on this grid. Reversed batch calls reproduced the original rows after reordering. The synthetic oracles exercise the failure and changed-winner paths.

The independent paired probe used 16 additional rows for each distance-3 memory basis and Stim seed 67132. It observed one CSS error and zero full-mode errors for X memory, and zero errors for both modes for Z memory. All 32 full-mode reconstructions reproduced the raw syndrome and observable parity. These samples measure smoke behavior at their recorded seeds.
