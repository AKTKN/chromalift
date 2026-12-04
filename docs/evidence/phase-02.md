# Phase 02 · Native DEM and color graph compiler

The compiler preserves ordered raw faults, maps them into independent CSS marginals within each basis and builds a restriction and lift topology for each color. It verifies the detector and observable projection identities in native code. The default `strict` policy supports all six tested Lee tri-optimal points without exclusions. `lee_compatible` records a per-color source mask for circuits outside that graph domain. [Projection and support decision](../decisions/0003-dem-projection.md)

## Inputs and artifacts

- Base `51f5307922a4b443831d75315276912abbe0d6b9` on clean public `main`. The Phase 00 catalog wheel corresponds to `21c784829d33a489a3ee350652865293ab7d5b14`. The Lee facade and `DemDecomp` comparison uses `0eb35935c1e5ff30ba3db9def30a9d35bca2f16d`. [Source pins](../SOURCES.md)
- CPython 3.12.16, Stim 1.16.0, NumPy 2.5.5, igraph 1.0.0, GCC 11.4.0 and CMake 4.5.1 on Linux x86-64. Wheel built with four jobs. Native test builds used two jobs each. The standalone wheel requires Stim and runs with the pinned PyMatching C++ subset embedded.
- Installed wheel SHA-256 `b496371a91f5909c92d6960018cd79027d70fbd8e371818ead12c0077ed1fa97`. Extension SHA-256 `563b021b6f0307b95b16121c97cc69a38abcef0af14b89808807a289d825285f`. The tests imported both compiled and optional catalog code from the isolated wheel installation, from disk-backed directories outside the source trees with `PYTHONPATH` unset.

## Acceptance on 2026-12-04 JST

One implementation agent owned raw validation, CSS grouping and probability arithmetic. The source investigator implemented the color topology after the row-space contract was fixed and audited it against the pristine Lee code. The independent tester supplied GF(2) and Bernoulli oracles and the real catalog acceptance cases. The coordinator owned bindings, build, installed artifacts and the separate Lee graph comparison.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel build | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>` | Built native CPython 3.12 wheel | 0 |
| Python unit and native-matching regression | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python` | 48 passed, 0 skipped, 0 failed | 0 |
| Catalog model integration | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/integration` | 10 passed, 0 skipped, 0 failed | 0 |
| Independent rerun | Both Python suites from `/tmp` | 58 passed, 0 skipped, 0 failed | 0 |
| Native release and ASan/UBSan | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 2 passed in each run, 0 skipped, 0 failed | 0 |
| Native projection stress | Independent reference enumeration in release and sanitizer builds | 400 tiny models, 2,066 raw faults and 2,310 Bernoulli groups in each run | 0 |
| Installed standalone | `pip check` and raw compilation in a clean venv containing ChromaLift and Stim | Verified single-fault projection with only the package's declared dependency closure | 0 |
| Pinned Lee topology | Installed compiler compared with pristine `DemDecomp` on the same CSS priors and supports | Every Stage 1 group and physical endpoint and every Stage 2 source, row and observable support matched. Maximum prior difference `1.2836953722228372e-16` | 0 |

The simulator/circuit comparison used the strict raw Stim options `decompose_errors=False`, `approximate_disjoint_errors=False` and `allow_gauge_detectors=False`. The oracle independently reconstructed the sparse parity maps, assigned observables in explicit X/Z order and enumerated the original Bernoulli states. Unit checks exercised repeated and shifted detectors, separators, duplicate parity targets, unused rows and observables, empty and observable-only mechanisms, endpoint and near-deterministic priors, invalid dimensions and annotations, and masked graph rows.

## Measured catalog coverage

Each Lee point used `rounds=distance`, `p=0.001` and one observable. The coordinator measured the first compilation of each in the installed-wheel process, including Stim extraction and binding overhead. Timings exclude catalog generation and reference comparison.

| Distance | Memory | Raw faults | X and Z variables | Compile time |
|---:|:---:|---:|---:|---:|
| 3 | X | 273 | 59, 22 | 1.94 ms |
| 3 | Z | 277 | 22, 59 | 1.75 ms |
| 5 | X | 2,142 | 329, 221 | 14.10 ms |
| 5 | Z | 2,146 | 220, 329 | 14.47 ms |
| 7 | X | 7,576 | 973, 758 | 45.67 ms |
| 7 | Z | 7,584 | 756, 973 | 49.70 ms |

Clorco middle-out compiled in strict mode for both memory bases at distance 5, three rounds and `p=0.001`. At the same settings, Clorco superdense had incompatible lift columns. The explicit compatibility policy preserved every raw fault and reported the excluded CSS IDs separately for each sector and color. The independent test observed exclusions `(30,33,21)` and `(18,18,18)` for the X and Z sectors of X memory, and `(10,11,7)` and `(30,30,30)` for Z memory. Decoder success on those masked models is a separate downstream check.
