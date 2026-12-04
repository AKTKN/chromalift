"""Exact raw-state and fresh-target oracles for conditional operators."""

from collections import defaultdict
from fractions import Fraction
from itertools import product
import math

import pytest
import stim

from chromalift import Decoder, _chromalift
from chromalift._model import compile_model


_MARGINAL_EFFECTS = (((0,), ()), ((0,), (0,)), ((1,), ()), ((), (0,)))
_MARGINAL_FAULTS = (
    (0.125, 0, 0), (0.25, 0, 0), (0.375, 0, 1), (0.5, 1, 0),
    (0.0625, 1, 2), (0.125, None, 1), (0.4, 1, None), (1, 2, None),
    (0, None, 3), (1e-220, 0, 2), (0.75, None, None),
)
_CANDIDATE_EFFECTS = (
    ((0,), ()), ((0,), (0,)), ((1,), ()), ((1,), (0,)),
    ((2,), ()), ((1, 2), ()), ((), (0,)),
)
_CANDIDATE_FAULTS = (
    (0.2, 0, 0), (0.15, 1, 1), (0.375, 2, 2), (0.125, 2, 3),
    (0.5, None, 4), (0.125, None, 5), (0.75, None, 6),
)


def _condition_model(faults, target_effects):
    dem = stim.DetectorErrorModel()
    for prior, x, z in faults:
        targets = [] if x is None else [stim.target_relative_detector_id(x)]
        if z is not None:
            detectors, observables = target_effects[z]
            targets.extend(stim.target_relative_detector_id(3 + i) for i in detectors)
            targets.extend(stim.target_logical_observable_id(i) for i in observables)
        dem.append(stim.DemInstruction("error", [prior], targets))
    for index in range(6):
        dem.append("detector", [index, 0, 0, index], [stim.target_relative_detector_id(index)])
    observable_bases = ("Z",) if dem.num_observables else None
    return compile_model(dem, observable_bases=observable_bases)


def _joint_distribution(faults):
    """Enumerate the exact probability of each projected pair of supports."""
    probabilities = [Fraction.from_float(float(probability)) for probability, _, _ in faults]
    joint = defaultdict(Fraction)
    for state in product((False, True), repeat=len(faults)):
        x, z = 0, 0
        p = Fraction(1)
        for fired, probability, (_, left, right) in zip(state, probabilities, faults, strict=True):
            p *= probability if fired else 1 - probability
            if fired:
                if left is not None:
                    x ^= 1 << left
                if right is not None:
                    z ^= 1 << right
        if p:
            joint[x, z] += p
    assert sum(joint.values()) == 1
    return joint


def _marginal_oracle(joint, conditioned_basis, support, target_width):
    condition = 0 if conditioned_basis == "X" else 1
    mask = sum(1 << i for i in support)
    atoms = {pair[1 - condition]: p for pair, p in joint.items() if pair[condition] == mask}
    mass = sum(atoms.values())
    if not mass:
        return None
    return [sum(p for target_mask, p in atoms.items() if (target_mask >> i) & 1) / mass
            for i in range(target_width)]


def _check_priors(priors, expected):
    assert len(priors) == len(expected)
    for got, want in zip(priors, expected, strict=True):
        assert got["probability"] == pytest.approx(float(want), rel=3e-14, abs=0)
        minority = float(min(want, 1 - want))
        assert got["minority"] == pytest.approx(minority, rel=3e-14, abs=0)
        assert got["inverted"] == (want > Fraction(1, 2))
        if want in (0, 1):
            assert got["log_odds"] == (math.inf if want == 0 else -math.inf)
        else:
            magnitude = math.log1p(-minority) - math.log(minority)
            assert got["log_odds"] == pytest.approx(-magnitude if want > 0.5 else magnitude,
                                                   rel=3e-14, abs=1e-15)


def test_all_conditional_hypotheses_match_exact_raw_enumeration_in_both_directions():
    model = _condition_model(_MARGINAL_FAULTS, _MARGINAL_EFFECTS)
    engine = _chromalift._ConditionalPriorEngine(model)
    joint = _joint_distribution(_MARGINAL_FAULTS)
    feasible = {"X": 0, "Z": 0}
    for basis, conditioned_width, target_width in (("X", 3, 4), ("Z", 4, 3)):
        for mask in range(1 << conditioned_width):
            support = tuple(i for i in range(conditioned_width) if (mask >> i) & 1)
            expected = _marginal_oracle(joint, basis, support, target_width)
            context = engine.condition(basis, support).debug_dict()
            assert context["model_hash"] == model.model_hash
            assert context["conditioned_basis"] == basis
            assert context["target_basis"] != basis
            assert context["conditioning_support"] == list(support)
            assert context["weight_scheme"] == "opposite-parity/v1"
            assert context["feasible"] == (expected is not None)
            if expected is None:
                assert not context["target_priors"]
            else:
                feasible[basis] += 1
                _check_priors(context["target_priors"], expected)
    assert feasible == {"X": 4, "Z": 8}


def test_conditional_dependence_is_not_an_independent_joint_model():
    model = _condition_model(_CANDIDATE_FAULTS, _CANDIDATE_EFFECTS)
    engine = _chromalift._ConditionalPriorEngine(model)
    joint = _joint_distribution(_CANDIDATE_FAULTS)
    # With X source 2 odd, Z sources 2 and 3 remain mutually exclusive.
    support = (0, 2)
    hypothesis = (1 << 0) | (1 << 2)
    context = engine.condition("X", support).debug_dict()
    expected = _marginal_oracle(joint, "X", support, len(_CANDIDATE_EFFECTS))
    _check_priors(context["target_priors"], expected)
    assert expected[2] == Fraction(21, 26) and expected[3] == Fraction(5, 26)
    assert expected[2] * expected[3] == Fraction(105, 676)
    assert not any(x == hypothesis and z & 0b1100 == 0b1100 for x, z in joint)


def test_rare_feasible_context_and_near_one_minority_are_preserved():
    rare_faults = ((1e-250, 0, 0), (2e-250, 0, 1), (1e-260, 1, 0), (2e-260, 1, None))
    rare_model = _condition_model(rare_faults, _MARGINAL_EFFECTS[:2])
    joint = _joint_distribution(rare_faults)
    hypothesis_mass = sum(probability for (x, _), probability in joint.items() if x == 0b11)
    assert hypothesis_mass > 0 and float(hypothesis_mass) == 0
    rare = _chromalift._ConditionalPriorEngine(rare_model).condition("X", (0, 1)).debug_dict()
    assert rare["feasible"]
    _check_priors(rare["target_priors"], _marginal_oracle(joint, "X", (0, 1), 2))

    near_one_faults = ((1, None, 0), (1e-250, 0, 0), (0.5, 0, None))
    near_one_model = _condition_model(near_one_faults, _MARGINAL_EFFECTS[:1])
    near_one = _chromalift._ConditionalPriorEngine(near_one_model).condition("X", ()).debug_dict()
    expected = _marginal_oracle(_joint_distribution(near_one_faults), "X", (), 1)
    _check_priors(near_one["target_priors"], expected)
    prior = near_one["target_priors"][0]
    assert prior["probability"] == 1 and prior["minority"] > 0 and math.isfinite(prior["log_odds"])


def test_nonzero_marginal_below_binary64_range_is_rejected_explicitly():
    faults = ((1e-220, 0, 0), (2e-220, 0, None))
    model = _condition_model(faults, _MARGINAL_EFFECTS[:1])
    expected, = _marginal_oracle(_joint_distribution(faults), "X", (), 1)
    assert expected > 0 and float(expected) == 0
    with pytest.raises(RuntimeError, match="minority probability is below the supported double range"):
        _chromalift._ConditionalPriorEngine(model).condition("X", ())


def test_empty_conditioning_sector_keeps_unconditional_target_priors():
    dem = stim.DetectorErrorModel("error(0.75) D0\ndetector(0,0,0,3) D0")
    engine = _chromalift._ConditionalPriorEngine(compile_model(dem))
    target = engine.condition("X", ()).debug_dict()
    assert target["feasible"] and target["target_basis"] == "Z"
    _check_priors(target["target_priors"], [Fraction(3, 4)])
    absent = engine.condition("Z", ()).debug_dict()
    assert absent["feasible"] and absent["target_basis"] == "X" and not absent["target_priors"]


def _candidate_score(support, priors):
    return math.fsum(math.log(float(1 - priors[i])) - math.log(float(priors[i]))
                     for i in support if priors[i] != 1)


def _parity(support, index):
    bits = set()
    for source in support:
        bits.symmetric_difference_update(_CANDIDATE_EFFECTS[source][index])
    return bits


def _signed_optima(priors, syndrome):
    fits = []
    for bits in product((False, True), repeat=len(priors)):
        if any(q in (0, 1) and q != bit for q, bit in zip(priors, bits, strict=True)):
            continue
        support = tuple(i for i, bit in enumerate(bits) if bit)
        if _parity(support, 0) == syndrome:
            fits.append((_candidate_score(support, priors), support))
    best = min(cost for cost, _ in fits)
    return [support for cost, support in fits if cost == best]


def _fresh_target_attempts(priors, syndrome):
    target = stim.DetectorErrorModel()
    for q, (detectors, observables) in zip(priors, _CANDIDATE_EFFECTS, strict=True):
        targets = [stim.target_relative_detector_id(i) for i in detectors]
        targets.extend(stim.target_logical_observable_id(i) for i in observables)
        target.append("error", [float(q)], targets)
    for row in range(3):
        target.append("detector", [row, 0, 0, row + 3], [stim.target_relative_detector_id(row)])
    fresh = Decoder.from_dem(
        target, observable_bases=("Z",), final_score="css_base", ensemble_size=1, relift_depth=0
    )
    _, details = fresh._decode_batch_details([syndrome])
    return details[0]["sectors"]["Z"]["candidates"]


def _check_candidate_beam(output, priors, syndrome):
    best = _signed_optima(priors, syndrome)
    assert tuple(output["beam"][0]["support"]) in best
    supports = set()
    for item in output["beam"]:
        support = tuple(item["support"])
        assert support not in supports
        supports.add(support)
        assert _parity(support, 0) == syndrome
        assert item["observables"] == sorted(_parity(support, 1))
        assert not any(priors[i] == 0 for i in support)
        assert all(i in support for i, q in enumerate(priors) if q == 1)
        assert item["css_score"] == pytest.approx(_candidate_score(support, priors), rel=3e-14, abs=1e-15)
        if item["rescored"]:
            assert item["lift_weight"] is None


def test_correlated_operator_matches_fresh_fixed_context_and_preserves_association():
    model = _condition_model(_CANDIDATE_FAULTS, _CANDIDATE_EFFECTS)
    engine = _chromalift._ConditionalPriorEngine(model)
    joint = _joint_distribution(_CANDIDATE_FAULTS)
    syndrome = [1, 1, 0]
    records = []
    for opposite, expected_support, obs in (
        ((0, 2), [0, 2, 6], [0]), ((1, 2), [1, 2, 6], []), ((0, 2), [0, 2, 6], [0]),
    ):
        context = engine.condition("X", opposite)
        output = _chromalift._conditional_candidates(model, context, syndrome)
        assert output["context"] == context.debug_dict()
        assert output["context"]["conditioning_support"] == list(opposite)
        assert output["stage1_calls"] == output["stage2_calls"] == 3
        assert output["relift_calls"] == output["relift_cache_hits"] == output["relift_iterations"] == 0
        priors = _marginal_oracle(joint, "X", opposite, len(_CANDIDATE_EFFECTS))
        _check_candidate_beam(output, priors, {0, 1})
        assert output["beam"][0]["support"] == expected_support
        assert output["beam"][0]["observables"] == obs
        fresh = _fresh_target_attempts(priors, syndrome)
        for candidate, reference in zip(output["attempts"], fresh, strict=True):
            for field in ("restriction_feasible", "restriction_edges", "restriction_weight", "lift_feasible",
                          "lift_weight", "support", "observables", "color"):
                assert candidate[field] == reference[field]
            assert candidate["css_score"] == pytest.approx(reference["css_score"], rel=3e-14, abs=1e-15)
        records.append(output)
    assert records[0] == records[2]
    assert records[0] != records[1]


def test_conditional_relift_rescores_compatible_seeds_only():
    model = _condition_model(_CANDIDATE_FAULTS, _CANDIDATE_EFFECTS)
    engine = _chromalift._ConditionalPriorEngine(model)
    opposite = (0, 2)
    context = engine.condition("X", opposite)
    priors = _marginal_oracle(_joint_distribution(_CANDIDATE_FAULTS), "X", opposite, len(_CANDIDATE_EFFECTS))
    valid_seed, deterministic_conflict, wrong_syndrome = (0, 3, 6), (1, 2, 6), (0, 6)
    output = _chromalift._conditional_candidates(
        model, context, [1, 1, 0], (valid_seed, deterministic_conflict, wrong_syndrome),
        beam_width=8, relift_depth=2,
    )
    _check_candidate_beam(output, priors, {0, 1})
    assert output["stage1_calls"] == 3
    assert output["stage2_calls"] == 3 + output["relift_calls"]
    assert output["relift_cache_hits"] > 0 and 1 <= output["relift_iterations"] <= 2
    assert output["relift_calls"] <= 3 * 8 * 2
    matches = [item for item in output["beam"] if item["support"] == list(valid_seed)]
    assert len(matches) == 1 and matches[0]["rescored"] and matches[0]["lift_weight"] is None
    assert all(item["support"] not in ([1, 2, 6], [0, 6]) for item in output["beam"])


def test_impossible_context_and_impossible_target_syndrome_are_distinct():
    model = _condition_model(_MARGINAL_FAULTS, _MARGINAL_EFFECTS)
    absent = _chromalift._ConditionalPriorEngine(model).condition("X", ())
    skipped = _chromalift._conditional_candidates(model, absent, [0, 0, 0])
    assert not skipped["context"]["feasible"] and skipped["beam"] == []
    assert skipped["stage1_calls"] == skipped["stage2_calls"] == 0

    model = _condition_model(_CANDIDATE_FAULTS, _CANDIDATE_EFFECTS)
    forced = _chromalift._ConditionalPriorEngine(model).condition("X", (0, 2))
    tried = _chromalift._conditional_candidates(model, forced, [0, 1, 0])
    assert tried["context"]["feasible"] and tried["beam"] == [] and tried["stage1_calls"] == 3


@pytest.mark.parametrize("basis,support", [("Y", ()), ("X", (-1,)), ("X", (3,)), ("X", (2, 0)), ("X", (1, 1))])
def test_invalid_conditioning_supports_rejected(basis, support):
    model = _condition_model(_CANDIDATE_FAULTS, _CANDIDATE_EFFECTS)
    with pytest.raises((ValueError, TypeError, IndexError, OverflowError)):
        _chromalift._ConditionalPriorEngine(model).condition(basis, support)


def test_conditional_context_cannot_be_reused_with_another_model():
    model = _condition_model(_CANDIDATE_FAULTS, _CANDIDATE_EFFECTS)
    context = _chromalift._ConditionalPriorEngine(model).condition("X", (0, 2))
    other = _condition_model(((0.125, 0, 0), *_CANDIDATE_FAULTS[1:]), _CANDIDATE_EFFECTS)
    with pytest.raises(ValueError, match="model|context"):
        _chromalift._conditional_candidates(other, context, [1, 1, 0])
