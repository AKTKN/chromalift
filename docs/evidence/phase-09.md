# Phase 09 · Paired profiling and release verification

The private matching wrapper reserves adjacency capacity from the already compiled slot counts and releases unused implied-rule setup data before moving the graph into the solver. It uses the same vendor insertion functions, graph order, priors and solves. [Profiling evidence and optimization decision](../decisions/0010-release-profiling.md)

## Measurements and source identity

- Base `d1857dc4b71829d75aa277f52c16f9e7b9c7498f` was verified on public `main`. The catalog and simulator used the Phase 00 pinned revisions and the same installed dependency builds on both sides. [Source inventory](../SOURCES.md)
- Ran Linux x86-64, Intel Core i7-13700H, CPython 3.12.16, GCC 11.4.0, C++20, and Release `-O3 -DNDEBUG`. Each scientific comparison pinned the benchmark to CPU 4 and limited native thread pools to one thread. No trace/evaluator work was timed.
- The native `gprof` probe used 32 distance-7 Lee X-memory rows at `p=0.001`, rounds 7, Stim seed 5601 and IDs 4500–4531. It recorded one warmup and four timed batches with full defaults. In the sampled executable, matching and search edge insertion accounted for 21.97% and 12.88% of self time, with 9.09% in the conditional prior method. The profile samples executable time, including the instrumented warmup, and are separate from uninstrumented wall times.
- The independent native Z-memory probe used the same physical settings with Z labels, 32 rows, 109 conditional contexts and the same IDs and seed. Its conditional prior calculation took a median 274.824 ms per 32-row replay. Conditional generation took 570.197 ms, within which isolated construction and destruction of the conditional workspaces took 556.504 ms.

| Native Z-memory variant | Median warm batch, ms | Median conditional workspace setup and teardown, ms |
|---|---:|---:|
| Phase 08 baseline | 868.744 | 543.256 |
| Release unused staging | 775.745 | 456.011 |
| Reserve adjacency and release unused staging | 607.116 | 337.753 |

The comparisons used one pinned CPU, the same saved native archive for unchanged translation units, and four timed 32-row repetitions after warmup. Trace fingerprints and matching counters agree across all three variants.

## Reproduce the paired grid

Use the baseline wheel from phase commit `d1857dc`, then build and install the optimized wheel in another environment with the same dependencies. Run the script with each installed interpreter from outside the checkout.

```sh
env -u PYTHONPATH OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  taskset -c 4 python -I -B /path/to/chromalift/benchmarks/paired_smoke.py \
  --output paired.json --shots 32 --repeats 3 --warmups 1
```

Use the same available core for both runs. The simulator's fixed DEM block supplies sample IDs and evaluator truth. Sampling uses seed 275317. The requested perturbation seed is 108195 and the effective seed follows the adapter's sample-set policy. Each mode is constructed separately three times. Each repeat measures construction, the first one-shot prediction, a warmed 32-shot batch, and 32 warmed single-shot calls. Timings cover the real Python entry points into native code. The script performs detailed score, parity and counter checks outside the timed region.

## Paired results

The twelve physical points supplied 384 common sampled rows to seven ablations per supported point for 2,688 decoder rows per build. The complete scientific result digest was `5f0a9083f7aec04ce915d0bd5036ba28134dec889ef11487a560d2077d79f390` in both builds. Per-case predictions, costs, ranked raw and CSS supports, full trace identities and native counters matched. All 2,688 selected corrections were valid in their declared domains with zero decoder failures and zero observed logical errors per build. The scoped samples measure correctness replay and local latency. [Paired measurements](phase-09-paired.csv), [inputs, cases and hashes](phase-09-inputs.json)

The separate independent six-point replay matched all 1,344 decoder rows and each case's complete scientific fingerprint. Its before-and-after scientific digest was `953d4a221ffeecee4e1febcfb461e34f17e21cf92d0ca30c4b5cb5cc7bb9b5c8`.

| Full Lee policy, `p=0.001` | Median before, ms per 32 shots | Median after, ms per 32 shots | Reduction |
|---|---:|---:|---:|
| Distance 3 X | 22.982 | 19.794 | 13.9% |
| Distance 3 Z | 22.870 | 17.872 | 21.9% |
| Distance 5 X | 193.314 | 144.227 | 25.4% |
| Distance 5 Z | 188.225 | 146.872 | 22.0% |
| Distance 7 X | 903.579 | 649.853 | 28.1% |
| Distance 7 Z | 977.801 | 695.885 | 28.8% |

At `p=0.0005`, distance-3 X and Z full-policy warm batches took 17.883 and 17.978 ms after the change. Clorco middle-out distance 5, rounds 3 passed in strict mode for both memory bases. Strict Clorco superdense rejected the same unsupported lift columns on both builds. The explicit `lee_compatible` policy passed all seven sets on the same sampled superdense rows for each memory basis and records the retained raw model and masks. [Color support decision](../decisions/0003-dem-projection.md)

The CSV reports constructor, first-shot and warmed timings, throughput, call totals, retained pair totals and conservative adapter memory estimates. Each steady single-shot p95 uses 96 samples. Percentile fields are blank below the script's sample thresholds of 20 for p95 and 100 for p99. The process-wide peak RSS was 139,580 KiB for the baseline run and 137,456 KiB for the optimized run. Those high-water marks include the interpreter, sampling and correctness checks. [Simulator memory estimate](../decisions/0009-simulator-protocol.md)

## Package and regression checks

Built the source archive with `python -I -m build --no-isolation --sdist` and rebuilt the Linux x86-64 CPython 3.12 wheel from a clean extraction using `python -I -m build --no-isolation --wheel <extracted-source>`. The rebuilt native binary matched the benchmarked binary byte for byte at SHA-256 `e66c40310443f0ebdcba8e1d0dc5d16b6a9d0b37754d383f41ad9ff2f23c3d66`.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Package content | Source archive inventory and wheel `RECORD` digests | Complete sources, five license files, manifests and patch, integration and benchmark fixtures. All 15 wheel members verified | 0 |
| Embedded solver | `sha256sum --quiet -c SHA256SUMS` in the extracted source archive | 37 pinned bundled files verified | 0 |
| Installed native binding | Offline wheel install, `pip check` and `nm -D --defined-only` | Imports from the isolated environment and one exported symbol, `PyInit__chromalift` | 0 |
| Installed Python and integration | `env -u PYTHONPATH python -I -m pytest -q -rs <extracted-source>/tests/python <extracted-source>/tests/integration`, including pinned Lee paths | 170 passed, 0 skipped, 0 failed | 0 |
| Existing simulator regression | Pinned installed simulator with registry, campaign, PBS generation and resume tests | 16 passed, 0 skipped, 0 failed | 0 |
| Native Release and ASan/UBSan | `ctest --test-dir <release-build> --output-on-failure` and `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 7 passed in each configuration, 0 skipped, 0 failed | 0 |
| Independent optimized wheel regression | Installed matching, perturbation and actual simulator acceptance tests with two visible CPUs | 69 passed, 0 skipped, 0 failed | 0 |
| Supplemental native allocation regression | ASan/UBSan exhaustive matching check and the 2,500-edge weighted path | 32,890 tiny cases and the path objective 41,943,037,500 verified | 0 |

The current source supports the validated triangular CSS cases. Each pair's raw matching objective uses signed quantized weights followed by a floating original-prior sum on the returned support. The final beam policy retains a bounded set of corrections. The simulator's raw-matrix route accepts `p<1` under its declared score convention. Cluster validation consists of the recorded local PBS dry run. [Raw reconstruction and failure behavior](../decisions/0008-joint-search.md), [offline simulator evidence](phase-08.md)
