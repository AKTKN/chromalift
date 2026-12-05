"""Validate the eight ChromaLift campaigns and their configuration-level case manifest."""

from __future__ import annotations

import argparse
import csv
import io
from itertools import product
from pathlib import Path
from typing import NamedTuple

from qec_decoder_sim.benchmark.config import ExecutionSpec, ExecutionTuning, StorageSpec
from qec_decoder_sim.benchmark.dataset.config import DatasetAnalysisSpec
from qec_decoder_sim.benchmark.dataset.policy import StoppingPolicy
from qec_decoder_sim.campaign.spec import load_campaign_spec, load_runtime_profile
from qec_decoder_sim.decoder_api import DecoderPointContext
from qec_decoder_sim.dem_manager import DemMatrixSpec

from chromalift.integrations.qec_decoder_sim import resolve_parameters

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
RECIPE = "color/666/color-code-stim-tri-optimal"
ADAPTER = "chromalift.integrations.qec_decoder_sim:create_decoder"
ROOT_SEED = 840173
STOPPING = StoppingPolicy(100_000_000, 1600, 0.05, 0.95, "logical_mismatch", version=2)
ANALYSIS = DatasetAnalysisSpec("logical_bit_parity_per_round", 0.95, "clopper_pearson")
RANDOMNESS = {
    "policy": "chromalift-sample-set-shot-v1",
    "rng_stream_id": "chromalift-subthreshold-v1",
}
RAW_MATRIX = DemMatrixSpec(
    input_dem="raw", merge_policy="none", observable_conflicts="error"
)
CAMPAIGNS = {
    "cluster/param_sweep/01-ensemble-small": 144,
    "cluster/param_sweep/02-ensemble-large": 36,
    "cluster/param_sweep/03-relift-small": 128,
    "cluster/param_sweep/04-relift-large": 32,
    "cluster/ablation/05-ablation-a-small": 612,
    "cluster/ablation/06-ablation-a-large": 258,
    "cluster/ablation/07-ablation-b-small": 700,
    "cluster/ablation/08-ablation-b-large": 280,
}


class Point(NamedTuple):
    distance: int
    rounds: int
    p: float
    memory_basis: str


class DecoderSettings(NamedTuple):
    ensemble_size: int = 1
    relift_depth: int = 0
    final_score: str = "css_base"
    color_selection: str = "independent"
    correlation_rounds: int = 0

    def parameters(self) -> dict:
        return {
            **self._asdict(),
            "support_policy": "strict",
            "beam_width": 32,
            "perturbation_alpha": 1.0 if self.ensemble_size > 1 else 0.0,
            "perturbation_seed": 0,
            "correlation_beam_width": 4,
            "conditional_relift_depth": 0,
            "early_stopping": True,
        }

    @property
    def preprocessing(self) -> DemMatrixSpec | None:
        return RAW_MATRIX if self.final_score == "global_fault_mwe" else None


MAIN = {
    "A0": DecoderSettings(color_selection="lee_shared"),
    "A1": DecoderSettings(),
    "A2": DecoderSettings(32),
    "A3-K2": DecoderSettings(1, 2),
    "A3-K4": DecoderSettings(1, 4),
    "A4-K2": DecoderSettings(32, 2),
    "A4-K4": DecoderSettings(32, 4),
    "B0": DecoderSettings(final_score="global_fault_mwe"),
    "B1-K2": DecoderSettings(32, 2, "global_fault_mwe"),
    "B1-K4": DecoderSettings(32, 4, "global_fault_mwe"),
    "B2": DecoderSettings(final_score="global_fault_mwe", correlation_rounds=1),
    "B3": DecoderSettings(32, final_score="global_fault_mwe", correlation_rounds=1),
    "B4-K2": DecoderSettings(32, 2, "global_fault_mwe", correlation_rounds=1),
    "B4-K4": DecoderSettings(32, 4, "global_fault_mwe", correlation_rounds=1),
}
ENSEMBLE = (1, 2, 4, 8, 12, 16, 24, 32, 64)
DECODER_IDS = {
    **{DecoderSettings(m): f"ensemble-m{m}" for m in ENSEMBLE},
    **{DecoderSettings(1, k): f"relift-k{k}" for k in range(1, 6)},
    **{settings: name for name, settings in MAIN.items()},
}

# Every case uses the pinned recipe and sampling/RNG plan. The point and the
# five varying decoder settings suffice as a key once those invariants and the
# mode-derived matrix policy have been verified. Aliases never enter the key.
Case = tuple[Point, DecoderSettings]


def expected_owners() -> dict[Case, str]:
    distances = (5, 7, 9, 11, 13)
    ensemble_p = (0.0008, 0.001)
    main_p = (
        0.0005,
        0.0006,
        0.0007,
        0.0008,
        0.0009,
        0.001,
        0.0015,
        0.002,
        0.0025,
        0.003,
    )
    owners = {}
    for d, p, basis in product(distances, (*ensemble_p, 0.002), ("X", "Z")):
        point = Point(d, 4 * d, p, basis)
        ensemble_campaign = "02-ensemble-large" if d == 13 else "01-ensemble-small"
        relift_campaign = "04-relift-large" if d == 13 else "03-relift-small"
        if p in ensemble_p:
            for m in ENSEMBLE:
                owners[point, DecoderSettings(m)] = ensemble_campaign
        for k in range(0 if p == 0.002 else 1, 6):
            owners[point, DecoderSettings(1, k)] = relift_campaign
    for d, p, basis in product((3, *distances, 15), main_p, ("X", "Z")):
        point = Point(d, 4 * d, p, basis)
        for name, settings in MAIN.items():
            if name.startswith("A"):
                campaign = "05-ablation-a-small" if d <= 11 else "06-ablation-a-large"
            else:
                campaign = "07-ablation-b-small" if d <= 11 else "08-ablation-b-large"
            owners.setdefault((point, settings), campaign)
    return owners


def point_settings(source) -> Point:
    spec = source.spec
    if spec.kind != "catalog" or spec.recipe != RECIPE or spec.snapshot is not None:
        raise ValueError(
            f"{source.id} must use the installed tri-optimal catalog recipe"
        )
    point = Point(**spec.parameters)
    if (
        type(point.distance) is not int
        or type(point.rounds) is not int
        or point.rounds != 4 * point.distance
    ):
        raise ValueError(
            f"{source.id} must couple integer distance and rounds as T=4d: {point}"
        )
    return point


def decoder_settings(decoder) -> DecoderSettings:
    spec = decoder.spec
    if (
        spec.adapter != ADAPTER
        or spec.metadata is not None
        or decoder.views != ("xyz",)
        or decoder.profile != "defaults"
        or decoder.randomness != RANDOMNESS
    ):
        raise ValueError(
            f"{decoder.id} must use the full ChromaLift view, metadata and common RNG stream"
        )
    # The adapter validates parameter types and ranges. Using a placeholder
    # sample identity here leaves actual RNG seeds to verified campaign locks.
    context = DecoderPointContext("0" * 64, parameters={"memory_basis": "X"})
    resolved, _ = resolve_parameters(spec.parameters, context, decoder.randomness)
    settings = DecoderSettings(*(resolved[field] for field in DecoderSettings._fields))
    if settings not in DECODER_IDS or spec.parameters != settings.parameters():
        raise ValueError(
            f"{decoder.id} has missing or unexpected scientific parameters"
        )
    if spec.preprocessing != settings.preprocessing:
        raise ValueError(
            f"{decoder.id} has unexpected matrix preprocessing for {settings.final_score}"
        )
    return settings


def campaign_cases(directory: Path) -> dict[Case, tuple[str, str]]:
    campaign = load_campaign_spec(directory / "experiment.v4.yaml")
    runtime = load_runtime_profile(directory / "runtime.yaml")
    if (
        campaign.name != directory.name
        or campaign.root_seed != ROOT_SEED
        or campaign.policy != STOPPING
    ):
        raise ValueError(
            f"{directory.name} has the wrong campaign name, root seed or stopping policy"
        )
    if any(metric != ANALYSIS for metric in campaign.analysis.values()):
        raise ValueError(f"{directory.name} has unexpected analysis metrics")
    if (
        runtime.execution
        != ExecutionSpec(cpus=96, tuning=ExecutionTuning(decoder_microbatch_shots=32))
        or runtime.storage != StorageSpec(directory / "results")
        or runtime.scheduler.kind != "local"
        or runtime.logging.level != "summary"
    ):
        raise ValueError(
            f"{directory.name} has unexpected execution or storage settings"
        )

    decoders = [(decoder, decoder_settings(decoder)) for decoder in campaign.decoders]
    points = {}
    cases = {}
    for source in campaign.sources:
        point = point_settings(source)
        if point in points:
            raise ValueError(
                f"Duplicate physical point {point} in {points[point]} and {source.id}"
            )
        points[point] = source.id
        for decoder, settings in decoders:
            if source.id in decoder.sources:
                case = (point, settings)
                if case in cases:
                    raise ValueError(
                        f"Duplicate scientific case {case} in {cases[case][1]} and {decoder.id}"
                    )
                cases[case] = (source.id, decoder.id)
    return cases


def validate() -> dict[Case, tuple[str, str, str]]:
    expected = expected_owners()
    cases = {}
    for path, count in CAMPAIGNS.items():
        directory = ROOT / path
        try:
            campaign = campaign_cases(directory)
        except (OSError, ValueError, TypeError) as error:
            raise ValueError(f"{path}: {error}") from error
        for case, (source, alias) in campaign.items():
            if case in cases:
                raise ValueError(
                    f"Duplicate scientific case {case} in {cases[case][0]} and {path}"
                )
            cases[case] = (path, source, alias)
        if len(campaign) != count:
            raise ValueError(
                f"{directory.name}: expected {count} cases, found {len(campaign)}"
            )

    missing, extra = expected.keys() - cases.keys(), cases.keys() - expected.keys()
    if missing or extra:
        raise ValueError(
            f"Case grid mismatch: missing {sorted(missing)[:3]}, unexpected {sorted(extra)[:3]}"
        )
    for case, (path, _, _) in cases.items():
        owner = Path(path).name
        if owner != expected[case]:
            raise ValueError(f"{case}: expected owner {expected[case]}, found {owner}")
    return cases


def render_manifest(cases: dict[Case, tuple[str, str, str]]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "campaign",
            "campaign_path",
            "source",
            "decoder_id",
            "decoder_alias",
            *Point._fields,
            *DecoderSettings().parameters(),
            "matrix_input_dem",
            "matrix_merge_policy",
            "matrix_observable_conflicts",
            "recipe",
            "view",
            "root_seed",
            "rng_policy",
            "rng_stream_id",
        )
    )
    for (point, settings), (path, source, alias) in sorted(cases.items()):
        matrix = ("raw", "none", "error") if settings.preprocessing else ("", "", "")
        writer.writerow(
            (
                Path(path).name,
                path,
                source,
                DECODER_IDS[settings],
                alias,
                *point,
                *settings.parameters().values(),
                *matrix,
                RECIPE,
                "full",
                ROOT_SEED,
                RANDOMNESS["policy"],
                RANDOMNESS["rng_stream_id"],
            )
        )
    return stream.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write-manifest",
        action="store_true",
        help="regenerate subthreshold_cases.csv",
    )
    args = parser.parse_args()
    try:
        cases = validate()
        manifest = BENCHMARKS / "subthreshold_cases.csv"
        expected = render_manifest(cases).encode("utf-8")
        if args.write_manifest:
            manifest.write_bytes(expected)
        elif not manifest.is_file() or manifest.read_bytes() != expected:
            raise ValueError(
                "subthreshold_cases.csv is missing or stale; run with --write-manifest"
            )
    except (OSError, ValueError, TypeError) as error:
        parser.exit(1, f"{error}\n")
    for path, count in CAMPAIGNS.items():
        print(f"{Path(path).name}: {count}")
    print(f"{len(cases)} unique scientific cases across {len(CAMPAIGNS)} campaigns")


if __name__ == "__main__":
    main()
