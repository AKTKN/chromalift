"""Transport a Stim detector error model into the native compiler."""

from collections.abc import Iterable
import hashlib
import json

import stim

from ._chromalift import _compile_model, _CompiledModel


def compile_model(
    dem: stim.DetectorErrorModel,
    *,
    observable_bases: Iterable[str] | None = None,
    support_policy: str = "strict",
) -> _CompiledModel:
    """Compile one raw model with explicit X/Z labels in observable ID order."""
    if not isinstance(dem, stim.DetectorErrorModel):
        raise TypeError("dem must be a stim.DetectorErrorModel")
    if isinstance(observable_bases, (str, bytes)):
        raise TypeError("observable_bases must be an iterable of X or Z labels")
    bases = () if observable_bases is None else tuple(observable_bases)
    if len(bases) != dem.num_observables or any(basis not in ("X", "Z") for basis in bases):
        raise ValueError("provide one X or Z basis for each observable in observable ID order")
    if support_policy not in ("strict", "lee_compatible"):
        raise ValueError("support_policy must be strict or lee_compatible")

    coordinates = dem.get_detector_coordinates()
    ordered_coordinates = [coordinates[index] for index in range(dem.num_detectors)]
    events = []
    for instruction in dem.flattened():
        if instruction.type != "error":
            continue
        detectors, observables = [], []
        for target in instruction.targets_copy():
            if target.is_relative_detector_id():
                detectors.append(target.val)
            elif target.is_logical_observable_id():
                observables.append(target.val)
            elif not target.is_separator():
                raise ValueError(f"unexpected Stim error target {target!r}")
        events.append((instruction.args_copy()[0], detectors, observables, instruction.tag))

    raw_hash = hashlib.sha256(str(dem).encode()).hexdigest()
    identity = json.dumps(
        ["chromalift-compiled-model/v1", raw_hash, bases, support_policy], separators=(",", ":")
    ).encode()
    return _compile_model(
        ordered_coordinates, bases, events, support_policy, raw_hash, hashlib.sha256(identity).hexdigest()
    )
