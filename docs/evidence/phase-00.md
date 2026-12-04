# Phase 00 · Lee tri-optimal catalog prerequisite

The recipe `color/666/color-code-stim-tri-optimal` uses Lee's pinned facade arguments and uniform circuit noise. The catalog changes the detector annotations before DEM extraction, and the simulator recognizes the resulting basis and color labels in the full raw view. [Catalog decision](../decisions/0001-catalog-color-authority.md)

## Sources and environment

| Repository | Preflight commit | Original worktree |
|---|---|---|
| qec-benchmark-catalog | `06f02b22915da8e59ae7ab961a602fe740096f6f` | Clean |
| qec-decoder-sim | `ca3bab60a13f770c4afc274ccc0d0cd25d006d2f` | Existing `.gitignore` edit |
| color_code_softoutput | `1e88fc4633beb8e2741e8a16cd3554ed5a106732` | Read-only reference with an existing notebook edit |

The sibling changes use separate `codex/chromalift-bootstrap` worktrees. Source and license checks used Lee's `0eb35935c1e5ff30ba3db9def30a9d35bca2f16d` archive. The vendored Lee graph, circuit, configuration and noise sources and both MIT license copies matched the pinned source. The license SHA-256 is `cf0682b65de1e852a4d849475763262001dba2d952e85c54ba623f05684b38b3`. [Pinned source license](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/LICENSE)

Tests used an isolated environment based on Conda `qec-decoder-sim`, CPython 3.12.16, Stim and Sinter 1.16.0, NumPy 2.5.5, igraph 1.0.0, jsonschema 4.26.0 and pytest 9.2.0. The stock Chromobius 1.1.1 wheel matched the published SHA-256 `2ac415f25764d9cfcf56669695c522bb3d7ff1ef438998003e51d6d717f7a649`. The first simulator baseline used the existing historical Chromobius build and reported 33 passes and one stock-adapter failure. The stock-wheel rerun passed all 34 baseline tests. [Chromobius wheel files](https://pypi.org/project/chromobius/1.1.1/#files)

## Acceptance on 2026-12-04 JST

The research agent inspected the pristine facade, source license and detector conventions. The implementation agent added the isolated catalog adapter and simulator compatibility rule. The independent tester used the pinned upstream builders, explicit arguments and separately calculated detector and observable parity to author both suites. The documentation reviewer checked source bytes, old locks and the offline examples. The coordinator separately ran the suites and the pristine-facade and installed-wheel gates.

| Gate | Command or fixture | Result | Exit |
|---|---|---|---:|
| Catalog generation | `python tools/build_catalog.py` | 19 sources, 94 recipes, 130 fixed artifacts | 0 |
| Catalog offline suite | `python -m pytest tests -m 'not network' -q -rs` | 235 passed, 0 failed, 0 skipped. Base 202 passed | 0 |
| Simulator regression and integration | `python -m pytest tests/benchmark/test_tri_optimal_catalog.py tests/benchmark/test_platform_inputs.py tests/benchmark/test_platform_campaign.py tests/benchmark/test_matrix_preparation.py -q -rs` | 41 passed, 0 failed, 0 skipped. Stock-wheel base 34 passed | 0 |
| Independent acceptance | Catalog offline suite and two simulator catalog-input test files | 235 catalog and 15 simulator passes, 0 failed, 0 skipped | 0 |
| Pristine Lee facade | Distances 3, 5, 7, X and Z memory, one round at `p=0` and `rounds=distance` at `p=0.001` | Physical instructions and strict raw columns matched for 12 points. All 12,000 paired circuit rows and 12,000 paired DEM rows matched | 0 |
| Legacy records and exports | Compare snapshots and resolve, materialize and replay three base portable locks | Existing recipe and source entries, provider fingerprints and three circuit digests matched. Prior locks retained their request IDs | 0 |
| Catalog distributions | `python -I -m build --no-isolation` | Catalog wheel and source distribution built | 0 |
| Simulator distribution | `python -I -m build --wheel --no-isolation` | Simulator wheel built | 0 |
| Installed distributions | `pip check`, offline `qec-catalog fetch` and `validate --strict-dem`, full raw view and stock decode | Imported both wheels outside the source trees with `PYTHONPATH` unset. Checked packaged schema and Lee notice, one generator and one fixed artifact, and 16 stock Chromobius rows | 0 |
| Diff | `git diff --check` and staged path review in each worktree | Clean | 0 |

The facade checks used circuit seed 901 and DEM seed 902, with 1,000 shots per point and matching Stim call shapes. They compared measurement and observable instructions, recursive repeat structure, absolute detector and qubit coordinates, strict raw error instructions, unmerged `H`, `O` and priors, and observable samples. The independent suite additionally exercised tags, nested repeats, invalid shifts and annotations, no-noise detectors, numeric request validation and portable locks.

## Bounded Chromobius smoke

The official decoder compiled all 12 strict raw models. It decoded 128 packed detector rows per point sampled from the DEM with seed 903. Each model tracks one observable. The six noiseless cases had zero faults and zero disagreements with sampled observables. The noisy measurements are small-sample compatibility evidence.

| Distance, rounds | Basis | Detectors | Raw faults | Observable disagreements out of 128 |
|---|---|---:|---:|---:|
| 3, 3 | X | 18 | 273 | 7 |
| 3, 3 | Z | 18 | 277 | 3 |
| 5, 5 | X | 90 | 2,142 | 1 |
| 5, 5 | Z | 90 | 2,146 | 0 |
| 7, 7 | X | 252 | 7,576 | 0 |
| 7, 7 | Z | 252 | 7,584 | 0 |

The independent tester also ran six noisy cases, with rounds 1, 3 and 7 at distances 3, 5 and 7, both memory bases, 64 shots per point and seed 7083. All 384 rows decoded, with zero observed disagreements. Chromobius also imposes structural restrictions on other DEMs. [Chromobius API reference](https://github.com/quantumlib/chromobius/blob/main/doc/chromobius_api_reference.md)

## Artifact identities

| Artifact | SHA-256 |
|---|---|
| Expanded catalog snapshot | `3938acb4b4a46d295a469579e712cf657825a742cb8aa95469482ca03bd7dfaf` |
| Catalog wheel | `ea0665014fb6f90162b138902b534cd6840279870ddf7972d05aa0f833a0765e` |
| Catalog source distribution | `fc50a788cc8cf874dcd1da74af8420433d34bb48ac6186d652f56a83df2c30a2` |
| Simulator wheel | `0a47af7280e32811f290c017ca853821ee46a0d8f5f73f96fea13c79d36b2006` |
| Installed CLI example circuit, distance 5, rounds 5, Z memory, `p=0.001` | `9986f63fb4a3171ee6c84e5beb06b88adc01261a3fb2aa041ff4b39054a17ad0` |

The test runs used disk-backed work directories and limited BLAS and OpenMP to one thread per process. The measurements cover the documented circuits and local package environment.
