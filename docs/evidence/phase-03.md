# Phase 03 · Baseline concatenated matching

The standalone `Decoder.from_dem` entry point runs native restriction and lift matching for all three colors of each active measurement sector. It ranks valid candidates by the original CSS log-odds sum and returns boolean observables in original order. Deterministic prior bits enter the syndrome as fixed offsets. The finite score measures the remaining variable contributions. The batch path validates binary inputs before conversion, owns the input used by native code and releases the GIL while solving. [Baseline decision and Lee reference](../decisions/0004-baseline-selection.md)

## Inputs and artifacts

Base `26164df92ee0c9eea8c6554c233ed4f7ee0cbf93` on clean public `main`. The reference used pristine Lee `0eb35935c1e5ff30ba3db9def30a9d35bca2f16d`, stock PyMatching 2.4.0, Stim 1.16.0 and the verified Phase 00 catalog. The isolated test environment used Python 3.12.16, NumPy 2.5.5, GCC 11.4.0 and CMake 4.5.1 on Linux x86-64. [Source inventory](../SOURCES.md)

The installed wheel SHA-256 is `dd9629843c5576d883f049854c9006c3cd48d39bdf5190fbfc26c2e6f9acbe38`. Its extension SHA-256 is `2ac89917163bd95d17e91148e0dbcac89dcceb381590f387f25de9d8e61be162`. All wheel smoke and Python acceptance commands ran with `PYTHONPATH` unset, outside the source tree.

## Acceptance on 2026-12-04 JST

The baseline implementer owned the sector workspace and two-stage reconstruction. The researcher inspected original color selection and matching weights, implemented fixed-prior matching and documented the conventions. The independent tester enumerated small graph fibers and ran the pinned decoder on separately prepared CSS input. The coordinator implemented the standalone batch path and repeated the required tests.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>` | Built and installed native CPython 3.12 wheel | 0 |
| Installed unit regressions | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python` | 69 passed, 0 skipped, 0 failed | 0 |
| Installed integration | `env -u PYTHONPATH python -I -m pytest -q -s -rs <checkout>/tests/integration` with `CHROMALIFT_LEE_SOURCE` and `CHROMALIFT_LEE_AUX_SITE_PACKAGES` set | 16 passed, 0 skipped, 0 failed | 0 |
| Native release and sanitizer | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 3 passed in each run, 0 skipped, 0 failed | 0 |
| Standalone concurrent smoke | Clean wheel environment with NumPy and Stim, same decoder instance, four threads and 16 requests | 512 correct one-edge predictions and empty-batch shape check | 0 |
| Developer exhaustive smoke | 100 graphlike models, signed and fixed priors, ASan and UBSan | 3,792 color attempts, 1,850 feasible restriction fibers, 1,136 valid lifts | 0 |

Native tests include exhaustive Stage 2 fibers, per-color infeasibility, a shot with no valid candidate, signed and deterministic priors, and scores and observables recomputed from the source support. The baseline sample checks cover split, reorder and repeat behavior, absent sectors, empty batches and overflow-prone input values before narrowing. The Python batch tests and the native graph suites also exercise the Phase 01 and Phase 02 contracts.

## Paired results

The integration tests hashed the pristine Lee inputs and prepared each basis from the same projected Bernoulli model. They used seed 16283, 128 raw DEM samples per point, `p=0.001` and `rounds=distance` for the six Lee tri-optimal X/Z points at distances 3, 5 and 7. Both solvers agreed on all 4,608 aligned color-sector candidates, Stage 1 supports, Stage 2 supports and integer objectives. They agreed on all 768 predictions. These rows had no observed support tie differences. The separate tiny fixtures cover ties. Both implementations had these observed observable errors by point.

| Distance | Memory | Errors out of 128 |
|---:|:---:|---:|
| 3 | X | 2 |
| 3 | Z | 2 |
| 5 | X | 0 |
| 5 | Z | 1 |
| 7 | X | 0 |
| 7 | Z | 0 |

The coordinator also decoded 768 rows at seed 5601 with the same point grid. Every one of the 4,608 color-sector candidates reproduced the syndrome, observables and base score on independent recomputation. Predictions agreed across whole, split and reordered calls. There was one observed error at distance 3 Z and zero at the other five points. Each first 128-row native batch took 0.54 to 3.78 milliseconds on this host. This timing covers the Python transport and prediction call after construction.

Original Lee full-shot selection shares one winning color across both bases. The native baseline selects by basis and ranks with floating CSS scores. The matched integration compares on identical sector problems. The separate reference selection probe documents the observed effect of sharing a color. [Reference comparison](../decisions/0004-baseline-selection.md)
