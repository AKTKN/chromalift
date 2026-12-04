"""Standalone color-code decoder API."""

from collections.abc import Iterable

import numpy as np
import stim

from ._chromalift import _CompiledModel, _Decoder
from ._model import compile_model


class Decoder:
    """Ordinary three-color concatenated matching with CSS-prior selection."""

    def __init__(self, model: _CompiledModel):
        self._model = model
        self._decoder = _Decoder(model)

    @classmethod
    def from_dem(
        cls,
        dem: stim.DetectorErrorModel,
        *,
        observable_bases: Iterable[str] | None = None,
        support_policy: str = "strict",
        final_score: str = "css_base",
    ) -> "Decoder":
        """Compile a raw DEM with Chromobius coordinates and explicit observable bases."""
        if final_score != "css_base":
            raise ValueError("final_score must be css_base for baseline decoding")
        return cls(compile_model(dem, observable_bases=observable_bases, support_policy=support_policy))

    @property
    def num_detectors(self) -> int:
        return self._model.num_detectors

    @property
    def num_observables(self) -> int:
        return self._model.num_observables

    @property
    def model_hash(self) -> str:
        return self._model.model_hash

    @property
    def final_score(self) -> str:
        return "css_base"

    def _prepare_samples(self, detectors, shot_ids):
        samples = np.asarray(detectors)
        if samples.ndim != 2 or samples.shape[1] != self.num_detectors:
            raise ValueError(f"detectors must have shape (shots, {self.num_detectors})")
        if samples.dtype.kind not in "biu":
            raise TypeError("detectors must contain booleans or binary integers")
        if samples.dtype.kind != "b" and np.any((samples != 0) & (samples != 1)):
            raise ValueError("detectors must contain only 0 and 1")
        if shot_ids is not None:
            ids = np.asarray(shot_ids)
            if ids.ndim != 1 or ids.shape[0] != samples.shape[0]:
                raise ValueError("shot_ids must contain one ID per detector row")
            if ids.dtype.kind not in "iu" or np.any(ids < 0) or np.any(ids > np.iinfo(np.int64).max):
                raise ValueError("shot_ids must be nonnegative int64 integers")
        return np.ascontiguousarray(samples, dtype=np.uint8)

    def decode_batch(self, detectors, *, shot_ids=None) -> np.ndarray:
        """Predict the observables in original order for each detector row."""
        return self._decoder.decode_batch(self._prepare_samples(detectors, shot_ids))

    def _decode_batch_details(self, detectors, *, shot_ids=None):
        return self._decoder.decode_batch_details(self._prepare_samples(detectors, shot_ids))
