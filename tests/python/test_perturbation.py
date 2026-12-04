"""Independent RNG and fresh-matching oracles for Stage 1 perturbations."""

from functools import partial
from itertools import combinations, islice
import math

import numpy as np
import pytest
import stim

from chromalift import Decoder, _chromalift
from chromalift._model import compile_model


_css_decoder = partial(Decoder.from_dem, final_score="css_base", ensemble_size=1, relift_depth=0)


_UINT64_MASK = (1 << 64) - 1
_STREAM_SALT = 0xD1B54A32D192ED03
_COLORS = (0, 1, 2, 0)
_SUPPORTS = ((0, 2), (1, 2, 3), (3,), (0,), (0, 3), (1, 3), (1, 2))
_PRIORS = (5 / 256, 21 / 256, 28 / 256, 13 / 256, 27 / 256, 14 / 256, 15 / 256)


def _splitmix64(value):
    scrambled = (value + 0x9E3779B97F4A7C15) & _UINT64_MASK
    for shift, multiplier in ((30, 0xBF58476D1CE4E5B9), (27, 0x94D049BB133111EB)):
        scrambled = ((scrambled ^ (scrambled >> shift)) * multiplier) & _UINT64_MASK
    return scrambled ^ (scrambled >> 31)


def _mt64_words(seed):
    # The standard recurrence is in-place: a twist may refer to a word
    # from the new block once the source index wraps around.
    state = [seed]
    for index in range(1, 312):
        last = state[-1]
        state.append((6364136223846793005 * (last ^ (last >> 62)) + index) & _UINT64_MASK)
    lower_mask = (1 << 31) - 1
    upper_mask = _UINT64_MASK ^ lower_mask
    while True:
        for index in range(312):
            joined = (state[index] & upper_mask) | (state[(index + 1) % 312] & lower_mask)
            shifted = joined >> 1
            if joined & 1:
                shifted ^= 0xB5026F5AA96619E9
            state[index] = state[(index + 156) % 312] ^ shifted
        for word in state:
            word ^= (word >> 29) & 0x5555555555555555
            word ^= (word << 17) & 0x71D67FFFEDA60000
            word ^= (word << 37) & 0xFFF7EEE000000000
            yield word ^ (word >> 43)


def _word_stream(seed, shot, stream):
    seed_material = seed ^ _splitmix64(shot) ^ _splitmix64((stream + _STREAM_SALT) & _UINT64_MASK)
    return _mt64_words(_splitmix64(seed_material))


def _log_odds(p):
    return math.log1p(-p) - math.log(p)


def _stage1_reference(priors, alpha, seed, shot, stream, members):
    stream = _word_stream(seed, shot, stream)
    yield [_log_odds(p) for p in priors if 0 < p < 1]
    for _ in range(1, members):
        member = []
        for p in priors:
            uniform = math.ldexp(next(stream) >> 11, -53)
            if 0 < p < 1:
                probability = min(1 - 1e-14, max(1e-14, p * (1 + alpha * (2 * uniform - 1))))
                member.append(math.log((1 - probability) / probability))
        yield member


@pytest.mark.parametrize(
    ("seed", "shot", "stream", "words"),
    [
        (0, 0, 0, (0x4D43189EF2B114A8, 0x490609C1625A2108, 0x008434B91E147A87)),
        (0, 0, 3, (0x21AF1DF8E5FB7B97, 0xA53CD5B791558E9E, 0x513C35ACD035F3C2)),
        (0x123456789ABCDEF0, 1 << 47, 4, (0x04AC224C99B43605, 0xF22655E1_41AADBD4, 0x18E2EE19635A243D)),
        (_UINT64_MASK, (1 << 63) - 1, 5, (0x5E00D2494FB81749, 0x9602351344DF8192, 0x874A80E5C09D235A)),
    ],
)
def test_fork_rng_known_vectors_match_native_weights(seed, shot, stream, words):
    # Recorded with the pinned 40ef9296 reference and checked first as raw
    # words. Comparing float weights then covers draw use, clipping and slots.
    assert _splitmix64(0) == 0xE220A8397B1DCDAF
    assert tuple(islice(_mt64_words(5489), 2)) == (14514284786278117030, 4620546740167642908)
    assert tuple(islice(_word_stream(seed, shot, stream), len(words))) == words
    priors = [0, 0.08, 1, 0.25, 1e-20]
    oracle = list(_stage1_reference(priors, 1.0, seed, shot, stream, 72))
    for member in (0, 1, 2, 11, 71):
        actual = _chromalift._stage1_weights(priors, 1.0, seed, shot, stream, member)
        np.testing.assert_allclose(actual, oracle[member], rtol=3e-15, atol=5e-15)
    assert oracle[1][-1] == math.log((1 - 1e-14) / 1e-14)


def _two_sector_model():
    dem = stim.DetectorErrorModel()
    for sector in (0, 1):
        offset = len(_COLORS) * sector
        for source, (probability, support) in enumerate(zip(_PRIORS, _SUPPORTS, strict=True)):
            targets = [stim.target_relative_detector_id(offset + row) for row in support]
            if source == 0:
                targets.append(stim.target_logical_observable_id(1 - sector))
            dem.append("error", [probability], targets)
        for row, color in enumerate(_COLORS):
            dem.append("detector", [row, 0, 0, 3 * sector + color],
                       [stim.target_relative_detector_id(offset + row)])
    return dem


def _edge_endpoints(rows):
    assert len(rows) <= 2
    return tuple(rows) + (-1,) * (2 - len(rows))


def _fresh_graphs(color):
    restricted = [i for i, c in enumerate(_COLORS) if c != color]
    lifted = [i for i, c in enumerate(_COLORS) if c == color]
    groups = {}
    stage2 = []
    for source, detectors in enumerate(_SUPPORTS):
        restrict = tuple(restricted.index(i) for i in detectors if i in restricted)
        lift = [lifted.index(i) for i in detectors if i in lifted]
        if restrict:
            if restrict not in groups:
                groups[restrict] = (len(groups), [])
            group_id, sources = groups[restrict]
            sources.append(source)
            lift.append(len(lifted) + group_id)
        stage2.append(_edge_endpoints(lift))
    probabilities = [
        0.5 * (1 - math.prod(1 - 2 * _PRIORS[i] for i in sources))
        for _, sources in groups.values()
    ]
    return restricted, [_edge_endpoints(rows) for rows in groups], probabilities, lifted, stage2


def _assert_fiber_optimum(syndrome, topology, lift_rows, selection, weights, actual):
    target = set(syndrome)
    best = None
    for width in range(len(_SUPPORTS) + 1):
        for support in combinations(range(len(_SUPPORTS)), width):
            physical, virtual = set(), set()
            for source in support:
                physical.symmetric_difference_update(_SUPPORTS[source])
                virtual.symmetric_difference_update(i - len(lift_rows) for i in topology[source]
                                                     if i >= len(lift_rows))
            if physical == target and virtual == set(selection):
                cost = sum(weights[i] for i in support)
                best = cost if best is None else min(best, cost)
    assert actual.feasible == (best is not None)
    if best is not None:
        tick_bound = len(_SUPPORTS) * max(map(abs, weights)) / (2**24 - 1)
        assert sum(weights[i] for i in actual.edge_ids) <= best + tick_bound + 1e-14


def test_twelve_members_use_fresh_equivalent_stage1_and_frozen_stage2():
    dem = _two_sector_model()
    config = {"observable_bases": ("Z", "X"), "ensemble_size": 12, "perturbation_alpha": 1.0}
    decoder = _css_decoder(dem, **config)
    rows = np.array([[0, 0, 1, 1] * 2, [1, 0, 1, 0, 0, 0, 1, 1], [0] * 8,
                     [0, 0, 1, 1, 1, 0, 1, 0], [0, 0, 1, 1] * 2], dtype=bool)
    ids = np.array([0, 1, 1 << 47, (1 << 63) - 1, 0], dtype=np.int64)
    builds = tuple(decoder._workspace_builds())
    assert len(builds) == 2 and all(n > 0 for n in builds)
    predictions, shots = decoder._decode_batch_details(rows, shot_ids=ids)
    css_weights = tuple(map(_log_odds, _PRIORS))
    for row, shot_id, prediction, shot in zip(rows, ids, predictions, shots, strict=True):
        all_observables = set()
        selected_costs = []
        lift_calls = 0
        for index, basis in enumerate(("X", "Z")):
            trace = shot["sectors"][basis]
            candidates = trace["candidates"]
            sector_rows = row[index * 4:(index + 1) * 4]
            assert [(c["color"], c["member"]) for c in candidates] == [
                (color, member) for color in range(3) for member in range(12)
            ]
            for color in range(3):
                restrict_rows, edges1, priors, lift_rows, edges2 = _fresh_graphs(color)
                odd1 = [i for i, r in enumerate(restrict_rows) if sector_rows[r]]
                odd_lift = [i for i, r in enumerate(lift_rows) if sector_rows[r]]
                members = _stage1_reference(priors, 1.0, 0, int(shot_id), 3 * index + color, 12)
                for member, weights in enumerate(members):
                    attempt = candidates[12 * color + member]
                    fresh1 = _chromalift._MatchingEngine(len(restrict_rows), edges1, weights).solve(odd1)
                    assert attempt["restriction_feasible"] == fresh1.feasible
                    assert attempt["lift_called"] == fresh1.feasible
                    if not fresh1.feasible:
                        assert not attempt["lift_feasible"]
                        continue
                    lift_calls += 1
                    assert attempt["restriction_edges"] == fresh1.edge_ids
                    assert attempt["restriction_weight"] == fresh1.quantized_weight
                    odd2 = odd_lift + [len(lift_rows) + j for j in fresh1.edge_ids]
                    fresh2 = _chromalift._MatchingEngine(len(lift_rows) + len(edges1), edges2, css_weights).solve(odd2)
                    _assert_fiber_optimum(np.flatnonzero(sector_rows), edges2, lift_rows,
                                          fresh1.edge_ids, css_weights, fresh2)
                    assert attempt["lift_feasible"] == fresh2.feasible
                    if not fresh2.feasible:
                        assert attempt["support"] is None
                        continue
                    assert attempt["support"] == fresh2.edge_ids
                    assert attempt["lift_weight"] == fresh2.quantized_weight
                    cost = sum(css_weights[i] for i in fresh2.edge_ids)
                    assert attempt["css_score"] == pytest.approx(cost, rel=2e-14, abs=2e-15)
                    assert attempt["observables"] == ([1 - index] if 0 in fresh2.edge_ids else [])

            selected = min((c for c in candidates if c["lift_feasible"]), key=lambda c: (
                c["css_score"], c["support"], c["color"], c["member"],
            ))
            assert (trace["selected_color"], trace["selected_member"]) == (selected["color"], selected["member"])
            all_observables.update(selected["observables"])
            selected_costs.append(selected["css_score"])
        assert shot["stage1_calls"] == 72 and shot["stage2_calls"] == lift_calls <= 72
        assert shot["css_score"] == sum(selected_costs)
        assert set(np.flatnonzero(prediction)) == all_observables

    assert tuple(decoder._workspace_builds()) == builds
    _, baseline = _css_decoder(dem, observable_bases=("Z", "X"))._decode_batch_details(rows)
    assert shots[0]["css_score"] < baseline[0]["css_score"]
    winner = shots[0]["sectors"]["X"]
    assert (winner["selected_color"], winner["selected_member"]) == (0, 8)
    assert winner["candidates"][8]["support"] == [5, 6]
    assert predictions[0, 1] == 0
    assert shots[0] == shots[4]
    assert [c["restriction_edges"] for c in shots[0]["sectors"]["X"]["candidates"]] != [
        c["restriction_edges"] for c in shots[0]["sectors"]["Z"]["candidates"]
    ]

    order = [3, 4, 1, 0, 2]
    reordered, traces = decoder._decode_batch_details(rows[order], shot_ids=ids[order])
    np.testing.assert_array_equal(reordered, predictions[order])
    assert traces == [shots[i] for i in order]
    split_first, first_trace = decoder._decode_batch_details(rows[:2], shot_ids=ids[:2])
    split_last, last_trace = decoder._decode_batch_details(rows[2:], shot_ids=ids[2:])
    np.testing.assert_array_equal(np.concatenate((split_first, split_last)), predictions)
    assert first_trace + last_trace == shots
    local, local_trace = decoder._decode_batch_details(rows)
    explicit, explicit_trace = decoder._decode_batch_details(rows, shot_ids=list(range(len(rows))))
    np.testing.assert_array_equal(local, explicit)
    assert local_trace == explicit_trace
    assert tuple(decoder._workspace_builds()) == builds
    alternate = _css_decoder(dem, perturbation_seed=_UINT64_MASK, **config)
    assert alternate._decode_batch_details(rows, shot_ids=ids)[1][0] != shots[0]


def test_member_one_and_alpha_zero_match_the_baseline_exactly():
    dem = _two_sector_model()
    rows = [[0, 0, 1, 1] * 2, [0] * 8]
    reference = _css_decoder(dem, observable_bases=("Z", "X"))
    predicted, expected = reference._decode_batch_details(rows)
    for options in ({"ensemble_size": 1, "perturbation_seed": 7},
                    {"ensemble_size": 12, "perturbation_alpha": 0, "perturbation_seed": 7}):
        decoder = _css_decoder(dem, observable_bases=("Z", "X"), **options)
        actual, details = decoder._decode_batch_details(rows, shot_ids=[0, (1 << 63) - 1])
        np.testing.assert_array_equal(actual, predicted)
        assert details == expected


def test_fixed_priors_stay_fixed_in_active_perturbations():
    dem = stim.DetectorErrorModel("""
        error(1) D0 L0
        error(0.25) D1
        error(0) D2
        detector(0,0,0,0) D0
        detector(1,0,0,1) D1
        detector(2,0,0,2) D2
    """)
    decoder = _css_decoder(dem, observable_bases=("X",), ensemble_size=12, perturbation_alpha=1)
    predictions, shots = decoder._decode_batch_details([[1, 1, 0], [1, 0, 0]], shot_ids=[0, 17])
    assert predictions.tolist() == [[True], [True]]
    for row, shot in enumerate(shots):
        assert all(candidate["support"] == ([0, 1] if row == 0 else [0])
                   for candidate in shot["sectors"]["X"]["candidates"])
    with pytest.raises(ValueError):
        decoder.decode_batch([[1, 1, 1]])
    empty = decoder.decode_batch(np.empty((0, 3), dtype=bool), shot_ids=[])
    assert empty.shape == (0, 1)


@pytest.mark.parametrize("p", [0.25000000000000006, 0.75])
def test_stochastic_domain_rejection_preserves_signed_baseline(p):
    model = stim.DetectorErrorModel(f"error({p}) D0 L0\ndetector(0,0,0,0) D0")
    exact = _css_decoder(model, observable_bases=("X",), ensemble_size=1)
    assert exact.decode_batch([[1]]).tolist() == [[True]]
    disabled = _css_decoder(model, observable_bases=("X",), ensemble_size=12, perturbation_alpha=0)
    assert disabled.decode_batch([[1]]).tolist() == [[True]]
    with pytest.raises(ValueError, match="[Pp]erturb|nonnegative|negative"):
        _css_decoder(model, observable_bases=("X",), ensemble_size=12, perturbation_alpha=1)


@pytest.mark.parametrize(
    "option",
    [
        {"ensemble_size": 0}, {"ensemble_size": -1}, {"ensemble_size": True}, {"ensemble_size": 1.0},
        {"perturbation_alpha": -0.01}, {"perturbation_alpha": 1.01}, {"perturbation_alpha": math.nan},
        {"perturbation_alpha": math.inf}, {"perturbation_alpha": True},
        {"perturbation_seed": -1}, {"perturbation_seed": 1 << 64}, {"perturbation_seed": True},
        {"perturbation_seed": 1.0},
    ],
)
def test_perturbation_numeric_options_are_validated(option):
    with pytest.raises((TypeError, ValueError, OverflowError)):
        _css_decoder(_two_sector_model(), observable_bases=("Z", "X"), **option)


def test_direct_decoder_construction_validates_perturbation_options():
    compiled = compile_model(_two_sector_model(), observable_bases=("Z", "X"))
    with pytest.raises((TypeError, ValueError)):
        Decoder(compiled, ensemble_size=True)
