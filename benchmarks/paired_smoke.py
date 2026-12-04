"""Bounded paired decoding benchmark against installed catalog and simulator wheels."""

import argparse
from dataclasses import asdict
import hashlib
from importlib import metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import statistics
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
import stim
from threadpoolctl import threadpool_limits

from chromalift import Decoder, NoFeasiblePairError, _chromalift
from chromalift._model import compile_model
from qec_decoder_sim.benchmark.config import SamplingSpec
from qec_decoder_sim.benchmark.sampling import DemSampler, unpack_detectors
from qec_decoder_sim.benchmark.serial import PointPlan
from qec_decoder_sim.decoder_api import DecoderPointContext
from qec_decoder_sim.decoders import DecoderSpec, estimate_resources, resolve_decoder
from qec_decoder_sim.dem_manager import DemMatrixSpec
from qec_decoder_sim.inputs import SourceSpec, prepare_input, prepare_source, prepare_view


FACTORY = "chromalift.integrations.qec_decoder_sim:create_decoder"
RAW_MATRIX = DemMatrixSpec(input_dem="raw", merge_policy="none")
RNG_STREAM = "paired-tri-optimal-v1"
ABLATIONS = {
    "A0": ("css", "css_base", 1, 0, 0, 0),
    "A1": ("raw_baseline", "global_fault_mwe", 1, 0, 0, 0),
    "A2": ("perturbation", "global_fault_mwe", 12, 0, 0, 0),
    "A3": ("relift", "global_fault_mwe", 1, 2, 0, 0),
    "A4": ("ensemble_relift", "global_fault_mwe", 12, 2, 0, 0),
    "A5": ("correlation", "global_fault_mwe", 1, 0, 1, 0),
    "A6": ("full", "global_fault_mwe", 12, 2, 1, 2),
}
POINTS = (
    [
        ("color-code-stim-tri-optimal", distance, distance, basis, 0.001)
        for distance in (3, 5, 7)
        for basis in ("X", "Z")
    ]
    + [("color-code-stim-tri-optimal", 3, 3, basis, 0.0005) for basis in ("X", "Z")]
    + [
        (recipe, 5, 3, basis, 0.001)
        for recipe in ("clorco-middle-out-uniform", "clorco-superdense-uniform")
        for basis in ("X", "Z")
    ]
)


def _digest(record):
    packed = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(packed).hexdigest()


def _file_identity(module):
    path = Path(module.__file__).resolve()
    return {"origin": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def _sample_digest(sample_set_id, raw_dem_sha256, shot_ids, detectors, truth):
    identity = _digest([sample_set_id, raw_dem_sha256, detectors.shape, truth.shape])
    digest = hashlib.sha256(b"chromalift-paired-smoke-input/v1\0" + bytes.fromhex(identity))
    digest.update(shot_ids.astype("<i8", copy=False).tobytes())
    digest.update(detectors.tobytes())
    digest.update(truth.tobytes())
    return digest.hexdigest()


def _latency(durations, *, batch_size):
    if not durations:
        return None
    count = len(durations)
    total = sum(durations)
    return {
        "samples": count,
        "batch_size": batch_size,
        "min_ns": min(durations),
        "max_ns": max(durations),
        "median_ns": statistics.median(durations),
        "p95_ns": int(np.percentile(durations, 95, method="higher")) if count >= 20 else None,
        "p99_ns": int(np.percentile(durations, 99, method="higher")) if count >= 100 else None,
        "mean_ns_per_shot": total / (count * batch_size),
        "shots_per_second": count * batch_size * 1e9 / total,
    }


def _is_shot_failure(error):
    return isinstance(error, NoFeasiblePairError) or str(error).startswith(
        "No valid CSS correction for batch row "
    )


def _work(decoder, samples, shot_ids):
    estimates, costs, counters = decoder._decode_batch_metrics(samples, shot_ids=shot_ids)
    predictions, trace = decoder._decode_batch_details(samples, shot_ids=shot_ids)
    np.testing.assert_array_equal(estimates, predictions)
    trace_costs = np.array([row["score"] for row in trace], dtype=np.float64)
    np.testing.assert_array_equal(costs.view(np.uint64), trace_costs.view(np.uint64))
    if any(column.dtype != np.dtype(np.uint64) for column in counters.values()):
        raise TypeError("Native counters must be uint64")
    return [
        {
            "shot_id": int(shot_id),
            "prediction": predictions[i].tolist(),
            "score_ieee_hex": float(costs[i]).hex(),
            "trace": trace[i],
            "counters": {name: int(values[i]) for name, values in counters.items()},
        }
        for i, shot_id in enumerate(shot_ids)
    ]


def _scientific_rows(decoder, samples, shot_ids):
    try:
        return _work(decoder, samples, shot_ids)
    except ValueError as error:
        if not _is_shot_failure(error):
            raise
    rows = []
    for i, shot_id in enumerate(shot_ids):
        try:
            rows.extend(_work(decoder, samples[i : i + 1], shot_ids[i : i + 1]))
        except ValueError as error:
            if not _is_shot_failure(error):
                raise
            rows.append(
                {"shot_id": int(shot_id), "error_type": type(error).__name__, "message": str(error)}
            )
    return rows


def _validate_raw(matrix, shot, expected_syndrome, predicted):
    support = shot["trace"]["joint"]["beam"][0]["raw_support"]
    if support != sorted(set(support)):
        raise ValueError("Selected raw support must contain sorted unique mechanism IDs")
    bits = np.zeros(matrix.num_mechanisms, dtype=np.uint8)
    bits[support] = 1
    np.testing.assert_array_equal((matrix.H @ bits) % 2, expected_syndrome)
    np.testing.assert_array_equal((matrix.O @ bits) % 2, predicted)
    priors = matrix.priors
    if np.any((priors == 0) & (bits != 0)) or np.any((priors == 1) & (bits == 0)):
        raise ValueError("Selected raw support violates an endpoint prior")
    chosen_priors = priors[(bits != 0) & (priors > 0) & (priors < 1)]
    return math.fsum(math.log1p(-prior) - math.log(prior) for prior in chosen_priors)


def _validate_css(model, shot, expected_syndrome, predicted):
    syndrome = np.zeros_like(expected_syndrome)
    observable = np.zeros_like(predicted)
    weights = []
    for basis, sector in shot["trace"]["sectors"].items():
        color = sector["selected_color"]
        if color is None:
            continue
        [winner] = [
            candidate
            for candidate in sector["candidates"]
            if (candidate["color"], candidate["member"]) == (color, sector["selected_member"])
        ]
        projection = model["sectors"][basis]
        for source in winner["support"]:
            variable = projection["variables"][source]
            detector_ids = [projection["detector_ids"][i] for i in variable["detectors"]]
            syndrome[detector_ids] ^= True
            observable[variable["observables"]] ^= True
            weights.append(variable["log_odds"])
    np.testing.assert_array_equal(syndrome, expected_syndrome)
    np.testing.assert_array_equal(observable, predicted)
    return math.fsum(weights)


def _evaluate(rows, detectors, truth, matrix, css_model):
    totals = {}
    failures = []
    errors = 0
    initial_support_count = 0
    for row, syndrome, actual in zip(rows, detectors, truth, strict=True):
        if "error_type" in row:
            failures.append(row)
            continue
        predicted = np.array(row["prediction"], dtype=np.bool_)
        expected = (
            _validate_raw(matrix, row, syndrome, predicted)
            if css_model is None
            else _validate_css(css_model, row, syndrome, predicted)
        )
        if not math.isclose(
            float.fromhex(row["score_ieee_hex"]), expected, rel_tol=2e-14, abs_tol=2e-14
        ):
            raise ValueError(
                f"Selected correction cost disagrees with original priors for shot {row['shot_id']}"
            )
        errors += bool(np.any(predicted != actual))
        for sector in row["trace"]["sectors"].values():
            initial_support_count += len(
                {
                    tuple(candidate["support"])
                    for candidate in sector["candidates"]
                    if candidate["support"] is not None
                }
            )
        for name, value in row["counters"].items():
            totals[name] = totals.get(name, 0) + value
    return {
        "shots": len(rows),
        "valid_corrections": len(rows) - len(failures),
        "logical_errors_on_valid_shots": errors,
        "decoder_failures": len(failures),
        "failure_details": failures,
        "counter_totals": totals,
        "distinct_initial_css_supports_summed_over_valid_shots_and_sectors": initial_support_count,
        "scientific_sha256": _digest(rows),
    }


def _timed_predictions(decoder, detectors, ids, expected):
    begin = perf_counter_ns()
    actual = decoder.decode_batch(detectors, shot_ids=ids)
    elapsed = perf_counter_ns() - begin
    np.testing.assert_array_equal(actual, expected)
    return elapsed


def _timings(dem, parameters, detectors, shot_ids, rows, *, repeats, warmups):
    good = np.array(["prediction" in row for row in rows])
    samples, ids = detectors[good], shot_ids[good]
    predictions = np.array([row["prediction"] for row in rows if "prediction" in row])
    nonzero = np.flatnonzero(np.any(samples, axis=1))
    first = int(nonzero[0]) if len(nonzero) else 0
    construction, first_decode, singles, batches = [], [], [], []
    for _ in range(repeats):
        begin = perf_counter_ns()
        decoder = Decoder.from_dem(dem, **parameters)
        construction.append(perf_counter_ns() - begin)
        if not len(ids):
            del decoder
            continue
        first_row = slice(first, first + 1)
        first_decode.append(
            _timed_predictions(decoder, samples[first_row], ids[first_row], predictions[first_row])
        )
        for _ in range(warmups):
            _timed_predictions(decoder, samples, ids, predictions)
        for i in range(len(ids)):
            row = slice(i, i + 1)
            singles.append(_timed_predictions(decoder, samples[row], ids[row], predictions[row]))
        batches.append(_timed_predictions(decoder, samples, ids, predictions))
        del decoder
    return {
        "status": "ok" if len(ids) else "no_successful_rows",
        "timed_shots_per_repeat": len(ids),
        "constructor_samples": len(construction),
        "constructor_median_ns": statistics.median(construction),
        "constructor_min_ns": min(construction),
        "constructor_max_ns": max(construction),
        "first_shot_id": int(ids[first]) if len(ids) else None,
        "first_syndrome_weight": int(np.count_nonzero(samples[first])) if len(ids) else None,
        "first_decode": _latency(first_decode, batch_size=1),
        "steady_single": _latency(singles, batch_size=1),
        "steady_batch": _latency(batches, batch_size=len(ids)),
    }


def _run_policy(args, point, view, dem, detectors, ids, truth, policy, recipe):
    basis = point.parameters["memory_basis"]
    try:
        model = compile_model(dem, observable_bases=(basis,), support_policy=policy)
    except ValueError as error:
        expected_rejection = (
            recipe == "clorco-superdense-uniform"
            and policy == "strict"
            and str(error).startswith("Non-graphlike CSS source ")
        )
        if not expected_rejection:
            raise
        rejection = {
            "status": "structural_rejection",
            "type": type(error).__name__,
            "message": str(error),
        }
        return {"support_policy": policy, **rejection, "scientific_sha256": _digest(rejection)}

    matrix = view.matrix_model
    css_model = model.debug_dict()
    modes = {}
    for code, (name, final_score, members, depth, rounds, conditional_depth) in ABLATIONS.items():
        parameters = {
            "ensemble_size": members,
            "perturbation_alpha": 1.0,
            "perturbation_seed": args.perturbation_seed,
            "beam_width": 32,
            "relift_depth": depth,
            "correlation_rounds": rounds,
            "correlation_beam_width": 4,
            "conditional_relift_depth": conditional_depth,
            "early_stopping": True,
            "support_policy": policy,
            "final_score": final_score,
        }
        css = final_score == "css_base"
        spec = DecoderSpec(FACTORY, parameters, preprocessing=None if css else RAW_MATRIX)
        resolved = resolve_decoder(
            spec, view, point=point, randomness={"rng_stream_id": RNG_STREAM}
        )
        native_options = dict(resolved.parameters)
        decoder = Decoder.from_dem(dem, **native_options)
        rows = _scientific_rows(decoder, detectors, ids)
        del decoder
        evaluation = _evaluate(rows, detectors, truth, matrix, css_model if css else None)
        timing = _timings(
            dem, native_options, detectors, ids, rows, repeats=args.repeats, warmups=args.warmups
        )
        modes[code] = {
            "name": name,
            "parameters": native_options,
            "randomness": asdict(resolved.randomness),
            "resource_estimate": asdict(estimate_resources(resolved, view)),
            **evaluation,
            "timing": timing,
        }
    return {
        "support_policy": policy,
        "status": "measured",
        "model_sha256": model.model_hash,
        "excluded_css_sources_by_sector_color": {
            basis: [
                sum(source is None for source in color["source_to_stage2"])
                for color in sector["colors"]
            ]
            for basis, sector in css_model["sectors"].items()
        },
        "scientific_sha256": _digest(
            {code: result["scientific_sha256"] for code, result in modes.items()}
        ),
        "ablations": modes,
    }


def _run_point(args, selection, cache):
    recipe, distance, rounds, basis, probability = selection
    full_recipe = "color/666/" + recipe
    parameters = {"distance": distance, "rounds": rounds, "memory_basis": basis, "p": probability}
    source = prepare_source(
        SourceSpec("catalog", recipe=full_recipe, parameters=parameters),
        cache_dir=cache,
        offline=True,
    )
    sampling_model = prepare_input(source)
    view = prepare_view(
        source,
        "full",
        color_coordinates=True,
        preprocessing=RAW_MATRIX,
        sampling_model=sampling_model,
    )
    if view.raw_dem != sampling_model.raw_dem or view.detector_map != tuple(
        range(view.num_detectors)
    ):
        raise ValueError(
            "Full decoder view differs from the simulator's raw physical sampling model"
        )
    plan = PointPlan(sampling_model, SamplingSpec(args.shots, args.seed), ())
    sampler = DemSampler(sampling_model.raw_dem, plan.sampling_identity, args.shots, cache_bytes=0)
    block = sampler.block(0)
    if block.sample_set_id != plan.sample_set_id or block.count != args.shots:
        raise ValueError("Unexpected simulator sample-set or block width")
    detectors = unpack_detectors(block.packed_detectors, view.num_detectors)
    shot_ids = np.arange(block.shot_start, block.shot_stop, dtype=np.int64)
    raw_hash = hashlib.sha256(view.raw_dem.encode()).hexdigest()
    sample_hash = _sample_digest(
        block.sample_set_id, raw_hash, shot_ids, detectors, block.actual_obs_value
    )
    point = DecoderPointContext(
        block.sample_set_id, source.source_id, view_id=view.model_hash, parameters=source.parameters
    )
    dem = stim.DetectorErrorModel(view.raw_dem)
    policies = (
        ("strict", "lee_compatible") if recipe == "clorco-superdense-uniform" else ("strict",)
    )
    results = {}
    for policy in policies:
        results[policy] = _run_policy(
            args, point, view, dem, detectors, shot_ids, block.actual_obs_value, policy, recipe
        )
        result = results[policy]
        decoder_failures = sum(
            row["decoder_failures"] for row in result.get("ablations", {}).values()
        )
        print(
            f"{recipe} d{distance} r{rounds} {basis} p={probability:g} {policy}: "
            f"{result['status']}, {decoder_failures} decoder failures",
            flush=True,
        )
    return {
        "recipe": full_recipe,
        "parameters": parameters,
        "source_id": source.source_id,
        "provenance": source.record["catalog_metadata"]["provenance"],
        "sampling_identity": asdict(plan.sampling_identity),
        "sample_set_id": block.sample_set_id,
        "raw_dem_sha256": raw_hash,
        "raw_matrix_sha256": view.matrix_model.model_hash,
        "paired_input_sha256": sample_hash,
        "shots": len(shot_ids),
        "nonzero_detector_rows": int(np.count_nonzero(np.any(detectors, axis=1))),
        "nonzero_observable_rows": int(np.count_nonzero(np.any(block.actual_obs_value, axis=1))),
        "detectors": view.num_detectors,
        "observables": view.num_observables,
        "raw_mechanisms": dem.num_errors,
        "support_policies": results,
    }


def _cpu_name():
    info = Path("/proc/cpuinfo")
    if info.is_file():
        for line in info.read_text().splitlines():
            name, _, value = line.partition(":")
            if name.strip() == "model name":
                return value.strip()
    return platform.processor()


def _point_id(selection):
    recipe, distance, rounds, basis, probability = selection
    return f"{recipe}:d{distance}:r{rounds}:{basis}:p{probability:g}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shots", type=int, choices=range(1, 33), default=32, metavar="1..32")
    parser.add_argument("--repeats", type=int, choices=range(1, 4), default=3, metavar="1..3")
    parser.add_argument("--warmups", type=int, choices=range(1, 4), default=1, metavar="1..3")
    parser.add_argument("--seed", type=int, default=275317)
    parser.add_argument("--perturbation-seed", type=int, default=108195)
    parser.add_argument(
        "--point", action="append", choices=[_point_id(selection) for selection in POINTS]
    )
    parser.add_argument(
        "--build-label", help="Record compiler and release build flags supplied by the builder"
    )
    args = parser.parse_args()
    if not 0 <= args.seed < 2**64 or not 0 <= args.perturbation_seed < 2**64:
        parser.error("seeds must be unsigned 64-bit integers")
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    selected = [point for point in POINTS if args.point is None or _point_id(point) in args.point]
    cpu = None
    if hasattr(os, "sched_getaffinity"):
        cpu = min(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {cpu})

    with (
        tempfile.TemporaryDirectory(prefix="chromalift-paired-smoke-") as scratch,
        threadpool_limits(limits=1),
    ):
        points = [_run_point(args, point, Path(scratch)) for point in selected]
    digests = [
        [
            point["paired_input_sha256"],
            {policy: row["scientific_sha256"] for policy, row in point["support_policies"].items()},
        ]
        for point in points
    ]
    policies = [policy for point in points for policy in point["support_policies"].values()]
    cases = [case for policy in policies for case in policy.get("ablations", {}).values()]
    counts = {
        "physical_points": len(points),
        "structural_rejections": sum(
            policy["status"] == "structural_rejection" for policy in policies
        ),
        "measured_cases": len(cases),
        "decoder_rows": sum(case["shots"] for case in cases),
        "decoder_failures": sum(case["decoder_failures"] for case in cases),
        "valid_corrections": sum(case["valid_corrections"] for case in cases),
        "logical_errors_on_valid_shots": sum(
            case["logical_errors_on_valid_shots"] for case in cases
        ),
    }
    report = {
        "schema_version": 1,
        "argv": sys.argv,
        "scientific_sha256": _digest(digests),
        "counts": counts,
        "timing_boundary": "perf_counter_ns around standalone from_dem and prediction-only decode_batch. "
        "Sampling, evaluation, detailed diagnostics and serialization are outside these intervals.",
        "sampling_seed": args.seed,
        "requested_perturbation_seed": args.perturbation_seed,
        "repeats": args.repeats,
        "whole_batch_warmups_per_repeat": args.warmups,
        "build_label": args.build_label,
        "platform": platform.platform(),
        "cpu_name": _cpu_name(),
        "cpu_affinity": cpu,
        "native_threads": 1,
        "process_peak_rss_kib_linux": (
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if sys.platform == "linux" else None
        ),
        "versions": {
            name: metadata.version(name)
            for name in (
                "chromalift",
                "qec-decoder-sim",
                "qec-benchmark-catalog",
                "numpy",
                "scipy",
                "stim",
            )
        },
        "python": sys.version,
        "native_implementation": _file_identity(_chromalift),
        "private_pymatching_commit": _chromalift.PYMATCHING_COMMIT,
        "points": points,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"{args.output} scientific SHA-256 {report['scientific_sha256']}")
    return int(counts["decoder_failures"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
