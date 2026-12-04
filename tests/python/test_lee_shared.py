"""Independent small-model checks for the Lee shared-color option."""

import math

import numpy as np
import pytest
import stim

from chromalift import Decoder


_BASELINE = {"final_score": "css_base", "ensemble_size": 1, "relift_depth": 0}
_TWO_SECTORS = """
    error(0.2) D0 L1
    error(1e-8) D1 L0
    detector(0, 0, 0, 0) D0
    detector(0, 0, 0, 4) D1
"""


def _log_odds(p):
    return math.log((1 - p) / p)


def test_lee_stage2_uses_one_scale_for_both_sectors():
    dem = stim.DetectorErrorModel(_TWO_SECTORS)
    decoder = Decoder.from_dem(dem, observable_bases=("Z", "X"), color_selection="lee_shared", **_BASELINE)
    assert decoder.color_selection == "lee_shared"
    rows = np.array([[0, 0], [1, 0], [0, 1], [1, 1]], dtype=np.uint8)
    shot_ids = np.arange(4, dtype=np.int64) + 2**35
    predictions, details = decoder._decode_batch_details(rows, shot_ids=shot_ids)
    compact, costs, counters = decoder._decode_batch_metrics(rows, shot_ids=shot_ids)
    np.testing.assert_array_equal(predictions, rows[:, ::-1])
    np.testing.assert_array_equal(compact, predictions)
    np.testing.assert_array_equal(decoder.decode_batch(rows, shot_ids=shot_ids), predictions)

    # In isolation both single-edge solvers return 2**24-1 ticks per selected
    # edge. With a full-color graph it is the Z log odds that fix the scale
    # and the X log odds that must be rounded in those units.
    original = [_log_odds(p) for p in (0.2, 1e-8)]
    x, z = [_log_odds((1 - (1 - 2 * p)) / 2) for p in (0.2, 1e-8)]
    scale = (2**24 - 1) / z
    weights = rows @ [math.floor(x * scale + 0.5), 2**24 - 1] / scale
    assert abs(weights[3] - sum(original)) > 1e-8
    np.testing.assert_allclose(costs, rows @ original, rtol=1e-14, atol=1e-14)
    np.testing.assert_array_equal(counters["stage1_calls"], [shot["stage1_calls"] for shot in details])
    np.testing.assert_array_equal(counters["stage2_calls"], [shot["stage2_calls"] for shot in details])
    for shot, weight in zip(details, weights, strict=True):
        assert shot["selected_shared_color"] == 0
        assert shot["color_selection_weights"] == pytest.approx([weight] * 3, rel=1e-14, abs=1e-14)
        assert all(sector["selected_color"] == 0 for sector in shot["sectors"].values())


def test_lee_shared_empty_sector_infeasible_color_and_impossible_shot():
    dem = stim.DetectorErrorModel("""
        error(0.01) D0 D1 L0
        error(0.2) D1 D2
        error(0.25) D2
        detector(0, 0, 0, 0) D0
        detector(0, 0, 0, 1) D1
        detector(0, 0, 0, 2) D2
        detector(0, 0, 0, 0) D3
    """)
    decoder = Decoder.from_dem(dem, observable_bases=("X",), color_selection="lee_shared", **_BASELINE)
    prediction, [shot] = decoder._decode_batch_details([[1, 1, 0, 0]])
    assert prediction.tolist() == [[True]]
    assert shot["selected_shared_color"] == 1
    assert shot["color_selection_weights"][0] is None
    assert shot["color_selection_weights"][1] == pytest.approx(_log_odds(0.01), abs=1e-12)
    assert shot["sectors"]["Z"] == {"selected_color": None, "candidates": []}
    with pytest.raises(ValueError, match="shared-color"):
        decoder.decode_batch([[0, 0, 0, 1]])
    assert decoder.decode_batch([[1, 1, 0, 0]]).tolist() == [[True]]


@pytest.mark.parametrize("override", [
    {"final_score": "global_fault_mwe"}, {"ensemble_size": 2}, {"relift_depth": 1}, {"correlation_rounds": 1},
])
def test_lee_shared_rejects_search_operators(override):
    with pytest.raises(ValueError, match="lee_shared|correlation_rounds"):
        Decoder.from_dem(
            stim.DetectorErrorModel(_TWO_SECTORS), observable_bases=("Z", "X"),
            color_selection="lee_shared", **(_BASELINE | override),
        )


@pytest.mark.parametrize("probability", [0, 0.5, 0.75, 1])
def test_ordinary_selector_still_accepts_neutral_fixed_and_signed_priors(probability):
    dem = stim.DetectorErrorModel(f"error({probability}) D0 L0\ndetector(0, 0, 0, 0) D0")
    with pytest.raises(ValueError, match="lee_shared|prior"):
        Decoder.from_dem(dem, observable_bases=("X",), color_selection="lee_shared", **_BASELINE)
    decoder = Decoder.from_dem(dem, observable_bases=("X",), **_BASELINE)
    assert decoder.color_selection == "independent"
    assert decoder.decode_batch([[int(probability > 0.5)]]).shape == (1, 1)


@pytest.mark.parametrize("options", [{}, _BASELINE])
def test_explicit_independent_mode_preserves_default_traces_and_metrics(options):
    dem = stim.DetectorErrorModel(_TWO_SECTORS)
    implied = Decoder.from_dem(dem, observable_bases=("Z", "X"), **options)
    explicit = Decoder.from_dem(dem, observable_bases=("Z", "X"), color_selection="independent", **options)
    assert implied.color_selection == explicit.color_selection == "independent"
    assert implied.search_policy == explicit.search_policy
    assert implied.weight_convention == explicit.weight_convention
    rows = [[0, 0], [1, 0], [0, 1], [1, 1]]
    ids = np.arange(len(rows), dtype=np.int64) + 29
    pred, trace = implied._decode_batch_details(rows, shot_ids=ids)
    explicit_pred, explicit_trace = explicit._decode_batch_details(rows, shot_ids=ids)
    assert trace == explicit_trace
    np.testing.assert_array_equal(pred, explicit_pred)
    implied_pred, implied_cost, implied_metrics = implied._decode_batch_metrics(rows, shot_ids=ids)
    explicit_pred, explicit_cost, explicit_metrics = explicit._decode_batch_metrics(rows, shot_ids=ids)
    np.testing.assert_array_equal(implied_pred, explicit_pred)
    np.testing.assert_array_equal(implied_cost, explicit_cost)
    assert implied_metrics.keys() == explicit_metrics.keys()
    for metric in implied_metrics:
        np.testing.assert_array_equal(implied_metrics[metric], explicit_metrics[metric])
