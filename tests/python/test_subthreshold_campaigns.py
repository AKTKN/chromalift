"""Coverage and bounded native checks for the subthreshold campaigns."""

import math
import shutil
import subprocess
import sys
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
import pytest
import stim

from chromalift import Decoder
from chromalift._model import compile_model

BENCHMARKS = Path(__file__).resolve().parents[2] / "benchmarks"
CAMPAIGNS = {
    "01-ensemble-small": 144,
    "02-ensemble-large": 36,
    "03-relift-small": 128,
    "04-relift-large": 32,
    "05-ablation-a-small": 612,
    "06-ablation-a-large": 258,
    "07-ablation-b-small": 700,
    "08-ablation-b-large": 280,
}
REFERENCE_CAMPAIGN = "09-tesseract-long-beam"
RECIPE = "color/666/color-code-stim-tri-optimal"
ADAPTER = "chromalift.integrations.qec_decoder_sim:create_decoder"
RNG = {"policy": "chromalift-sample-set-shot-v1", "rng_stream_id": "chromalift-subthreshold-v1"}
RAW = {"input_dem": "raw", "merge_policy": "none", "observable_conflicts": "error"}
ENSEMBLE_SIZES = (1, 2, 4, 8, 12, 16, 24, 32, 64)
MAIN_P = (0.0005, 0.0006, 0.0007, 0.0008, 0.0009, 0.001, 0.0015, 0.002, 0.0025, 0.003)
VARIANT_FIELDS = (
    "ensemble_size", "relift_depth", "final_score", "color_selection", "correlation_rounds",
)
TABLE = {
    # Ensemble size, relift depth, final score, color selection, correlation rounds.
    "a0": (1, 0, "css_base", "lee_shared", 0),
    "a1": (1, 0, "css_base", "independent", 0),
    "a2": (32, 0, "css_base", "independent", 0),
    "a3-k2": (1, 2, "css_base", "independent", 0),
    "a3-k4": (1, 4, "css_base", "independent", 0),
    "a4-k2": (32, 2, "css_base", "independent", 0),
    "a4-k4": (32, 4, "css_base", "independent", 0),
    "b0": (1, 0, "global_fault_mwe", "independent", 0),
    "b1-k2": (32, 2, "global_fault_mwe", "independent", 0),
    "b1-k4": (32, 4, "global_fault_mwe", "independent", 0),
    "b2": (1, 0, "global_fault_mwe", "independent", 1),
    "b3": (32, 0, "global_fault_mwe", "independent", 1),
    "b4-k2": (32, 2, "global_fault_mwe", "independent", 1),
    "b4-k4": (32, 4, "global_fault_mwe", "independent", 1),
}
COUNTERS = (
    "stage1_calls", "stage2_calls", "relift_iterations", "relift_cache_hits",
    "correlation_calls", "joint_score_calls", "joint_score_cache_hits",
    "infeasible_pairs", "retained_joint_pairs",
)


def _campaign_dir(name):
    stage = "parametersweep" if int(name[:2]) < 5 else "ablation"
    return BENCHMARKS / stage / name


def _deployment_dir(name):
    stage = "param_sweep" if int(name[:2]) < 5 else "ablation"
    return Path("cluster") / stage / name


def _expected_owners():
    expected = {}
    for d, p, basis, (alias, options) in product(range(3, 16, 2), MAIN_P, "XZ", TABLE.items()):
        series = alias[0]
        campaign_id = (5 if series == "a" else 7) + (d >= 13)
        size = "small" if d < 13 else "large"
        expected[d, p, basis, options] = f"{campaign_id:02d}-ablation-{series}-{size}"
    assert len(expected) == 1960

    for d, p, basis, m in product(range(5, 14, 2), (0.0008, 0.001), "XZ", ENSEMBLE_SIZES):
        options = (m, 0, "css_base", "independent", 0)
        expected[d, p, basis, options] = "02-ensemble-large" if d == 13 else "01-ensemble-small"
    assert len(expected) == 2100

    for d, p, basis, k in product(range(5, 14, 2), (0.0008, 0.001, 0.002), "XZ", range(6)):
        if k or p == 0.002:
            options = (1, k, "css_base", "independent", 0)
            expected[d, p, basis, options] = "04-relift-large" if d == 13 else "03-relift-small"
    assert len(expected) == 2190
    return expected


@pytest.fixture(scope="module")
def simulator_spec():
    return pytest.importorskip("qec_decoder_sim.campaign.spec")


def test_campaign_coverage_and_ownership(simulator_spec):
    seen = {}
    for name in CAMPAIGNS:
        spec = simulator_spec.load_campaign_spec(_campaign_dir(name) / "experiment.v4.yaml")
        assert spec.root_seed == 840173
        assert spec.policy.to_dict() == {
            "version": 2, "max_shots": 100_000_000, "max_errors": 1600,
            "target_relative_ci_half_width": 0.05, "confidence_level": 0.95,
            "error_metric": "logical_mismatch",
        }
        points = set()
        for source in spec.sources:
            assert source.spec.kind == "catalog" and source.spec.recipe == RECIPE
            assert spec.analysis[source.id].metric == "logical_bit_parity_per_round"
            params = source.spec.parameters
            assert params.keys() == {"distance", "rounds", "p", "memory_basis"}
            d, p, basis = params["distance"], params["p"], params["memory_basis"]
            assert params["rounds"] == 4 * d
            assert (d, p, basis) not in points
            points.add((d, p, basis))
            for decoder in spec.decoders:
                if source.id not in decoder.sources:
                    continue
                assert decoder.spec.adapter == ADAPTER and decoder.views == ("xyz",)
                assert decoder.randomness == RNG
                options = decoder.spec.parameters
                signature = tuple(options[key] for key in VARIANT_FIELDS)
                assert options == {
                    **dict(zip(VARIANT_FIELDS, signature, strict=True)),
                    "support_policy": "strict", "beam_width": 32, "perturbation_seed": 0,
                    "perturbation_alpha": float(options["ensemble_size"] > 1),
                    "correlation_beam_width": 4, "conditional_relift_depth": 0, "early_stopping": True,
                }
                prep = decoder.spec.preprocessing
                if options["final_score"] == "css_base":
                    assert prep is None
                else:
                    assert prep.to_dict() == {"version": 1, **RAW}
                if signature in TABLE.values():
                    assert TABLE[decoder.id] == signature
                scientific_case = (d, p, basis, signature)
                assert scientific_case not in seen, (scientific_case, seen.get(scientific_case), name)
                seen[scientific_case] = name
    assert Counter(seen.values()) == CAMPAIGNS
    assert seen == _expected_owners()


@pytest.mark.parametrize("name", (*CAMPAIGNS, REFERENCE_CAMPAIGN))
def test_runtime_and_pbs_paths(simulator_spec, name):
    folder = _campaign_dir(name)
    reference = name == REFERENCE_CAMPAIGN
    config = folder / ("config.yaml" if reference else "experiment.v4.yaml")
    assert simulator_spec.load_campaign_spec(config).sources
    runtime = simulator_spec.load_runtime_profile(folder / "runtime.yaml")
    assert runtime.storage.path == folder / "results"
    assert runtime.storage.checkpoint_interval is None
    assert runtime.scheduler.kind == "local" and runtime.logging.level == "summary"
    assert runtime.execution.cpus == 96 and runtime.execution.memory_limit == 350 * 1024**3
    assert runtime.execution.tuning.decoder_microbatch_shots == 32
    assert runtime.execution.tuning.task_shots is runtime.execution.tuning.ipc_buffer_bytes is None
    script = folder / ("run.pbs" if reference else "run.pbs.sh")
    subprocess.run(["bash", "-n", script], check=True)
    contents = script.read_text()
    lines = contents.splitlines()
    assert "#PBS -l select=1:ncpus=96:mem=350gb" in contents
    prefix = _deployment_dir(name)
    assert f'CONFIG_FILE="{prefix / config.name}"' in lines
    assert f'RUNTIME_FILE="${{RUNTIME_FILE:-{prefix / "runtime.yaml"}}}"' in lines
    assert f'LOCK_FILE="${{LOCK_FILE:-{prefix / "prepared/apptainer/benchmark.lock.json"}}}"' in lines
    assert 'cd "$PBS_O_WORKDIR"' in lines
    assert "benchmarks/parametersweep/" not in contents
    assert "benchmarks/ablation/" not in contents
    assert "experiments/chromalift_subthreshold/" not in contents
    assert "POINT_DIR" not in contents
    if reference:
        assert "#PBS -o cluster/logs/tesseract-long-beam.o" in lines
        assert "#PBS -e cluster/logs/tesseract-long-beam.e" in lines
    else:
        assert "#PBS -j oe" in lines
        assert "#PBS -o cluster/logs/" in lines


@pytest.mark.parametrize("name", ("01-ensemble-small", REFERENCE_CAMPAIGN))
def test_pbs_prepares_once_and_reruns_from_same_lock(tmp_path, monkeypatch, name):
    reference = name == REFERENCE_CAMPAIGN
    config_name = "config.yaml" if reference else "experiment.v4.yaml"
    script_name = "run.pbs" if reference else "run.pbs.sh"
    source = _campaign_dir(name)
    prefix = _deployment_dir(name)
    repo = tmp_path / "submission directory"
    campaign = repo / prefix
    campaign.mkdir(parents=True)
    for filename in (config_name, "runtime.yaml", script_name):
        shutil.copy2(source / filename, campaign)

    bin_dir = tmp_path / "test commands"
    bin_dir.mkdir()
    qec_exec = bin_dir / "qec-exec"
    qec_exec.write_text(
        r"""#!/usr/bin/env bash
set -eu
if [[ "$1" == --check-pbs ]]; then
    [[ "$2" == 96 && "$3" == 350 ]]
    exit
fi
[[ "$1" == qec-benchmark ]]
shift
printf '%s\n' "$*" >> "$PBS_TEST_CALLS"
case "$1" in
    prepare)
        [[ -f "$2" && "$3" == --output && ! -e "$4" && "$5" == --offline ]]
        printf '%s\n' 'prepared' > "$4"
        ;;
    run|preflight)
        [[ "$2" == --lock && -f "$3" && "$4" == --runtime && -f "$5" ]]
        ;;
    *) exit 1 ;;
esac
"""
    )
    qec_exec.chmod(0o755)
    calls = tmp_path / "calls"
    monkeypatch.setenv("QEC_EXEC", str(qec_exec))
    monkeypatch.setenv("PBS_TEST_CALLS", str(calls))
    monkeypatch.setenv("PBS_O_WORKDIR", str(repo))
    monkeypatch.setenv("PBS_JOBID", "111.test")
    monkeypatch.delenv("REUSE_LOCK_JOB_ID", raising=False)
    monkeypatch.delenv("RUNTIME_FILE", raising=False)
    monkeypatch.delenv("LOCK_FILE", raising=False)
    monkeypatch.setenv("PREFLIGHT_ONLY", "1")
    command = ["bash", campaign / script_name]

    historical_lock = campaign / "prepared/benchmark.lock.json"
    historical_lock.parent.mkdir()
    historical_lock.write_text("historical implementation\n")

    subprocess.run(command, cwd=tmp_path, check=True)
    monkeypatch.setenv("PBS_JOBID", "112.test")
    monkeypatch.delenv("PREFLIGHT_ONLY", raising=False)
    subprocess.run(command, cwd=tmp_path, check=True)

    lock = prefix / "prepared/apptainer/benchmark.lock.json"
    run_args = f"--lock {lock} --runtime {prefix / 'runtime.yaml'}"
    expected_calls = [
        f"prepare {prefix / config_name} --output {lock} --offline",
        f"preflight {run_args}",
        f"run {run_args}",
    ]
    assert calls.read_text().splitlines() == expected_calls
    assert historical_lock.read_text() == "historical implementation\n"
    if not reference:
        config = campaign / config_name
        config.write_bytes(config.read_bytes() + b"\n# changed since preparation\n")
        stale = subprocess.run(command, cwd=tmp_path, capture_output=True, check=False)
        assert stale.returncode != 0
        assert calls.read_text().splitlines() == expected_calls


def test_validator_reproduces_manifest_and_rejects_renamed_duplicate(simulator_spec, tmp_path):
    yaml = pytest.importorskip("yaml")
    validator = tmp_path / "benchmarks" / "validate_subthreshold.py"
    validator.parent.mkdir()
    manifest = validator.with_name("subthreshold_cases.csv")
    shutil.copyfile(BENCHMARKS / validator.name, validator)
    for name in CAMPAIGNS:
        folder = _campaign_dir(name)
        copy = validator.parent / folder.relative_to(BENCHMARKS)
        copy.mkdir(parents=True)
        for filename in ("experiment.v4.yaml", "runtime.yaml", "run.pbs.sh"):
            shutil.copy2(folder / filename, copy / filename)
    args = [sys.executable, str(validator)]
    subprocess.run([*args, "--write-manifest"], cwd=tmp_path.parent, check=True)
    assert manifest.read_bytes() == (BENCHMARKS / manifest.name).read_bytes()
    subprocess.run(args, cwd=tmp_path.parent, check=True)

    source = _campaign_dir("01-ensemble-small") / "experiment.v4.yaml"
    [baseline] = [decoder for decoder in yaml.safe_load(source.read_text())["decoders"]
                  if decoder["id"] == "a1"]
    config = validator.parent / "ablation" / "05-ablation-a-small" / "experiment.v4.yaml"
    destination = simulator_spec.load_campaign_spec(config)
    [overlap] = [entry.id for entry in destination.sources if entry.spec.parameters == {
        "distance": 5, "rounds": 20, "p": 0.0008, "memory_basis": "X",
    }]
    edited = yaml.safe_load(config.read_text())
    edited["decoders"].append({**baseline, "id": "same-science-new-alias", "sources": [overlap]})
    config.write_text(yaml.safe_dump(edited))
    error = subprocess.run(args, cwd=tmp_path.parent, capture_output=True, text=True, check=False)
    assert error.returncode != 0
    assert "duplicate scientific case" in (error.stdout + error.stderr).lower()


def _prepare_one(name, basis, tmp_path, simulator_spec, yaml):
    from qec_decoder_sim.campaign import prepare_campaign

    config = _campaign_dir(name) / "experiment.v4.yaml"
    document = yaml.safe_load(config.read_text())
    point = {"distance": 5, "rounds": 20, "p": 0.0008, "memory_basis": basis}
    [source] = [entry for entry in simulator_spec.load_campaign_spec(config).sources
                if entry.spec.parameters == point]
    cases = [entry for entry in document["decoders"] if source.id in entry["sources"]]
    cases = [{**entry, "sources": [source.id]} for entry in cases]
    document["sources"] = [{"id": source.id, "kind": "catalog", "recipe": RECIPE, "parameters": point}]
    document["analysis"]["metrics"] = {source.id: document["analysis"]["metrics"][source.id]}
    document["decoders"] = cases
    return prepare_campaign(document, output=tmp_path / name / "benchmark.lock.json", offline=True)


def _check_correction(trace, row, prediction, sectors, faults):
    # Multiply the selected support by the check and observable matrices over GF(2).
    detector_parity, observable_parity = set(), set()
    if "joint" in trace:
        support = trace["joint"]["beam"][0]["raw_support"]
        costs = []
        for index in support:
            fault = faults[index]
            prior = fault.args_copy()[0]
            costs.append(math.log1p(-prior) - math.log(prior))
            for target in fault.targets_copy():
                if target.is_relative_detector_id():
                    detector_parity ^= {target.val}
                elif target.is_logical_observable_id():
                    observable_parity ^= {target.val}
        assert trace["score"] == pytest.approx(math.fsum(costs), rel=2e-14, abs=2e-15)
    else:
        for basis, proof in trace["sectors"].items():
            if "beam" in proof:
                chosen = proof["beam"][0]
            else:
                chosen = next(candidate for candidate in proof["candidates"] if (
                    candidate["color"], candidate["member"]
                ) == (proof["selected_color"], proof["selected_member"]))
            sector = sectors[basis]
            for index in chosen["support"]:
                projected = sector["variables"][index]
                detector_parity ^= {sector["detector_ids"][d] for d in projected["detectors"]}
                observable_parity ^= set(projected["observables"])
    assert detector_parity == set(np.flatnonzero(row))
    assert observable_parity == set(np.flatnonzero(prediction))


@pytest.mark.parametrize("basis", ("X", "Z"))
def test_native_sampling_and_ensemble_prefixes(simulator_spec, tmp_path, monkeypatch, basis):
    pytest.importorskip("qec_benchmark_catalog")
    yaml = pytest.importorskip("yaml")
    from qec_decoder_sim.benchmark.sampling import unpack_detectors
    from qec_decoder_sim.benchmark.serial import PointExecutor
    from qec_decoder_sim.campaign.lock import point_from_lock

    monkeypatch.setenv("QEC_BENCHMARK_CATALOG_CACHE", str(tmp_path / "cache"))
    sample_ids, seeds = set(), set()
    rows_ref, truth_ref, native_model = None, None, None
    traces_by_size = {}
    for name in (campaign for campaign in CAMPAIGNS if campaign.endswith("-small")):
        lock = _prepare_one(name, basis, tmp_path, simulator_spec, yaml)
        [point] = lock.points
        prepared = point_from_lock(lock, point, lock.policy, matrices=True)
        executor = PointExecutor(prepared.plan)
        # Straddle a fixed sampler block boundary to exercise absolute shot IDs.
        sample_ids.add(point["sample_set_id"])
        shot_ids = np.array([255, 256], dtype=np.int64)
        num_detectors = prepared.plan.sampling_model.num_detectors
        rows = np.concatenate([unpack_detectors(block.packed_detectors[selection], num_detectors)
                               for block, selection in executor.sampler.spans(255, 257)])
        if native_model is None:
            dem = stim.DetectorErrorModel(prepared.plan.sampling_model.raw_dem)
            native_model = compile_model(dem, observable_bases=(basis,), support_policy="strict")
            sectors = native_model.debug_dict()["sectors"]
            faults = [item for item in dem.flattened() if item.type == "error"]
            rows_ref = rows
        np.testing.assert_array_equal(rows, rows_ref)

        for batch in executor.evaluate(255, 257, microbatch_shots=1).batches:
            np.testing.assert_array_equal(batch.shot_id, shot_ids)
            truth_ref = batch.actual_obs_value if truth_ref is None else truth_ref
            np.testing.assert_array_equal(batch.actual_obs_value, truth_ref)
            instance = prepared.plan.prepared_cases[batch.decoder_case_id]
            assert instance.resolved.protocol_version == 2
            assert instance.view.raw_dem == prepared.plan.sampling_model.raw_dem
            assert instance.view.detector_map == tuple(range(num_detectors))
            resolved = instance.resolved
            assert resolved.sample_set_id == batch.sample_set_id
            assert resolved.randomness.rng_stream_id == RNG["rng_stream_id"]
            assert resolved.randomness.requested_seed == 0
            seeds.add(resolved.randomness.effective_seed)
            options = dict(resolved.parameters)
            assert options["perturbation_seed"] == resolved.randomness.effective_seed
            assert options.pop("support_policy") == "strict"
            assert options.pop("observable_bases") == (basis,)
            native = Decoder(native_model, **options)
            matrix = instance.view.matrix_model
            weight = executor.descriptors[batch.decoder_case_id].correction_weight
            if native.final_score == "css_base":
                assert matrix is None and weight.variable_domain == "chromalift_css_variable"
            else:
                assert matrix.spec.to_dict() == {"version": 1, **RAW}
                assert matrix.num_mechanisms == matrix.num_source_mechanisms == len(faults)
                assert weight.variable_domain == "dem_matrix_variable"
            predictions, records = native._decode_batch_details(rows, shot_ids=shot_ids)
            np.testing.assert_array_equal(batch.decoder.estimated_obs_value, predictions)
            np.testing.assert_array_equal(batch.decoder.correction_weight, [item["score"] for item in records])
            assert set(batch.decoder.metadata) == {
                f"chromalift.{field}" for field in (*COUNTERS, "syndrome_consistent")
            }
            assert batch.decoder.metadata["chromalift.syndrome_consistent"].all()
            for row, prediction, trace in zip(rows, predictions, records, strict=True):
                assert ("selected_shared_color" in trace) == (batch.decoder_case_id == "a0_xyz")
                _check_correction(trace, row, prediction, sectors, faults)
            if name == "01-ensemble-small":
                traces_by_size[native.ensemble_size] = records

    assert len(sample_ids) == len(seeds) == 1
    assert set(traces_by_size) == set(ENSEMBLE_SIZES)
    for m, records in traces_by_size.items():
        for smaller, largest in zip(records, traces_by_size[64], strict=True):
            for sector in "XZ":
                candidates = smaller["sectors"][sector]["candidates"]
                reference = largest["sectors"][sector]["candidates"]
                assert len(candidates) == 3 * m
                assert candidates == [candidate for candidate in reference if candidate["member"] < m]
