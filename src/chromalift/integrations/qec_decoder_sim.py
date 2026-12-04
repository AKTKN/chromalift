"""Protocol 2 adapter for full annotated raw detector models."""

from __future__ import annotations

from collections.abc import Mapping
import hashlib
import json
import math
import re
import sys

import numpy as np
import stim

from qec_decoder_sim.decoder_api import (
    CorrectionWeightSpec,
    DecodeContext,
    DecoderBatch,
    DecoderDescriptorV2,
    DecoderPointContext,
    ImplementationDependency,
    MetadataField,
    MetadataSchema,
    PreparedView,
    ResourceContext,
    ResourceEstimate,
    RngIdentity,
    matrix_correction_weight,
)
from qec_decoder_sim.decoders import DecoderRequirements, DecoderSpec, ResolvedDecoderSpec
from qec_decoder_sim.dem_manager import DemMatrixSpec

from .._model import compile_model
from ..decoder import Decoder, _checked_integer, _resolve_decoder_options

_POLICY = "chromalift-sample-set-shot-v1"
_NATIVE_RNG = "chromalift-stage1/1"
_DEFAULT_STREAM = "chromalift"
_RAW_SPEC = DemMatrixSpec(input_dem="raw", merge_policy="none", observable_conflicts="error")
_CSS_DOMAIN = "chromalift_css_variable"
_CSS_PRIORS = "chromalift_css_base_marginals_fixed_zero"
_OPTIONS = frozenset(_resolve_decoder_options())
_HEX_DIGEST = re.compile(r"[0-9a-fA-F]{64}")
_COUNTERS = (
    ("stage1_calls", "solve", "Stage 1 matching calls across initial and conditional generation"),
    ("stage2_calls", "solve", "Stage 2 matching calls across initial, relift and conditional generation"),
    ("relift_iterations", "layer", "Total expansion layers across sectors and conditional contexts"),
    ("relift_cache_hits", "hit", "Relift requests served from their fixed-context cache"),
    ("correlation_calls", "context", "Opposite-sector conditioning hypotheses processed"),
    ("joint_score_calls", "solve", "Distinct CSS pairs passed to the raw reconstruction scorer"),
    ("joint_score_cache_hits", "hit", "Joint score requests served from the shot-local cache"),
    ("infeasible_pairs", "pair", "Distinct CSS pairs without a feasible raw correction"),
    ("retained_joint_pairs", "pair", "Feasible pairs retained in the final joint beam"),
)
_SYNDROME_CONSISTENT = "chromalift.syndrome_consistent"
_METADATA = MetadataSchema(
    tuple(MetadataField(f"chromalift.{name}", "uint64", description=description, unit=unit)
          for name, unit, description in _COUNTERS)
    + (MetadataField(_SYNDROME_CONSISTENT, "bool",
                     description="The selected correction reproduces the syndrome in its declared domain"),)
)


def derive_effective_seed(requested_seed: int, sample_set_id: str, rng_stream_id: str) -> int:
    """Derive the native seed from the versioned sample-set and stream identity."""
    seed = _checked_integer(requested_seed, name="perturbation_seed", low=0, high=2**64 - 1)
    if not isinstance(sample_set_id, str) or not _HEX_DIGEST.fullmatch(sample_set_id):
        raise ValueError("sample_set_id must be a full hexadecimal SHA-256 digest")
    if not isinstance(rng_stream_id, str):
        raise ValueError("rng_stream_id must be a nonempty UTF-8 string")
    try:
        stream = rng_stream_id.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("rng_stream_id must be valid UTF-8") from error
    if not 1 <= len(stream) <= 4096:
        raise ValueError("rng_stream_id must contain between 1 and 4096 UTF-8 bytes")
    digest = hashlib.sha256(
        b"chromalift-sample-set-shot-v1\0"
        + seed.to_bytes(8, "little")
        + bytes.fromhex(sample_set_id)
        + len(stream).to_bytes(8, "little")
        + stream
    ).digest()
    return int.from_bytes(digest[:8], "little")


def _options(parameters: Mapping[str, object]):
    if not isinstance(parameters, Mapping):
        raise TypeError("ChromaLift parameters must be a mapping")
    options = dict(parameters)
    bases = options.pop("observable_bases", None)
    if bases is not None:
        if not isinstance(bases, (tuple, list)) or any(basis not in ("X", "Z") for basis in bases):
            raise ValueError("observable_bases must be an ordered sequence of X or Z labels")
        bases = tuple(bases)
    support_policy = options.pop("support_policy", "strict")
    if support_policy not in ("strict", "lee_compatible"):
        raise ValueError("support_policy must be strict or lee_compatible")
    unknown = options.keys() - _OPTIONS
    if unknown:
        raise ValueError(f"ChromaLift parameters contain unknown keys {sorted(unknown)}")
    return _resolve_decoder_options(**options), bases, support_policy


def resolve_parameters(
    parameters: Mapping[str, object],
    point: DecoderPointContext | None,
    randomness: Mapping[str, object] | None = None,
) -> tuple[dict, RngIdentity]:
    """Resolve scientific options, observable bases, and an absolute-shot stream."""
    if not isinstance(point, DecoderPointContext):
        raise ValueError("ChromaLift requires a point context with a sample_set_id")
    randomness = {} if randomness is None else randomness
    if not isinstance(randomness, Mapping) or randomness.keys() - {"policy", "rng_stream_id"}:
        raise ValueError("ChromaLift randomness accepts only policy and rng_stream_id")
    if randomness.get("policy", _POLICY) != _POLICY:
        raise ValueError(f"ChromaLift randomness requires policy {_POLICY}")
    options, bases, support_policy = _options(parameters)
    memory_basis = point.parameters.get("memory_basis")
    if bases is None:
        if memory_basis not in ("X", "Z"):
            raise ValueError("Provide observable_bases in observable ID order or a recorded X/Z memory_basis")
        bases = (memory_basis,)
    elif len(bases) == 1 and memory_basis in ("X", "Z") and bases[0] != memory_basis:
        raise ValueError("observable_bases disagrees with the point's recorded memory_basis")
    stream = randomness.get("rng_stream_id", _DEFAULT_STREAM)
    requested = options["perturbation_seed"]
    effective = derive_effective_seed(requested, point.sample_set_id, stream)
    return (
        dict(options, observable_bases=bases, support_policy=support_policy, perturbation_seed=effective),
        RngIdentity(_POLICY, stream, requested, effective, _NATIVE_RNG),
    )


def _requirements(spec: DecoderSpec | ResolvedDecoderSpec) -> DecoderRequirements:
    matrix_input = spec.parameters.get("final_score", "global_fault_mwe") != "css_base"
    if spec.preprocessing is not None:
        if not matrix_input:
            raise ValueError("ChromaLift css_base uses CSS weights and requires no matrix preprocessing")
        if spec.preprocessing != _RAW_SPEC:
            raise ValueError("ChromaLift requires raw matrix preprocessing with merge_policy=none and observable_conflicts=error")
    return DecoderRequirements(color_coordinates=True, matrix_input=matrix_input)


def _metadata_schema(resolved: ResolvedDecoderSpec) -> MetadataSchema:
    names = _METADATA.names if resolved.metadata is None else resolved.metadata
    fields = {field.name: field for field in _METADATA.fields}
    if (unknown := set(names) - fields.keys()):
        raise ValueError(f"ChromaLift does not supply metadata {sorted(unknown)}")
    return MetadataSchema(tuple(fields[name] for name in names))


def _sha256_json(record: dict) -> str:
    text = json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _case(view: PreparedView, resolved: ResolvedDecoderSpec):
    if not isinstance(view, PreparedView):
        raise TypeError("ChromaLift requires a PreparedView")
    if view.mode != "xyz" or any(index != original for index, original in enumerate(view.detector_map)):
        raise ValueError("ChromaLift requires the full xyz detector view in source order")
    if view.color_coordinates is not True or not view.num_detectors:
        raise ValueError("ChromaLift requires authoritative Chromobius detector coordinates")
    if not view.num_observables:
        raise ValueError("The ChromaLift simulator adapter requires at least one tracked observable")
    if resolved.protocol_version != 2:
        raise ValueError("ChromaLift requires decoder protocol 2")
    options_keys = _OPTIONS | {"observable_bases", "support_policy"}
    # Earlier resolved independent cases predate the color_selection option.
    if resolved.parameters.keys() not in (options_keys, options_keys - {"color_selection"}):
        raise ValueError("ChromaLift requires fully resolved parameters")
    options, bases, support_policy = _options(resolved.parameters)
    if bases is None or len(bases) != view.num_observables:
        raise ValueError("Provide one observable basis for each observable in the prepared view")
    rng = resolved.randomness
    if (resolved.sample_set_id is None or rng.policy != _POLICY or rng.native_version != _NATIVE_RNG
            or rng.rng_stream_id is None or rng.requested_seed is None
            or rng.effective_seed != options["perturbation_seed"]
            or rng.effective_seed != derive_effective_seed(
                rng.requested_seed, resolved.sample_set_id, rng.rng_stream_id)):
        raise ValueError("ChromaLift requires the resolved sample-set and absolute-shot RNG identity")

    dem = stim.DetectorErrorModel(view.raw_dem)
    if (dem.num_detectors, dem.num_observables) != (view.num_detectors, view.num_observables):
        raise ValueError("ChromaLift raw DEM dimensions differ from its prepared view")
    for coordinates in dem.get_detector_coordinates().values():
        if (len(coordinates) < 4 or coordinates[3] not in range(6)
                or not all(map(math.isfinite, coordinates))):
            raise ValueError("ChromaLift requires finite Chromobius basis/color annotations in 0..5")

    matrix = view.matrix_model
    if options["final_score"] == "global_fault_mwe":
        if matrix is None or resolved.preprocessing != _RAW_SPEC or matrix.spec != _RAW_SPEC:
            raise ValueError("ChromaLift global scoring requires a prepared raw, unmerged DEM matrix model")
        if (matrix.input_dem_sha256 != hashlib.sha256(view.raw_dem.encode()).hexdigest()
                or matrix.detector_map != view.detector_map or matrix.observable_conflict_count
                or matrix.num_mechanisms != dem.num_errors or matrix.num_source_mechanisms != dem.num_errors):
            raise ValueError("ChromaLift matrix source identity differs from the ordered raw DEM")
        if np.any(matrix.priors == 1.0):
            raise ValueError("ChromaLift global matrix scoring requires p < 1 for every raw fault")
    elif matrix is not None or resolved.preprocessing is not None:
        raise ValueError("ChromaLift css_base requires a view without matrix preprocessing")
    return dem, matrix, options, bases, support_policy, _metadata_schema(resolved)


def _event_sizes(dem: stim.DetectorErrorModel) -> tuple[int, int]:
    targets = tags = 0
    for item in dem:
        if isinstance(item, stim.DemRepeatBlock):
            nested_targets, nested_tags = _event_sizes(item.body_copy())
            targets += item.repeat_count * nested_targets
            tags += item.repeat_count * nested_tags
        elif item.type == "error":
            targets += len(item.targets_copy())
            tags += len(item.tag.encode("utf-8"))
    return targets, tags


def _estimate(view: PreparedView, dem, matrix, options, schema: MetadataSchema) -> ResourceEstimate:
    detectors, observables, faults = dem.num_detectors, dem.num_observables, dem.num_errors
    targets, tags = _event_sizes(dem)
    text_bytes = len(view.raw_dem.encode("utf-8"))
    width, depth = options["beam_width"], options["relift_depth"]
    members = options["ensemble_size"] if options["perturbation_alpha"] else 1
    rounds = options["correlation_rounds"]
    conditional_width = min(options["correlation_beam_width"], width)
    conditional_depth = options["conditional_relift_depth"]

    # Charge the largest one-shot search pool to the per-engine allocation.
    # Lee mode retains three full-color solutions and the selected support.
    slots = 8 if options["color_selection"] == "lee_shared" else 3 * members + 6 * width + 8
    if depth:
        slots += 3 * members + 3 * width * depth
    if options["final_score"] == "global_fault_mwe":
        slots += width**2 + 2 * rounds * conditional_width * width
    if rounds and conditional_depth:
        slots += 3 + 3 * width * conditional_depth
    # A pair can own both CSS supports, a raw support, and original observable IDs.
    slot_bytes = 512 + 64 * (faults + observables + 1)
    retained = (2**20 + 8192 * (detectors + observables + faults) + 1024 * targets
                + tags + text_bytes + slots * slot_bytes)
    conversion = (2**21 + 128 * (detectors + observables) + 512 * (faults + targets)
                  + 4 * (text_bytes + tags) + (2 * matrix.nbytes if matrix is not None else 0))
    output = observables + 8 + schema.bytes_per_shot
    temporary = 2 * detectors + 80 + 3 * (observables + 8 + 8 * len(_COUNTERS) + 1)
    if max(retained + conversion, temporary) > sys.maxsize:
        raise ValueError("ChromaLift resource estimate exceeds native addressable size")
    return ResourceEstimate(retained, retained + conversion, output, temporary, "conservative", threads=1)


def estimate_resources(view: PreparedView, resolved: ResolvedDecoderSpec) -> ResourceEstimate:
    """Estimate model, engine, one-shot search and batch buffer allocations."""
    dem, matrix, options, _, _, schema = _case(view, resolved)
    return _estimate(view, dem, matrix, options, schema)


def _verify_matrix(matrix, model, dem: stim.DetectorErrorModel, manifest: dict) -> None:
    if (_sha256_json(manifest) != matrix.model_hash
            or model.source_dem_sha256 != hashlib.sha256(str(dem).encode("utf-8")).hexdigest()):
        raise ValueError("ChromaLift matrix manifest or normalized raw DEM identity differs")
    raw_faults = model.raw_faults()
    priors = matrix.priors
    if len(raw_faults) != matrix.num_mechanisms or not np.array_equal(
        matrix.source_to_column, np.arange(len(raw_faults), dtype=np.int64)
    ):
        raise ValueError("ChromaLift requires identity lineage for each raw matrix column")
    checks, observables = matrix.H.tocsc(), matrix.O.tocsc()
    if np.any(checks.data != 1) or np.any(observables.data != 1):
        raise ValueError("ChromaLift requires canonical binary check and observable matrices")
    for index, fault in enumerate(raw_faults):
        detector_rows = checks.indices[checks.indptr[index]:checks.indptr[index + 1]].tolist()
        observable_rows = observables.indices[observables.indptr[index]:observables.indptr[index + 1]].tolist()
        if (fault["id"] != index or priors[index] != fault["probability"]
                or detector_rows != list(fault["detectors"]) or observable_rows != list(fault["observables"])):
            raise ValueError(f"ChromaLift raw fault {index} differs from prepared matrix column")


class _ChromaLiftAdapter:
    def __init__(self, view: PreparedView, resolved: ResolvedDecoderSpec, resources: ResourceContext):
        dem, matrix, options, bases, support_policy, schema = _case(view, resolved)
        estimate = _estimate(view, dem, matrix, options, schema)
        cap = resources.max_workspace_bytes
        if cap is not None and estimate.retained_bytes > cap:
            raise ValueError(f"ChromaLift estimated workspace {estimate.retained_bytes} exceeds admitted {cap} bytes")

        model = compile_model(dem, observable_bases=bases, support_policy=support_policy)
        if matrix is not None:
            artifact = matrix.manifest()
            _verify_matrix(matrix, model, dem, artifact)
            weight = matrix_correction_weight(matrix.model_hash)
        self._decoder = Decoder(model, **options)
        if matrix is None:
            artifact = {
                "schema_version": 1,
                "kind": "chromalift_css_base_weights",
                "input_dem_sha256": model.source_dem_sha256,
                "compiled_model_hash": model.model_hash,
                "observable_bases": bases,
                "support_policy": support_policy,
                "formula": "prior_log_odds_sum",
                "variable_domain": _CSS_DOMAIN,
                "probability_source": _CSS_PRIORS,
                "weight_convention": self._decoder.weight_convention,
            }
            weight = CorrectionWeightSpec("prior_log_odds_sum", _CSS_DOMAIN, _CSS_PRIORS, _sha256_json(artifact))
        self._artifact_json = json.dumps(artifact, sort_keys=True, separators=(",", ":"), allow_nan=False)
        self._sample_set_id = resolved.sample_set_id
        self._randomness = resolved.randomness
        roles = (("syndrome_consistent", _SYNDROME_CONSISTENT),) if (
            matrix is not None and _SYNDROME_CONSISTENT in schema.names
        ) else ()
        layer_field = "chromalift.relift_iterations"
        units = ((layer_field, "layer"),) if layer_field in schema.names else ()
        self.descriptor = DecoderDescriptorV2(
            weight, schema, dem_kind="raw", batch_invariant=True, metadata_roles=roles, iteration_units=units,
        )

    @property
    def weight_artifact(self) -> dict:
        return json.loads(self._artifact_json)

    def decode_batch(self, detectors: np.ndarray, context: DecodeContext) -> DecoderBatch:
        if not isinstance(context, DecodeContext):
            raise TypeError("ChromaLift requires a DecodeContext")
        if context.sample_set_id != self._sample_set_id or context.randomness != self._randomness:
            raise ValueError("ChromaLift decode context differs from the resolved sample-set/RNG identity")
        estimates, costs, counters = self._decoder._decode_batch_metrics(detectors, shot_ids=context.shot_ids)
        metadata = {
            name: (np.ones(len(estimates), dtype=np.bool_) if name == _SYNDROME_CONSISTENT
                   else counters[name.removeprefix("chromalift.")])
            for name in self.descriptor.metadata_schema.names
        }
        return DecoderBatch(estimates, costs, metadata)


def create_decoder(view: PreparedView, resolved: ResolvedDecoderSpec, resources: ResourceContext):
    """Construct a worker-local protocol 2 ChromaLift decoder from a resolved case."""
    return _ChromaLiftAdapter(view, resolved, resources)


create_decoder.protocol_version = 2
create_decoder.requirements = _requirements
create_decoder.resolve_parameters = resolve_parameters
create_decoder.estimate_resources = estimate_resources
create_decoder.metadata_schema = _METADATA
create_decoder.implementation_sources = ("chromalift", "chromalift.decoder", "chromalift._model")
create_decoder.implementation_dependencies = (
    ImplementationDependency("chromalift", "chromalift._chromalift"),
    ImplementationDependency("numpy", "numpy._core._multiarray_umath" if hasattr(np, "_core")
                             else "numpy.core._multiarray_umath"),
    ImplementationDependency("stim", stim.DetectorErrorModel.__module__),
)
