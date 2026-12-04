"""Exhaustive small-model checks for the native two-stage baseline."""

from dataclasses import dataclass
from functools import partial
from itertools import combinations
import math

import numpy as np
import pytest
import stim

from chromalift import Decoder


_css_decoder = partial(Decoder.from_dem, final_score="css_base", ensemble_size=1, relift_depth=0)


@dataclass(frozen=True)
class Event:
    probability: float
    detectors: tuple[int, ...]
    observables: tuple[int, ...] = ()


_COLORS = (0, 1, 2, 0)
_EVENTS = (
    Event(0.125, (0, 1, 2), (0,)),
    Event(0.25, (1, 2)),
    Event(0.1875, (0, 3)),
    Event(0.21875, (1, 3)),
    Event(0.09375, (0, 2), (0,)),
    Event(0.0625, (1,)),
    Event(0.03125, (0,)),
)


def _dem(colors, events):
    dem = stim.DetectorErrorModel()
    for event in events:
        targets = [stim.target_relative_detector_id(d) for d in event.detectors]
        targets.extend(stim.target_logical_observable_id(o) for o in event.observables)
        dem.append("error", [event.probability], targets)
    for i, color in enumerate(colors):
        dem.append("detector", [i, 0, 0, color], [stim.target_relative_detector_id(i)])
    return dem


def _xor_support(columns):
    parity = set()
    for column in columns:
        parity.symmetric_difference_update(column)
    return frozenset(parity)


def _supports(width):
    for size in range(width + 1):
        yield from combinations(range(width), size)


def _log_odds(probability):
    return math.log1p(-probability) - math.log(probability)


def _int_weights(weights):
    scale = 1 if all(w.is_integer() for w in weights) else (2**24 - 1) / max(map(abs, weights))
    return tuple(int(math.copysign(math.floor(abs(w * scale) + 0.5), w)) for w in weights)


def _minimum_supports(eligible, weights):
    score_to_supports = {}
    for support in eligible:
        score_to_supports.setdefault(sum(weights[i] for i in support), []).append(support)
    return (None, []) if not score_to_supports else (min(score_to_supports), score_to_supports[min(score_to_supports)])


def _oracle_restriction(events, colors, color, syndrome):
    groups = {}
    for var_id, event in enumerate(events):
        reduced_support = tuple(i for i in event.detectors if colors[i] != color)
        if reduced_support:
            groups.setdefault(reduced_support, []).append(var_id)
    expected = frozenset(i for i in syndrome if colors[i] != color)
    group_keys = tuple(groups)
    probabilities = [
        (1 - math.prod(1 - 2 * events[i].probability for i in sources)) / 2
        for sources in groups.values()
    ]
    best_tick, minimizers = _minimum_supports(
        (choice for choice in _supports(len(groups))
         if _xor_support(group_keys[i] for i in choice) == expected),
        _int_weights(tuple(map(_log_odds, probabilities))),
    )
    edge_by_var = {source: edge for edge, sources in enumerate(groups.values()) for source in sources}
    return best_tick, minimizers, edge_by_var


def _oracle_lift(events, syndrome, edge_by_var, restriction_edges):
    # The fiber is defined directly in the original CSS variable domain.
    # Its two constraints use physical rows and the restriction-edge parity.
    def fits_fiber(support):
        physical = _xor_support(events[i].detectors for i in support)
        restricted = _xor_support((edge_by_var[i],) for i in support if i in edge_by_var)
        return physical == syndrome and restricted == frozenset(restriction_edges)

    return _minimum_supports(
        (support for support in _supports(len(events)) if fits_fiber(support)),
        _int_weights(tuple(_log_odds(event.probability) for event in events)),
    )


def _assert_fiber_candidates(predictions, records, rows, colors, events):
    assert len(records) == len(rows)
    assert predictions.dtype == np.bool_ and predictions.flags.c_contiguous
    for prediction, shot, row in zip(predictions, records, rows, strict=True):
        x = shot["sectors"]["X"]
        assert shot["sectors"]["Z"] == {"selected_color": None, "candidates": []}
        assert [candidate["color"] for candidate in x["candidates"]] == [0, 1, 2]
        syndrome = frozenset(np.flatnonzero(row))
        for candidate in x["candidates"]:
            color = candidate["color"]
            _, stage1, edge_by_var = _oracle_restriction(events, colors, color, syndrome)
            assert candidate["restriction_feasible"] == bool(stage1)
            if not stage1:
                assert not candidate["lift_feasible"] and candidate["support"] is None
                continue
            restriction = tuple(candidate["restriction_edges"])
            assert restriction in stage1
            ticks, lift = _oracle_lift(events, syndrome, edge_by_var, restriction)
            assert candidate["lift_feasible"] == bool(lift)
            if not lift:
                assert candidate["support"] is None and candidate["observables"] is None
                assert candidate["css_score"] is None and candidate["lift_weight"] is None
                continue
            support = tuple(candidate["support"])
            assert support in lift
            assert candidate["lift_weight"] == ticks
            assert set(candidate["observables"]) == _xor_support(events[i].observables for i in support)
            assert candidate["css_score"] == pytest.approx(
                math.fsum(_log_odds(events[i].probability) for i in support), rel=2e-14, abs=2e-15
            )
        best = min(
            (candidate for candidate in x["candidates"] if candidate["lift_feasible"]),
            key=lambda candidate: (candidate["css_score"], tuple(candidate["support"]), candidate["color"]),
        )
        assert x["selected_color"] == best["color"]
        assert shot["css_score"] == best["css_score"]
        assert set(np.flatnonzero(prediction)) == set(best["observables"])


def test_baseline_all_syndromes_and_all_color_fibers():
    decoder = _css_decoder(_dem(_COLORS, _EVENTS), observable_bases=("X",))
    rows = np.array([[bits >> i & 1 for i in range(4)] for bits in range(16)], dtype=np.int16)
    predictions, records = decoder._decode_batch_details(rows)
    _assert_fiber_candidates(predictions, records, rows, _COLORS, _EVENTS)
    np.testing.assert_array_equal(decoder.decode_batch(rows), predictions)
    order = np.random.default_rng(7819).permutation(len(rows))
    shot_ids = np.arange(11_800, 11_816, dtype=np.int64)
    other, reordered = decoder._decode_batch_details(rows[order], shot_ids=shot_ids[order])
    np.testing.assert_array_equal(other, predictions[order])
    assert reordered == [records[i] for i in order]
    pieces = [decoder.decode_batch(rows[start:start + 3]) for start in range(0, len(rows), 3)]
    np.testing.assert_array_equal(np.concatenate(pieces), predictions)


def test_infeasible_color_lift_does_not_hide_a_valid_alternative():
    # Red restriction chooses D1-D2 plus D2-boundary. Its lift cannot produce
    # D0 because those restriction choices exclude the only D0 variable.
    colors = (0, 1, 2)
    events = (Event(0.01, (0, 1), (0,)), Event(0.2, (1, 2)), Event(0.25, (2,)))
    decoder = _css_decoder(_dem(colors, events), observable_bases=("X",))
    rows = [[1, 1, 0]]
    predictions, shots = decoder._decode_batch_details(rows)
    _assert_fiber_candidates(predictions, shots, rows, colors, events)
    red = shots[0]["sectors"]["X"]["candidates"][0]
    assert red["restriction_feasible"] and not red["lift_feasible"]
    assert tuple(red["restriction_edges"]) == (1, 2)
    assert predictions.tolist() == [[True]]


def test_infeasible_shot_fails_and_workspace_can_decode_afterwards():
    decoder = _css_decoder(_dem((0, 1), (Event(0.1, (0, 1), (0,)),)), observable_bases=("X",))
    with pytest.raises(ValueError):
        decoder.decode_batch([[0, 0], [0, 1], [1, 1]])
    assert decoder.decode_batch([[0, 0], [1, 1]]).tolist() == [[False], [True]]


def test_signed_and_fixed_priors_in_both_sectors_preserve_observable_order():
    dem = stim.DetectorErrorModel("""
        error(1) D0 L1
        error(0) D0
        error(0.75) L0
        detector(0,0,0,0) D0
    """)
    decoder = _css_decoder(dem, observable_bases=("Z", "X"))
    predictions, records = decoder._decode_batch_details([[1], [1]])
    np.testing.assert_array_equal(predictions, [[True, True], [True, True]])
    assert records[0] == records[1]
    shot = records[0]
    assert shot["css_score"] == pytest.approx(_log_odds(0.75), rel=2e-14)
    for basis in ("X", "Z"):
        assert shot["sectors"][basis]["selected_color"] == 0
        for candidate in shot["sectors"][basis]["candidates"]:
            assert candidate["support"] == [0] and candidate["lift_feasible"]
    assert shot["sectors"]["X"]["candidates"][0]["css_score"] == 0
    with pytest.raises(ValueError):
        decoder.decode_batch([[0]])
    assert decoder.decode_batch([[1]]).tolist() == [[True, True]]


def test_equal_parallel_scores_are_repeatable_and_empty_batch_keeps_shape():
    events = (Event(0.125, (0,), (0,)), Event(0.125, (0,)))
    decoder = _css_decoder(_dem((0,), events), observable_bases=("X",))
    predictions, records = decoder._decode_batch_details([[0], [1], [1]])
    assert records[1] == records[2]
    assert predictions.tolist() == [[False], [True], [True]]
    selected = records[1]["sectors"]["X"]
    assert selected["selected_color"] == 0
    assert all(candidate["support"] == [0] for candidate in selected["candidates"])
    empty, details = decoder._decode_batch_details(np.empty((0, 1), dtype=np.bool_))
    assert empty.shape == (0, 1) and empty.dtype == np.bool_ and empty.flags.c_contiguous
    assert details == []


def test_no_detectors_no_observables_and_strided_integer_input():
    empty = _css_decoder(stim.DetectorErrorModel())
    result = empty.decode_batch(np.empty((3, 0), dtype=np.uint8))
    assert result.dtype == np.bool_ and result.shape == (3, 0)
    decoder = _css_decoder(_dem(_COLORS, _EVENTS), observable_bases=("X",))
    data = np.zeros((5, 8), dtype=np.uint64)
    data[0, 0] = data[1, 4] = 1
    strided = data[::-1, ::2]
    assert not strided.flags.c_contiguous
    np.testing.assert_array_equal(decoder.decode_batch(strided), decoder.decode_batch(strided != 0))


@pytest.mark.parametrize(
    "data",
    [
        [[0, 1]], [0], [[[0]]], [[0.0]], np.array([[True]], dtype="object"),
        np.array([[256]], dtype=np.uint16), np.array([[2**63]], dtype=np.uint64),
        np.array([[-1]], dtype=np.int64),
    ],
)
def test_sample_matrix_validation_happens_before_narrowing(data):
    decoder = _css_decoder(_dem((0,), (Event(0.125, (0,), (0,)),)), observable_bases=("X",))
    with pytest.raises((TypeError, ValueError)):
        decoder.decode_batch(data)


@pytest.mark.parametrize("bad", ([], [True], [1.0], [-1], [[1]], np.array([2**63], dtype=np.uint64)))
def test_shot_ids_are_integer_nonnegative_width_matched_int64(bad):
    decoder = _css_decoder(_dem((0,), (Event(0.125, (0,), (0,)),)), observable_bases=("X",))
    with pytest.raises((TypeError, ValueError, OverflowError)):
        decoder.decode_batch([[1]], shot_ids=bad)


def test_constructor_rejects_unknown_final_score():
    dem = _dem((0,), (Event(0.125, (0,), (0,)),))
    with pytest.raises(ValueError):
        _css_decoder(dem, observable_bases=("X",), final_score="invalid")
