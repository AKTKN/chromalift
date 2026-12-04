# Phase 04 · Native Stage 1 perturbation

ChromaLift generates candidate restriction edges with the pinned native perturbation law, keyed to the requested seed, explicit shot ID and basis/color stream. Member 0 retains the baseline. The lift and CSS ranking use the original priors. The engine updates both matching and search weight slots in existing workspaces. [RNG, applicability and workspace decision](../decisions/0005-stage1-perturbation.md)

## Inputs and artifacts

- Base `da29d6580bd81389284d8a6797754a1f7603a14d` on clean public `main`. The random law uses the Apache-2.0 research source `40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5`. Production uses the isolated Sparse Blossom backend already installed by Phase 01. [Sources](../SOURCES.md)
- CPython 3.12.16 from Conda `qec-decoder-sim`, Stim 1.16.0, NumPy 2.5.5, stock PyMatching 2.4.0, GCC 11.4.0, CMake 4.5.1 on Linux x86-64. The wheel build used four jobs. Native test builds used two jobs each.
- Reviewed wheel SHA-256 `6f9c926cc0d8432f7f2eaf16442fcf78a425889731831129e5ee3ee51bca14cd`. Installed extension SHA-256 `c65bde7e2a7e733a968572610a11e6081c6b80a104db40e1903dc8ac235dc93d`. Test processes imported the installed wheel from outside source with `PYTHONPATH` unset.

## Acceptance on 2026-12-04 JST

The researcher verified the fork law and recorded the distinct historical-module probe. The implementer added the native RNG, weight updates and Stage 1 ensemble path. The independent tester used a separate MT19937-64 implementation, pinned expected words and fresh graph solves. The coordinator integrated config and input validation and reran all gates.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel and import | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>`, install, `pip check` | Native wheel built and imported. Dependency check passed | 0 |
| Installed Python and catalog regressions | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python <checkout>/tests/integration` with pinned Lee source and auxiliary import paths | 108 passed, 0 skipped, 0 failed | 0 |
| Native release and sanitizers | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 4 passed in each run, 0 skipped, 0 failed | 0 |
| Stochastic-law and fresh-workspace scratch oracle | Exact fork draws and independent fresh-weight solves with both coordinate bases and all three colors | 1,980 draws, 2,112 fresh solves and 192 replay/ablation checks in release and sanitizer runs | 0 |
| Standalone parameter validation | `from_dem` and direct compiled-model construction, signed/invalid priors, seed and shot ID bounds | Invalid inputs rejected before a decode. Boolean configuration inputs raise `TypeError` | 0 |

The first full run caught a recorded hex digit error in the independent known-vector fixture. The tester checked the pinned source output and corrected the literal. A direct-constructor regression also detected acceptance of Boolean configuration values. Moving shared validation into the constructor fixed the issue for both entry points. The final installed gates used the corrected fixture and wheel.

The tests verify the upper probability guard and the clipping floor, fixed-edge draw positions, distinct streams, exact baseline behavior for one member or zero perturbation, and generation against the same fixed lift objective. Diagnostics count Stage 1 solve calls and attempted Stage 2 solves separately. A retained lower-score CSS candidate can come from a nonzero member, as exercised by the independent two-sector fixture.

## Paired ensemble smoke

Stim sampled 128 rows per point at seed 5601 on the Lee tri-optimal recipe. Both memory bases used `p=0.001` and `rounds=distance`. The native configuration used `M=12`, `alpha=1`, seed 0 and explicit shot IDs `6000²` through `6127²` in ascending order. The ensemble decoded all 768 rows, retained valid lifts for all 55,296 attempts and selected a CSS score at most the member-0 value on each row. Whole-batch, partitioned and reversed predictions agreed, and reversed candidate traces agreed after restoring input order.

| Distance | Memory | Stage 1 supports different from member 0 | Baseline / ensemble observable errors | First batch time |
|---:|:---:|---:|---:|---:|
| 3 | X | 33 | 0 / 0 | 7.21 ms |
| 3 | Z | 8 | 1 / 1 | 6.80 ms |
| 5 | X | 51 | 0 / 0 | 33.80 ms |
| 5 | Z | 104 | 0 / 0 | 36.19 ms |
| 7 | X | 260 | 0 / 0 | 118.54 ms |
| 7 | Z | 321 | 0 / 0 | 115.11 ms |

Each point recorded 9,216 Stage 1 and 9,216 Stage 2 solves. The workspace counts were six Stage 1 and six Stage 2 before decoding and after all repeated and reordered calls. Timings exclude construction, sampling and diagnostics. They describe one first 128-row prediction call per setting.

## Historical binary cross-check

The separate `color_code_so` environment loaded its read-only PyMatching 2.2.dev2 research binary with scheme version 1. It matched 24,192 expected weight entries and 1,728 reference corrections and weights against fresh native graphs. This check establishes the historical reference behavior independently of the ChromaLift wheel and stock installed regressions. [Historical binary identity and exact scope](../decisions/0005-stage1-perturbation.md)
