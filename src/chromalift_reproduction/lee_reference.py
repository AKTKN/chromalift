"""Stream reproducible batches through the official color-code-stim facade."""

from __future__ import annotations

import argparse
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from hashlib import sha256
from importlib.metadata import version
from itertools import product
import json
import logging
from multiprocessing import get_context
from pathlib import Path
import platform
from time import perf_counter

import numpy as np
import yaml

from ._output import atomic_text, write_csv

_LOG = logging.getLogger(__name__)
_DECODER = "lee_cmwpm"
_SEED_POLICY = "lee-cmwpm-batch-v1"


@dataclass(frozen=True)
class Point:
    distance: int
    rounds: int
    p: float
    memory_basis: str


@dataclass(frozen=True)
class Counts:
    shots: int
    failures: int
    wall_seconds: float
    batches: int
    batch_seconds: float
    discarded_batches: int
    discarded_shots: int
    cancelled_batches: int


_FIELDS = (
    "reference_decoder", "distance", "rounds", "p", "memory_basis", "shots", "failures", "ler",
    "wall_seconds", "batches", "batch_seconds", "discarded_batches", "discarded_shots", "cancelled_batches",
)


def _integer(value, label, minimum=1) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def _mapping(value, label) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a mapping")
    return value


def _list(section, key) -> list:
    values = section.get(key)
    if not isinstance(values, list) or not values:
        raise ValueError(f"{key} must be a nonempty list")
    return values


def _configuration(config, worker_override) -> tuple[list[Point], dict]:
    points = _mapping(config.get("points"), "points")
    sampling = _mapping(config.get("sampling"), "sampling")
    execution = _mapping(config.get("execution", {}), "execution")
    multiplier = _integer(points.get("rounds_multiplier", 4), "rounds_multiplier")
    distances = _list(points, "distances")
    for distance in distances:
        if _integer(distance, "distance", 3) % 2 == 0:
            raise ValueError("triangular distances must be odd")
    p_values = _list(points, "p_values")
    if any(type(p) not in (int, float) or not 0 < p < 1 for p in p_values):
        raise ValueError("p_values must contain probabilities strictly between 0 and 1")
    bases = _list(points, "memory_bases")
    if any(basis not in ("X", "Z") for basis in bases):
        raise ValueError("memory_bases must contain X or Z")
    grid = [Point(d, multiplier * d, float(p), basis) for d, p, basis in product(distances, p_values, bases)]
    if len(set(grid)) != len(grid):
        raise ValueError("physical points must be unique")

    target = sampling.get("max_errors")
    return grid, {
        "max_shots": _integer(sampling.get("max_shots"), "max_shots"),
        "max_errors": None if target is None else _integer(target, "max_errors"),
        "root_seed": _integer(sampling.get("root_seed"), "root_seed", 0),
        "workers": _integer(execution.get("workers", 1) if worker_override is None else worker_override, "workers"),
        "batch_shots": _integer(execution.get("batch_shots", 1024), "batch_shots"),
    }


def batch_seed(root_seed: int, point: Point, index: int) -> int:
    """Derive a Stim uint64 seed from the physical point and batch index."""
    key = f"{_SEED_POLICY}|{root_seed}|{point.distance}|{point.rounds}|{point.p.hex()}|{point.memory_basis}|{index}"
    return int.from_bytes(sha256(key.encode("ascii")).digest()[:8], "big")


def build_color_code(point: Point):
    from color_code_stim import ColorCode, NoiseModel

    return ColorCode(
        d=point.distance, d2=point.distance, rounds=point.rounds, circuit_type="tri",
        cnot_schedule="tri_optimal", superdense_circuit=False, temp_bdry_type=point.memory_basis,
        noise_model=NoiseModel.uniform_circuit_noise(point.p), perfect_init_final=False,
        perfect_logical_initialization=False, perfect_logical_measurement=False,
        perfect_first_syndrome_extraction=False, exclude_non_essential_pauli_detectors=False,
        cultivation_circuit=None, comparative_decoding=False,
    )


def count_failures(observed, predicted, shots: int) -> int:
    observed = np.asarray(observed, dtype=bool)
    predicted = np.asarray(predicted, dtype=bool)
    if observed.ndim == 1:
        observed = observed[:, None]
    if predicted.ndim == 1:
        predicted = predicted[:, None]
    if observed.ndim != 2 or observed.shape[0] != shots or observed.shape != predicted.shape:
        raise ValueError(f"expected matching observable arrays for {shots} shots, got {observed.shape} and {predicted.shape}")
    return int(np.count_nonzero(np.any(np.logical_xor(observed, predicted), axis=1)))


def _sample_batch(code, shots: int, seed: int) -> tuple[int, int, float]:
    start = perf_counter()
    detectors, observed = code.sample(shots=shots, seed=seed)
    predicted = code.decode(
        detectors, colors="all", bp_predecoding=False, erasure_matcher_predecoding=False,
        partial_correction_by_predecoding=False, full_output=False, verbose=False,
    )
    return shots, count_failures(observed, predicted, shots), perf_counter() - start


_worker_code = None


def _init_worker(point: Point) -> None:
    global _worker_code
    _worker_code = build_color_code(point)


def _worker_batch(shots: int, seed: int) -> tuple[int, int, float]:
    return _sample_batch(_worker_code, shots, seed)


def run_point(
    point: Point, *, max_shots: int, max_errors: int | None, root_seed: int, workers: int, batch_shots: int,
) -> Counts:
    batch_count = (max_shots + batch_shots - 1) // batch_shots
    workers = min(workers, batch_count)
    jobs = (
        (min(batch_shots, max_shots - offset), batch_seed(root_seed, point, index))
        for index, offset in enumerate(range(0, max_shots, batch_shots))
    )
    start = last_report = perf_counter()
    shots = failures = batches = 0
    batch_seconds = 0.0
    discarded_shots = discarded_batches = cancelled_batches = 0
    label = f"d={point.distance} T={point.rounds} p={point.p:g} {point.memory_basis}"
    _LOG.info("%s  start with %d worker(s), up to %d batches", label, workers, batch_count)

    def accept(result):
        nonlocal shots, failures, batches, batch_seconds, last_report
        size, errors, seconds = result
        shots += size
        failures += errors
        batches += 1
        batch_seconds += seconds
        now = perf_counter()
        if now - last_report >= 10:
            _LOG.info("%s  accepted %d/%d batches, %d/%d failures", label, batches, batch_count, failures, shots)
            last_report = now
        return max_errors is not None and failures >= max_errors

    if workers == 1:
        code = build_color_code(point)
        for job in jobs:
            if accept(_sample_batch(code, *job)):
                break
    else:
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn"), initializer=_init_worker, initargs=(point,),
        ) as pool:
            pending = deque(pool.submit(_worker_batch, *next(jobs)) for _ in range(workers))
            while pending:
                if accept(pending.popleft().result()):
                    break
                job = next(jobs, None)
                if job is not None:
                    pending.append(pool.submit(_worker_batch, *job))
            for future in pending:
                future.cancel()
            for future in pending:
                if future.cancelled():
                    cancelled_batches += 1
                else:
                    discarded_shots += future.result()[0]
                    discarded_batches += 1

    _LOG.info(
        "%s  accepted %d batches, %d/%d failures, discarded %d batches (%d shots), cancelled %d batches",
        label, batches, failures, shots, discarded_batches, discarded_shots, cancelled_batches,
    )
    return Counts(
        shots, failures, perf_counter() - start, batches, batch_seconds, discarded_batches,
        discarded_shots, cancelled_batches,
    )


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="aggregate CSV path")
    parser.add_argument("--workers", type=int, help="override the configured worker count")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        config = _mapping(yaml.safe_load(args.config.read_text(encoding="utf-8")), "configuration")
        points, settings = _configuration(config, args.workers)
        sidecar = args.output.with_suffix(".json")
        if args.output.suffix != ".csv" or args.config.resolve() in (args.output.resolve(), sidecar.resolve()):
            raise ValueError("use a .csv output path and keep the input config separate from both output files")
        metadata = {
            "reference_decoder": _DECODER,
            "versions": {name: version(name) for name in ("color-code-stim", "pymatching", "stim", "numpy")},
            "python": platform.python_version(),
            "platform": platform.platform(),
            "seed_policy": _SEED_POLICY,
            "config": config,
            "settings": settings,
        }
        rows = []
        write_csv(args.output, _FIELDS, rows)
        with atomic_text(sidecar) as stream:
            json.dump(metadata, stream, indent=2)
            stream.write("\n")
        for point in points:
            counts = run_point(point, **settings)
            rows.append({"reference_decoder": _DECODER, **asdict(point), **asdict(counts), "ler": counts.failures / counts.shots})
            write_csv(args.output, _FIELDS, rows)
    except (OSError, ValueError, yaml.YAMLError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
