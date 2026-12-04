"""Write one pair of campaign configs and a runtime file per distance and p."""

import argparse
from itertools import product
from pathlib import Path
from shutil import copyfile

import yaml


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    templates = Path(__file__).resolve().parent / "templates"
    lee_template = (templates / "lee_reference.yaml").read_text(encoding="utf-8")
    a0_template = (templates / "chromalift_a0.v4.yaml").read_text(encoding="utf-8")
    grid = yaml.safe_load(lee_template)["points"]

    for distance, p in product(grid["distances"], grid["p_values"]):
        name = f"d{distance}_p{p}".replace(".", "p")
        point_dir = args.output_directory / name
        point_dir.mkdir(parents=True)

        lee = yaml.safe_load(lee_template)
        lee["experiment"] = f"lee_tri_optimal_{name}_reference"
        lee["points"].update(distances=[distance], p_values=[p])
        a0 = yaml.safe_load(a0_template)
        a0["experiment"]["name"] = f"lee_tri_optimal_{name}_a0"
        a0["sources"][0]["parameters"].update(distance=distance, p=p, rounds=grid["rounds_multiplier"] * distance)
        a0["sources"][0]["sweep"]["memory_basis"] = grid["memory_bases"]

        (point_dir / "lee_reference.yaml").write_text(yaml.safe_dump(lee, sort_keys=False), encoding="utf-8")
        (point_dir / "chromalift_a0.v4.yaml").write_text(yaml.safe_dump(a0, sort_keys=False), encoding="utf-8")
        copyfile(templates / "runtime.yaml", point_dir / "runtime.yaml")


if __name__ == "__main__":
    main()
