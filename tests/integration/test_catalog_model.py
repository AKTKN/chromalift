"""Verify compiled model support and provenance on real catalog circuits."""

import pytest

from chromalift._model import compile_model


@pytest.fixture
def catalog(tmp_path):
    qbc = pytest.importorskip("qec_benchmark_catalog")
    return qbc.Catalog.open(cache_dir=tmp_path / "catalog-cache", offline=True)


def _catalog_dem(catalog, recipe, distance, rounds, basis):
    bundle = catalog.load(
        f"color/666/{recipe}", distance=distance, rounds=rounds, p=0.001, memory_basis=basis
    )
    assert bundle.metadata.structure["observable_labels"] == [f"logical_{basis}"]
    return bundle.circuit.detector_error_model(
        decompose_errors=False,
        flatten_loops=False,
        allow_gauge_detectors=False,
        approximate_disjoint_errors=False,
        ignore_decomposition_failures=False,
    )


def _assert_raw_and_projected_provenance(dem, model, basis):
    assert model["num_detectors"] == dem.num_detectors
    assert model["num_observables"] == dem.num_observables == 1
    assert list(model["observable_bases"]) == [basis]
    assert len(model["raw_faults"]) == dem.num_errors
    for raw_id, instruction in enumerate(i for i in dem.flattened() if i.type == "error"):
        raw_detectors = set()
        raw_observables = set()
        for target in instruction.targets_copy():
            if target.is_relative_detector_id():
                raw_detectors ^= {target.val}
            elif target.is_logical_observable_id():
                raw_observables ^= {target.val}
        fault = model["raw_faults"][raw_id]
        assert fault["id"] == raw_id and fault["tag"] == instruction.tag
        assert fault["probability"] == instruction.args_copy()[0]
        assert set(fault["detectors"]) == raw_detectors
        assert set(fault["observables"]) == raw_observables

        projected_detectors = set()
        projected_observables = set()
        for sector in model["sectors"].values():
            variable_id = sector["raw_to_variable"][raw_id]
            if variable_id is not None:
                variable = sector["variables"][variable_id]
                projected_detectors ^= {sector["detector_ids"][d] for d in variable["detectors"]}
                projected_observables ^= set(variable["observables"])
        assert projected_detectors == raw_detectors
        assert projected_observables == raw_observables


def _excluded_by_color(model):
    return tuple(
        tuple(sum(source is None for source in color["source_to_stage2"]) for color in sector["colors"])
        for sector in model["sectors"].values()
    )


@pytest.mark.parametrize(
    ("distance", "basis", "raw_and_sector_counts"),
    [
        (3, "X", (273, 59, 22)), (3, "Z", (277, 22, 59)),
        (5, "X", (2142, 329, 221)), (5, "Z", (2146, 220, 329)),
        (7, "X", (7576, 973, 758)), (7, "Z", (7584, 756, 973)),
    ],
)
def test_lee_tri_optimal_compile_strict(catalog, distance, basis, raw_and_sector_counts):
    dem = _catalog_dem(catalog, "color-code-stim-tri-optimal", distance, distance, basis)
    model = compile_model(dem, observable_bases=(basis,)).debug_dict()
    _assert_raw_and_projected_provenance(dem, model, basis)
    assert (
        len(model["raw_faults"]), len(model["sectors"]["X"]["variables"]),
        len(model["sectors"]["Z"]["variables"]),
    ) == raw_and_sector_counts
    assert _excluded_by_color(model) == ((0, 0, 0), (0, 0, 0))


@pytest.mark.parametrize("basis", ["X", "Z"])
def test_clorco_middle_out_compile_strict(catalog, basis):
    dem = _catalog_dem(catalog, "clorco-middle-out-uniform", 5, 3, basis)
    model = compile_model(dem, observable_bases=(basis,)).debug_dict()
    _assert_raw_and_projected_provenance(dem, model, basis)
    assert _excluded_by_color(model) == ((0, 0, 0), (0, 0, 0))


@pytest.mark.parametrize(
    ("basis", "excluded"),
    [("X", ((30, 33, 21), (18, 18, 18))), ("Z", ((10, 11, 7), (30, 30, 30)))],
)
def test_clorco_superdense_strict_rejects_and_compatible_preserves_raw(catalog, basis, excluded):
    dem = _catalog_dem(catalog, "clorco-superdense-uniform", 5, 3, basis)
    with pytest.raises(ValueError, match="unsupported|graphlike|graph-like|Stage|stage"):
        compile_model(dem, observable_bases=(basis,))
    model = compile_model(dem, observable_bases=(basis,), support_policy="lee_compatible").debug_dict()
    _assert_raw_and_projected_provenance(dem, model, basis)
    assert _excluded_by_color(model) == excluded
