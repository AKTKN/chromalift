# ChromaLift subthreshold benchmarks

These campaigns measure logical error suppression in triangular 6.6.6 color
codes under uniform circuit-level noise. They use the Lee reproduction's
tri-optimal extraction, Chromobius detector coordinates, and full raw detector
error model (DEM). A distance-`d` circuit runs `T = 4d` full extraction
rounds. X and Z memory are separate cases. [Catalog
provider](https://github.com/AKTKN/qec-benchmark-catalog/blob/21c784829d33a489a3ee350652865293ab7d5b14/src/qec_benchmark_catalog/providers/color_code_stim_tri_optimal.py) ·
[Lee reproduction](../reproduction/lee_cmwpm/README.md)

## Campaigns

| Campaign | Distances | Decoder cases, including both bases |
| --- | --- | ---: |
| [01-ensemble-small](parametersweep/01-ensemble-small/experiment.v4.yaml) | 5, 7, 9, 11 | 144 |
| [02-ensemble-large](parametersweep/02-ensemble-large/experiment.v4.yaml) | 13 | 36 |
| [03-relift-small](parametersweep/03-relift-small/experiment.v4.yaml) | 5, 7, 9, 11 | 128 |
| [04-relift-large](parametersweep/04-relift-large/experiment.v4.yaml) | 13 | 32 |
| [05-ablation-a-small](ablation/05-ablation-a-small/experiment.v4.yaml) | 3, 5, 7, 9, 11 | 612 |
| [06-ablation-a-large](ablation/06-ablation-a-large/experiment.v4.yaml) | 13, 15 | 258 |
| [07-ablation-b-small](ablation/07-ablation-b-small/experiment.v4.yaml) | 3, 5, 7, 9, 11 | 700 |
| [08-ablation-b-large](ablation/08-ablation-b-large/experiment.v4.yaml) | 13, 15 | 280 |
| **Total** | | **2,190** |

The Tesseract long-beam reference has its own campaign in the ablation
directory. [Reference configuration](ablation/09-tesseract-long-beam/config.yaml)

The ensemble sweep uses `M = 1, 2, 4, 8, 12, 16, 24, 32, 64` at
`p = 0.0008, 0.001` with relift disabled. The relift sweep uses
`K = 1, 2, 3, 4, 5` at `p = 0.0008, 0.001, 0.002` with one unperturbed
member. It includes the `K = 0` control at `p = 0.002`. At the other two
rates, get that control from the ensemble sweep's `M = 1` result.

The main grid uses `p = 0.0005, 0.0006, 0.0007, 0.0008, 0.0009, 0.001,
0.0015, 0.002, 0.0025, 0.003` at all seven distances. The 14 ablations
vary ensemble size, cross-color relift depth, the final correction-weight
objective, and correlated matching. A0 uses Lee's shared-color selection.
A1 is the independent-color baseline. A-series cases score CSS base
marginals directly. B-series cases use global raw-fault scoring with explicit
`raw`/`none`/`error` preprocessing to preserve the DEM's ordered, unmerged
fault mechanisms. All cases use strict support, beam width 32, correlation
beam width 4, conditional relift depth 0, and search early stopping. Stage 1
perturbation strength is 0 with one ensemble member and 1 with more members.
[Decoder adapter](../src/chromalift/integrations/qec_decoder_sim.py)

At sweep distances, campaigns 01–02 own A1 and A2 at `p = 0.0008, 0.001`.
Campaigns 03–04 own A1 at `p = 0.002` and A3-K2 and A3-K4 at all three
relift sweep rates. Source selection omits those cases from campaigns 05–06
and includes them at every other point in the main grid. A0, A4-K2,
A4-K4, and every B-series configuration cover the full main grid. The
union contains 1,960 main cases, 140 additional ensemble cases, and 90
additional relift cases. [Case ownership manifest](subthreshold_cases.csv)

The manifest maps campaign, source group, physical parameters, decoder alias,
and scientific settings for each planned case. Prepared locks record the
materialized circuit and DEM identities, the resolved perturbation seed and
the simulator's `sample_set_id` and `decoder_case_id`.

## Sampling and pairing

Every campaign uses root seed `840173`. The simulator evaluates the Wilson
stopping rule independently for each decoder case in blocks of 256 shots.
A case stops when it reaches a 5% relative half-width for the 95% Wilson
interval on logical mismatch, 1,600 logical errors, or 100,000,000 shots.
The accepted block can cross the error target. The coordinator discards
already-dispatched work beyond the stopping prefix. The summary records the
committed counts, stopping interval, achieved precision, and stopping reason.
[Stopping
rule](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/statistics.py#L196-L220) ·
[Block admission](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/dataset/admission.py#L67-L107)

Pair rows by the verified `sample_set_id` and absolute `shot_id` within
each memory basis. Compare only the common committed prefix of the cases
in the comparison. The physical DEM, sampling protocol, root seed, and Stim
implementation determine sampling compatibility. ChromaLift's
`chromalift-sample-set-shot-v1` policy uses requested seed `0` and stream
`chromalift-subthreshold-v1` throughout. The native generator keys the
stream to each absolute shot and sector/color. The first member is
unperturbed. The subsequent members of a smaller ensemble are a prefix of
the larger ensemble's generated members. [Simulator
sampling](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/sampling.py) ·
[Native ensemble loop](../cpp/decoder/baseline.cc)

The historical A0 dataset used `lee-reproduction-a0-shared`, a different
RNG stream recorded in the decoder-case identity even with perturbation
disabled. Its stopping criteria were a one-million-shot cap and a
1,000-error target. The simulator supports changing stopping budgets
for a compatible case in its existing dataset. The new A0 stream and
dataset identity require fresh cases for this campaign. Keep the historical
dataset as Lee reproduction evidence. An overlapping historical and current
development point produced identical circuit and DEM bytes, but different
sample IDs under different catalog environment provenance. Use matching
installed dependencies on every compute node so paired campaigns resolve
the same source and sample IDs. [Case identity
implementation](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/dataset/identity.py) ·
[Checkpoint policy epochs](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/storage/dataset.py#L393-L449)

## PBS execution

Install ChromaLift, the simulator and the catalog in the shared Apptainer
virtual environment on a compute node before submitting these jobs. Case 09
also uses the official `tesseract-decoder==0.1.1.dev20261117025421` wheel
and its `DetectorOrderMethod.Index` API. The PBS scripts use
`${QEC_EXEC:-$HOME/containers/qec-decoder/bin/qec-exec}` for preparation,
preflight and decoding. [Shared environment setup](https://github.com/AKTKN/qec-decoder-sim/blob/main/docs/development/package_first/PBS.md)

Each job requests one node with 96 CPUs and `mem=350gb`. Its local runtime
sets `execution.cpus: 96`, including the coordinator, and
`execution.memory_limit: 350GiB`. The helper limits native thread pools to
one thread and the simulator checks the CPU affinity and memory visible
inside the container. The runtime admits workers and sizes IPC for the
available headroom while keeping the decoder microbatch at 32 shots. For a
different allocation, use a separate runtime with matching CPU and memory
settings and preserve relative storage paths. [Simulator
main used for verification](https://github.com/AKTKN/qec-decoder-sim/commit/0d80951699fede01057d6d233b0a6c3f7bb19b82) ·
[Catalog main used for verification](https://github.com/AKTKN/qec-benchmark-catalog/commit/21c784829d33a489a3ee350652865293ab7d5b14) ·
[ChromaLift decoder baseline](https://github.com/AKTKN/chromalift/commit/0f5cad3b85dbc2baae233b444f450c1f5a38487e)

The experiment files live in `benchmarks/`. For a fresh site deployment,
copy the campaign files from `benchmarks/parametersweep/` to
`cluster/param_sweep/` and from `benchmarks/ablation/` to `cluster/ablation/`.
Preserve the individual campaign directory names. Git ignores `cluster/`,
which holds the deployed copies beneath the checkout root.

```text
cluster/
├── logs/
├── param_sweep/
│   ├── 01-ensemble-small/
│   ├── 02-ensemble-large/
│   ├── 03-relift-small/
│   └── 04-relift-large/
└── ablation/
    ├── 05-ablation-a-small/
    ├── 06-ablation-a-large/
    ├── 07-ablation-b-small/
    ├── 08-ablation-b-large/
    └── 09-tesseract-long-beam/
```

Each campaign directory holds its scientific YAML, `runtime.yaml`, and
its PBS script. The job prepares `prepared/apptainer/benchmark.lock.json` and the
rest of the bundle beside it. Each profile sets `storage.path` to
`results` and `checkpoint` to `auto`, so results and checkpoints stay
in that campaign's `results/` directory. With the default storage profile,
the writer stages segment files in the durable point directory. A site
with verified writable node-local space can bind that directory and set
`storage.scratch` in a job-specific runtime.
At the live site, submit `cluster/param_sweep/01-ensemble-small/run.apptainer.pbs.sh`.
It reads `runtime.apptainer.yaml` in the same directory. The previously submitted
job has its original launcher and profile.

Create the shared log directory and submit from the repository root.
ChromaLift keeps stdout and stderr merged and PBS assigns an output filename
in `cluster/logs/`. Tesseract writes its existing `tesseract-long-beam.o`
and `tesseract-long-beam.e` files in the same directory. [PBS output paths](https://help.altair.com/2024.1.0/PBS%20Professional/PBSReferenceGuide2024.1.pdf#page=239)

```sh
mkdir -p cluster/logs
```

An optional preflight-only job prepares the campaign offline on
its compute node and prints the detected allocation and per-point resource
plan. Use this mode for campaigns 01–09 to inspect workers, summed models
per worker, native scratch, IPC slots, writer capacity, and
`planning_storage_bytes`. Check the results filesystem and site quota
against the estimates. Wait for diagnostics to finish before using the
allocation for production. [Simulator
preflight](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/campaign/execution.py#L83-L125)

```sh
qsub -v PREFLIGHT_ONLY=1 cluster/param_sweep/01-ensemble-small/run.pbs.sh
```

Submit the four sweeps first, with at most four jobs active. Use `qstat`
for job state and check the campaign's `results/points/*/progress.json`
files for committed counts during the run. The simulator writes a point's
`summary.json` when it closes the point, reports campaign completion in
its final JSON, and saves an execution receipt under `results/executions/`.

```sh
qsub cluster/param_sweep/01-ensemble-small/run.pbs.sh
qsub cluster/param_sweep/02-ensemble-large/run.pbs.sh
qsub cluster/param_sweep/03-relift-small/run.pbs.sh
qsub cluster/param_sweep/04-relift-large/run.pbs.sh
qstat
```

After the four sweeps complete, submit the four ablation campaigns.

```sh
qsub cluster/ablation/05-ablation-a-small/run.pbs.sh
qsub cluster/ablation/06-ablation-a-large/run.pbs.sh
qsub cluster/ablation/07-ablation-b-small/run.pbs.sh
qsub cluster/ablation/08-ablation-b-large/run.pbs.sh
```

Submit the Tesseract reference when a slot is available.

```sh
qsub cluster/ablation/09-tesseract-long-beam/run.pbs
```

### Resuming campaigns

Repeat the same `qsub` command after the previous job exits. Each script
serializes preparation with a per-campaign file lock and reuses the
existing `prepared/apptainer/benchmark.lock.json`, including one from a
finished preflight. ChromaLift checks the scientific YAML digest and the
simulator verifies each lock's inputs and implementation. The run resumes
from compatible committed prefixes in the campaign's results directory.
If an installed implementation changes, set `LOCK_FILE` to a fresh
preparation directory and keep the prior bundle and results. A different
decoder binary or sampler fingerprint can create new case or sample
identities even with the same version string. Set `PREFLIGHT_ONLY=1` for a
preflight on an existing lock and checkpoint. [Lock
verification](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/campaign/lock.py#L312-L357)

To resume a run created under the previous layout, keep the original
prepared bundle and results in place. Copy the new runtime profile to
`runtime.resume.yaml` and edit only `storage.path` to the absolute
path of the existing results directory. Copy the PBS script to
`run.resume.pbs.sh` and set its paths explicitly. For example, these
assignments resume the small ensemble campaign.

```bash
RUNTIME_FILE="cluster/param_sweep/01-ensemble-small/runtime.resume.yaml"
LOCK_FILE="/absolute/path/to/existing/lock-bundle/benchmark.lock.json"
```

Keep the existing checksum alongside its ChromaLift lock. The script
accepts that receipt when the configuration bytes match, even if the receipt
records the old path. The `REUSE_LOCK_JOB_ID` option now directs old
submissions to the explicit-path resume procedure. Submit the copy from the
repository root.

```sh
qsub cluster/param_sweep/01-ensemble-small/run.resume.pbs.sh
```

Submission uses host `qsub`. The documented generated-script dry run uses
a separate host Python environment. The direct PBS scripts above use the
shared container and their local runtime profiles. [Generated-script example](../docs/INTEGRATION.md#campaign-configuration)

## Results and storage

On a compute node, use the shared Apptainer environment to verify the
dataset and export a campaign summary from its committed checkpoint. The
summary has separate X and Z counts and both the analysis confidence
interval and the Wilson
stopping interval. It uses `logical_bit_parity_per_round` and the Lee
campaign's 95% Clopper–Pearson display intervals. Compute the Lee plot's
combined per-round estimate as `(L_X/N_X + L_Z/N_Z) / T` from the two
endpoint counts and their own denominators. [Summary and metric
implementation](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/dataset/reader.py)

```sh
QEC_EXEC=${QEC_EXEC:-$HOME/containers/qec-decoder/bin/qec-exec}
"$QEC_EXEC" qec-benchmark verify cluster/param_sweep/01-ensemble-small/results
"$QEC_EXEC" qec-benchmark summarize cluster/param_sweep/01-ensemble-small/results \
    --output cluster/param_sweep/01-ensemble-small/results/summary.csv
```

Use the simulator's dataset reader to stream committed shot rows.
Parquet segments preserve predictions, observed logical values, correction
weights, `chromalift.syndrome_consistent`, and nine `chromalift.*` counters
covering Stage 1, Stage 2, relift, correlation and joint scoring. The
weight descriptors declare CSS-variable versus raw-fault objectives.
Compare weights within their declared objective. Use counters for
operation counts. Aggregate multiprocessing wall time measures campaign
throughput, including setup and orchestration. [Dataset
reader and weights](../docs/INTEGRATION.md#campaign-configuration)

The maximum is 219 billion committed decoder rows. The simulator's
planning estimate is about 56.1 TB (decimal) at 256 bytes per row plus
point overhead. For scale, the existing A0 reproduction's compressed
Parquet segments occupied 58,316,290 bytes for 4,692,096 committed rows,
about 12.4 bytes per row. That ratio would still imply about 2.7 TB at
the full row cap. This is an illustration from A0. Actual size depends
on independent stopping and on the heavier decoders' counter and score
compressibility. The row cap therefore presents a multi-terabyte storage
risk even with compression. [Planner estimate
implementation](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/dataset/runner.py#L179-L200)

## Development validation

From the repository root with the development environment active, run
`python benchmarks/validate_subthreshold.py` to validate campaign and
runtime schemas, case coverage, and the checked-in manifest. Use
`--write-manifest` to regenerate the manifest when editing configs.
[Validation report](VALIDATION.md)
