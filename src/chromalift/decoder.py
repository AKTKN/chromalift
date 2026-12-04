"""Standalone color-code decoder API."""

from collections.abc import Iterable
import math
from numbers import Integral, Real

import numpy as np
import stim

from ._chromalift import _CompiledModel, _Decoder
from ._model import compile_model


def _checked_integer(value, *, name: str, low: int, high: int) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise TypeError(f"{name} must be an integer")
    if not low <= value <= high:
        raise ValueError(f"{name} must be in [{low}, {high}]")
    return int(value)


def _resolve_decoder_options(
    *,
    ensemble_size: int = 12,
    perturbation_alpha: float = 1.0,
    perturbation_seed: int = 0,
    beam_width: int = 32,
    relift_depth: int = 2,
    early_stopping: bool = True,
    final_score: str = "global_fault_mwe",
    color_selection: str = "independent",
    correlation_rounds: int | None = None,
    correlation_beam_width: int = 4,
    conditional_relift_depth: int = 2,
) -> dict:
    limit = np.iinfo(np.intp).max
    ensemble_size = _checked_integer(ensemble_size, name="ensemble_size", low=1, high=limit)
    perturbation_seed = _checked_integer(
        perturbation_seed, name="perturbation_seed", low=0, high=(1 << 64) - 1
    )
    if isinstance(perturbation_alpha, (bool, np.bool_)) or not isinstance(perturbation_alpha, Real):
        raise TypeError("perturbation_alpha must be a real number")
    if not 0 <= perturbation_alpha <= 1 or not math.isfinite(perturbation_alpha):
        raise ValueError("perturbation_alpha must be finite and in [0, 1]")
    beam_width = _checked_integer(beam_width, name="beam_width", low=1, high=limit)
    relift_depth = _checked_integer(relift_depth, name="relift_depth", low=0, high=limit)
    if not isinstance(final_score, str):
        raise TypeError("final_score must be a string")
    if final_score not in ("global_fault_mwe", "css_base"):
        raise ValueError("final_score must be global_fault_mwe or css_base")
    if not isinstance(color_selection, str):
        raise TypeError("color_selection must be a string")
    if color_selection not in ("independent", "lee_shared"):
        raise ValueError("color_selection must be independent or lee_shared")
    if correlation_rounds is None:
        correlation_rounds = int(final_score == "global_fault_mwe")
    correlation_rounds = _checked_integer(
        correlation_rounds, name="correlation_rounds", low=0, high=limit
    )
    correlation_beam_width = _checked_integer(
        correlation_beam_width, name="correlation_beam_width", low=1, high=limit
    )
    conditional_relift_depth = _checked_integer(
        conditional_relift_depth, name="conditional_relift_depth", low=0, high=limit
    )
    if color_selection == "lee_shared" and (
        final_score != "css_base" or ensemble_size != 1 or relift_depth or correlation_rounds
    ):
        raise ValueError(
            "lee_shared requires final_score=css_base, ensemble_size=1, "
            "relift_depth=0 and correlation_rounds=0"
        )
    if final_score == "css_base" and correlation_rounds:
        raise ValueError("css_base requires correlation_rounds=0")
    if type(early_stopping) is not bool:
        raise TypeError("early_stopping must be a boolean")
    return {
        "ensemble_size": ensemble_size,
        "perturbation_alpha": float(perturbation_alpha),
        "perturbation_seed": perturbation_seed,
        "beam_width": beam_width,
        "relift_depth": relift_depth,
        "early_stopping": early_stopping,
        "final_score": final_score,
        "color_selection": color_selection,
        "correlation_rounds": correlation_rounds,
        "correlation_beam_width": correlation_beam_width,
        "conditional_relift_depth": conditional_relift_depth,
    }


class Decoder:
    """Bounded native color-code search with original raw-fault selection."""

    def __init__(
        self,
        model: _CompiledModel,
        ensemble_size: int = 12,
        perturbation_alpha: float = 1.0,
        perturbation_seed: int = 0,
        beam_width: int = 32,
        relift_depth: int = 2,
        early_stopping: bool = True,
        *,
        final_score: str = "global_fault_mwe",
        color_selection: str = "independent",
        correlation_rounds: int | None = None,
        correlation_beam_width: int = 4,
        conditional_relift_depth: int = 2,
    ):
        options = _resolve_decoder_options(
            ensemble_size=ensemble_size,
            perturbation_alpha=perturbation_alpha,
            perturbation_seed=perturbation_seed,
            beam_width=beam_width,
            relift_depth=relift_depth,
            early_stopping=early_stopping,
            final_score=final_score,
            color_selection=color_selection,
            correlation_rounds=correlation_rounds,
            correlation_beam_width=correlation_beam_width,
            conditional_relift_depth=conditional_relift_depth,
        )
        self._model = model
        self._decoder = _Decoder(model, **options)

    @classmethod
    def from_dem(
        cls,
        dem: stim.DetectorErrorModel,
        *,
        observable_bases: Iterable[str] | None = None,
        support_policy: str = "strict",
        final_score: str = "global_fault_mwe",
        color_selection: str = "independent",
        ensemble_size: int = 12,
        perturbation_alpha: float = 1.0,
        perturbation_seed: int = 0,
        beam_width: int = 32,
        relift_depth: int = 2,
        correlation_rounds: int | None = None,
        correlation_beam_width: int = 4,
        conditional_relift_depth: int = 2,
        early_stopping: bool = True,
    ) -> "Decoder":
        """Compile a raw DEM with Chromobius coordinates and explicit observable bases."""
        return cls(
            compile_model(dem, observable_bases=observable_bases, support_policy=support_policy),
            ensemble_size,
            perturbation_alpha,
            perturbation_seed,
            beam_width,
            relift_depth,
            early_stopping,
            final_score=final_score,
            color_selection=color_selection,
            correlation_rounds=correlation_rounds,
            correlation_beam_width=correlation_beam_width,
            conditional_relift_depth=conditional_relift_depth,
        )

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
        return self._decoder.final_score

    @property
    def color_selection(self) -> str:
        return self._decoder.color_selection

    @property
    def ensemble_size(self) -> int:
        return self._decoder.ensemble_size

    @property
    def perturbation_alpha(self) -> float:
        return self._decoder.perturbation_alpha

    @property
    def perturbation_seed(self) -> int:
        return self._decoder.perturbation_seed

    @property
    def rng_scheme(self) -> str:
        return "chromalift-stage1/1"

    @property
    def beam_width(self) -> int:
        return self._decoder.beam_width

    @property
    def relift_depth(self) -> int:
        return self._decoder.relift_depth

    @property
    def correlation_rounds(self) -> int:
        return self._decoder.correlation_rounds

    @property
    def correlation_beam_width(self) -> int:
        return self._decoder.correlation_beam_width

    @property
    def conditional_relift_depth(self) -> int:
        return self._decoder.conditional_relift_depth

    @property
    def search_policy(self) -> str:
        if self.color_selection == "lee_shared":
            return "chromalift-lee-shared/1"
        return "chromalift-joint/1" if self.final_score == "global_fault_mwe" else "chromalift-css/1"

    @property
    def selection_weight_convention(self) -> str:
        if self.color_selection == "lee_shared":
            return "pymatching-2.4.0-full-color-stage2-log-odds/1"
        if self.final_score == "css_base":
            return "css-base-original-prior-log-odds/1"
        return self.weight_convention

    @property
    def weight_convention(self) -> str:
        return "pm24-log-odds/fixed-zero/1"

    @property
    def early_stopping(self) -> bool:
        return self._decoder.early_stopping

    def _prepare_samples(self, detectors, shot_ids):
        samples = np.asarray(detectors)
        if samples.ndim != 2 or samples.shape[1] != self.num_detectors:
            raise ValueError(f"detectors must have shape (shots, {self.num_detectors})")
        if samples.dtype.kind not in "biu":
            raise TypeError("detectors must contain booleans or binary integers")
        if samples.dtype.kind != "b" and np.any((samples != 0) & (samples != 1)):
            raise ValueError("detectors must contain only 0 and 1")
        if shot_ids is None:
            ids = np.arange(samples.shape[0], dtype=np.int64)
        else:
            ids = np.asarray(shot_ids)
            if ids.ndim != 1 or ids.shape[0] != samples.shape[0]:
                raise ValueError("shot_ids must contain one ID per detector row")
            if ids.size and (ids.dtype.kind not in "iu" or np.any(ids < 0) or np.any(ids > np.iinfo(np.int64).max)):
                raise ValueError("shot_ids must be nonnegative int64 integers")
        return np.ascontiguousarray(samples, dtype=np.uint8), np.ascontiguousarray(ids, dtype=np.int64)

    def decode_batch(self, detectors, *, shot_ids=None) -> np.ndarray:
        """Predict the observables in original order for each detector row."""
        return self._decoder.decode_batch(*self._prepare_samples(detectors, shot_ids))

    def _decode_batch_details(self, detectors, *, shot_ids=None):
        return self._decoder.decode_batch_details(*self._prepare_samples(detectors, shot_ids))

    def _decode_batch_metrics(self, detectors, *, shot_ids):
        return self._decoder.decode_batch_metrics(*self._prepare_samples(detectors, shot_ids))

    def _workspace_builds(self) -> tuple[int, int]:
        return self._decoder.workspace_builds()
