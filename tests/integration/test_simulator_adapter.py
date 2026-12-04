"""Protocol-2 acceptance gates against installed catalog and simulator wheels."""

from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import numpy as np
import pytest
import stim

from chromalift import Decoder, NoFeasiblePairError
from chromalift._model import compile_model

pytest.importorskip("qec_decoder_sim")
pytest.importorskip("qec_benchmark_catalog")

from qec_decoder_sim.benchmark import open_dataset
from qec_decoder_sim.campaign import (
    load_campaign_lock,
    load_runtime_profile,
    preflight_campaign,
    prepare_campaign,
    run_campaign,
)
from qec_decoder_sim.campaign.pbs import submit_campaign
from qec_decoder_sim.decoder_api import (
    DecodeContext,
    DecoderDescriptorV2,
    DecoderPointContext,
    PreparedView,
    ResourceContext,
    RngIdentity,
    matrix_correction_weight,
)
from qec_decoder_sim.decoders import (
    DecoderSpec,
    ResolvedDecoderSpec,
    compile_decoder,
    compile_resolved_decoder,
    decoder_requirements,
    estimate_resources,
    resolve_decoder,
    verify_implementation,
)
from qec_decoder_sim.dem_manager import DemMatrixSpec, build_dem_matrices
from qec_decoder_sim.inputs import SourceSpec, prepare_input, prepare_source, prepare_view


CHROMALIFT_FACTORY = "chromalift.integrations.qec_decoder_sim:create_decoder"
_RECIPE = "color/666/color-code-stim-tri-optimal"
_RAW_MATRIX = DemMatrixSpec(input_dem="raw", merge_policy="none")
_RNG_POLICY = "chromalift-sample-set-shot-v1"
_SAMPLE_SET = "839bd3e07ce0d5aada1c378ca4539663" * 2
_REQUESTED_SEED = 2**64 - 63
_STREAM = "paired-π"
_COUNTERS = (
    "stage1_calls",
    "stage2_calls",
    "relift_iterations",
    "relift_cache_hits",
    "correlation_calls",
    "joint_score_calls",
    "joint_score_cache_hits",
    "infeasible_pairs",
    "retained_joint_pairs",
)
_DISABLED_SEARCH = {
    "ensemble_size": 1,
    "relift_depth": 0,
    "correlation_rounds": 0,
    "conditional_relift_depth": 0,
}


def _seed(requested, sample_set, stream):
    stream_bytes = stream.encode("utf-8")
    message = b"".join(
        (
            _RNG_POLICY.encode("ascii"),
            bytes(1),
            requested.to_bytes(8, byteorder="little"),
            bytes.fromhex(sample_set),
            len(stream_bytes).to_bytes(8, byteorder="little"),
            stream_bytes,
        )
    )
    return int.from_bytes(hashlib.sha256(message).digest()[:8], byteorder="little")


def _file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _artifact_digest(record):
    content = json.dumps(record, separators=(",", ":"), sort_keys=True, allow_nan=False)
    return hashlib.sha256(content.encode()).hexdigest()


def _catalog_point(tmp_path, basis, preprocessing=_RAW_MATRIX):
    params = {"distance": 3, "rounds": 3, "p": 0.001, "memory_basis": basis}
    source = prepare_source(
        SourceSpec("catalog", recipe=_RECIPE, parameters=params),
        cache_dir=tmp_path / "cache",
        offline=True,
    )
    view = prepare_view(source, "full", color_coordinates=True, preprocessing=preprocessing)
    point = DecoderPointContext(
        _SAMPLE_SET, source.source_id, "tiny-tri-optimal", view.model_hash, source.parameters
    )
    return source, view, point


def _spec(parameters=None, *, preprocessing=_RAW_MATRIX, metadata=None):
    return DecoderSpec(CHROMALIFT_FACTORY, parameters or {}, metadata, preprocessing)


def _context(resolved, shot_ids):
    return DecodeContext(resolved.sample_set_id, np.asarray(shot_ids, dtype=np.int64), resolved.randomness)


def _batch_matches(actual, predictions, weights, counters):
    np.testing.assert_array_equal(actual.estimated_obs_value, predictions)
    np.testing.assert_array_equal(actual.correction_weight, weights)
    assert actual.estimated_obs_value.dtype == np.bool_
    assert actual.correction_weight.dtype == np.float64
    expected_names = {f"chromalift.{name}" for name in _COUNTERS}
    expected_names.add("chromalift.syndrome_consistent")
    assert set(actual.metadata) == expected_names
    consistent = actual.metadata["chromalift.syndrome_consistent"]
    assert consistent.dtype == np.bool_ and np.all(consistent)
    for name in _COUNTERS:
        values = actual.metadata[f"chromalift.{name}"]
        assert values.dtype == np.uint64 and values.shape == (len(weights),)
        np.testing.assert_array_equal(values, counters[name])


@pytest.mark.parametrize("basis", ["X", "Z"])
def test_protocol2_raw_adapter_matches_standalone_and_actual_matrix(tmp_path, basis):
    source, view, point = _catalog_point(tmp_path, basis)
    spec = _spec({"perturbation_seed": _REQUESTED_SEED})
    assert decoder_requirements(spec).color_coordinates
    assert decoder_requirements(spec).matrix_input
    assert view.mode == "xyz" and view.detector_map == tuple(range(source.num_detectors))
    assert view.decomposed_dem is None and view.raw_dem == prepare_input(source).raw_dem
    assert {item.basis for item in source.detector_annotations} == {"X", "Z"}

    options = {"policy": _RNG_POLICY, "rng_stream_id": _STREAM}
    resolved = resolve_decoder(spec, view, point=point, randomness=options)
    expected_seed = _seed(_REQUESTED_SEED, _SAMPLE_SET, _STREAM)
    assert resolved.adapter == CHROMALIFT_FACTORY and resolved.protocol_version == 2
    assert resolved.sample_set_id == _SAMPLE_SET
    assert resolved.parameters["observable_bases"] == (basis,)
    assert resolved.randomness == RngIdentity(
        _RNG_POLICY, _STREAM, _REQUESTED_SEED, expected_seed, resolved.randomness.native_version
    )
    assert resolved.randomness.native_version
    assert resolved.parameters["perturbation_seed"] == expected_seed
    assert resolved.implementation["factory"] == CHROMALIFT_FACTORY
    origins = verify_implementation(resolved)
    [native] = [
        dep for dep in resolved.implementation["dependencies"]
        if dep["module"] == "chromalift._chromalift"
    ]
    assert native["distribution"] == "chromalift"
    assert native["sha256"] == _file_digest(origins[native["module"]])
    adapter_module = CHROMALIFT_FACTORY.split(":")[0]
    assert resolved.implementation["sources"][adapter_module] == _file_digest(origins[adapter_module])

    for sample_set, stream in [(point.sample_set_id, "other"), ("5d" * 32, _STREAM)]:
        alternate = resolve_decoder(
            spec, view, point=replace(point, sample_set_id=sample_set),
            randomness={**options, "rng_stream_id": stream},
        )
        assert alternate.randomness.effective_seed == _seed(_REQUESTED_SEED, sample_set, stream)
        assert alternate.randomness.effective_seed != expected_seed
        assert alternate.implementation == resolved.implementation

    record = json.loads(json.dumps(resolved.to_dict()))
    reloaded = ResolvedDecoderSpec.from_dict(record)
    assert reloaded == resolved
    adapter = compile_resolved_decoder(reloaded, view)
    descriptor = adapter.descriptor
    assert isinstance(descriptor, DecoderDescriptorV2)
    assert descriptor.batch_invariant and descriptor.dem_kind == "raw"
    assert descriptor.metadata_roles == (("syndrome_consistent", "chromalift.syndrome_consistent"),)
    model = view.matrix_model
    assert descriptor.correction_weight == matrix_correction_weight(model.model_hash)
    assert _artifact_digest(model.manifest()) == model.model_hash
    assert model.input_dem_sha256 == hashlib.sha256(view.raw_dem.encode()).hexdigest()
    np.testing.assert_array_equal(model.source_to_column, np.arange(model.num_mechanisms))
    for name, unit in descriptor.iteration_units:
        assert unit and name in {f"chromalift.{key}" for key in _COUNTERS}
    estimate = estimate_resources(resolved, view)
    assert estimate.kind == "conservative" and estimate.threads == 1
    assert 0 < estimate.retained_bytes <= estimate.construction_peak_bytes

    dem = stim.DetectorErrorModel(view.raw_dem)
    samples, _, _ = dem.compile_sampler(seed=1099).sample(96)
    assert samples.any() and (~samples.any(axis=1)).any()
    ids = np.arange(len(samples), dtype=np.int64) * 17 + 2**40
    standalone = Decoder.from_dem(dem, **resolved.parameters)
    predictions, weights, counters = standalone._decode_batch_metrics(samples, shot_ids=ids)
    assert np.any(counters["joint_score_calls"]) and np.any(counters["correlation_calls"])
    batch = adapter.decode_batch(samples, _context(resolved, ids))
    assert batch.estimated_obs_value.shape == (len(samples), view.num_observables)
    assert estimate.output_bytes_per_shot >= batch.nbytes // len(samples)
    _batch_matches(batch, predictions, weights, counters)

    # Check raw-fault costs and syndromes against the simulator's independent
    # matrix conversion, using no evaluator truth.
    traced_predictions, details = standalone._decode_batch_details(samples, shot_ids=ids)
    np.testing.assert_array_equal(traced_predictions, predictions)
    for index, shot in enumerate(details):
        joint = shot["joint"]
        correction = np.zeros(model.num_mechanisms, dtype=np.uint8)
        correction[joint["beam"][0]["raw_support"]] = 1
        np.testing.assert_array_equal((model.H @ correction) % 2, samples[index])
        np.testing.assert_array_equal((model.O @ correction) % 2, predictions[index])
        chosen_priors = model.priors[correction != 0]
        expected_cost = math.fsum(math.log1p(-p) - math.log(p) for p in chosen_priors)
        assert weights[index] == pytest.approx(expected_cost, abs=2e-14, rel=2e-14)
        assert {name: counters[name][index] for name in _COUNTERS} == {
            "stage1_calls": shot["stage1_calls"],
            "stage2_calls": shot["stage2_calls"],
            "relift_iterations": shot["relift_iterations"] + joint["conditional_relift_iterations"],
            "relift_cache_hits": shot["relift_cache_hits"] + joint["conditional_relift_cache_hits"],
            "correlation_calls": joint["contexts"],
            "joint_score_calls": joint["score_calls"],
            "joint_score_cache_hits": joint["cache_hits"],
            "infeasible_pairs": joint["infeasible_pairs"],
            "retained_joint_pairs": len(joint["beam"]),
        }

    other_worker = compile_resolved_decoder(reloaded, view)
    order = np.random.default_rng(23).permutation(len(samples))
    for selected in (order[:1], order[1:11], order[11:], order[:0]):
        shuffled = other_worker.decode_batch(samples[selected].astype(np.uint64), _context(resolved, ids[selected]))
        _batch_matches(
            shuffled, predictions[selected], weights[selected],
            {name: values[selected] for name, values in counters.items()},
        )


def test_css_ablation_declares_its_own_prior_model_and_cost(tmp_path):
    _, view, point = _catalog_point(tmp_path, "X", preprocessing=None)
    spec = _spec({**_DISABLED_SEARCH, "final_score": "css_base"}, preprocessing=None)
    assert not decoder_requirements(spec).matrix_input
    resolved = resolve_decoder(spec, view, point=point)
    assert resolved.preprocessing is None and view.matrix_model is None
    adapter = compile_resolved_decoder(resolved, view)
    descriptor = adapter.descriptor
    weight = descriptor.correction_weight
    assert descriptor.dem_kind == "raw" and descriptor.metadata_roles == ()
    assert weight.formula == "prior_log_odds_sum" and weight.log_base == "e"
    assert weight.variable_domain == "chromalift_css_variable"
    assert weight.probability_source == "chromalift_css_base_marginals_fixed_zero"
    assert weight.model_hash == _artifact_digest(adapter.weight_artifact)

    dem = stim.DetectorErrorModel(view.raw_dem)
    samples, _, _ = dem.compile_sampler(seed=1902).sample(64)
    ids = np.arange(128, 128 + len(samples), dtype=np.int64)
    standalone = Decoder.from_dem(dem, **resolved.parameters)
    predictions, weights, counters = standalone._decode_batch_metrics(samples, shot_ids=ids)
    actual = adapter.decode_batch(samples, _context(resolved, ids))
    _batch_matches(actual, predictions, weights, counters)
    assert samples.any()
    assert all(not np.any(counters[name]) for name in _COUNTERS[4:])
    sectors = compile_model(dem, observable_bases=("X",)).debug_dict()["sectors"]
    _, details = standalone._decode_batch_details(samples, shot_ids=ids)
    for syndrome, prediction, cost, shot in zip(samples, predictions, weights, details, strict=True):
        reconstructed = np.zeros_like(syndrome)
        flips = np.zeros_like(prediction)
        selected_weights = []
        for basis, sector in shot["sectors"].items():
            color = sector["selected_color"]
            if color is None:
                continue
            [selected] = [candidate for candidate in sector["candidates"] if candidate["color"] == color]
            projection = sectors[basis]
            for variable_id in selected["support"]:
                variable = projection["variables"][variable_id]
                detectors = [projection["detector_ids"][local] for local in variable["detectors"]]
                reconstructed[detectors] ^= True
                flips[variable["observables"]] ^= True
                selected_weights.append(variable["log_odds"])
        np.testing.assert_array_equal(reconstructed, syndrome)
        np.testing.assert_array_equal(flips, prediction)
        assert cost == pytest.approx(math.fsum(selected_weights), rel=2e-14, abs=2e-14)
    with pytest.raises(ValueError, match="matrix"):
        compile_decoder(replace(spec, preprocessing=_RAW_MATRIX), view, point=point)


def test_generic_external_factory_resolves_and_executes_lee_shared(tmp_path):
    _, view, point = _catalog_point(tmp_path, "Z", preprocessing=None)
    options = {**_DISABLED_SEARCH, "final_score": "css_base"}
    implied = resolve_decoder(_spec(options, preprocessing=None), view, point=point)
    explicit = resolve_decoder(
        _spec({**options, "color_selection": "independent"}, preprocessing=None), view, point=point,
    )
    shared_spec = _spec({**options, "color_selection": "lee_shared"}, preprocessing=None)
    assert not decoder_requirements(shared_spec).matrix_input
    shared = resolve_decoder(shared_spec, view, point=point)
    assert implied.parameters == explicit.parameters
    assert implied.parameters["color_selection"] == "independent"
    assert shared.parameters["color_selection"] == "lee_shared"
    assert shared.parameters["observable_bases"] == implied.parameters["observable_bases"]
    assert shared.preprocessing is None and view.matrix_model is None

    adapter = compile_resolved_decoder(shared, view)
    independent = compile_resolved_decoder(implied, view)
    assert adapter.descriptor.correction_weight == independent.descriptor.correction_weight
    dem = stim.DetectorErrorModel(view.raw_dem)
    rows, _, _ = dem.compile_sampler(seed=8840).sample(32)
    ids = np.arange(len(rows), dtype=np.int64) + 2**41
    standalone = Decoder.from_dem(dem, **shared.parameters)
    assert standalone.search_policy != Decoder.from_dem(dem, **implied.parameters).search_policy
    prediction, cost, counters = standalone._decode_batch_metrics(rows, shot_ids=ids)
    _batch_matches(adapter.decode_batch(rows, _context(shared, ids)), prediction, cost, counters)
    wrong = _spec({**options, "color_selection": "lee_shared", "relift_depth": 1}, preprocessing=None)
    with pytest.raises(ValueError, match="lee_shared|relift_depth"):
        resolve_decoder(wrong, view, point=point)


def _synthetic_view(raw_dem, *, matrix_spec=_RAW_MATRIX, detector_map=None):
    dem = stim.DetectorErrorModel(raw_dem)
    mapping = tuple(range(dem.num_detectors)) if detector_map is None else detector_map
    return PreparedView(
        "xyz", dem.num_detectors, dem.num_observables, mapping, raw_dem, raw_dem,
        hashlib.sha256(raw_dem.encode()).hexdigest(), color_coordinates=True,
        matrix_model=build_dem_matrices(raw_dem, spec=matrix_spec, detector_map=mapping),
    )


@pytest.mark.parametrize("bad_view", ["unverified-color", "split", "detector-map", "merged", "decomposed"])
def test_rejects_unsupported_view_and_matrix(tmp_path, bad_view):
    source, view, point = _catalog_point(tmp_path, "Z")
    preprocessing = _RAW_MATRIX
    if bad_view == "unverified-color":
        view = replace(view, color_coordinates=False)
        message = "basis/color"
    elif bad_view == "split":
        view = prepare_view(source, "z_only", color_coordinates=True, preprocessing=preprocessing)
        message = "full|xyz"
    elif bad_view == "detector-map":
        # An internally consistent matrix and view cannot legitimize source reordering.
        view = replace(
            prepare_view(
                source, "explicit", color_coordinates=True, preprocessing=preprocessing,
                detector_map=tuple(reversed(view.detector_map)),
            ),
            mode="xyz",
        )
        message = "detector|identity|order"
    elif bad_view == "merged":
        preprocessing = DemMatrixSpec(merge_policy="detector_and_observable")
        view = prepare_view(source, "full", color_coordinates=True, preprocessing=preprocessing)
        message = "merge|unmerged|preprocessing"
    else:
        preprocessing = DemMatrixSpec(input_dem="decomposed", merge_policy="none")
        view = _synthetic_view(
            "error(0.1) D0 L0\ndetector(0, 0, 0, 3) D0",
            matrix_spec=preprocessing,
        )
        message = "decomposed|raw|preprocessing"
    with pytest.raises(ValueError, match=message):
        compile_decoder(_spec(preprocessing=preprocessing), view, point=point)


@pytest.mark.parametrize("coordinates", ["0, 0, 0", "0, 0, 0, 6", "0, 0, 0, 0.5"])
def test_verified_flag_does_not_bypass_coordinate_validation(coordinates):
    view = _synthetic_view(f"error(0.1) D0 L0\ndetector({coordinates}) D0")
    point = DecoderPointContext(_SAMPLE_SET, view_id=view.model_hash, parameters={"memory_basis": "X"})
    with pytest.raises(ValueError, match="coord|color|basis"):
        compile_decoder(_spec(_DISABLED_SEARCH), view, point=point)


def test_rejects_incompatible_parameters_rng_and_resource_admission(tmp_path):
    _, view, point = _catalog_point(tmp_path, "X")
    with pytest.raises(ValueError, match="basis|observable|memory"):
        resolve_decoder(_spec({"observable_bases": ["Z"]}), view, point=point)
    with pytest.raises(ValueError, match="metadata|unknown"):
        compile_decoder(_spec(metadata=("chromalift.confidence",)), view, point=point)
    with pytest.raises(ValueError, match="point|sample"):
        resolve_decoder(_spec(), view)
    with pytest.raises(ValueError, match="[Pp]olicy|randomness"):
        resolve_decoder(_spec(), view, point=point, randomness={"policy": "sequential"})
    with pytest.raises(ValueError, match="stream"):
        resolve_decoder(_spec(), view, point=point, randomness={"rng_stream_id": ""})
    with pytest.raises((TypeError, ValueError), match="ensemble"):
        resolve_decoder(_spec({"ensemble_size": True}), view, point=point)
    resolved = resolve_decoder(_spec(), view, point=point)
    with pytest.raises(ValueError, match="workspace|bytes|admi"):
        compile_resolved_decoder(resolved, view, resources=ResourceContext(max_workspace_bytes=1))
    corrupted = replace(resolved, parameters={**resolved.parameters, "perturbation_seed": 7})
    with pytest.raises(ValueError, match="seed|randomness|RNG"):
        compile_resolved_decoder(corrupted, view)


def test_protocol2_context_width_values_and_empty_batch(tmp_path):
    _, view, point = _catalog_point(tmp_path, "Z")
    resolved = resolve_decoder(_spec(_DISABLED_SEARCH), view, point=point)
    adapter = compile_resolved_decoder(resolved, view)
    width = view.num_detectors
    row = np.zeros((1, width), dtype=bool)
    context = _context(resolved, [2**62])
    for samples, invalid_context, message in (
        (row, None, "DecodeContext"),
        (row, replace(context, sample_set_id="ff" * 32), "sampling|RNG"),
        (row, replace(context, randomness=RngIdentity("other")), "sampling|RNG"),
        (row, _context(resolved, [100, 101]), "one entry per row"),
        (row[:, :-1], context, "shape"),
        (row.astype(np.float64), context, "Boolean|binary"),
        (np.full(row.shape, 256, dtype=np.uint16), context, "binary"),
        (np.full(row.shape, -1, dtype=np.int64), context, "binary"),
    ):
        with pytest.raises(ValueError, match=message):
            adapter.decode_batch(samples, invalid_context)
    with pytest.raises(ValueError, match="nonnegative"):
        _context(resolved, [-1])
    with pytest.raises(ValueError, match="int64"):
        DecodeContext(_SAMPLE_SET, np.array([1], dtype=np.uint64), resolved.randomness)
    empty = adapter.decode_batch(np.empty((0, width), dtype=bool), _context(resolved, []))
    assert empty.count == 0 and empty.estimated_obs_value.shape == (0, view.num_observables)
    assert empty.correction_weight.shape == (0,)
    assert all(column.shape == (0,) for column in empty.metadata.values())


def test_raw_matrix_preserves_p_zero_and_rejects_unrepresentable_p_one():
    for prior in (0, 1):
        view = _synthetic_view(
            f"error({prior}) D0 L0\nerror(0.0625) D1\n"
            "detector(0, 0, 0, 0) D0\ndetector(0, 0, 0, 3) D1"
        )
        point = DecoderPointContext(_SAMPLE_SET, view_id=view.model_hash, parameters={"memory_basis": "X"})
        spec = _spec(_DISABLED_SEARCH)
        assert view.matrix_model.priors[0] == prior
        if prior:
            with pytest.raises(ValueError, match="requires p < 1 for every raw fault"):
                compile_decoder(spec, view, point=point)
        else:
            resolved = resolve_decoder(spec, view, point=point)
            adapter = compile_resolved_decoder(resolved, view)
            batch = adapter.decode_batch([[0, 0]], _context(resolved, [7]))
            assert batch.estimated_obs_value.tolist() == [[False]]
            assert batch.correction_weight.tolist() == [0.0]


def test_protocol2_preserves_typed_no_feasible_pair_failure():
    # The locally best X and Z marginals belong to different raw-graph components.
    view = _synthetic_view(
        "error(0.0625) D0 D1\n"
        "error(0.0625) D0 D1 L0\n"
        "error(0.0625) D0 D1 L1 L3\n"
        "error(0.0625) D0 D1 L2 L3\n"
        "detector(0, 0, 0, 0) D0\ndetector(0, 0, 0, 3) D1"
    )
    point = DecoderPointContext(_SAMPLE_SET, view_id=view.model_hash)
    resolved = resolve_decoder(
        _spec({**_DISABLED_SEARCH, "observable_bases": ["Z", "X", "X", "Z"]}),
        view,
        point=point,
    )
    adapter = compile_resolved_decoder(resolved, view)
    with pytest.raises(NoFeasiblePairError, match=r"row 1.*198"):
        adapter.decode_batch([[0, 0], [1, 1]], _context(resolved, [123, 198]))
    assert adapter.decode_batch([[0, 0]], _context(resolved, [123])).count == 1


def _runtime(path, *, cpus, pbs=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    scheduler = {"kind": "local"}
    if pbs:
        scheduler = {
            "kind": "pbs",
            "cpus_per_node": cpus,
            "memory": "8gb",
            "walltime": "00:10:00",
            "environment": {"kind": "python", "executable": sys.executable},
        }
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "storage": {"path": "dataset", "checkpoint": "auto"},
                "execution": {"cpus": cpus, "tuning": "auto"},
                "scheduler": scheduler,
            }
        )
    )
    return load_runtime_profile(path)


def _dataset_arrays(path, point, case):
    batches = list(
        open_dataset(path).iter_batches(
            sample_set_id=point["sample_set_id"],
            decoder_case_id=case["record"]["decoder_case_id"],
            rows_per_batch=5,
        )
    )
    [names] = {tuple(sorted(batch.decoder.metadata)) for batch in batches}
    parts = {
        "ids": [batch.shot_id for batch in batches],
        "truth": [batch.actual_obs_value for batch in batches],
        "predictions": [batch.decoder.estimated_obs_value for batch in batches],
        "mismatch": [batch.logical_mismatch for batch in batches],
        "weights": [batch.decoder.correction_weight for batch in batches],
    }
    parts.update({name: [batch.decoder.metadata[name] for batch in batches] for name in names})
    return {name: np.concatenate(values) for name, values in parts.items()}


def test_offline_campaign_locks_pairs_relocates_and_preserves_resume(tmp_path):
    pytest.importorskip("chromobius")
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "chromalift-campaign.yaml"
    plan = prepare_campaign(fixture, output=tmp_path / "prepared" / "campaign.lock.json", offline=True)
    directory = tmp_path / "relocated prepared campaign"
    shutil.copytree(plan.path.parent, directory)
    copied = load_campaign_lock(directory / plan.path.name)
    assert copied.sha256 == plan.sha256 and copied.points == plan.points
    assert len(copied.points) == 2 and len({point["sample_set_id"] for point in copied.points}) == 2
    runtime_path = tmp_path / "resumable" / "runtime.yaml"
    original_runtime = _runtime(runtime_path, cpus=1)
    preflight = preflight_campaign(copied, runtime=original_runtime)
    assert preflight["max_additional_decoder_rows"] == 2 * 7 * 24
    prefix = run_campaign(copied, runtime=original_runtime, max_shots=8)
    assert prefix.complete and prefix.decoder_rows == 2 * 7 * 8
    prefixes = {
        (point["sample_set_id"], case["local_id"]): _dataset_arrays(prefix.path, point, case)
        for point in copied.points
        for case in point["cases"]
    }

    resumed = run_campaign(copied, runtime=_runtime(runtime_path, cpus=2))
    fresh = run_campaign(plan, runtime=_runtime(tmp_path / "fresh" / "runtime.yaml", cpus=1))
    assert resumed.complete and fresh.complete
    assert resumed.decoder_rows == fresh.decoder_rows == 2 * 7 * 24
    assert open_dataset(resumed.path).verify().column("shots").to_pylist() == [24] * 14

    for point in copied.points:
        case_names = {case["local_id"] for case in point["cases"]}
        assert case_names == {
            "a0_css_xyz", "a1_raw_xyz", "perturbation_xyz", "relift_xyz",
            "correlation_xyz", "full_xyz", "chromobius_stock_xyz",
        }
        shared_truth = None
        native_seeds = set()
        for case in point["cases"]:
            key = (point["sample_set_id"], case["local_id"])
            manifest = case["record"]
            decoder = case["resolved"]
            assert decoder["sample_set_id"] == point["sample_set_id"]
            assert manifest["view"]["color_coordinates"] and manifest["mode"] == "xyz"
            assert manifest["view"]["raw_dem_sha256"] == point["sampling"]["artifact"]["sha256"]
            weight = manifest["descriptor"]["correction_weight"]
            implementation = decoder["implementation"]
            if case["local_id"] == "chromobius_stock_xyz":
                assert "chromobius" in {item["module"] for item in implementation["dependencies"]}
                assert weight["probability_source"] == "quantized_mobius_graph"
            else:
                rng = decoder["randomness"]
                assert rng["effective_seed"] == _seed(
                    rng["requested_seed"], point["sample_set_id"], rng["rng_stream_id"]
                )
                native_seeds.add(rng["effective_seed"])
                assert implementation["factory"] == CHROMALIFT_FACTORY
                assert weight["model_hash"] == _file_digest(directory / case["files"]["weight.json"]["path"])
                if case["local_id"] == "a0_css_xyz":
                    assert decoder["preprocessing"] is None and case["matrix_bytes"] == 0
                    assert manifest["descriptor"]["metadata_roles"] == []
                else:
                    assert weight["variable_domain"] == "dem_matrix_variable"
                    assert weight["model_hash"] == manifest["view"]["matrix_model_hash"]
                    assert case["matrix_bytes"] > 0
                    assert manifest["descriptor"]["metadata_roles"] == [
                        ["syndrome_consistent", "chromalift.syndrome_consistent"],
                    ]
            expected = _dataset_arrays(fresh.path, point, case)
            actual = _dataset_arrays(resumed.path, point, case)
            assert actual.keys() == prefixes[key].keys() == expected.keys()
            for name, values in actual.items():
                np.testing.assert_array_equal(values[:8], prefixes[key][name])
                np.testing.assert_array_equal(values, expected[name])
            np.testing.assert_array_equal(actual["ids"], np.arange(24))
            np.testing.assert_array_equal(actual["mismatch"], actual["truth"] != actual["predictions"])
            if shared_truth is None:
                shared_truth = actual["truth"]
            else:
                np.testing.assert_array_equal(actual["truth"], shared_truth)
        assert len(native_seeds) == 1

    jobs = tmp_path / "jobs"
    generated = submit_campaign(
        copied, runtime=_runtime(tmp_path / "pbs" / "runtime.yaml", cpus=2, pbs=True),
        output=jobs, dry_run=True,
    )
    assert len(generated["jobs"]) == 2
    for job in generated["jobs"]:
        script = Path(job["script"]).read_text()
        assert "#PBS -l select=1:ncpus=2:mem=8gb" in script
        assert job["point_store_id"] in script and "--expected-lock-sha256" in script
        assert len(job["case_ids"]) == 7
    assert not list(jobs.glob("*.submission.json"))
