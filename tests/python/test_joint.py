"""Independent raw reconstruction and joint-policy oracles."""

from itertools import product
import math

import numpy as np
import pytest
import stim

from chromalift import Decoder, NoFeasiblePairError, _chromalift
from chromalift._model import compile_model


_SIGNED_LINKS = (
    (0.125, 0, 0), (0.875, 0, 0), (0.25, 0, 1), (0.5, 1, 0),
    (0.125, 1, None), (0.625, None, 1), (1, 2, None), (0, None, 2),
    (0.75, None, None), (1, None, None), (0.25, None, None), (0.5, None, None),
)
_STAGE_COLUMNS = ((0, 2), (1, 2, 3), (3,), (0,), (0, 3), (1, 3), (1, 2))
_STAGE_PRIORS = (5 / 256, 21 / 256, 28 / 256, 13 / 256, 27 / 256, 14 / 256, 15 / 256)
_SWEEP_LINKS = tuple((p, i, i) for i, p in enumerate(_STAGE_PRIORS)) + (
    (8 / 256, 0, 5), (20 / 256, 6, 4), (22 / 256, None, 5),
    (12 / 256, 6, 2), (22 / 256, 4, 1),
)
_OFF = {"ensemble_size": 1, "relift_depth": 0, "correlation_rounds": 0}


def _diagonal_model(columns_x, columns_z, links, *, observable_x=None, observable_z=None):
    observable_x = observable_x or {}
    observable_z = observable_z or {}
    x_count = 1 + max((d for column in columns_x for d in column), default=-1)
    z_count = 1 + max((d for column in columns_z for d in column), default=-1)
    dem = stim.DetectorErrorModel()
    for p, x, z in links:
        targets = []
        for source, columns, observable, offset in ((x, columns_x, observable_x, 0),
                                                     (z, columns_z, observable_z, x_count)):
            if source is not None:
                targets.extend(stim.target_relative_detector_id(offset + i) for i in columns[source])
                targets.extend(stim.target_logical_observable_id(i) for i in observable.get(source, ()))
        dem.append(stim.DemInstruction("error", [p], targets))
    for count, offset, basis_color in ((x_count, 0, 0), (z_count, x_count, 3)):
        for local in range(count):
            dem.append("detector", [local, 0, 0, basis_color + local % 3],
                       [stim.target_relative_detector_id(offset + local)])
    return dem


def _odds(p):
    if p in (0, 1):
        return 0.0
    minority = min(p, 1 - p)
    weight = math.log1p(-minority) - math.log(minority)
    return -weight if p > 0.5 else weight


def _minima(links):
    """Enumerate all raw supports, minimizing only the declared integer objective."""
    weights = [_odds(p) for p, _, _ in links]
    scale = 1 if all(w.is_integer() for w in weights) else (2**24 - 1) / max(map(abs, weights))
    ticks = [int(math.copysign(math.floor(abs(w * scale) + 0.5), w)) for w in weights]
    outcomes = {}
    for bits in product((False, True), repeat=len(links)):
        if any(p in (0, 1) and p != bit for (p, _, _), bit in zip(links, bits, strict=True)):
            continue
        x, z = set(), set()
        support = tuple(i for i, bit in enumerate(bits) if bit)
        for i in support:
            _, left, right = links[i]
            if left is not None:
                x ^= {left}
            if right is not None:
                z ^= {right}
        pair = tuple(sorted(x)), tuple(sorted(z))
        cost = sum(ticks[i] for i in support)
        if pair not in outcomes or cost < outcomes[pair][0]:
            outcomes[pair] = cost, [support]
        elif cost == outcomes[pair][0]:
            outcomes[pair][1].append(support)
    return outcomes, weights, scale


def _raw_score(support, weights):
    return math.fsum(weights[source] for source in support)


def _verify_score(record, pair, minima, raw_weights):
    if pair not in minima:
        assert not record["feasible"]
        assert record["raw_support"] == [] and record["observables"] == []
        assert record["score"] == math.inf and record["quantized_weight"] == 0
        return
    ticks, witnesses = minima[pair]
    assert record.get("feasible", True)
    support = tuple(record["raw_support"])
    assert support in witnesses
    assert record["quantized_weight"] == ticks
    assert record["score"] == pytest.approx(_raw_score(support, raw_weights), rel=2e-14, abs=2e-15)


def test_signed_parallel_and_deterministic_raw_reconstruction_exhaustive():
    columns = ((0,), (1,), (2,))
    dem = _diagonal_model(columns, columns, _SIGNED_LINKS, observable_x={0: (1,)}, observable_z={0: (0,)})
    # The scorer must keep the compiled model alive after the temporary wrapper returns.
    scorer = _chromalift._JointScorer(compile_model(dem, observable_bases=("Z", "X")))
    minima, weights, scale = _minima(_SIGNED_LINKS)
    assert len(minima) == 16
    for x_mask, z_mask in product(range(8), repeat=2):
        x = tuple(i for i in range(3) if (x_mask >> i) & 1)
        z = tuple(i for i in range(3) if (z_mask >> i) & 1)
        syndrome = [int(i in x) for i in range(3)] + [int(i in z) for i in range(3)]
        record = scorer.score(x, z, syndrome)
        _verify_score(record, (x, z), minima, weights)
        assert record["weight_scale"] == pytest.approx(scale, rel=2e-15)
        if record["feasible"]:
            expected_observables = ([0] if 0 in z else []) + ([1] if 0 in x else [])
            assert record["observables"] == expected_observables
            assert {6, 8, 9} <= set(record["raw_support"])
            assert 7 not in record["raw_support"] and 10 not in record["raw_support"]


def test_raw_score_keeps_real_cost_of_the_quantized_parallel_tie_winner():
    links = ((0.125, 0, 0), (0.125 + 1e-10, 0, 0))
    dem = _diagonal_model(((0,),), ((0,),), links)
    scorer = _chromalift._JointScorer(compile_model(dem))
    minima, weights, _ = _minima(links)
    record = scorer.score((0,), (0,), [1, 1])
    _verify_score(record, ((0,), (0,)), minima, weights)
    assert record["raw_support"] == [0]
    assert record["quantized_weight"] == 2**24 - 1
    assert record["score"] > weights[1]


@pytest.mark.parametrize("x,z,syndrome", [((0, 0), (), [0, 0]), ((), (1,), [0, 0]),
                                          ((), (), [0]), ((), (), [2, 0])])
def test_joint_scorer_validates_pair_supports_and_syndrome(x, z, syndrome):
    dem = _diagonal_model(((0,),), ((0,),), ((0.125, 0, 0),))
    scorer = _chromalift._JointScorer(compile_model(dem))
    with pytest.raises((ValueError, TypeError, OverflowError)):
        scorer.score(x, z, syndrome)


def _rescore_witness(*, mirrored=False):
    links = []
    for i, p in enumerate(_STAGE_PRIORS):
        opposite = i if mirrored else None
        if i == 4:
            # This split preserves the CSS XOR marginal but increases the
            # minimum cost of one selected underlying raw mechanism.
            split = (1 - math.sqrt(1 - 2 * p)) / 2
            links.extend(((split, i, opposite), (split, i, opposite)))
        else:
            links.append((p, i, opposite))
    dem = _diagonal_model(_STAGE_COLUMNS, _STAGE_COLUMNS if mirrored else (), links,
                          observable_x={1: (1 if mirrored else 0,)}, observable_z={1: (0,)})
    return dem, links


def test_global_rescoring_alone_changes_the_legacy_css_prediction():
    dem, links = _rescore_witness()
    syndrome = [[1, 1, 1, 1]]
    baseline = Decoder.from_dem(dem, observable_bases=("X",), final_score="css_base", **_OFF)
    global_decoder = Decoder.from_dem(dem, observable_bases=("X",), **_OFF)
    css_predicted, css_details = baseline._decode_batch_details(syndrome)
    raw_predicted, raw_details = global_decoder._decode_batch_details(syndrome)
    assert css_predicted.tolist() == [[False]]
    assert raw_predicted.tolist() == [[True]]
    assert css_details[0]["score_kind"] == "css_base"
    assert raw_details[0]["score_kind"] == "global_fault_mwe"
    selected = raw_details[0]["joint"]["beam"][0]
    assert (selected["x_support"], selected["z_support"]) == ([1, 3], [])
    minima, weights, _ = _minima(links)
    _verify_score(selected, ((1, 3), ()), minima, weights)
    losing_ticks, losing_supports = minima[((4, 6), ())]
    assert losing_ticks > 0 and selected["score"] < _raw_score(losing_supports[0], weights)
    assert css_details[0]["css_score"] < _raw_score(selected["raw_support"], weights)


def test_no_feasible_initial_pair_is_a_typed_shot_failure():
    # The strongest X marginal is the center of the first raw graph star;
    # the strongest Z marginal is the center of the other disconnected star.
    # One fault can produce syndrome (1,1), but the two winners cannot pair.
    links = ((0.0625, 0, 0), (0.0625, 0, 1), (0.0625, 1, 2), (0.0625, 2, 2))
    columns = ((0,),) * 3
    dem = _diagonal_model(columns, columns, links,
                          observable_x={1: (1,), 2: (2,)}, observable_z={1: (0,), 2: (3,)})
    assert ((0,), (0,)) in _minima(links)[0] and ((0,), (2,)) not in _minima(links)[0]
    decoder = Decoder.from_dem(dem, observable_bases=("Z", "X", "X", "Z"), **_OFF)
    with pytest.raises(NoFeasiblePairError, match=r"row 1.*198"):
        decoder.decode_batch([[0, 0], [1, 1]], shot_ids=[123, 198])
    assert decoder.decode_batch([[0, 0]], shot_ids=[123]).tolist() == [[False] * 4]


def _read_pair(record):
    return tuple(record["x_support"]), tuple(record["z_support"])


def _pair_rank(pairs, minima, weights, width):
    def order(pair):
        scores = [_raw_score(support, weights) for support in minima[pair][1]]
        # These sweep fixtures have no differing real scores among integer
        # optima. The separate parallel-tie test covers that distinction.
        assert max(scores) - min(scores) < 1e-14
        return min(scores), *pair

    return sorted((pair for pair in set(pairs) if pair in minima), key=order)[:width]


def test_ordered_directions_use_exact_fixed_opposites_and_update_joint_beam():
    # Synthetic 12-fault witness with a strict improvement in Z|X. The next
    # direction has to use that newly recovered Z support.
    dem = _diagonal_model(_STAGE_COLUMNS, _STAGE_COLUMNS, _SWEEP_LINKS,
                          observable_x={1: (1,)}, observable_z={1: (0,)})
    bases = ("Z", "X")
    syndrome = [0, 0, 1, 1]
    settings = {"observable_bases": bases, "ensemble_size": 1, "beam_width": 4,
                "relift_depth": 0, "correlation_beam_width": 2,
                "conditional_relift_depth": 1, "early_stopping": False}
    decoder = Decoder.from_dem(dem, **settings, correlation_rounds=1)
    no_sweep = Decoder.from_dem(dem, **settings, correlation_rounds=0)
    predicted, records = decoder._decode_batch_details([syndrome * 2], shot_ids=[81])
    initial_prediction, initial_records = no_sweep._decode_batch_details([syndrome * 2], shot_ids=[81])
    assert initial_prediction.tolist() == [[True, True]] and predicted.tolist() == [[False, False]]
    shot, joint = records[0], records[0]["joint"]
    assert shot["sectors"] == initial_records[0]["sectors"]
    assert joint["correlation_sweeps"] == 1 and not joint["early_stopped"]

    seeds = [[tuple(c["support"]) for c in shot["sectors"][basis]["beam"]] for basis in ("X", "Z")]
    minima, weights, scale = _minima(_SWEEP_LINKS)
    requested = list(product(*seeds))
    assert joint["initial_pairs"] == len(requested) == 4
    beam = _pair_rank(requested, minima, weights, 4)
    assert [_read_pair(record) for record in joint["initial_beam"]] == beam
    assert beam[0] == ((1, 2, 5), (1, 2, 5))
    assert joint["weight_scale"] == pytest.approx(scale, rel=2e-15)

    model = compile_model(dem, observable_bases=bases)
    engine = _chromalift._ConditionalPriorEngine(model)
    expanded = 0
    conditional = {name: 0 for name in ("stage1_calls", "stage2_calls", "relift_calls", "relift_cache_hits")}
    assert [d["conditioned_basis"] for d in joint["directions"]] == ["X", "Z"]
    for index, direction in enumerate(joint["directions"]):
        before = beam
        other = 1 - index
        labels = list(dict.fromkeys(pair[index] for pair in before))[:2]
        assert [tuple(event["conditioning_support"]) for event in direction["expansions"]] == labels
        proposals = list(before)
        if index == 1:
            assert labels[0] == (0, 4)
        for support, event in zip(labels, direction["expansions"], strict=True):
            target_seeds = tuple(dict.fromkeys([pair[other] for pair in before if pair[index] == support]
                                               + seeds[other]))
            context = engine.condition(direction["conditioned_basis"], support)
            generated = _chromalift._conditional_candidates(
                model, context, syndrome, target_seeds, beam_width=4, relift_depth=1, early_stopping=False
            )
            expected = [tuple(candidate["support"]) for candidate in generated["beam"]]
            assert [tuple(target) for target in event["target_supports"]] == expected
            pairs = [(support, target) if index == 0 else (target, support) for target in expected]
            proposals.extend(pairs)
            requested.extend(pairs)
            expanded += 1
            for metric in conditional:
                conditional[metric] += generated[metric]
        beam = _pair_rank(proposals, minima, weights, 4)
        assert [_read_pair(record) for record in direction["beam"]] == beam
        prior_best = _raw_score(minima[before[0]][1][0], weights)
        assert _raw_score(minima[beam[0]][1][0], weights) <= prior_best

    assert beam[0] == ((0, 4), (0, 4))
    assert [_read_pair(record) for record in joint["beam"]] == beam
    for pair, record in zip(beam, joint["beam"], strict=True):
        _verify_score(record, pair, minima, weights)
        assert record["observables"] == ([0] if 1 in pair[1] else []) + ([1] if 1 in pair[0] else [])
    unique = set(requested)
    assert joint["score_calls"] == len(unique) == 7
    assert joint["cache_hits"] == len(requested) - len(unique) == 7
    assert joint["infeasible_pairs"] == sum(pair not in minima for pair in unique) == 3
    assert joint["contexts"] == expanded == 4 and joint["infeasible_contexts"] == 0
    for metric, count in conditional.items():
        assert joint[f"conditional_{metric}"] == count
    assert shot["stage1_calls"] == shot["initial_stage1_calls"] + conditional["stage1_calls"]
    assert shot["stage2_calls"] == shot["initial_stage2_calls"] + conditional["stage2_calls"]
    assert shot["score"] == joint["beam"][0]["score"] < initial_records[0]["score"]


def test_round_zero_and_alpha_zero_ablations_leave_the_same_search():
    dem, _ = _rescore_witness(mirrored=True)
    syndrome = [[1] * 8, [0] * 8]
    bases = {"observable_bases": ("Z", "X"), "ensemble_size": 1, "relift_depth": 0}
    none = Decoder.from_dem(dem, **bases, correlation_rounds=0, conditional_relift_depth=0,
                           correlation_beam_width=1)
    irrelevant = Decoder.from_dem(dem, **bases, correlation_rounds=0, conditional_relift_depth=29,
                                 correlation_beam_width=47)
    assert none._decode_batch_details(syndrome)[1] == irrelevant._decode_batch_details(syndrome)[1]
    base_predicted, base_shots = none._decode_batch_details(syndrome)
    assert base_shots[0]["joint"]["directions"] == [] and base_shots[0]["joint"]["contexts"] == 0
    low, high = (
        Decoder.from_dem(dem, observable_bases=("Z", "X"), ensemble_size=members, relift_depth=0,
                         correlation_rounds=1, conditional_relift_depth=0, perturbation_alpha=0)
        for members in (1, 12)
    )
    small, small_shots = low._decode_batch_details(syndrome, shot_ids=[41, 7])
    large, large_shots = high._decode_batch_details(syndrome, shot_ids=[41, 7])
    np.testing.assert_array_equal(small, large)
    np.testing.assert_array_equal(base_predicted, small)
    assert small_shots == large_shots


def test_stationary_joint_beam_early_stop_and_context_cap_larger_than_beam():
    dem, _ = _rescore_witness(mirrored=True)
    settings = {"observable_bases": ("Z", "X"), "ensemble_size": 1, "beam_width": 1, "relift_depth": 0,
                "correlation_rounds": 4, "correlation_beam_width": 32, "conditional_relift_depth": 0}
    row = [[1] * 8]
    stop = Decoder.from_dem(dem, **settings, early_stopping=True)
    continue_ = Decoder.from_dem(dem, **settings, early_stopping=False)
    early_pred, early_shots = stop._decode_batch_details(row)
    full_pred, full_shots = continue_._decode_batch_details(row)
    early, full = early_shots[0]["joint"], full_shots[0]["joint"]
    np.testing.assert_array_equal(early_pred, full_pred)
    assert early["beam"] == full["beam"] and len(full["beam"]) == 1
    assert early["early_stopped"] and 1 <= early["correlation_sweeps"] < 4
    assert not full["early_stopped"] and full["correlation_sweeps"] == 4
    for checked in (early, full):
        assert len(checked["directions"]) == checked["contexts"] == 2 * checked["correlation_sweeps"]
        assert all(len(entry["expansions"]) == 1 for entry in checked["directions"])


def test_full_mode_defaults_and_absent_sector():
    dem = _diagonal_model(((0,),), (), ((0.0625, 0, None),), observable_x={0: (0,)})
    decoder = Decoder.from_dem(dem, observable_bases=("X",))
    expected = {
        "ensemble_size": 12, "perturbation_alpha": 1.0, "perturbation_seed": 0,
        "beam_width": 32, "relift_depth": 2, "correlation_rounds": 1, "correlation_beam_width": 4,
        "conditional_relift_depth": 2, "final_score": "global_fault_mwe", "early_stopping": True,
        "search_policy": "chromalift-joint/1", "weight_convention": "pm24-log-odds/fixed-zero/1",
    }
    assert {name: getattr(decoder, name) for name in expected} == expected
    predicted, shots = decoder._decode_batch_details([[0], [1]], shot_ids=[1, 2])
    assert predicted.dtype == np.bool_ and predicted.tolist() == [[False], [True]]
    assert all(record["joint"]["beam"][0]["z_support"] == [] for record in shots)
    assert all(record["joint"]["initial_pairs"] == 1 for record in shots)


@pytest.mark.parametrize(
    "option",
    [{"correlation_rounds": True}, {"correlation_rounds": -1}, {"correlation_beam_width": 0},
     {"conditional_relift_depth": False}, {"conditional_relift_depth": -1},
     {"final_score": "unknown"}, {"final_score": "css_base", "correlation_rounds": 1}],
)
def test_invalid_joint_policy_options(option):
    dem = _diagonal_model(((0,),), ((0,),), ((0.0625, 0, 0),))
    with pytest.raises((TypeError, ValueError, OverflowError)):
        Decoder.from_dem(dem, **option)


@pytest.mark.parametrize("basis", ["X", "Z"])
def test_tri_optimal_paired_joint_smoke_preserves_raw_correction(tmp_path, basis):
    qbc = pytest.importorskip("qec_benchmark_catalog")
    catalog = qbc.Catalog.open(cache_dir=tmp_path / "cache", offline=True)
    bundle = catalog.load(
        "color/666/color-code-stim-tri-optimal", distance=3, rounds=3, p=0.001, memory_basis=basis
    )
    dem = bundle.circuit.detector_error_model(
        decompose_errors=False, approximate_disjoint_errors=False, allow_gauge_detectors=False
    )
    samples, observed, _ = dem.compile_sampler(seed=67132).sample(16)
    decoder = Decoder.from_dem(dem, observable_bases=(basis,))
    ids = np.arange(164, 180, dtype=np.int64)
    predicted, records = decoder._decode_batch_details(samples, shot_ids=ids)
    np.testing.assert_array_equal(decoder.decode_batch(samples[::-1], shot_ids=ids[::-1]), predicted[::-1])
    phases = [fault for fault in dem.flattened() if fault.type == "error"]
    for row, prediction, shot in zip(samples, predicted, records, strict=True):
        physical, observables = set(), set()
        support = shot["joint"]["beam"][0]["raw_support"]
        costs = []
        for source in support:
            event = phases[source]
            p = event.args_copy()[0]
            costs.append(_odds(p))
            for target in event.targets_copy():
                if target.is_relative_detector_id():
                    physical ^= {target.val}
                elif target.is_logical_observable_id():
                    observables ^= {target.val}
        assert physical == set(np.flatnonzero(row))
        assert observables == set(np.flatnonzero(prediction))
        assert shot["score"] == pytest.approx(math.fsum(costs), rel=2e-14, abs=2e-15)
    legacy = Decoder.from_dem(dem, observable_bases=(basis,), final_score="css_base", **_OFF)
    reference = legacy.decode_batch(samples, shot_ids=ids)
    print(f"paired d3 {basis}: n={len(ids)}, joint_failures={np.count_nonzero(predicted != observed)}, "
          f"legacy_failures={np.count_nonzero(reference != observed)}")
