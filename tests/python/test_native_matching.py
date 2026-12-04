"""Verify strict Python transport and isolated extension coexistence."""

import importlib.machinery
import importlib.metadata
import importlib.util
import math
import os
import re
import subprocess
import sys

import pytest

from chromalift import _chromalift


def _result(result):
    return result.feasible, tuple(result.edge_ids), result.quantized_weight, result.weight


def test_native_build_identity():
    assert _chromalift.__file__.endswith(tuple(importlib.machinery.EXTENSION_SUFFIXES))
    assert _chromalift.__version__ == importlib.metadata.version("chromalift")
    assert re.fullmatch(r"[0-9a-f]{40}", _chromalift.PYMATCHING_COMMIT)


def test_matching_boundary_support_reweight_and_solver_reset():
    edges = ((0, -1), (-1, 0), (1, 2), (-1, -1))
    base = (3, 2, 1, -1)
    engine = _chromalift._MatchingEngine(3, edges, base)
    assert _result(engine.solve((2, 0, 1))) == (True, (1, 2, 3), 2, 2.0)
    assert _result(engine.solve([1])) == (False, (), 0, 0.0)
    assert _result(engine.solve(())) == (True, (3,), -1, -1.0)
    assert _result(engine.solve([1, 2, 0])) == (True, (1, 2, 3), 2, 2.0)

    updated = (-3, 1, 4, 2)
    engine.set_weights(updated)
    fresh = _chromalift._MatchingEngine(3, edges, updated)
    for odd in ([], [0], [1], [2, 0, 1]):
        assert _result(engine.solve(odd)) == _result(fresh.solve(odd))
    assert _result(engine.solve([0])) == (True, (0,), -3, -3.0)
    engine.set_weights(base)
    assert _result(engine.solve((2, 0, 1))) == (True, (1, 2, 3), 2, 2.0)


@pytest.mark.parametrize(
    ("num_nodes", "edges", "weights"),
    [
        (True, [], []),
        (1.0, [], []),
        (-1, [], []),
        (1, [(False, -1)], [1]),
        (1, [(0.0, -1)], [1]),
        (1, [(0, -2)], [1]),
        (1, [(1, -1)], [1]),
        (1, [(0, 0)], [1]),
        (1, [(0,)], [1]),
        (1, [(0, -1)], []),
        (1, [(0, -1)], [True]),
        (1, [(0, -1)], [float("nan")]),
        (1, [(0, -1)], [float("inf")]),
        (1, [(0, -1)], [-float("inf")]),
        (1, [(0, -1)], [2**24]),
    ],
)
def test_matching_constructor_rejects_invalid_transport(num_nodes, edges, weights):
    with pytest.raises((TypeError, ValueError, IndexError, OverflowError)):
        _chromalift._MatchingEngine(num_nodes, edges, weights)


@pytest.mark.parametrize("odd", [[True], [0.0], [-1], [1], [0, 0]])
def test_matching_solve_rejects_invalid_odd_nodes(odd):
    engine = _chromalift._MatchingEngine(1, [(0, -1)], [0.25])
    with pytest.raises((TypeError, ValueError, IndexError, OverflowError)):
        engine.solve(odd)
    assert _result(engine.solve([0])) == (True, (0,), 2**24 - 1, 0.25)


def test_matching_requires_exact_integer_indices():
    class FalseBoundary(int):
        def __eq__(self, other):
            return other == -1

    with pytest.raises(TypeError):
        _chromalift._MatchingEngine(1, [(0, FalseBoundary(5))], [1])
    engine = _chromalift._MatchingEngine(1, [(0, -1)], [1])
    with pytest.raises(TypeError):
        engine.solve([FalseBoundary(0)])


@pytest.mark.parametrize("weights", [[], [True], [float("nan")], [math.ulp(0.0)], [2**24]])
def test_rejected_weight_update_preserves_workspace(weights):
    engine = _chromalift._MatchingEngine(1, [(0, -1)], [2])
    with pytest.raises((TypeError, ValueError, IndexError, OverflowError)):
        engine.set_weights(weights)
    assert engine.weight_scale == 1
    assert _result(engine.solve([0])) == (True, (0,), 2, 2.0)


@pytest.mark.parametrize(
    "order",
    [
        ("chromalift._chromalift", "pymatching", "chromobius"),
        ("chromobius", "pymatching", "chromalift._chromalift"),
    ],
)
def test_native_and_stock_extensions_coexist_in_fresh_process(tmp_path, order):
    if importlib.util.find_spec("chromobius") is None:
        pytest.skip("Chromobius stock wheel is unavailable")
    code = """
import importlib
import math
import sys

import numpy as np
import stim

modules = {name: importlib.import_module(name) for name in sys.argv[1:]}
native = modules['chromalift._chromalift']
pm = modules['pymatching']
chromobius = modules['chromobius']
dem = stim.DetectorErrorModel('error(0.125) D0 L0\\ndetector(0,0,0,0) D0')
rows = np.array([[0], [1]], dtype=np.uint8)
stock_predictions, stock_weights = pm.Matching.from_detector_error_model(dem).decode_batch(
    rows, return_weights=True,
)
np.testing.assert_array_equal(stock_predictions, rows)
np.testing.assert_array_equal(
    chromobius.compile_decoder_for_dem(dem).predict_obs_flips_from_dets_bit_packed(rows), rows,
)
engine = native._MatchingEngine(1, [(0, -1)], [math.log(7)])
empty, active = engine.solve([]), engine.solve([0])
assert empty.feasible and not empty.edge_ids and empty.quantized_weight == 0
assert active.feasible and list(active.edge_ids) == [0] and active.quantized_weight == 2**24 - 1
np.testing.assert_allclose(
    [empty.weight, active.weight], stock_weights, rtol=0, atol=4 * math.ulp(math.log(7)),
)
"""
    child_env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    process = subprocess.run(
        [sys.executable, "-I", "-c", code, *order],
        cwd=tmp_path,
        env=child_env,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert process.returncode == 0, process.stdout + process.stderr
