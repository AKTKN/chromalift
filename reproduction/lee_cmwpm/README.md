# Lee cMWPM reproduction

The independent reference command samples circuits built by the official
`color-code-stim` package and decodes them with stock PyMatching. The A0 campaign
samples full physical DEMs from `qec-benchmark-catalog` in `qec-decoder-sim`
and decodes them with native ChromaLift in `lee_shared` mode. Each run has its
own seed. The matched-input oracle uses common detector rows in a separate test.
[Matched-input evidence](../../docs/decisions/0004-baseline-selection.md)

## Installation

In the ChromaLift checkout, install the reference command and its Python
dependencies into the active environment.

```sh
python -m pip install '.[reproduction]'
```

The extra pins official `color-code-stim==1.1.1` and `pymatching==2.4.0`.
Upstream imports CairoSVG, which needs the system Cairo shared library
(`libcairo2` on Debian and Ubuntu). The reference and comparison commands
can run with the catalog and simulator absent. The comparison uses the
Python standard library. Native-only installations can use `pip install .`.
[Official Lee distribution](https://pypi.org/project/color-code-stim/1.1.1/) · [Stock PyMatching](https://pypi.org/project/PyMatching/2.4.0/)

For A0, use the existing catalog and simulator or install the tested branch
revisions separately.

```sh
python -m pip install \
  'qec-benchmark-catalog @ git+https://github.com/AKTKN/qec-benchmark-catalog.git@21c784829d33a489a3ee350652865293ab7d5b14' \
  'qec-decoder-sim[benchmark] @ git+https://github.com/AKTKN/qec-decoder-sim.git@49453a4720eb311b76c665827cdf42bbd76dac6d'
```

Both revisions are available on `codex/chromalift-bootstrap`. The inspected
catalog `main` at `06f02b2` lacks the tri-optimal recipe, and the inspected
simulator `main` at `fbc1f65` lacks the recipe's full-view annotation rule.
[Pinned catalog](https://github.com/AKTKN/qec-benchmark-catalog/commit/21c784829d33a489a3ee350652865293ab7d5b14) · [Pinned simulator](https://github.com/AKTKN/qec-decoder-sim/commit/49453a4720eb311b76c665827cdf42bbd76dac6d)

## Points and launch

From an experiment workspace, generate 20 fresh distance/noise directories with
one reference YAML, one schema 4 campaign YAML and one runtime YAML each.

```sh
python /path/to/chromalift/reproduction/lee_cmwpm/generate_configs.py configs
```

Both configurations cover X and Z memory, giving 40 physical/basis points
per decoder. Distances are 3, 5, 7, 9 and 11, with `T = 4*d` full rounds
and `p` equal to 0.001, 0.002, 0.003 or 0.005. The circuits use a triangular
6.6.6 patch, the `tri_optimal` CNOT schedule and uniform circuit-level
depolarizing noise. Perfect initialization, measurement and extraction,
superdense circuits, comparative decoding and predecoding are disabled.
Both detector bases enter the A0 adapter. The `p=0.005` point is above the
reported circuit-noise threshold of about 0.0046. [Lee, Li and Bartlett, Quantum 9, 1609](https://doi.org/10.22331/q-2025-01-27-1609)

For a local smoke test, reduce both `max_shots` values and the runtime `cpus`
before running the commands. Delete `max_errors` from the simulator YAML
and delete it or set it to `null` on the reference side for fixed-shot runs.

```sh
point=configs/d7_p0p001
chromalift-lee-reference --config "$point/lee_reference.yaml" \
  --output "$point/results/lee_counts.csv" --workers 2
qec-benchmark prepare "$point/chromalift_a0.v4.yaml" \
  --output "$point/work/benchmark.lock.json" --offline
qec-benchmark run --lock "$point/work/benchmark.lock.json" --runtime "$point/runtime.yaml"
qec-benchmark summarize "$point/results/chromalift_a0" \
  --decoder chromalift_a0_lee_shared --output "$point/results/a0_counts.csv"
chromalift-compare-reference --reference "$point/results/lee_counts.csv" \
  --simulator "$point/results/a0_counts.csv" --output "$point/results/comparison.csv"
```

The tools also support `python -m chromalift_reproduction.lee_reference` and
`python -m chromalift_reproduction.compare`. The comparison accepts multiple
input CSVs on each side, with one row per physical/basis key.

For cluster runs, copy the [PBS scripts](templates/) and edit their job names,
log paths, Conda environment and `POINT_DIR`. Add a `host` constraint to the
`select` line only when required by the allocation. Create `cluster/logs/`
in the submission workspace before submitting. PBS opens the log files
there. The runtime storage path is relative to `runtime.yaml`, so each
generated directory has its own dataset. Set the CPU and memory settings
for the selected node, and use distinct destinations and log names for jobs
that run concurrently. The scripts request up to 96 CPUs and limit native
thread pools to one thread. Use fewer Lee workers if memory is limited. Each
worker owns its upstream `ColorCode` and one batch at a time. Lee's upstream
decoder allocates dense batch-correction arrays, so the reference template
starts at 1,024 shots per batch. The simulator
uses its local scheduler with generic memory admission inside the PBS job.

## Counts and interpretation

Each point is capped at one million shots. The reference evaluates its
`max_errors: 1000` target at configured batch boundaries. The pinned
simulator evaluates it at 256-shot sampling blocks, with a shorter final
block if needed for the cap. Both accept the complete block that crosses
the target. The reference consumes batch indexes in order and separately
reports speculative work it discarded or cancelled. Its SHA-256 batch seeds
depend on root seed, physical point and batch index. Changing workers preserves
accepted counts with the same versions and batch size. Changing batch size
changes the sample plan. A new reference invocation replaces the output and
writes completed point rows atomically. To retry a point, use its scalar YAML
and a separate output path. The CSV fields include
`reference_decoder,distance,rounds,p,memory_basis,shots,failures,ler,wall_seconds`.
The adjacent `.json` records the configuration, resolved sampling and worker
settings, seed policy and installed versions. Wall time includes setup and
process management.

The comparison joins on `(distance, rounds, p, memory_basis)` and selects
`chromalift_a0_lee_shared` by the summary's decoder ID or aliases. The
simulator summary's `errors` column counts logical mismatches. Comparisons
use the raw `shots` and `errors`. Output per basis contains counts, empirical
rates, 95% Wilson intervals, A0 minus Lee, and A0 divided by Lee when Lee's
rate is positive.
Zero failures give a valid zero estimate and interval, with the ratio blank
when the denominator is zero. Wilson intervals describe the estimates when
using an error target. Fixed-shot runs use their usual fixed-N interpretation.

`comparison.paper.csv` contains one row per complete X/Z pair. It applies
the paper convention `p_fail = F_X/N_X + F_Z/N_Z` and reports `p_fail / T`
for each decoder. The estimate combines two separate memory experiments
with their actual denominators. The pilot results cover only small local
samples. [Commands, counts and checks](../../docs/evidence/lee-reproduction.md)
