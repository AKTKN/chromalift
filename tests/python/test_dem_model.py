"""Independent raw DEM, Bernoulli, and GF(2) oracles for the compiler."""

import itertools
import math

import numpy as np
import pytest
import stim

from chromalift._model import compile_model


_BASES = ("X", "Z")
_BASIS_COLOR = (("X", 0), ("X", 1), ("X", 2), ("Z", 0), ("Z", 1), ("Z", 2))


def _raw_columns(dem):
    columns = []
    for instruction in dem.flattened():
        if instruction.type == "error":
            detector_set = set()
            observable_set = set()
            for target in instruction.targets_copy():
                if target.is_relative_detector_id():
                    detector_set.symmetric_difference_update([target.val])
                elif target.is_logical_observable_id():
                    observable_set.symmetric_difference_update([target.val])
            columns.append((
                instruction.args_copy()[0], tuple(sorted(detector_set)),
                tuple(sorted(observable_set)), instruction.tag,
            ))
    return columns


def _odd_probability(priors):
    # Sum the probability of odd configurations directly, independently of
    # the compiler's closed-form XOR marginal recurrence.
    return math.fsum(
        math.prod(p if bit else 1 - p for p, bit in zip(priors, bits, strict=True))
        for bits in itertools.product((False, True), repeat=len(priors))
        if sum(bits) % 2
    )


def _incidence(row_count, columns):
    matrix = np.zeros((row_count, len(columns)), dtype=np.uint8)
    for col_id, rows in enumerate(columns):
        for row in rows:
            if row != -1:
                matrix[row, col_id] ^= 1
    return matrix


def _dot(left, right):
    return (left @ right) & 1


def _assert_raw_columns(model, expected_raw):
    observed = model["raw_faults"]
    assert len(observed) == len(expected_raw)
    for fault_id, (fault, (p, detectors, observables, tag)) in enumerate(
        zip(observed, expected_raw, strict=True)
    ):
        assert fault["id"] == fault_id
        assert fault["probability"] == p
        assert tuple(fault["detectors"]) == detectors
        assert tuple(fault["observables"]) == observables
        assert fault["tag"] == tag


def _assert_projection(model, coordinates, observable_bases, raw_columns):
    assert model["num_detectors"] == len(coordinates)
    assert model["num_observables"] == len(observable_bases)
    assert tuple(model["observable_bases"]) == observable_bases
    _assert_raw_columns(model, raw_columns)
    for entry, coords in zip(model["detectors"], coordinates, strict=True):
        assert tuple(entry["coordinates"]) == tuple(coords)
        assert (entry["basis"], entry["color"]) == _BASIS_COLOR[int(coords[3])]

    h_global = _incidence(len(coordinates), [column[1] for column in raw_columns])
    o_global = _incidence(len(observable_bases), [column[2] for column in raw_columns])
    detector_columns = []
    observable_columns = []
    q_rows = []
    expected_variables = {}
    for basis in _BASES:
        detector_ids = [i for i, c in enumerate(coordinates) if _BASIS_COLOR[int(c[3])][0] == basis]
        observable_ids = [i for i, b in enumerate(observable_bases) if b == basis]
        sector = model["sectors"][basis]
        assert list(sector["detector_ids"]) == detector_ids
        assert list(sector["observable_ids"]) == observable_ids
        index_in_sector = {detector: local for local, detector in enumerate(detector_ids)}

        groups = {}
        for fault_id, (_, detectors, observables, _) in enumerate(raw_columns):
            det = tuple(t for t in detectors if t in index_in_sector)
            obs = tuple(t for t in observables if t in observable_ids)
            if det or obs:
                groups.setdefault((det, obs), []).append(fault_id)

        variables = sector["variables"]
        assert len(variables) == len(groups)
        raw_to_variable = [None] * len(raw_columns)
        expected_variables[basis] = []
        for variable_id, (variable, ((sd, so), raw_ids)) in enumerate(
            zip(variables, groups.items(), strict=True)
        ):
            sector_local = tuple(index_in_sector[i] for i in sd)
            probability = _odd_probability([raw_columns[i][0] for i in raw_ids])
            expected_variables[basis].append((sector_local, probability))
            assert tuple(variable["detectors"]) == sector_local
            assert tuple(variable["observables"]) == so
            assert list(variable["raw_fault_ids"]) == raw_ids
            assert variable["probability"] == pytest.approx(probability, rel=2e-14, abs=0)
            assert variable["minority"] == pytest.approx(
                min(probability, 1 - probability), rel=2e-14, abs=0
            )
            assert variable["inverted"] == (probability > 0.5)

            row = np.zeros(len(raw_columns), dtype=np.uint8)
            for raw_id in raw_ids:
                raw_to_variable[raw_id] = variable_id
                row[raw_id] = 1
            detector_columns.append(sd)
            observable_columns.append(so)
            q_rows.append(row)
        assert list(sector["raw_to_variable"]) == raw_to_variable

    q = np.array(q_rows, dtype=np.uint8).reshape(len(q_rows), len(raw_columns))
    assert np.all(q.sum(axis=0) <= 2)
    np.testing.assert_array_equal(_dot(_incidence(len(coordinates), detector_columns), q), h_global)
    np.testing.assert_array_equal(
        _dot(_incidence(len(observable_bases), observable_columns), q), o_global
    )
    return expected_variables


def test_repeat_shift_separator_order_and_css_projection():
    dem = stim.DetectorErrorModel("""
        error[coupled](0.125) D0 L1 ^ D1 L0 ^ D0
        detector(0,0,0,0) D0
        detector(1,0,0,3) D1
        repeat 2 {
            error[paired](0.25) D2 L1 ^ D3 L0
            error[canceled](0.75) D2 ^ D2
            detector(0,1,0,1) D2
            detector(1,1,0,4) D3
            shift_detectors(0,0,1) 2
        }
        error(0) D0 L1
        error(1) D0 L1
        error(0.5) L0
        error(1e-20) L1
        error(0.5) D0
        detector(2,1,0,5) D2
        logical_observable L2
    """)
    # IDs below are derived by hand from the two increments. In particular,
    # the first fault has one detector even though it has three components.
    coordinates = (
        (0, 0, 0, 0), (1, 0, 0, 3), (0, 1, 0, 1), (1, 1, 0, 4),
        (0, 1, 1, 1), (1, 1, 1, 4), (2, 1, 2, 5),
    )
    raw = [
        (0.125, (1,), (0, 1), "coupled"),
        (0.25, (2, 3), (0, 1), "paired"),
        (0.75, (), (), "canceled"),
        (0.25, (4, 5), (0, 1), "paired"),
        (0.75, (), (), "canceled"),
        (0, (4,), (1,), ""),
        (1, (4,), (1,), ""),
        (0.5, (), (0,), ""),
        (1e-20, (), (1,), ""),
        (0.5, (4,), (), ""),
    ]
    bases = ("Z", "X", "Z")
    model = compile_model(dem, observable_bases=bases).debug_dict()
    _assert_projection(model, coordinates, bases, raw)
    assert list(model["sectors"]["X"]["raw_to_variable"]) == [0, 1, None, 2, None, 2, 2, None, 0, 3]
    assert list(model["sectors"]["Z"]["raw_to_variable"]) == [0, 1, None, 2, None, None, None, 3, None, None]


def test_tiny_probabilities_keep_high_probability_minority_and_finite_cost():
    dem = stim.DetectorErrorModel("""
        error(1) D0
        error(1e-210) D0
        error(1e-210) D1
        error(2e-210) D1
        error(0) D2
        error(1) D3
        detector(0,0,0,0) D0
        detector(1,0,0,1) D1
        detector(2,0,0,3) D2
        detector(3,0,0,4) D3
    """)
    model = compile_model(dem).debug_dict()
    high, low = model["sectors"]["X"]["variables"]
    zero, one = model["sectors"]["Z"]["variables"]
    assert high["probability"] == 1
    assert high["inverted"] and high["minority"] == pytest.approx(1e-210, rel=2e-14, abs=0)
    assert high["log_odds"] == pytest.approx(math.log(1e-210), rel=2e-14)
    assert not low["inverted"]
    assert low["probability"] == pytest.approx(3e-210, rel=2e-14, abs=0)
    assert low["log_odds"] == pytest.approx(-math.log(3e-210), rel=2e-14)
    assert (zero["probability"], zero["log_odds"]) == (0, math.inf)
    assert (one["probability"], one["log_odds"]) == (1, -math.inf)


def _graph_fixture():
    return stim.DetectorErrorModel("""
        error(0.125) D0 D1 D2 L0
        error(0.25) D3 D1 D2
        error(0.375) D1 D2
        error(0.0625) D0 D1 D2
        error(0.2) D0 D3
        error(0.3) D1
        error(0.75) L0
        error(0.4) D5 D6 L1
        detector(0,0,0,0) D0
        detector(1,0,0,1) D1
        detector(2,0,0,2) D2
        detector(3,0,0,0) D3
        detector(4,0,0,2) D4
        detector(5,0,0,3) D5
        detector(6,0,0,4) D6
    """)


def _endpoints(incidence):
    return tuple(incidence) + (-1,) * (2 - len(incidence))


def _assert_color_graphs(dem, observable_bases, policy):
    raw = _raw_columns(dem)
    coords = tuple(dem.get_detector_coordinates()[i] for i in range(dem.num_detectors))
    model = compile_model(dem, observable_bases=observable_bases, support_policy=policy).debug_dict()
    expected_by_sector = _assert_projection(model, coords, observable_bases, raw)
    for basis in _BASES:
        sector = model["sectors"][basis]
        detector_colors = [int(coords[i][3]) % 3 for i in sector["detector_ids"]]
        sector_vars = expected_by_sector[basis]
        h_sector = _incidence(len(detector_colors), [item[0] for item in sector_vars])

        for color, graph in enumerate(sector["colors"]):
            restricted = [i for i, rank in enumerate(detector_colors) if rank != color]
            lift = [i for i, rank in enumerate(detector_colors) if rank == color]
            restricted_lookup = {det_id: i for i, det_id in enumerate(restricted)}
            lift_lookup = {det_id: i for i, det_id in enumerate(lift)}
            assert graph["color"] == color
            assert list(graph["restriction_detector_ids"]) == restricted
            assert list(graph["lift_detector_ids"]) == lift

            group_ids = {}
            group_sources = []
            lifting_columns = []
            supported = []
            to_stage1 = [None] * len(sector_vars)
            to_stage2 = [None] * len(sector_vars)
            for var_id, (rows, _) in enumerate(sector_vars):
                restriction_col = tuple(restricted_lookup[i] for i in rows if i in restricted_lookup)
                lift_col = tuple(lift_lookup[i] for i in rows if i in lift_lookup)
                if len(restriction_col) > 2 or len(lift_col) + bool(restriction_col) > 2:
                    assert policy == "lee_compatible"
                    continue
                supported.append(var_id)
                if restriction_col:
                    if restriction_col not in group_ids:
                        group_ids[restriction_col] = len(group_sources)
                        group_sources.append([])
                    group_id = group_ids[restriction_col]
                    group_sources[group_id].append(var_id)
                    to_stage1[var_id] = group_id
                    lift_col += (len(lift) + group_id,)
                to_stage2[var_id] = len(lifting_columns)
                lifting_columns.append(lift_col)

            stage1_edges = [tuple(edge) for edge in graph["stage1_edges"]]
            stage2_edges = [tuple(edge) for edge in graph["stage2_edges"]]
            assert stage1_edges == [_endpoints(rows) for rows in group_ids]
            assert stage2_edges == [_endpoints(rows) for rows in lifting_columns]
            assert list(graph["source_to_stage1"]) == to_stage1
            assert list(graph["source_to_stage2"]) == to_stage2
            assert list(graph["stage2_to_source"]) == supported
            assert [list(group) for group in graph["stage1_sources"]] == group_sources
            probabilities = [
                _odd_probability([sector_vars[source][1] for source in group]) for group in group_sources
            ]
            np.testing.assert_allclose(graph["stage1_probabilities"], probabilities, rtol=2e-14, atol=0)
            np.testing.assert_allclose(
                graph["stage1_log_odds"], [math.log1p(-p) - math.log(p) for p in probabilities],
                rtol=2e-14, atol=2e-15,
            )

            h1 = _incidence(len(restricted), stage1_edges)
            h2 = _incidence(len(lift) + len(stage1_edges), stage2_edges)
            a = _incidence(
                len(stage1_edges), [() if i is None else (i,) for i in graph["source_to_stage1"]]
            )[:, supported]
            p = _incidence(len(stage2_edges), [(i,) for i in range(len(supported))])
            np.testing.assert_array_equal(_dot(h1, a), h_sector[restricted, :][:, supported])
            np.testing.assert_array_equal(
                _dot(h2, p), np.vstack((h_sector[lift, :][:, supported], a))
            )
    return model


def test_color_graph_incidence_boundary_zero_and_parallel_edges():
    model = _assert_color_graphs(_graph_fixture(), ("X", "Z"), "strict")
    red = model["sectors"]["X"]["colors"][0]
    assert tuple(red["stage2_edges"][0]) == tuple(red["stage2_edges"][3])
    assert red["stage2_to_source"][0] != red["stage2_to_source"][3]
    assert tuple(red["stage2_edges"][6]) == (-1, -1)


def test_unsupported_columns_have_explicit_per_color_masks_and_remain_raw():
    dem = _graph_fixture() + stim.DetectorErrorModel("""
        error(0.25) D0 D3 D1
        error(0.05) D0 D3 D1 D2
    """)
    with pytest.raises(ValueError, match="unsupported|graphlike|graph-like|Stage|stage"):
        compile_model(dem, observable_bases=("X", "Z"))
    model = _assert_color_graphs(dem, ("X", "Z"), "lee_compatible")
    assert model["support_policy"] == "lee_compatible"
    assert len(model["raw_faults"]) == 10
    x = model["sectors"]["X"]
    green_only, unsupported = x["raw_to_variable"][-2:]
    assert [color["source_to_stage2"][green_only] is not None for color in x["colors"]] == [
        False, True, False,
    ]
    assert all(color["source_to_stage2"][unsupported] is None for color in x["colors"])


@pytest.mark.parametrize("bases", [None, (), ("X",), ("X", "Y"), ("x", "Z"), ("X", "Z", "X")])
def test_observable_bases_must_match_observable_order_and_width(bases):
    dem = stim.DetectorErrorModel("error(0.1) L0\nlogical_observable L1")
    with pytest.raises((TypeError, ValueError)):
        compile_model(dem, observable_bases=bases)


@pytest.mark.parametrize(
    "annotation",
    ["", "detector(0,0,0) D0", "detector(0,0,0,-1) D0", "detector(0,0,0,1.5) D0",
     "detector(0,0,0,6) D0"],
)
def test_missing_ignored_and_invalid_detector_annotations_rejected(annotation):
    with pytest.raises(ValueError):
        compile_model(stim.DetectorErrorModel(f"error(0.1) D0\n{annotation}"))


@pytest.mark.parametrize("kind", ["prior", "position"])
def test_nonfinite_native_input_rejected(kind):
    detector = stim.target_relative_detector_id(0)
    dem = stim.DetectorErrorModel()
    dem.append("detector", [0, 0, 0 if kind == "prior" else math.nan, 0], [detector])
    dem.append("error", [math.nan if kind == "prior" else 0.1], [detector])
    with pytest.raises(ValueError):
        compile_model(dem)


def test_model_fingerprints_distinguish_inputs_and_policy():
    dem = _graph_fixture()
    base = compile_model(dem, observable_bases=("X", "Z")).debug_dict()
    same = compile_model(stim.DetectorErrorModel(str(dem)), observable_bases=("X", "Z")).debug_dict()
    compatible = compile_model(
        dem, observable_bases=("X", "Z"), support_policy="lee_compatible"
    ).debug_dict()
    other_bases = compile_model(dem, observable_bases=("Z", "X")).debug_dict()
    modified = compile_model(
        stim.DetectorErrorModel(str(dem).replace("0.125", "0.1875", 1)), observable_bases=("X", "Z")
    ).debug_dict()
    assert base == same
    assert base["source_dem_sha256"] == compatible["source_dem_sha256"] == other_bases["source_dem_sha256"]
    assert base["source_dem_sha256"] != modified["source_dem_sha256"]
    assert len({model["model_hash"] for model in (base, compatible, other_bases, modified)}) == 4
