"""Reproduce the synthetic relift witness inputs from seed 52913."""

from itertools import combinations
import json
from random import Random


def generate_witness():
    seed = 52913
    witness_trial = 284
    syndrome_index = 13
    rng = Random(seed)

    for _ in range(witness_trial + 1):
        detector_count = rng.choice((5, 6, 7))
        colors = [detector % 3 for detector in range(detector_count)]
        legal_supports = [
            support
            for size in (1, 2, 3)
            for support in combinations(range(detector_count), size)
            if size < 3 or len({colors[detector] for detector in support}) == 3
        ]
        supports = rng.sample(legal_supports, rng.randint(8, 12))
        masks = rng.sample(range(1, 1 << detector_count), min(16, (1 << detector_count) - 1))

    mask = masks[syndrome_index]
    return {
        "seed": seed,
        "trial": witness_trial,
        "syndrome_index": syndrome_index,
        "detector_colors": colors,
        "css_detectors": supports,
        "css_observables": [[0]] + [[] for _ in supports[1:]],
        "probability": 0.0625,
        "syndrome": [detector for detector in range(detector_count) if (mask >> detector) & 1],
    }


if __name__ == "__main__":
    print(json.dumps(generate_witness(), indent=2))
