"""Compare Lee and ChromaLift shot-level counts from aggregate CSVs."""

from __future__ import annotations

import argparse
import csv
import json
from math import sqrt
from pathlib import Path
from statistics import NormalDist

from ._output import write_csv

_A0 = "chromalift_a0_lee_shared"
_POINT_FIELDS = ("distance", "rounds", "p", "memory_basis")
_COUNT_FIELDS = ("shots", "failures", "ler", "ci_low", "ci_high")
_FIELDS = (
    *_POINT_FIELDS, *(f"lee_{field}" for field in _COUNT_FIELDS), *(f"a0_{field}" for field in _COUNT_FIELDS),
    "a0_minus_lee", "a0_over_lee",
)
_PAPER_FIELDS = (*_POINT_FIELDS[:3], "lee_p_fail", "lee_paper_per_round", "a0_p_fail", "a0_paper_per_round")
_Z95 = NormalDist().inv_cdf(0.975)


def wilson_interval(failures: int, shots: int) -> tuple[float, float]:
    rate = failures / shots
    z_squared = _Z95 * _Z95
    denominator = 1 + z_squared / shots
    center = (rate + z_squared / (2 * shots)) / denominator
    radius = _Z95 * sqrt((rate * (1 - rate) + z_squared / (4 * shots)) / shots) / denominator
    return (0.0 if failures == 0 else center - radius, 1.0 if failures == shots else center + radius)


def _is_a0(row) -> bool:
    if row["decoder"] == _A0:
        return True
    aliases = json.loads(row.get("aliases") or "[]")
    if not isinstance(aliases, list) or any(not isinstance(alias, str) for alias in aliases):
        raise ValueError("aliases must be a JSON list of decoder IDs")
    return _A0 in aliases


def _read_counts(paths, *, simulator: bool) -> dict:
    counts = {}
    error_field = "errors" if simulator else "failures"
    required = {*_POINT_FIELDS, "shots", error_field}
    if simulator:
        required.add("decoder")
    for path in paths:
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            missing = required.difference(reader.fieldnames or ())
            if missing:
                raise ValueError(f"{path}: missing columns {', '.join(sorted(missing))}")
            for row in reader:
                try:
                    if simulator and not _is_a0(row):
                        continue
                    distance, rounds = int(row["distance"]), int(row["rounds"])
                    p, basis = float(row["p"]), row["memory_basis"]
                    shots, failures = int(row["shots"]), int(row[error_field])
                    if distance < 1 or rounds < 1 or not 0 < p < 1 or basis not in ("X", "Z"):
                        raise ValueError("invalid physical point")
                    if not 0 <= failures <= shots or shots == 0:
                        raise ValueError("counts must satisfy 0 <= failures <= shots and shots > 0")
                    point = (distance, rounds, p, basis)
                    if point in counts:
                        raise ValueError(f"duplicate physical point {point}")
                    counts[point] = shots, failures
                except (TypeError, ValueError) as error:
                    raise ValueError(f"{path}:{reader.line_num}: {error}") from error
    if not counts:
        label = _A0 if simulator else "Lee reference"
        raise ValueError(f"no {label} counts found")
    return counts


def _comparison(lee, a0) -> list[dict]:
    if lee.keys() != a0.keys():
        raise ValueError(f"missing matching points. Lee: {sorted(a0.keys() - lee.keys())}. A0: {sorted(lee.keys() - a0.keys())}")
    rows = []
    for point in sorted(lee):
        row = dict(zip(_POINT_FIELDS, point, strict=True))
        for label, counts in (("lee", lee), ("a0", a0)):
            shots, failures = counts[point]
            interval = wilson_interval(failures, shots)
            values = (shots, failures, failures / shots, *interval)
            row.update({f"{label}_{field}": value for field, value in zip(_COUNT_FIELDS, values, strict=True)})
        row["a0_minus_lee"] = row["a0_ler"] - row["lee_ler"]
        row["a0_over_lee"] = row["a0_ler"] / row["lee_ler"] if row["lee_ler"] else None
        rows.append(row)
    return rows


def _paper_aggregate(rows) -> list[dict]:
    groups = {}
    for row in rows:
        point = tuple(row[field] for field in _POINT_FIELDS[:3])
        groups.setdefault(point, []).append(row)
    aggregate = []
    for point, rows_by_basis in groups.items():
        if len(rows_by_basis) == 2:
            row = dict(zip(_POINT_FIELDS[:3], point, strict=True))
            for label in ("lee", "a0"):
                p_fail = sum(basis[f"{label}_ler"] for basis in rows_by_basis)
                row[f"{label}_p_fail"] = p_fail
                row[f"{label}_paper_per_round"] = p_fail / row["rounds"]
            aggregate.append(row)
    return aggregate


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, nargs="+", type=Path, help="Lee reference CSV file(s)")
    parser.add_argument("--simulator", required=True, nargs="+", type=Path, help="qec-benchmark summary CSV file(s)")
    parser.add_argument("--output", required=True, type=Path, help="per-basis comparison CSV")
    parser.add_argument("--paper-output", type=Path, help="X/Z aggregate CSV (default: <output stem>.paper.csv)")
    args = parser.parse_args(argv)
    try:
        paper_output = args.paper_output or args.output.with_suffix(".paper.csv")
        inputs = {path.resolve() for path in (*args.reference, *args.simulator)}
        outputs = {args.output.resolve(), paper_output.resolve()}
        if len(outputs) != 2 or inputs & outputs:
            raise ValueError("comparison outputs and input files must have separate paths")
        rows = _comparison(_read_counts(args.reference, simulator=False), _read_counts(args.simulator, simulator=True))
        write_csv(args.output, _FIELDS, rows)
        write_csv(paper_output, _PAPER_FIELDS, _paper_aggregate(rows))
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
