# qec-decoder-sim integration

The optional adapter uses the simulator's protocol 2 external factory
`chromalift.integrations.qec_decoder_sim:create_decoder`. Install the
ChromaLift, simulator, and catalog wheels in the environment that will
prepare and run the campaign. The standalone ChromaLift API has no
simulator dependency. The pinned input and simulator revisions are in the
source inventory. [Sources](SOURCES.md) · [Protocol and scoring decision](decisions/0009-simulator-protocol.md)

## Prepared input and score mode

Use the full detector view with authoritative Chromobius basis and color
coordinates. `prepare_view(..., "full", color_coordinates=True)` and
`views: [full]` select the simulator's canonical `xyz` mode. Pass
`observable_bases` in the source's observable ID order. For a single
observable, the resolver can use a recorded X or Z `memory_basis` and
checks an explicit single basis against that record. The catalog's
Lee tri-optimal memory recipe supplies `logical_X` or `logical_Z` labels
and the corresponding memory basis. [Catalog transformation and validation](evidence/phase-00.md)

For `global_fault_mwe`, specify `input_dem: raw` and `merge_policy: none`
in preprocessing. The shared `DemMatrixModel` preserves the order and
priors of the original DEM mechanisms. Its manifest identifies the
reported raw-fault correction cost. The adapter rejects raw priors equal
to one in this mode because the simulator's original-prior formula uses
signed infinite log odds and the standalone score normalizes forced bits
to zero. Zero priors are allowed.

For `css_base`, omit preprocessing. The adapter prepares the raw color
view and supplies its own weight artifact identifying the projected CSS
variable domain and base prior convention. This mode supports the legacy
CSS baseline in the same paired campaign. The two modes share detector
samples and have their own correction-weight identities. For the Lee A0
reproduction, pass `color_selection: lee_shared` with the ordinary CSS
baseline settings. The resolved option participates in case identity and
uses the same protocol 2 correction-cost and metadata fields.
[Standalone scoring modes](decisions/0008-joint-search.md)

## Campaign configuration

The checked schema-4 campaign uses Lee tri-optimal X and Z memory at
distance 3, three rounds, and `p=0.001`. It pairs A0 CSS selection and
raw baseline rescoring with perturbation, relift, correlation, the full
default policy, and stock Chromobius. The six ChromaLift cases share a
requested seed and named stream on each physical point.
[Campaign fixture](../tests/fixtures/chromalift-campaign.yaml)

Save the prefix runtime as `prefix.yaml`. Runtime paths are relative to
this file.

```yaml
schema_version: 1
storage: {path: dataset-resumed, checkpoint: auto}
execution:
  cpus: 1
  memory_limit: 768MiB
  tuning: {task_shots: 4, decoder_microbatch_shots: 2, max_in_flight_tasks: 2}
scheduler: {kind: local}
```

Save `resume.yaml` with the same storage and memory settings. Set
`cpus` to 2, `task_shots` to 8 and `decoder_microbatch_shots` to 3.
These execution settings preserve the sampling and decoder identities.
Run from outside the checkout with `chromalift_checkout` set to the
checkout and `chromalift_python` set to the installed wheel interpreter.

```sh
bench() {
  env -u PYTHONPATH "$chromalift_python" -I -m qec_decoder_sim.benchmark "$@"
}
bench prepare "$chromalift_checkout/tests/fixtures/chromalift-campaign.yaml" \
  --output prepared/chromalift.lock.json --offline
bench preflight --lock prepared/chromalift.lock.json --runtime prefix.yaml
bench run --lock prepared/chromalift.lock.json --runtime prefix.yaml --max-shots 8
bench run --lock prepared/chromalift.lock.json --runtime resume.yaml
bench verify dataset-resumed
```

The preparation directory holds the portable source, model artifact
digests, plan, and implementation receipts. The checked workflow
extended eight shots per case to 24. All 336 rows in the 14 cases
matched an uninterrupted run, including shot IDs, actual and estimated
observables, costs, and typed metadata. `open_dataset("dataset-resumed")`
reads committed batches and case artifacts. Use `iter_batches` with a
full `decoder_case_id` to compare these columns and the `sample_set_id`.
`iter_cases` gives verified access to `weight.json`, `view.raw.dem`, and
`detector_map.json` through `read_case_artifact`.
[Simulator campaign contract](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/docs/development/platform_integration/campaign.md)

For PBS script generation, save `pbs.yaml` with the same execution
settings as `resume.yaml`, `storage.path` set to `dataset-pbs`, and
the following scheduler. Use the absolute interpreter path of the
installed wheel environment for `executable`.

```yaml
scheduler:
  kind: pbs
  cpus_per_node: 2
  memory: 2gb
  walltime: '00:10:00'
  environment: {kind: python, executable: /path/to/installed/environment/bin/python}
```

The checked dry run wrote two shell scripts and a job plan with seven
case IDs per point shard. No jobs were submitted.

```sh
bench submit --lock prepared/chromalift.lock.json --runtime pbs.yaml --output pbs-jobs --dry-run
```

## Direct factory use

For an existing source and detector batch, prepare the same full raw
view, then use `resolve_decoder` and `compile_resolved_decoder` from
`qec_decoder_sim.decoders`. Construct `DecoderPointContext` with the
actual sample-set ID and pass it to `resolve_decoder`. Supply the
factory's import string on `DecoderSpec.adapter`, the chosen options on
`DecoderSpec.parameters`, and the raw unmerged `DemMatrixSpec` on
`DecoderSpec.preprocessing` for global scoring. `compile_resolved_decoder`
accepts a `ResourceContext` with an optional `max_workspace_bytes` cap.

Call the compiled decoder with the detector rows and
`DecodeContext(sample_set_id, shot_ids, resolved.randomness)`. The
simulator supplies signed-int64 absolute shot IDs. For a standalone
comparison, use the resolved effective `perturbation_seed` with the same
detector rows and IDs. The protocol returns a `DecoderBatch` with
Boolean predictions, float64 correction costs, and selected scalar
metadata. [RNG, metadata and resource contracts](decisions/0009-simulator-protocol.md)
