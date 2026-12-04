# Lee shared-color reproduction · local verification

The implementation starts from ChromaLift `655360b6d579750ea06322bc9f47b82c9c9a0bba`.
The native implementer built the full-color workspaces and updated the external
adapter. The independent verification worker authored and ran the matching,
runner and comparison tests. A read-only research worker checked upstream
sources, repeated the installed-wheel regression and reviewed the docs and
templates. The parent ran the installed reference and simulator pilots.
[Decision and tie audit](../decisions/0004-baseline-selection.md)

## Sources and installation

The pilot and regression wheels used CPython 3.12.16 virtual environments
created with Conda `qec-decoder-sim` Python on Linux x86-64. The native builds
used GCC 11.4.0. Tests and CLI launches used installed `site-packages` modules
from outside the source tree, with `PYTHONPATH` unset. Durable dataset tests
used disk-backed ext4 temporary directories.

| Input | Verified identity |
| --- | --- |
| Stock Lee package | PyPI `color-code-stim==1.1.1`, wheel SHA-256 `83c32b4d323be9206281ee9c04563a7125bbd3e6eaabda857ea43ef50beb4bc0` |
| Lee source | The upstream `v1.1.1` tag peels to `0eb35935c1e5ff30ba3db9def30a9d35bca2f16d`. All 22 Python files matched the official wheel |
| Stock PyMatching | PyPI `pymatching==2.4.0`, CPython 3.12 Linux wheel SHA-256 `15e6d73153713a8f383f44ba4497d478fb4c4d765fbdd30f9fc1e1d47af75760` |
| Other reference dependencies | Stim 1.16.0, NumPy 2.5.5, PyYAML 6.0.4, CairoSVG 2.9.1 and system `libcairo.so.2` |
| Catalog | `21c784829d33a489a3ee350652865293ab7d5b14` on `codex/chromalift-bootstrap`, local archive-built wheel `ed0d44a2b97797c94274dfba0fb19f2e086749d88c076d89d8fa7a354cc82135` |
| Simulator | `49453a4720eb311b76c665827cdf42bbd76dac6d` on `codex/chromalift-bootstrap`, local archive-built wheel `64f146c6bb77803cfd19751dc5019d834a1ee699e18cb9ec72ef3eb348d93a76` |
| ChromaLift simulator pilot wheel | CPython 3.12 Linux wheel SHA-256 `c78b65b23add0162be6a1e71a93bbef9f7746adf29fad8d128516e443e927a96` |

The published catalog `main` at `06f02b22915da8e59ae7ab961a602fe740096f6f`
lacks the tri-optimal recipe. The published simulator `main` at
`fbc1f6585cc06cf964ac0d6356449be98994fd59` lacks the recipe's color-coordinate
authority rule. Preparation on the two pins resolved a full `xyz` view with
the recipe's detector order and memory basis. The generic protocol 2 factory
resolved `color_selection` from the campaign, kept the CSS correction-cost
descriptor and metadata roles, and used generic resource admission. Native
`lee_shared` uses the private Sparse Blossom build. Sibling source and Git
branches were read-only. [Installation and launch commands](../../reproduction/lee_cmwpm/README.md)

The base wheel installed only ChromaLift, NumPy and Stim. `pip check`, native
import and the CSV comparison CLI succeeded with stock PyMatching, Lee,
PyYAML and both siblings absent. On Linux, `nm -D --defined-only` reported
only `PyInit__chromalift`. `python -m pip install '.[reproduction]'` from the
checkout and `pip check` succeeded in a separate fresh environment. From
there, the installed reference CLI ran with the simulator and catalog
absent. A test import guard also rejected attempts to import `chromalift`
or either sibling during reference execution.

`python -I -m build --sdist` exited zero. The archive contains the isolated
Python namespace, PBS templates and third-party notices.

## Native and runner checks

| Verification | Command | Result | Exit |
| --- | --- | --- | ---: |
| Native Release | CMake with `-DCHROMALIFT_BUILD_PYTHON=OFF -DCHROMALIFT_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release`, then `ctest --test-dir <build> --output-on-failure` | 7 passed | 0 |
| Native sanitizer | Debug with `-fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie` and `-no-pie` at link, then the same CTest command with leak detection and UBSan halt enabled | 7 passed | 0 |
| Installed Python and integration | `python -I -m pytest -q -s -rs <checkout>/tests/python <checkout>/tests/integration --ignore <checkout>/tests/integration/test_lee_baseline.py` | 189 passed in 72.46 s, zero skipped | 0 |
| Historical baseline | Set `CHROMALIFT_LEE_SOURCE` to the pristine `0eb3593` source and run `python -I -m pytest -q -rs <checkout>/tests/integration/test_lee_baseline.py` in a separate process | 6 passed in 8.19 s, zero skipped | 0 |

The independent installed-wheel test run also passed 189 current tests and
six historical baseline tests. Its package set included stock Chromobius
1.1.1 for the existing coexistence and multi-decoder campaign regressions.

The installed stock-vs-native test sampled 64 rows each at `d=3,5,7`, with
both bases, `rounds=4*d`, `p=0.001` and Stim seed `16283`. It built upstream
and catalog circuits independently, aligned detector coordinates and
observable IDs, and verified identical raw supports and priors. The six
points matched on all 384 winning colors and logical predictions. All 1,152
single-color candidates matched their tested stock lifts and scores within
`5e-12` log-odds units, with maximum observed difference zero, including
288 provably unique one-edge or empty fibers. Of the 384 final color
selections, 353 had an exact weight tie for the minimum. The tested
candidates had zero observed Stage 1 or Stage 2 support
differences. The stock graph audit checked 150 parallel Stage 2 columns
across the six distance-3 color graphs and 50 selected edge instances in
those groups, with zero selected-representative differences. Matched
counts gave 3/64 failures at distance-3 X, 1/64 at
distance-5 Z and 0/64 at each of the other points on both decoders.

An additional local range probe used 32 rows in each basis at each of
`d=9,11` with `rounds=4*d`, `p=0.005` and seed `314139`. The paired
per-color reported weights, chosen colors and predictions matched on these
128 rows. A separate distance-11 Z probe at seed `3537201` matched 14/32
failures, with 3,960 detectors and 141,844 raw mechanisms. Its combined
stock and native setup and oracle checks peaked at 530,404 KiB RSS and took
28.07 seconds. These tests scope the observed compatibility to the inputs
and seeded rows checked.

An installed-wheel replay compared the prior release to the updated wheel
on 144 rows at `d=3`, `rounds=12`, `p=0.005`, both bases, seed `79328`,
and absolute shot IDs 811–834. It covered ordinary CSS, CSS with the
default search and the default raw joint mode. Omitting `color_selection`
and explicitly passing `independent` both yielded the same predictions,
scores, traces, metrics and previous resolved option values as the prior
release. All three serialized snapshots had SHA-256
`2c0621aebfdca3d40d9ba90d91dd0a29f858e04658b8abed08f726c2dfa5d201`.

The runner checked fixed-shot and adaptive ordered replay at one and two
workers, the final partial batch and small shot caps, seed uniqueness,
external error propagation, one-dimensional observables and a same-seed
stock `ColorCode.simulate` cross-check. The comparison checked a zero count,
an undefined ratio, alternate decoder alias filtering, missing pairs and
unequal X/Z denominators. The generated 20 scalar config pairs parsed on
both sides and produced identical 40-point keys and 20 separate dataset
paths. `bash -n` passed separately for both PBS templates.

## Independent Monte Carlo pilot

The pilot used distance 3, 12 rounds, `p=0.001`, 512 fixed shots per
memory basis and distinct roots `840172` (Lee) and `840173` (A0). The
reference used two workers and batches of `127, 127, 127, 127, 4` shots.
The simulator runtime used three CPUs, two admitted workers, 2 GiB memory,
128 shots per task and 32 shots per microbatch. All tested commands ran
with OpenMP, OpenBLAS, MKL and Rayon thread limits set to one.

```sh
chromalift-lee-reference --config lee_reference.yaml --output results/lee_counts.csv --workers 2
qec-benchmark prepare chromalift_a0.v4.yaml --output prepared/benchmark.lock.json --offline
qec-benchmark preflight --lock prepared/benchmark.lock.json --runtime runtime.yaml
qec-benchmark run --lock prepared/benchmark.lock.json --runtime runtime.yaml
qec-benchmark verify results/chromalift_a0
qec-benchmark summarize results/chromalift_a0 --decoder chromalift_a0_lee_shared --output results/a0_counts.csv
chromalift-compare-reference --reference results/lee_counts.csv --simulator results/a0_counts.csv --output results/comparison.csv
```

Each command exited zero. An earlier exploratory `run --lock ... --log-level
debug` call exited one because the pinned CLI takes configuration for
prepared runs from the runtime profile. Running the documented command
resolved the error and committed both verified stores.

| Memory | Lee failures/shots | A0 failures/shots | A0 minus Lee shot LER |
| --- | ---: | ---: | ---: |
| X | 15/512 | 14/512 | −0.001953125 |
| Z | 16/512 | 20/512 | +0.0078125 |

The separate X/Z sums were 0.060546875 (Lee) and 0.06640625 (A0), giving
0.005045572916666667 and 0.005533854166666667 per round by the paper
convention. The commands recorded 9.17 s and 192,860 KiB peak RSS for the
reference process tree, and 14.11 s and 109,920 KiB peak RSS for the
simulator run command. These are different workflows with independent
samples and small counts. The full 40-point grid remains for cluster execution.
