# Phase 01 · Native matching foundation

The standalone package builds a private C++20 sparse-blossom solver. Its engine returns source edge IDs and both the quantized and original floating scores. Fixed topology and mutable edge weights support repeated solves. The foundation accepts signed, finite, graph-structured weights and has an explicit infeasible result. [Native matching decision](../decisions/0002-native-matching.md)

## Source and build identity

- Base commit `84dd7132a2f251e11707c22db85fa1039a8c820a`, clean public `main` at preflight.
- PyMatching v2.4.0 `6f63b2b9474ba0fa7e511fe52bffdce858a06984`, Apache-2.0. The archived fork was inspected for dynamic graph updates. Its native library is outside the production dependency closure. [Sources](../SOURCES.md)
- The local two-file wide-radius patch has SHA-256 `83dae8f0eb9584741959e8ca959c4874f1d5647f34d052e2a6157a54f8cc992c`. The independent reviewer verified 37 upstream file hashes, applied the patch, and verified 37 effective hashes against the vendored checkout. [Patch and reproduction](../../third_party/pymatching/README.md)
- CPython 3.12.16 from Conda `qec-decoder-sim`, GCC 11.4.0, CMake 4.5.1, Ninja 1.13.2, scikit-build-core 1.1.2 and pybind11 3.1.0. Verification ran on Linux x86-64 with an Intel Core i7-13700H. Wheel builds used up to four jobs, and recorded CTest builds used two jobs each.
- The source distribution includes the vendored files, upstream and effective manifests, and the patch. The wheel includes the private extension and five license or attribution files. Both standalone and coexistence environments passed `pip check`. [Third-party notices](../../THIRD_PARTY_NOTICES.md)

## Acceptance on 2026-12-04 JST

The research and review agent audited the pins, code closure, licenses and build isolation. The implementer built the reusable graph workspace and found the upstream radius bug. The independent tester enumerated raw edge subsets for each tiny graph and exercised the installed package in fresh processes. The coordinator integrated the build, bindings, upstream fix and notices and reran the gates.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Offline distribution build | `python -I -m build --no-isolation` | Source distribution and Linux CPython 3.12 wheel built from the bundled inputs | 0 |
| Native release | `ctest --test-dir <release-build> --output-on-failure` | 1 passed, 0 failed, 0 skipped | 0 |
| Native sanitizers | `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 1 passed, 0 failed, 0 skipped, without sanitizer findings | 0 |
| Installed Python | `env -u PYTHONPATH python -m pytest -q -rs <checkout>/tests/python` | 30 passed, 0 failed, 0 skipped | 0 |
| Independent rerun | Release CTest, ASan/UBSan CTest, installed Python from outside the checkout | 1, 1 and 30 passed respectively, 0 failed, 0 skipped | 0 |
| Coordinator random oracle | Exhaustive subsets for 384 seeded graphs, each under a base, changed and restored weight context | 23,616 syndrome, feasibility and cost checks | 0 |
| Standalone installation | Isolated `python -I` using the wheel without Stim, PyMatching, Chromobius or sibling packages | Native graph construction and forced-chain solve passed | 0 |
| Coexistence and exports | Real PyMatching 2.4.0 and Chromobius 1.1.1 decoded in both import orders. `nm -D --defined-only` on ChromaLift | Wheel binaries matched the separately installed stock modules. `PyInit__chromalift` was the only defined dynamic export | 0 |

The sanitizer build used `-O1 -g1 -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all` and linked with `-fsanitize=address,undefined -no-pie`. On the coordinator's run the native release build took 17.32 seconds with a maximum compiler process RSS of 232,428 KiB. The sanitizer build took 27.54 seconds with 331,428 KiB maximum process RSS. The installed test suite took 1.12 seconds. These observations are build and test costs.

Before widening the radius, the unmodified solver timed out on the forced 200-edge maximum-weight path. The revised engine returned every edge and an exact sum of 3,355,443,000 ticks and remained reusable. The implementer's separate sanitizer probe passed seven long paths up to 2,500 edges, across nine wraps of the 32-bit cycle-relative clock, and 32,890 tiny oracle cases. The graph tests cover signed original variables, ties, parallel IDs, boundary edges, zero-support variables, infeasible syndromes, invalid input and context rollback. The Python binding deliberately requires exact integer node IDs and reports invalid weight scales before replacing a committed context.

The installed extension SHA-256 was `a149d574832f9abc9062807be2f4429e665017ef59f5dd2e4b00dad50023128d`. Full artifact hashes and the post-push receipt are recorded in the local phase ledger. The Phase 01 test results establish the graph solver and its input boundary. Circuit-level decoder benchmarks begin after the decoding and integration phases.
