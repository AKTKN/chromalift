"""Independent tiny fiber and finite-beam oracles for cross-color relift."""

from functools import partial
from itertools import combinations
import math

import numpy as np
import pytest
import stim

from chromalift import Decoder, _chromalift


_css_decoder = partial(Decoder.from_dem, final_score="css_base", ensemble_size=1, relift_depth=0)


# A newly enumerated graph, distinct from the archived distance-five study.
# The generator in tests/fixtures/generate_relift_witness.py reproduces the
# graph and syndrome from trial 284 of the bounded search with seed 52913.
_COLORS = (0, 1, 2, 0, 1, 2, 0)
_CSS_COLUMNS = ((2, 6), (0, 2, 4), (6,), (3, 6), (0, 1), (4, 5),
                (4, 6), (5,), (2,), (1, 5, 6), (0, 6), (1, 3))
_SYNDROME = frozenset((1, 2, 4, 5, 6))
_ROW = [int(i in _SYNDROME) for i in range(len(_COLORS))]
_WEIGHT = math.log(15.0)
_TICK = 2**24 - 1
_FIRST = (1, 2, 9, 10)
_ALTERNATE = (5, 7, 8, 9)
_UNLOCK = (2, 6, 8, 9)
_BETTER = (0, 6, 9)


def _dem():
    dem = stim.DetectorErrorModel()
    for variable, column in enumerate(_CSS_COLUMNS):
        targets = [stim.target_relative_detector_id(i) for i in column]
        if variable == 0:
            targets.append(stim.target_logical_observable_id(0))
        dem.append("error", [0.0625], targets)
    for row, color in enumerate(_COLORS):
        dem.append("detector", [row, 0, 0, color], [stim.target_relative_detector_id(row)])
    return dem


def _beam_ids(sector):
    return [tuple(candidate["support"]) for candidate in sector["beam"]]


def _odd(columns):
    parity = set()
    for column in columns:
        parity.symmetric_difference_update(column)
    return frozenset(parity)


def _graph_for_color(color):
    physical = [i for i, c in enumerate(_COLORS) if c == color]
    group_ids = {}
    source_to_group = {}
    lift_edges = []
    for source, column in enumerate(_CSS_COLUMNS):
        reduced = tuple(i for i in column if i not in physical)
        lift = tuple(physical.index(i) for i in column if i in physical)
        if reduced:
            group = group_ids.setdefault(reduced, len(group_ids))
            source_to_group[source] = group
            lift += (len(physical) + group,)
        assert len(lift) <= 2
        lift_edges.append(lift + (-1,) * (2 - len(lift)))
    return physical, source_to_group, len(group_ids), lift_edges


def _projection(support, source_to_group):
    return tuple(sorted(_odd((source_to_group[i],) for i in support if i in source_to_group)))


def _valid_css_supports(syndrome):
    return [
        support for weight in range(len(_CSS_COLUMNS) + 1)
        for support in combinations(range(len(_CSS_COLUMNS)), weight)
        if _odd(_CSS_COLUMNS[i] for i in support) == syndrome
    ]


def _fresh_fiber(color_graph, projection, syndrome, valid_supports):
    physical, source_to_group, num_groups, lift_edges = color_graph
    lift_odd = [i for i, d in enumerate(physical) if d in syndrome]
    lift_odd.extend(len(physical) + edge for edge in projection)
    fresh = _chromalift._MatchingEngine(len(physical) + num_groups, lift_edges,
                                       [_WEIGHT] * len(_CSS_COLUMNS)).solve(lift_odd)
    fiber = [support for support in valid_supports if _projection(support, source_to_group) == projection]
    assert fresh.feasible == bool(fiber)
    if not fiber:
        return None
    found = tuple(fresh.edge_ids)
    assert found in fiber and len(found) == min(map(len, fiber))
    assert fresh.quantized_weight == len(found) * _TICK
    return found


def _independent_beam(initial, syndrome, width, depth, early):
    graphs = [_graph_for_color(color) for color in range(3)]
    valid = _valid_css_supports(syndrome)
    seed_supports = set()
    checked_fibers = set()
    for record in initial:
        if record["lift_called"]:
            color = record["color"]
            projection = tuple(record["restriction_edges"])
            found = _fresh_fiber(graphs[color], projection, syndrome, valid)
            native = None if record["support"] is None else tuple(record["support"])
            assert native == found
            checked_fibers.add((color, projection))
            if found is not None:
                seed_supports.add(found)

    beam = sorted(seed_supports, key=lambda support: (len(support), support))[:width]
    layers = [beam]
    calls = hits = 0
    for _ in range(depth):
        next_supports = set(beam)
        for parent in beam:
            for color, graph in enumerate(graphs):
                projection = _projection(parent, graph[1])
                key = color, projection
                if key in checked_fibers:
                    hits += 1
                else:
                    calls += 1
                    checked_fibers.add(key)
                # Solve afresh even for a known key. The exhaustive fiber
                # determines objective correctness independent of caching.
                child = _fresh_fiber(graph, projection, syndrome, valid)
                assert child is not None and len(child) <= len(parent)
                next_supports.add(child)
        next_beam = sorted(next_supports, key=lambda support: (len(support), support))[:width]
        layers.append(next_beam)
        if early and next_beam == beam:
            break
        beam = next_beam
    return layers, calls, hits


def _check_relift_trace(predicted, shot, initial, width, depth, early):
    sector = shot["sectors"]["X"]
    layers, calls, hits = _independent_beam(initial, _SYNDROME, width, depth, early)
    assert _beam_ids(sector) == layers[-1]
    assert sector["relift_iterations"] == len(layers) - 1
    assert sector["relift_calls"] == calls
    assert sector["relift_cache_hits"] == hits
    assert sector["relift_incompatible"] == 0
    for name in ("relift_iterations", "relift_calls", "relift_cache_hits", "relift_incompatible"):
        assert shot[name] == sector[name]
    np.testing.assert_allclose(
        sector["beam_minimum_history"], [len(layer[0]) * _WEIGHT for layer in layers],
        rtol=2e-15, atol=0,
    )
    scores = sector["beam_minimum_history"]
    assert all(a >= b for a, b in zip(scores, scores[1:]))
    for candidate in sector["beam"]:
        support = tuple(candidate["support"])
        assert len(support) == len(set(support))
        assert _odd(_CSS_COLUMNS[i] for i in support) == _SYNDROME
        assert candidate["observables"] == ([0] if 0 in support else [])
        assert candidate["css_score"] == pytest.approx(len(support) * _WEIGHT, rel=2e-15)
        assert candidate["lift_weight"] == len(support) * _TICK
        assert 0 <= candidate["relift_depth"] <= depth
    selected = sector["beam"][0]
    assert (sector["selected_color"], sector["selected_member"]) == (selected["color"], selected["member"])
    assert shot["css_score"] == selected["css_score"]
    assert bool(predicted[0]) == (0 in selected["support"])
    return layers


def test_equal_cost_distinct_supports_enable_a_second_layer_improvement():
    dem = _dem()
    base = _css_decoder(dem, observable_bases=("X",))
    prediction, initial = base._decode_batch_details([_ROW])
    assert prediction.tolist() == [[False]]
    candidates = initial[0]["sectors"]["X"]["candidates"]
    assert [tuple(c["support"]) for c in candidates if c["lift_feasible"]] == [_FIRST, _ALTERNATE]

    for depth, expected, counts in (
        (1, [_FIRST, _UNLOCK, _ALTERNATE], (4, 2)),
        (2, [_BETTER, _FIRST, _UNLOCK, _ALTERNATE], (6, 9)),
    ):
        decoder = _css_decoder(dem, observable_bases=("X",), relift_depth=depth, beam_width=8)
        predictions, shots = decoder._decode_batch_details([_ROW])
        shot = shots[0]
        layers = _check_relift_trace(predictions[0], shot, candidates, 8, depth, True)
        assert layers[-1] == expected
        assert (shot["relift_calls"], shot["relift_cache_hits"]) == counts
        assert shot["stage1_calls"] == initial[0]["stage1_calls"]
        assert shot["stage2_calls"] == initial[0]["stage2_calls"] + counts[0]
        assert predictions.tolist() == [[depth == 2]]
        assert shot["sectors"]["X"]["candidates"] == candidates


@pytest.mark.parametrize("early", [True, False])
def test_width_prunes_candidate_supports_and_early_stop_tracks_frontier(early):
    dem = _dem()
    decoder = _css_decoder(
        dem, observable_bases=("X",), relift_depth=5, beam_width=1, early_stopping=early
    )
    predictions, shots = decoder._decode_batch_details([_ROW])
    shot = shots[0]
    candidates = shot["sectors"]["X"]["candidates"]
    _check_relift_trace(predictions[0], shot, candidates, 1, 5, early)
    assert _beam_ids(shot["sectors"]["X"]) == [_FIRST]
    assert shot["relift_iterations"] == (1 if early else 5)
    assert shot["relift_calls"] == 2
    assert shot["relift_cache_hits"] == (1 if early else 13)


def test_two_retained_supports_prune_by_support_after_equal_cost():
    decoder = _css_decoder(_dem(), observable_bases=("X",), beam_width=2, relift_depth=1)
    predicted, shots = decoder._decode_batch_details([_ROW])
    shot = shots[0]
    candidates = shot["sectors"]["X"]["candidates"]
    _check_relift_trace(predicted[0], shot, candidates, 2, 1, True)
    assert _beam_ids(shot["sectors"]["X"]) == [_FIRST, _UNLOCK]
    assert all(not candidate["observables"] for candidate in shot["sectors"]["X"]["beam"])


def test_ensemble_relift_keeps_stage1_and_base_lift_weights_and_shot_scope():
    dem = _dem()
    settings = {"observable_bases": ("X",), "ensemble_size": 12, "perturbation_seed": 9}
    ids = [0, 1 << 45, 0]
    rows = [_ROW] * len(ids)
    initial = _css_decoder(dem, **settings)
    disabled = _css_decoder(dem, relift_depth=0, **settings)
    baseline, ordinary = initial._decode_batch_details(rows, shot_ids=ids)
    same, unchanged = disabled._decode_batch_details(rows, shot_ids=ids)
    np.testing.assert_array_equal(same, baseline)
    assert unchanged == ordinary

    decoder = _css_decoder(dem, relift_depth=2, beam_width=8, **settings)
    predictions, shots = decoder._decode_batch_details(rows, shot_ids=ids)
    for new, old, predicted in zip(shots, ordinary, predictions, strict=True):
        seeds = old["sectors"]["X"]["candidates"]
        assert new["sectors"]["X"]["candidates"] == seeds
        assert new["stage1_calls"] == old["stage1_calls"]
        assert new["stage2_calls"] == old["stage2_calls"] + new["relift_calls"]
        assert new["stage1_calls"] + new["stage2_calls"] <= 6 * 12 + 3 * 8 * 2
        _check_relift_trace(predicted, new, seeds, 8, 2, True)

    assert shots[0] == shots[2]
    reordered, details = decoder._decode_batch_details(rows[::-1], shot_ids=[ids[1], ids[2], ids[0]])
    np.testing.assert_array_equal(reordered, predictions[[1, 2, 0]])
    assert details == [shots[1], shots[2], shots[0]]
    first, detail0 = decoder._decode_batch_details(rows[:1], shot_ids=ids[:1])
    rest, detail1 = decoder._decode_batch_details(rows[1:], shot_ids=ids[1:])
    np.testing.assert_array_equal(np.concatenate((first, rest)), predictions)
    assert detail0 + detail1 == shots


@pytest.mark.parametrize(
    "option",
    [{"beam_width": 0}, {"beam_width": True}, {"beam_width": 1.0},
     {"relift_depth": -1}, {"relift_depth": True}, {"early_stopping": 1}],
)
def test_invalid_relift_options_raise(option):
    with pytest.raises((TypeError, ValueError, OverflowError)):
        _css_decoder(_dem(), observable_bases=("X",), **option)
