"""Pair native shared-color solves with the PyPI Lee release and stock PyMatching."""

from collections import Counter, defaultdict
from importlib.metadata import distribution
from pathlib import Path

import numpy as np
import pytest

from chromalift import Decoder
from chromalift._model import compile_model


_SHOTS = 64
_SEED = 16283
_TOL = 5e-12  # Much smaller than one matching tick at these points.


def _detector_map(catalog_circuit, reference_circuit):
    upstream = {
        (x, y, t, int(color) + 3 * (pauli == 2)): d
        for d, (x, y, t, pauli, color) in reference_circuit.get_detector_coordinates().items()
    }
    catalog_coords = catalog_circuit.get_detector_coordinates()
    mapping = [upstream[tuple(catalog_coords[i])] for i in range(catalog_circuit.num_detectors)]
    assert len(set(mapping)) == catalog_circuit.num_detectors == reference_circuit.num_detectors
    return mapping


def _observable_instructions(circuit):
    return [i for i in circuit.flattened() if i.name == "OBSERVABLE_INCLUDE"]


def _effects(dem, detector_map):
    effects = defaultdict(list)
    for instruction in dem.flattened():
        if instruction.type != "error":
            continue
        ds, obs = set(), set()
        for target in instruction.targets_copy():
            if target.is_relative_detector_id():
                ds ^= {detector_map[target.val]}
            elif target.is_logical_observable_id():
                obs ^= {target.val}
        effects[tuple(sorted(ds)), tuple(sorted(obs))].append(instruction.args_copy()[0])
    return {key: sorted(priors) for key, priors in effects.items()}


def _column_supports(matrix):
    csc = matrix.tocsc()
    return [tuple(sorted(csc.indices[a:b])) for a, b in zip(csc.indptr[:-1], csc.indptr[1:], strict=True)]


def _css_map(cc, model, detector_map):
    reference = {
        key: i for i, key in enumerate(zip(_column_supports(cc.H), _column_supports(cc.obs_matrix), strict=True))
    }
    assert len(reference) == cc.dem_xz.num_errors
    native = {}
    for basis, sector in model["sectors"].items():
        native[basis] = [
            reference[tuple(sorted(detector_map[sector["detector_ids"][d]] for d in var["detectors"])),
                      tuple(var["observables"])]
            for var in sector["variables"]
        ]
        np.testing.assert_allclose(
            [var["probability"] for var in sector["variables"]], cc.probs_xz[native[basis]],
            atol=2e-16, rtol=1e-13,
        )
    mapped = sorted(i for sector in native.values() for i in sector)
    assert mapped == list(range(cc.dem_xz.num_errors))
    return native


def _matching_ticks(pm, check_matrix, priors):
    weights = np.log((1 - priors) / priors)
    graph = pm.Matching.from_check_matrix(check_matrix, weights=weights)
    edges = graph.edges()
    surviving = [attrs["weight"] for _, _, attrs in edges]
    scale = 1 if all(w.is_integer() for w in surviving) else (2**24 - 1) / max(surviving)
    ticks = np.floor(weights * scale + 0.5).astype(np.int64)
    column_supports = _column_supports(check_matrix)
    retained = {column for _, _, data in edges for column in data["fault_ids"]}
    assert len(retained) == len(edges)
    assert {column_supports[i] for i in retained} == {support for support in column_supports if support}
    return ticks, scale, retained, column_supports


def _native_candidates(details, color, stage1, stage1_columns, native_to_css, model, detector_map, css_count):
    native_css = np.zeros((len(details), css_count), dtype=np.uint8)
    native_stage1 = np.zeros_like(stage1)
    for basis, native_sector in model["sectors"].items():
        layout = native_sector["colors"][color]
        restricted_ids = [detector_map[native_sector["detector_ids"][d]] for d in layout["restriction_detector_ids"]]
        edges = [stage1_columns[tuple(sorted(restricted_ids[i] for i in edge if i >= 0))]
                 for edge in layout["stage1_edges"]]
        for index, shot in enumerate(details):
            candidate = shot["sectors"][basis]["candidates"][color]
            assert candidate["restriction_feasible"] and candidate["lift_feasible"]
            native_stage1[index, [edges[i] for i in candidate["restriction_edges"]]] = 1
            native_css[index, [native_to_css[basis][i] for i in candidate["support"]]] = 1
    return native_stage1, native_css


@pytest.mark.parametrize("distance", [3, 5, 7])
@pytest.mark.parametrize("basis", ["X", "Z"])
def test_lee_shared_paired_oracle(tmp_path, distance, basis):
    lee = pytest.importorskip("color_code_stim")
    pm = pytest.importorskip("pymatching")
    catalog = pytest.importorskip("qec_benchmark_catalog")
    for name, module, expected in [("color-code-stim", lee, "1.1.1"), ("pymatching", pm, "2.4.0")]:
        installed = distribution(name)
        assert installed.version == expected
        assert Path(module.__file__).resolve() == installed.locate_file(f"{module.__name__}/__init__.py").resolve()

    rounds, p = 4 * distance, 0.001
    cc = lee.ColorCode(
        d=distance, d2=distance, rounds=rounds, circuit_type="tri", cnot_schedule="tri_optimal",
        superdense_circuit=False, temp_bdry_type=basis, noise_model=lee.NoiseModel.uniform_circuit_noise(p),
        perfect_init_final=False, perfect_logical_initialization=False, perfect_logical_measurement=False,
        perfect_first_syndrome_extraction=False, exclude_non_essential_pauli_detectors=False,
        cultivation_circuit=None, comparative_decoding=False,
    )
    bundle = catalog.Catalog.open(cache_dir=tmp_path / "cache", offline=True).load(
        "color/666/color-code-stim-tri-optimal", distance=distance, rounds=rounds, p=p, memory_basis=basis,
    )
    detector_map = _detector_map(bundle.circuit, cc.circuit)
    assert bundle.metadata.structure["observable_labels"] == [f"logical_{basis}"]
    assert bundle.circuit.num_observables == cc.circuit.num_observables == 1
    assert _observable_instructions(bundle.circuit) == _observable_instructions(cc.circuit)
    dem_flags = dict(decompose_errors=False, approximate_disjoint_errors=False, allow_gauge_detectors=False)
    catalog_dem = bundle.circuit.detector_error_model(**dem_flags)
    upstream_dem = cc.circuit.detector_error_model(**dem_flags)
    assert _effects(catalog_dem, detector_map) == _effects(upstream_dem, range(upstream_dem.num_detectors))

    compiled = compile_model(catalog_dem, observable_bases=(basis,))
    model = compiled.debug_dict()
    native_to_css = _css_map(cc, model, detector_map)
    decoder = Decoder(compiled, final_score="css_base", ensemble_size=1, relift_depth=0, color_selection="lee_shared")
    upstream_rows, truth = cc.sample(_SHOTS, seed=_SEED)
    native_prediction, details = decoder._decode_batch_details(upstream_rows[:, detector_map])
    native_weights = np.asarray([shot["color_selection_weights"] for shot in details])
    colors = np.array([shot["selected_shared_color"] for shot in details])
    np.testing.assert_array_equal(colors, native_weights.argmin(axis=1))
    stock_weights, stock_parities, stock_supports, native_parities = [], [], [], []
    audited = defaultdict(int)
    max_weight_difference = 0.0

    for color, label in enumerate("rgb"):
        prediction, public = cc.decode(upstream_rows, colors=[label], full_output=True, check_validity=True)
        assert public["validity"].all()
        assert np.all(public["best_colors"] == color)
        decomposition = cc.dems_decomposed[label]
        h1, h2 = decomposition.Hs
        stage1 = cc.concat_matching_decoder._decode_stage1(upstream_rows, label)
        stage1_columns = {support: i for i, support in enumerate(_column_supports(h1))}
        assert len(stage1_columns) == h1.shape[1]
        native_stage1, native_css = _native_candidates(
            details, color, stage1, stage1_columns, native_to_css, model, detector_map, cc.H.shape[1],
        )
        ticks1, scale1, retained1, _ = _matching_ticks(pm, h1, decomposition.probs[0])
        np.testing.assert_allclose([shot["stage1_weight_scales"][color] for shot in details], scale1, rtol=1e-13)
        np.testing.assert_array_equal(native_stage1 @ ticks1, stage1 @ ticks1)
        np.testing.assert_array_equal((native_stage1 @ h1.T) % 2, (stage1 @ h1.T) % 2)
        restriction_ties = np.any(native_stage1 != stage1, axis=1)
        audited["stage1_ties"] += np.count_nonzero(restriction_ties)

        # Compare in ChromaLift's exact lifted fiber when Stage 1 ties change
        # the restriction. A different Stage 2 support is valid only at the
        # same solver objective on that fiber.
        stock_fiber, fiber_weights = cc.concat_matching_decoder._decode_stage2(upstream_rows, native_stage1, label)
        stage2_to_css = decomposition.error_map_matrices[1]
        np.testing.assert_array_equal(np.diff(stage2_to_css.indptr), 1)
        native_stage2 = native_css[:, stage2_to_css.indices]
        ticks2, scale2, retained, stage2_supports = _matching_ticks(pm, h2, decomposition.probs[1])
        np.testing.assert_allclose([shot["stage2_weight_scales"][color] for shot in details], scale2, rtol=1e-13)
        np.testing.assert_array_equal((native_stage2 @ h2.T) % 2, (stock_fiber @ h2.T) % 2)
        np.testing.assert_array_equal(native_stage2 @ ticks2, stock_fiber @ ticks2)
        np.testing.assert_allclose(native_weights[:, color], fiber_weights, atol=_TOL, rtol=0)

        retained_by_support = {stage2_supports[i]: i for i in retained}
        counts_by_support = Counter(stage2_supports)
        parallel_representatives = [i for i in retained if counts_by_support[stage2_supports[i]] > 1]
        audited["parallel_columns"] += h2.shape[1] - len(retained)
        audited["selected_parallel_representatives"] += np.count_nonzero(native_stage2[:, parallel_representatives])
        for column in set(np.nonzero(native_stage2)[1]) - retained:
            # Identify a representative discrepancy explicitly, down to the
            # actual parallel endpoints and a stock-quantized objective.
            representative = retained_by_support[stage2_supports[column]]
            assert ticks2[column] == ticks2[representative]
            np.testing.assert_allclose(decomposition.probs[1][column], decomposition.probs[1][representative],
                                       atol=2e-16, rtol=1e-13)
            audited["parallel_representative_differences"] += 1

        np.testing.assert_array_equal((native_css @ cc.H.T) % 2, upstream_rows)
        parity = ((native_css @ cc.obs_matrix.T) % 2).ravel().astype(bool)
        np.testing.assert_array_equal(((public["error_preds"].astype(np.uint8) @ cc.obs_matrix.T) % 2).ravel(), prediction)
        untied_restrictions = ~restriction_ties
        np.testing.assert_allclose(native_weights[untied_restrictions, color], public["weights"][untied_restrictions],
                                   atol=_TOL, rtol=0)
        lift_ties = np.any(native_stage2 != stock_fiber, axis=1)
        audited["stage2_ties"] += np.count_nonzero(lift_ties)
        weight_difference = np.abs(native_weights[:, color] - public["weights"])
        audited["per_color_weight_differences"] += np.count_nonzero(weight_difference > _TOL)
        max_weight_difference = max(max_weight_difference, float(weight_difference.max()))
        audited["per_color_parity_differences"] += np.count_nonzero(parity != prediction)
        same_support = ~np.any(native_css != public["error_preds"], axis=1)
        audited["same_color_supports"] += np.count_nonzero(same_support)
        assert np.all(same_support | restriction_ties | lift_ties)
        np.testing.assert_array_equal(parity[same_support], prediction[same_support])
        # Below twice the cheapest retained edge, a nonempty optimum contains
        # exactly one edge. Its two endpoints (or singleton boundary endpoint)
        # identify it uniquely in the merged stock graph.
        unique = ((stage1 @ ticks1) < 2 * min(ticks1[list(retained1)])) & (
            (stock_fiber @ ticks2) < 2 * min(ticks2[list(retained)])
        )
        assert np.all(same_support[unique])
        audited["unique_matched_color_candidates"] += np.count_nonzero(unique)
        stock_weights.append(public["weights"])
        stock_parities.append(prediction)
        stock_supports.append(public["error_preds"])
        native_parities.append(parity)

    rows = np.arange(_SHOTS)
    stock_weights = np.column_stack(stock_weights)
    prediction, ordinary = cc.decode(upstream_rows, colors="all", full_output=True, check_validity=True)
    stock_colors = stock_weights.argmin(axis=1)
    assert ordinary["validity"].all()
    np.testing.assert_array_equal(ordinary["best_colors"], stock_colors)
    np.testing.assert_array_equal(ordinary["weights"], stock_weights[rows, stock_colors])
    np.testing.assert_array_equal(ordinary["error_preds"], np.stack(stock_supports, axis=1)[rows, stock_colors])
    np.testing.assert_array_equal(prediction, np.column_stack(stock_parities)[rows, stock_colors])
    np.testing.assert_array_equal(native_prediction.ravel(), np.column_stack(native_parities)[rows, colors])

    different_colors = colors != stock_colors
    differing_fiber_weights = np.abs(native_weights - stock_weights) > _TOL
    tie_only = different_colors & ~differing_fiber_weights[rows, colors] & ~differing_fiber_weights[rows, stock_colors]
    np.testing.assert_allclose(stock_weights[rows[tie_only], colors[tie_only]],
                               stock_weights[rows[tie_only], stock_colors[tie_only]], atol=_TOL, rtol=0)
    audited["shared_color_differences"] = np.count_nonzero(different_colors)
    audited["final_parity_differences"] = np.count_nonzero(native_prediction.ravel() != prediction)
    audited["stock_equal_minimum_rows"] = np.count_nonzero(
        (stock_weights == stock_weights[rows, stock_colors, None]).sum(axis=1) > 1,
    )
    assert np.all(native_prediction.ravel()[~upstream_rows.any(axis=1)] == 0)
    print("lee_shared_matched", distance, basis, len(rows), catalog_dem.num_errors,
          np.count_nonzero(native_prediction.ravel() != truth), np.count_nonzero(prediction != truth), max_weight_difference,
          {key: int(value) for key, value in audited.items()})
