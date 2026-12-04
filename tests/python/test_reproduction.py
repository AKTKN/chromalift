"""Regression checks for independent Lee sampling and CSV-only analysis."""

import csv
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest


@pytest.fixture
def reference():
    pytest.importorskip("color_code_stim")
    from chromalift_reproduction import lee_reference

    return lee_reference


def test_batch_seed_and_observable_shapes(reference):
    points = [reference.Point(3, 12, p, basis) for basis in ("X", "Z") for p in (0.001, 0.002)]
    seeds = [reference.batch_seed(root, point, index) for root in (28, 29) for point in points for index in range(16)]
    assert len(set(seeds)) == len(seeds)
    assert all(0 <= seed < 2**64 for seed in seeds)
    assert reference.batch_seed(28, points[0], 0) == seeds[0]
    observed, predicted = np.array([0, 0, 1, 1]), np.array([[0], [1], [1], [0]])
    assert reference.count_failures(observed, predicted, 4) == 2
    assert reference.count_failures(np.ones((2, 2)), np.zeros((2, 2)), 2) == 2
    with pytest.raises(ValueError):
        reference.count_failures(np.zeros((3, 2)), np.zeros((3, 1)), 3)


def test_serial_worker_reuses_point_and_caps_final_batch(reference, monkeypatch):
    point = reference.Point(3, 12, 0.001, "Z")
    built, requested = [], []

    class ColorCodeStub:
        def sample(self, shots, seed):
            requested.append((shots, seed))
            return np.zeros((shots, 0)), np.arange(shots) == 0

        def decode(self, detectors, **flags):
            assert not flags["bp_predecoding"]
            assert not flags["erasure_matcher_predecoding"]
            assert not flags["partial_correction_by_predecoding"]
            return np.zeros(len(detectors), dtype=bool)

    def build(spec):
        built.append(spec)
        return ColorCodeStub()

    monkeypatch.setattr(reference, "build_color_code", build)
    result = reference.run_point(point, max_shots=11, max_errors=None, root_seed=28, workers=1, batch_shots=4)
    assert (result.shots, result.failures) == (11, 3)
    assert built == [point]
    assert requested == [(size, reference.batch_seed(28, point, i)) for i, size in enumerate((4, 4, 3))]

    built.clear()
    requested.clear()
    monkeypatch.setattr(reference, "_worker_code", None)
    reference._init_worker(point)
    assert reference._worker_batch(4, 11)[:2] == (4, 1)
    assert reference._worker_batch(3, 12)[:2] == (3, 1)
    assert built == [point] and requested == [(4, 11), (3, 12)]

    requested.clear()
    stopped = reference.run_point(point, max_shots=11, max_errors=2, root_seed=28, workers=1, batch_shots=4)
    assert (stopped.shots, stopped.failures) == (8, 2)
    assert [size for size, _ in requested] == [4, 4]

    def fail(*args, **kwargs):
        raise RuntimeError("sample failure")

    monkeypatch.setattr(ColorCodeStub, "sample", fail)
    with pytest.raises(RuntimeError, match="sample failure"):
        reference.run_point(point, max_shots=3, max_errors=None, root_seed=28, workers=1, batch_shots=16)


def test_reference_replays_stock_simulate_and_parallel_early_stop(reference):
    point = reference.Point(3, 12, 0.005, "X")
    options = dict(max_shots=37, max_errors=1, root_seed=840172, batch_shots=7)
    cc = reference.build_color_code(point)
    expected_shots, expected_failures = 0, 0
    for index in range(6):
        size = min(options["max_shots"] - expected_shots, options["batch_shots"])
        seed = reference.batch_seed(options["root_seed"], point, index)
        expected_failures += int(cc.simulate(size, seed=seed, full_output=False))
        expected_shots += size
        if expected_failures >= options["max_errors"]:
            break
    assert 0 < expected_shots < options["max_shots"]
    for workers in (1, 2):
        result = reference.run_point(point, workers=workers, **options)
        assert (result.shots, result.failures) == (expected_shots, expected_failures)
        assert result.discarded_batches + result.cancelled_batches <= workers - 1
        assert result.shots + result.discarded_shots <= options["max_shots"]


def _read_csv(path):
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def _write_csv(path, rows):
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _installed_cli(name, *args, cwd, **options):
    command = Path(sys.executable).with_name(name)
    return subprocess.run([command, *args], cwd=cwd, text=True, capture_output=True, **options)


def test_installed_reference_cli_replays_uneven_fixed_batches(reference, tmp_path):
    config = tmp_path / "lee.yaml"
    config.write_text("""
experiment: fixed-small
points:
  distances: [3]
  p_values: [0.005]
  memory_bases: [X, Z]
  rounds_multiplier: 4
sampling:
  max_shots: 31
  root_seed: 840172
execution:
  workers: 1
  batch_shots: 7
""", encoding="utf-8")
    rows = []
    for workers in (1, 2):
        destination = tmp_path / f"counts-{workers}.csv"
        result = _installed_cli(
            "chromalift-lee-reference", "--config", config, "--output", destination, "--workers", str(workers),
            cwd=tmp_path,
        )
        assert result.returncode == 0, result.stderr
        metadata = json.loads(destination.with_suffix(".json").read_text(encoding="utf-8"))
        assert metadata["settings"]["workers"] == workers
        assert metadata["settings"]["root_seed"] == 840172
        assert metadata["versions"]["color-code-stim"] == "1.1.1"
        assert metadata["versions"]["pymatching"] == "2.4.0"
        rows.append(_read_csv(destination))
    for one, two, basis in zip(*rows, ("X", "Z"), strict=True):
        assert one["shots"] == two["shots"] == "31"
        assert one["rounds"] == two["rounds"] == "12"
        assert one["memory_basis"] == two["memory_basis"] == basis
        assert one["failures"] == two["failures"]
        assert float(one["ler"]) == int(one["failures"]) / 31

    invalid = tmp_path / "invalid.csv"
    result = _installed_cli(
        "chromalift-lee-reference", "--config", config, "--output", invalid, "--workers", "0", cwd=tmp_path,
    )
    assert result.returncode != 0 and not invalid.exists()


def test_reference_runs_with_native_and_platform_imports_forbidden(reference, tmp_path):
    code = """
import importlib.abc
import sys

class DenyUnrelatedImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'chromalift', 'qec_decoder_sim', 'qec_benchmark_catalog'}:
            raise AssertionError(fullname)

sys.meta_path.insert(0, DenyUnrelatedImports())
from chromalift_reproduction.lee_reference import Point, run_point

result = run_point(Point(3, 12, .001, 'X'), max_shots=3, max_errors=None, root_seed=9, workers=1, batch_shots=4096)
assert result.shots == 3
"""
    result = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_installed_comparison_uses_raw_counts_and_separate_basis_denominators(tmp_path):
    ref, sim, comparison, paper = (tmp_path / f"{name}.csv" for name in ("lee", "sim", "comparison", "paper"))
    key = {"distance": 3, "rounds": 12, "p": 0.001}
    _write_csv(ref, [
        {**key, "reference_decoder": "lee", "memory_basis": "X", "shots": 100, "failures": 0},
        {**key, "reference_decoder": "lee", "memory_basis": "Z", "shots": 200, "failures": 8},
    ])
    tagged = {**key, "decoder": "content-hash", "aliases": json.dumps(["chromalift_a0_lee_shared"]),
              "failure_count": 42}
    _write_csv(sim, [
        {**tagged, "memory_basis": "X", "shots": 50, "errors": 2},
        {**tagged, "memory_basis": "Z", "shots": 100, "errors": 4},
        {**tagged, "aliases": json.dumps(["chromalift_a0_independent"]), "memory_basis": "X", "shots": 50, "errors": 9},
    ])
    args = ("chromalift-compare-reference", "--reference", ref, "--simulator", sim, "--output", comparison,
            "--paper-output", paper)
    result = _installed_cli(*args, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    x, z = sorted(_read_csv(comparison), key=lambda row: row["memory_basis"])
    assert (int(x["lee_failures"]), float(x["lee_ler"]), int(x["a0_failures"])) == (0, 0, 2)
    assert float(x["lee_ci_low"]) == 0
    assert float(x["lee_ci_high"]) == pytest.approx(0.03699349820698568)
    assert float(x["a0_minus_lee"]) == pytest.approx(0.04)
    assert x["a0_over_lee"] == ""
    assert float(z["a0_over_lee"]) == 1
    [totals] = _read_csv(paper)
    assert float(totals["lee_p_fail"]) == pytest.approx(0.04)
    assert float(totals["a0_p_fail"]) == pytest.approx(0.08)
    assert float(totals["lee_paper_per_round"]) == pytest.approx(0.04 / 12)
    assert float(totals["a0_paper_per_round"]) == pytest.approx(0.08 / 12)

    _write_csv(sim, [{**tagged, "memory_basis": "X", "shots": 50, "errors": 2}])
    assert _installed_cli(*args, cwd=tmp_path).returncode != 0
