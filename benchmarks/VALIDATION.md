# Subthreshold campaign validation

Validation used clean wheel builds from the three `main` commits below. The
remote branch heads and local source revisions matched on 2026-12-05 JST.
The isolated Python 3.12 environment used Stim 1.16.0, NumPy 2.5.5 and
PyArrow 26.0.1. The native test build used GNU C++ 11.4.0.
[ChromaLift 0f5cad3](https://github.com/AKTKN/chromalift/commit/0f5cad3b85dbc2baae233b444f450c1f5a38487e) ·
[Simulator 0d80951](https://github.com/AKTKN/qec-decoder-sim/commit/0d80951699fede01057d6d233b0a6c3f7bb19b82) ·
[Catalog 21c7848](https://github.com/AKTKN/qec-benchmark-catalog/commit/21c784829d33a489a3ee350652865293ab7d5b14)

## Configuration and native tests

| Check | Observed result |
| --- | --- |
| `python benchmarks/validate_subthreshold.py` | Eight campaign and eight runtime profiles parsed. The checked-in manifest matched byte for byte. Counts by campaign were 144, 36, 128, 32, 612, 258, 700 and 280. All 2,190 scientific cases had a single owner. |
| Python and integration suites | 201 passed, zero skipped. This includes the independent case-grid oracle and a cross-campaign duplicate inserted under a new alias, which the validator rejected. |
| Historical Lee oracle in a separate interpreter | 6 passed, zero skipped, with `CHROMALIFT_LEE_SOURCE` pointing to the pinned Lee `0eb3593` checkout's `src` directory. |
| `ctest --test-dir <native-build> --output-on-failure` | 7 passed. |
| Simulator sampling, dataset statistics, identity and execution regressions | 30 passed, zero skipped. |
| `bash -n` and isolated script execution | All eight scripts parsed and used their expected config, result and lock paths. Compatible lock reuse reached preflight and run. A changed YAML digest and an invalid reuse job ID were rejected. |

The regular suite ran with `python -I -m pytest -q tests` and excluded
`tests/integration/test_lee_baseline.py`, which was run separately to isolate
the historical import. An initial run reached a forked Chromobius installed
in the base Conda environment and failed the stock adapter test. Installing
the official Chromobius 1.1.1 wheel in the isolated environment resolved
that failure. [Independent tests](../tests/python/test_subthreshold_campaigns.py)

At distance 5, `p=0.0008`, the tests took shots 255 and 256 across a sampling
block boundary in each of the four scientific stages for both bases. For
each basis, the campaigns produced identical sample-set IDs, detector rows,
observables, absolute shot IDs and effective perturbation seeds. The actual
Stage 1 member corrections for all nine ensemble sizes matched their
prefixes of `M=64` in both sectors. The selected corrections passed
independent GF(2) syndrome and observable checks. The B-series corrections
also matched the original raw-fault log-odds score. A0 used Lee shared-color
selection. The CSS and raw scoring settings matched the ablation
table. B explicitly requires the unmerged matrix policy because the
simulator's automatic matrix default merges faults with the same detector
and observable support. [Campaign lock preparation](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/campaign/lock.py#L127-L151)

At distance 15, `p=0.003`, A0 and B4-K4 prepared offline in both X and Z
memory with 10,080 detectors. Per-basis sample-set IDs matched across the two
campaigns. The retained estimate was about 4.74 GiB for A0 and 50.80 GiB for
B4-K4 in either basis. The B4-K4 raw matrix occupied about 14.21 MiB. Strict
preparation also succeeded for all seven B cases at the distance-15 X and Z
points used in the resource check. The local planner rejected single-case
distance-15 runs on CPU and fallback memory.

Offline preparation and preflight covered the full 340-case preliminary
stage. Representative ablation locks added 119 cases. Across the preliminary
locks and the representative ablation locks, the 29 shared physical
selections had identical source circuit and raw DEM bytes, physical point
IDs and sample-set IDs. The check compared campaign locks prepared with
the same installed dependencies.

## Execution and checkpoint

A scratch copy of campaign 05 used distance 3, `p=0.003`, both memories,
and A0 and A4-K4. A preflight-only invocation prepared its lock, and the
same PBS script with that job's lock committed 16 shots per case. A CLI
restart used the same results and lock, increased the cap to 64 and the
local CPU request from one to two, and retained all case and sample IDs.
`qec-benchmark verify` verified four cases and 256 rows. All 256 committed
rows matched a fresh 64-shot run, including absolute shot IDs, observable
values, weights and counters. The summary export reported both confidence
intervals, achieved precision and the `max_shots` stopping reason for this
pilot. The PBS environment in this run was local with a single-host
nodefile. The cluster scheduler and storage quota remain unmeasured.

The historical A0 extraction has 40 physical/basis points, 30 overlapping
the new main grid. It used `lee-reproduction-a0-shared`, a one-million-shot
cap and a 1,000-error target. At `d=7`, `p=0.001`, X memory, the old and
current development circuit and DEM hashes agreed. The historical sample
ID started with `bcdb29a8` and the new development sample ID with
`c2de1857`, because the recorded catalog environment differed. The
historical environment recorded `ldpc` 2.4.1 and the development environment
omitted it. Even on a node with matching source provenance, the new stream
changes the case identity. Budget changes in the existing dataset can
extend a compatible case. The new A0 campaigns require fresh results.
[Dataset identity and case hashing](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/dataset/identity.py)

## Resource and storage planning

With the production runtime profiles the development host reported 20
affinity CPUs. The simulator rejected the 96-CPU request with
`execution.cpus requests 96, available allocation is 20`. Without a node
memory reservation it used its conservative 2 GiB fallback. With the
development CPU request in a temporary profile, admission at distance 15
required about 6.17 GB for A0 alone and 55.67 GB for B4-K4 alone, versus
about 1.66 GB available after reserves.

The table uses the simulator's off-node PBS preflight with a temporary
scheduler profile of 96 CPUs and `350gb` (350 GiB). It covers every
point of the sweeps and representative ablation points at every distance and
CSS source-roster category. Each preflight loaded a native-prepared lock.
The ablation checks used X memory at `p=0.0005`, plus `p=0.0008` and
`p=0.002` at the largest sweep distance in each A campaign and Z memory at
`d=15`, `p=0.003` in the large B campaign. Model memory includes every
active decoder in a physical point's roster, the prepared input charge and
worker overhead. Build scratch is the largest additional construction
allocation for one case. The table reports estimates and capacities from
the planner.

| Campaign | Workers | Model GiB per worker | Max build scratch GiB | IPC budget GiB | Writer capacity, shots/task | Capped storage TB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 01-ensemble-small | 8–95 | 2.69–34.87 | 0.37 | 2.40–43.75 | 13,481 | 3.69 |
| 02-ensemble-large | 5 | 59.17 | 0.63 | 15.74–15.76 | 13,481 | 0.92 |
| 03-relift-small | 9–95 | 2.31–32.99 | 0.37 | 2.92–43.75 | 20,223–24,268 | 3.28 |
| 04-relift-large | 5–6 | 50.12–55.95 | 0.63 | 10.23–31.87 | 20,223–24,268 | 0.82 |
| 05-ablation-a-small | 8–95 | 0.54–36.23 | 0.37 | 5.32–43.75 | 17,334–40,449 | 15.68 |
| 06-ablation-a-large | 3–10 | 28.49–96.34 | 0.99 | 4.26–24.55 | 17,334–40,449 | 6.61 |
| 07-ablation-b-small | 2–95 | 1.39–110.33 | 0.38 | 5.98–43.75 | 17,334 | 17.93 |
| 08-ablation-b-large | 1 | 187.21–293.43 | 1.02 | 20.28–43.75 | 17,334 | 7.17 |

The coordinator occupies one CPU. The summed model estimates limit worker
count at larger distances, especially the seven-case B roster at distance
15. The largest sampled microbatch scratch estimate was about 5.6 MiB per
worker at 32 shots. Every sampled plan admitted two minimum-size IPC slots
per worker. The per-task IPC share was tighter than the writer at distance
7 in the ensemble and relift checks, with minimum capacities of 7,538 and
13,084 shots respectively. The planner chooses actual task sizes dynamically.
Real worker throughput, RAM usage, and filesystem performance require a
compute-node pilot. [Resource planning implementation](https://github.com/AKTKN/qec-decoder-sim/blob/0d80951699fede01057d6d233b0a6c3f7bb19b82/src/qec_decoder_sim/benchmark/runtime/resources.py#L396-L560)

The capped storage column uses 256 bytes per row and 128 MiB per point store,
matching the simulator's planning floor for the observed schema. The 219
billion row cap across 330 campaign point stores gives about 56.11 TB. The
existing A0 extraction stored 4,692,096 rows in 58,316,290 Parquet bytes.
Applying that historical ratio as an illustration gives about 2.72 TB at
the cap. Actual results depend on when each case stops and how its rows
compress. No production Monte Carlo ran during validation.

## Cluster path migration

SHA-256 checks matched all 18 scientific and runtime YAML files before and
after relocation. The validator matched all 2,190 case records against
the earlier manifest, with a new `campaign_path` field for the deployed
directories. The Tesseract configuration still expands to 140 cases.

All nine launchers passed `bash -n`. A local shell harness verified that
they enter the submission directory and use nine distinct prepared locks
and results directories. Concurrent starts in a ChromaLift campaign and
the Tesseract campaign each prepared one lock. The ChromaLift preflight
and digest check exercised the reuse of a checksum receipt that named the
old configuration path. The two fixed Tesseract PBS log paths matched
their original directives. The ChromaLift scripts route their joined logs
to the shared `cluster/logs/` directory.

The independent campaign suite passed all 15 tests, and the full regular
Python and integration suite passed all 204 tests. The separate historical
Lee suite passed six tests, and CTest passed all seven native tests.

A bounded ChromaLift pilot used A0 and A4-K4 at distance 3, `p=0.003`, in
both bases. The old launcher prepared a lock in a scratch copy of the old
layout, and a capped run committed 16 shots per case. The relocated launcher
reused the original lock and results in place, extended each case to 64
shots, and matched all 256 rows from a fresh run under the new layout.
Both prepared locks retained their SHA-256 digests after reuse.

A separate native Tesseract pilot used the audited stock wheel
`0.1.1.dev20261117025421` with the supplied decoder parameters. It ran 16
shots for each memory basis at distance 3 and `p=0.003`. The rerun reused
the prepared lock, and `qec-benchmark verify` confirmed 32 rows across two
cases. Both pilots used local scratch copies of the launchers and simulated
PBS variables. Live scheduler submission and log routing remain untested.
