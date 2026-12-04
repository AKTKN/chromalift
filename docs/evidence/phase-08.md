# Phase 08 · Simulator protocol and paired workflow

The installed protocol 2 factory connects the standalone decoder to an offline simulator campaign. Global scoring uses the original ordered raw matrix and its manifest. The CSS reference mode supplies a separately identified CSS prior artifact and can share the same physical rows. [Protocol decision](../decisions/0009-simulator-protocol.md), [integration guide](../INTEGRATION.md)

## Inputs and installed artifacts

- ChromaLift base `209cc1599e5f2d9a733a37b734981a652bfd5d1f` on clean public `main`. The catalog and simulator prerequisite branches were reread at `21c784829d33a489a3ee350652865293ab7d5b14` and `49453a4720eb311b76c665827cdf42bbd76dac6d`. Phase 08 uses their existing interfaces. [Source inventory](../SOURCES.md)
- Python 3.12.16 from the isolated Conda `qec-decoder-sim` environment, installed simulator 0.1.0, catalog 0.0.1, Stim 1.16.0, NumPy 2.5.5, stock Chromobius 1.1.1, and stock PyMatching 2.4.0. GCC 11.4.0 and CMake 4.5.1 built the extension on Linux x86-64.
- Installed wheel SHA-256 `b25e484d2e9df5c280ce8a428c74e98ab9fc4125d0ff2d86c96e770e7e8c1635`. Installed extension SHA-256 `3be605b663363ce6b54b1c60a1504501a845c420ed301df7d44fde22f33b0d65`. Imports and `pip check` passed outside source with `PYTHONPATH` unset. The receipt fingerprints the private ChromaLift extension, loaded NumPy native module, and `stim._stim_sse2`. Stock PyMatching loaded from the parent Conda site packages and stock Chromobius from the wheel environment.

## Acceptance on 2026-12-04 JST

The adapter author implemented and checked protocol resolution, model validation, RNG and resource identity. The independent tester used the installed factory and the simulator's real matrix, campaign, recovery and storage paths. The coordinator integrated the native compact metrics, ran the installed and native regressions, and executed the separate CLI campaign below.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Wheel | `python -I -m build --no-isolation --wheel -C build-dir=<build-dir>`, offline install, `pip check` | Native wheel and optional factory import from the installed environment | 0 |
| Installed Python and integration | `env -u PYTHONPATH python -I -m pytest -q -rs <checkout>/tests/python <checkout>/tests/integration`, including pinned Lee comparison | 170 passed, 0 skipped, 0 failed | 0 |
| Native Release and sanitizer | `ctest --test-dir <release-build> --output-on-failure`, `ASAN_OPTIONS=detect_leaks=1 ctest --test-dir <san-build> --output-on-failure` | 7 passed in each build, 0 skipped, 0 failed | 0 |
| Independent integration | `env -u PYTHONPATH python -I -B -m pytest -q -ra tests/integration/test_simulator_adapter.py` outside source | 16 passed, 0 skipped, 0 failed | 0 |
| Existing simulator regression | Installed simulator with pinned `test_platform_registry.py`, `test_platform_campaign.py`, `test_pbs_runtime.py`, and `test_resume.py` | 16 passed, 0 skipped, 0 failed | 0 |
| Actual CLI | `prepare --offline`, `preflight`, `run` on a committed prefix and resume, `verify`, and `submit --dry-run` | Two prepared points, 336 verified case rows, two syntax-checked PBS scripts | 0 |

The independent tests checked 96 real rows for each distance-3 memory basis. Native selected raw corrections matched the simulator's `H` and `O` parity and original-prior weights. Adapter predictions, costs and all nine compact counters matched standalone with the effective seed. The tests include split/reorder, empty and invalid inputs, unsupported view and matrix cases, admitted and denied resource caps, portable lock relocation, paired readback, and CSS score-domain identity.

## CLI lock, paired rows and resource observation

The versioned [campaign fixture](../../tests/fixtures/chromalift-campaign.yaml) selects the Lee tri-optimal catalog recipe at distance and rounds 3, physical probability 0.001, and X and Z memory. Each point pairs A0 CSS, A1 raw rescoring, perturbation, relift, correlation, full, and stock Chromobius on 24 common physical shots. The prepared lock SHA-256 was `08320de6dfa809cb13873db0bc43542800bf819700e9f14d0fd13178a433c2c8`. Its sampling seed was 275317. The requested ChromaLift seed 108195 and stream `paired-tri-optimal-v1` yielded effective seeds 8434201261154823959 for X and 772543388905033660 for Z.

| Run | CPU allocation | Task size | Decoder microbatch | Verified case rows |
|---|---:|---:|---:|---:|
| Inline prefix through shot ID 7 | 1 | 4 | 2 | 112 |
| Resume through shot ID 23 | 3 | 8 | 3 | 336 total |
| Fresh inline run through shot ID 23 | 1 | 6 | 4 | 336 |

Disk-backed storage was ext4. Readback verified the same ordered shot IDs, shared evaluator truth, raw/CSS costs, predictions, and all typed metadata in the resumed and fresh datasets. The previously committed 112 rows retained their per-case digests. The three-CPU allocation included a coordinator and two worker slots. Runtime logs recorded two distinct spawned worker processes decoding X-memory tasks and two in-flight tasks. The sampled process-tree RSS on the resumed points peaked at 262,213,632 bytes. Workers imported the installed simulator wheel.

The full-mode retained allocation estimates were 39,500,802 bytes for X and 40,045,552 for Z, including bounded one-shot search scratch. Its construction peaks were estimated at 42,274,664 and 42,830,372 bytes. The declared batch output is 82 bytes per shot with all metadata selected, and the adapter batch temporary estimate is 362 bytes per shot at these points.

All six ChromaLift configurations produced zero logical errors on each set of 24 rows. Stock Chromobius produced one error on each set. The two PBS scripts came from the validated lock using `submit --dry-run`; their job-plan SHA-256 was `97aefd60326a15ea3d9b539f5940e69c625a38fa8d42d9211cba022e888c25e6`. Both passed `bash -n`. The dataset, lock, profiles and PBS outputs are local artifacts under `.chromalift-local/artifacts/phase-08-cli`.
