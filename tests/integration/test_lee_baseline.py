"""Compare ChromaLift with pristine Lee code on identical projected inputs."""

import hashlib
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest
import stim

from chromalift import Decoder


_LEE_FILES = {
    "decoders/concat_matching_decoder.py": "482aec6b506ebb13d9a10543a7128b74dbb6c5bd866af386160ce276800f2b67",
    "dem_utils/dem_decomp.py": "cd5190f87a8c5be3cefb3a2c1d90ea4863dad21307353cfaf22a2fd3a27d6151",
    "stim_symbolic.py": "ff5ed8baee717ee89f56b948c938541647e98f4af02d8db18b1d568e688d35e7",
    "stim_utils.py": "2169fc1aa1dc9b1870730e0314fe299e36bf1cf4d3f44c564760cfad785f46ba",
    "utils.py": "22c57a31702db385a083065fb24c7c346231c6741fa5397aaebb4da49f4b3b91",
}
_COLOURS = "rgb"
_SHOTS = 128
_SEED = 16283


@pytest.fixture(scope="module")
def lee_api():
    source = os.environ.get("CHROMALIFT_LEE_SOURCE")
    if source is None:
        pytest.skip("CHROMALIFT_LEE_SOURCE must point to the pinned Lee checkout's src directory")
    source_root = Path(source).resolve()
    package = source_root / "color_code_stim"
    for name, expected in _LEE_FILES.items():
        assert hashlib.sha256((package / name).read_bytes()).hexdigest() == expected, name
    with pytest.MonkeyPatch.context() as patch:
        extra = os.environ.get("CHROMALIFT_LEE_AUX_SITE_PACKAGES")
        patch.setattr(sys, "path", [str(source_root), *sys.path] + ([extra] if extra else []))
        import color_code_stim
        from color_code_stim.decoders.concat_matching_decoder import ConcatMatchingDecoder
        from color_code_stim.dem_utils.dem_decomp import DemDecomp
        from color_code_stim.stim_utils import dem_to_parity_check

        assert Path(color_code_stim.__file__).resolve().parent == package
        yield DemDecomp, ConcatMatchingDecoder, dem_to_parity_check


def _sector_input(dem, memory_basis, sector_basis):
    # Reconstruct the unmerged raw Bernoulli supports from Stim, then group the
    # sector effects directly, before invoking the pinned reference decoder.
    offset = 3 if sector_basis == "Z" else 0
    coords = dem.get_detector_coordinates()
    detector_ids = [i for i in range(dem.num_detectors) if offset <= coords[i][3] < offset + 3]
    sector_row = {global_id: local for local, global_id in enumerate(detector_ids)}
    local_colors = [int(coords[global_id][3]) - offset for global_id in detector_ids]
    groups = {}
    for instruction in dem.flattened():
        if instruction.type != "error":
            continue
        detectors = set()
        observables = set()
        for target in instruction.targets_copy():
            if target.is_relative_detector_id() and target.val in sector_row:
                detectors ^= {sector_row[target.val]}
            if target.is_logical_observable_id() and sector_basis == memory_basis:
                observables ^= {target.val}
        if detectors or observables:
            effect = (tuple(sorted(detectors)), tuple(sorted(observables)))
            groups.setdefault(effect, []).append(instruction.args_copy()[0])

    projected = stim.DetectorErrorModel()
    for (detectors, observables), probs in groups.items():
        probability = (1 - math.prod(1 - 2 * single for single in probs)) / 2
        targets = [stim.target_relative_detector_id(d) for d in detectors]
        targets.extend(stim.target_logical_observable_id(o) for o in observables)
        projected.append("error", [probability], targets)
    for local, global_id in enumerate(detector_ids):
        xyz = tuple(coords[global_id][:3])
        projected.append("detector", (*xyz, 2 if sector_basis == "Z" else 0, local_colors[local]),
                         [stim.target_relative_detector_id(local)])
    if sector_basis == memory_basis:
        projected.append("logical_observable", [], [stim.target_logical_observable_id(0)])
    return projected, detector_ids, local_colors, tuple(groups)


def _ticks(priors):
    weights = tuple(math.log1p(-p) - math.log(p) for p in priors)
    scale = 1 if all(w.is_integer() for w in weights) else (2**24 - 1) / max(map(abs, weights))
    ticks = np.array([math.floor(w * scale + 0.5) for w in weights], dtype=np.int64)
    return ticks, np.asarray(weights), scale


def _compare_sector(lee_api, dem, input_rows, native_shots, memory_basis, sector_basis):
    decompose, concat_decoder, dem_to_matrix = lee_api
    sector_dem, detector_ids, detector_colors, effects = _sector_input(dem, memory_basis, sector_basis)
    original_h, original_o, original_priors = dem_to_matrix(sector_dem)
    sector_rows = input_rows[:, detector_ids]
    stage_models = {
        label: decompose(org_dem=sector_dem, color=label, remove_non_edge_like_errors=False)
        for label in _COLOURS
    }
    decoder = concat_decoder(SimpleNamespace(
        circuit_type="tri",
        circuit=SimpleNamespace(num_observables=sector_dem.num_observables),
        comparative_decoding=False,
        H=original_h,
        obs_matrix=original_o,
        dems_decomposed=stage_models,
        detector_ids_by_color={
            label: [i for i, color in enumerate(detector_colors) if color == c]
            for c, label in enumerate(_COLOURS)
        },
    ))
    css_ticks, css_weights, css_scale = _ticks(original_priors)
    row_ties = np.zeros(len(input_rows), dtype=bool)
    audit = {"candidates": 0, "stage1_ties": 0, "stage2_ties": 0, "final_ties": 0}

    for color, label in enumerate(_COLOURS):
        stage_model = stage_models[label]
        by_native_order = list(dict.fromkeys(
            reduced for detectors, _ in effects
            if (reduced := tuple(d for d in detectors if detector_colors[d] != color))
        ))
        h1 = stage_model.Hs[0]
        by_lee_support = {tuple(h1.getcol(i).indices): i for i in range(h1.shape[1])}
        assert set(by_lee_support) == set(by_native_order)
        lee_stage1 = decoder._decode_stage1(sector_rows, label)
        native_stage1 = np.zeros_like(lee_stage1)
        candidates = [shot["sectors"][sector_basis]["candidates"][color] for shot in native_shots]

        for row_index, candidate in enumerate(candidates):
            assert candidate["restriction_feasible"] and candidate["lift_feasible"]
            for edge in candidate["restriction_edges"]:
                native_stage1[row_index, by_lee_support[by_native_order[edge]]] = 1

        restriction_ticks, _, _ = _ticks(stage_model.probs[0])
        np.testing.assert_array_equal(native_stage1 @ restriction_ticks, lee_stage1 @ restriction_ticks)
        restriction_ties = np.any(native_stage1 != lee_stage1, axis=1)
        audit["stage1_ties"] += int(np.count_nonzero(restriction_ties))
        row_ties |= restriction_ties

        # Compare both decoders in the very same Stage 2 fiber. If their
        # restriction tie-breaking differed, explicitly pass ChromaLift's y.
        reference_lifts, _ = decoder._decode_stage2(sector_rows, native_stage1, label)
        aligned = stage_model.map_errors_to_org_dem(reference_lifts, stage=2)
        for row_index, (candidate, ref_support) in enumerate(zip(candidates, aligned, strict=True)):
            actual_ids = list(candidate["support"])
            ref_ids = np.flatnonzero(ref_support).tolist()
            actual_support = np.zeros(len(effects), dtype=np.uint8)
            actual_support[actual_ids] = 1
            np.testing.assert_array_equal(original_h @ actual_support % 2, sector_rows[row_index])
            np.testing.assert_array_equal(original_h @ ref_support.astype(np.uint8) % 2, sector_rows[row_index])
            assert candidate["lift_weight"] == int(css_ticks[actual_ids].sum())
            assert candidate["lift_weight"] == int(css_ticks[ref_ids].sum())
            np.testing.assert_allclose(candidate["css_score"], css_weights[actual_ids].sum(), rtol=2e-12, atol=2e-14)
            # Supports at equal rounded objective may differ in raw score by
            # at most the number of selected edges times half a solver tick.
            raw_bound = (len(actual_ids) + len(ref_ids)) / (2 * css_scale)
            assert abs(css_weights[actual_ids].sum() - css_weights[ref_ids].sum()) <= raw_bound + 2e-12
            assert candidate["observables"] == np.flatnonzero(original_o @ actual_support % 2).tolist()
            if actual_ids != ref_ids:
                audit["stage2_ties"] += 1
                row_ties[row_index] = True
            audit["candidates"] += 1

    predictions, details = decoder.decode(sector_rows, full_output=True, check_validity=True)
    assert details["validity"].all()
    if sector_basis == memory_basis:
        for i, (reference_prediction, native_shot) in enumerate(zip(predictions, native_shots, strict=True)):
            record = native_shot["sectors"][sector_basis]
            candidate = record["candidates"][record["selected_color"]]
            if reference_prediction != bool(candidate["observables"]) and not row_ties[i]:
                # The pinned final stage compares solver ticks by color, while
                # ChromaLift ranks the physical CSS log-odds and support.
                ref_ids = np.flatnonzero(details["error_preds"][i])
                assert int(css_ticks[ref_ids].sum()) == candidate["lift_weight"]
                audit["final_ties"] += 1
    return np.asarray(predictions), audit


@pytest.mark.parametrize("basis", ["X", "Z"])
@pytest.mark.parametrize("distance", [3, 5, 7])
def test_lee_pinned_baseline_same_projected_model(lee_api, tmp_path, distance, basis):
    qbc = pytest.importorskip("qec_benchmark_catalog")
    catalog = qbc.Catalog.open(cache_dir=tmp_path / "cache", offline=True)
    bundle = catalog.load(
        "color/666/color-code-stim-tri-optimal", distance=distance, rounds=distance, p=0.001, memory_basis=basis
    )
    dem = bundle.circuit.detector_error_model(
        decompose_errors=False, approximate_disjoint_errors=False, allow_gauge_detectors=False
    )
    rows, true_obs, _ = dem.compile_sampler(seed=_SEED).sample(_SHOTS)
    decoder = Decoder.from_dem(
        dem, observable_bases=(basis,), final_score="css_base", ensemble_size=1, relift_depth=0
    )
    predicted_obs, records = decoder._decode_batch_details(rows)
    comparisons = {sector: _compare_sector(lee_api, dem, rows, records, basis, sector) for sector in ("X", "Z")}
    reference = comparisons[basis][0].reshape(_SHOTS, 1)
    counts = {
        "distance": distance,
        "basis": basis,
        "shots": _SHOTS,
        "native_errors": int(np.count_nonzero(predicted_obs != true_obs)),
        "reference_errors": int(np.count_nonzero(reference != true_obs)),
        "prediction_differences": int(np.count_nonzero(predicted_obs != reference)),
    }
    for audit_field in ("candidates", "stage1_ties", "stage2_ties", "final_ties"):
        counts[audit_field] = sum(comparisons[sector][1][audit_field] for sector in ("X", "Z"))
    print(f"matched_lee_baseline {counts}")
