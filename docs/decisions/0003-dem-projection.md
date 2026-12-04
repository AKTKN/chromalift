# 0003 · Raw CSS projection and color graph support

## Raw model and measurement sectors

`compile_model` accepts a Stim `DetectorErrorModel` and one explicit X or Z
label per observable in observable ID order. The observable labels describe
the measured logical operators. For the catalog's `logical_Z` observable,
pass `observable_bases=("Z",)`. This also assigns observable-only faults
whose detector support contains no sector information. Detector coordinates
use the fourth-coordinate codes `0..2` for red, green and blue X and `3..5`
for red, green and blue Z. [Measurement annotation convention](../CATALOG.md)

Stim expands repeats and shifts at the Python input boundary. Each flattened
`error(p)` instruction becomes one native fault with its original order,
probability and tag. A separator `^` joins suggested pieces of that same
fault. Native code reduces repeated detector and observable targets modulo
two across all its pieces. The raw model retains empty and observable-only
supports, multiple faults with equal supports, and all declared rows.

The compiler groups nonempty sector components by canonical detector and
observable support together. Detector support in each group uses sector-local
indices into the complete ordered detector map. Observable support keeps the
original global observable IDs. The first raw occurrence fixes each sector
variable ID, and the forward and reverse fault maps specify `Q`. The compiler
checks `H0 = Hcss Q` and `O0 = Ocss Q` by reconstructing each raw column in
original row order. Each column of `Q` contains up to one entry per sector.

The projected prior stores `min(q, 1−q)` and a complement bit. Its XOR update
for minority probabilities `a` and `b` evaluates `a + b − 2ab` with a fused
multiply-add and XORs the complement bits. A minority mass of zero identifies
deterministic parity. The stored minority mass and sign give the log odds
even when converting a nearly certain probability to a float produces `1.0`.
Stage 1 combines the retained independent CSS source priors with the same
operation. [CSS probability and provenance contract](../ALGORITHM.md#1-raw-dem-and-css-projection)

`source_dem_sha256` hashes the input Stim serialization. The compiled model
hash also binds the observable labels, support policy and model identity
format version. The native source coordinates and associations remain
available through the inspectable compiled model.

## Restriction and lift row spaces

For a color `c`, split every source support into `R`, its detectors of the
other two colors, and `C`, its detectors of color `c`. Restriction rows are
the sector's non-`c` detectors in order. The first lift rows are its `c`
detectors in order. Each distinct nonempty eligible `R` defines one Stage 1
edge and a Stage 2 virtual row at `len(lift_detector_ids) + stage1_edge_id`.
Groups follow their first eligible source occurrence. The lift has one edge
per eligible source, with support `C` plus the virtual row for `R` when it
exists. A singleton is adjacent to the boundary. A logical-only source has
an empty lift support and retains its edge and observable identity.

`R_c` and `D_c` select the ordered non-`c` and `c` physical rows. On the
eligible source domain, the native constructor verifies the following
identities over GF(2).

```text
H1_c A_c = R_c H_sigma
H2_c P_c = [D_c H_sigma; A_c]
```

`A_c` maps each source to its restriction edge if it has one. `P_c` maps each
eligible source to its lift edge. The native reverse maps retain the source
IDs for both stages. The compact row spaces include physical rows with zero
incidence. A fired zero row remains a syndrome constraint for decoding. Lee's
matrix representation retains original row indices and appends virtual rows
at offset `m`, then omits empty restriction rows when forming its solver
input. [Pinned Lee decomposition](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/dem_utils/dem_decomp.py), [pinned Lee decoding](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/decoders/concat_matching_decoder.py)

The exact support rule is `len(R) <= 2` and `len(C) + bool(R) <= 2`.
The default `strict` policy rejects the first incompatible source with its
sector, color, source ID and endpoint counts. `lee_compatible` creates an
explicit mask per sector and color. Its excluded sources have no Stage 2
edge. The raw model, the CSS variables, their priors and the full syndrome
retain their original meaning. The Stage 1 grouping uses only eligible
sources for that color. The full physical syndrome is the input contract for
subsequent graph solves under either policy.

## Reference comparison

The source comparison ran from a disk-backed temporary directory using the
isolated `qec-decoder-sim`-based Python 3.12.16 environment, Stim 1.16.0, NumPy
2.5.5, igraph 1.0.0, the installed Phase 00 catalog wheel, and the pinned Lee
source from the commit below. The process used these environment settings.

```sh
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 \
  MPLCONFIGDIR="$PWD/matplotlib-cache" "$chromalift_python" compare.py
```

The temporary comparison script imported the pristine Lee `src` directory
and used the existing `color_code_so` environment for its auxiliary imports.
It loaded each named catalog point offline and built the Lee facade with
the following explicit settings. The strict raw DEM used `decompose_errors`,
`approximate_disjoint_errors` and `allow_gauge_detectors` all set to `False`.

```python
reference = ColorCode(
    d=d, d2=d, rounds=d, circuit_type="tri", cnot_schedule="tri_optimal",
    superdense_circuit=False, temp_bdry_type=basis,
    noise_model=NoiseModel.uniform_circuit_noise(0.001),
    perfect_init_final=False, perfect_logical_initialization=False,
    perfect_logical_measurement=False, perfect_first_syndrome_extraction=False,
    exclude_non_essential_pauli_detectors=False, cultivation_circuit=None,
    comparative_decoding=False, _generate_dem=False, _decompose_dem=False,
)
lee_css = separate_depolarizing_errors(reference.circuit).detector_error_model(
    flatten_loops=True,
)
```

The script independently grouped the raw DEM by sector-specific detector and
observable support using the parity product with `log1p` and `expm1`.
Comparison against `lee_css` used canonical support keys, with exact support
equality and a maximum absolute prior difference of `1.3877787807814457e-17`.
The raw mechanism counts and the individually projected supports are distinct
model dimensions. The table gives the observed counts at `rounds=d`,
`p=0.001` with zero excluded CSS sources in every color and sector.

| Distance | Memory | Raw faults | X detectors | Z detectors | X variables | Z variables |
|---:|:---:|---:|---:|---:|---:|---:|
| 3 | X | 273 | 12 | 6 | 59 | 22 |
| 3 | Z | 277 | 6 | 12 | 22 | 59 |
| 5 | X | 2,142 | 54 | 36 | 329 | 221 |
| 5 | Z | 2,146 | 36 | 54 | 220 | 329 |
| 7 | X | 7,576 | 144 | 108 | 973 | 758 |
| 7 | Z | 7,584 | 108 | 144 | 756 | 973 |

The script also gave the independently projected CSS model to pinned
`DemDecomp(org_dem=css_stim, color=..., remove_non_edge_like_errors=False)`
for red, green and blue. It checked every Stage 1 restricted support and
source group and every Stage 2 source ID, row and observable support against
the equations above. Across both sectors, each memory basis produced Stage 1
edge counts of `(30, 30, 30)`, `(217, 216, 218)` and `(694, 704, 696)` for
distances 3, 5 and 7 respectively, in red, green and blue order. The maximum
absolute differences from the independently evaluated priors were
`1.2836953722228372e-16` for Stage 1 and `2.7755575615628914e-17` for Stage 2.
The command exited zero. Its conclusions apply to these circuit settings and
support, prior and incidence checks.
[Pinned Lee source](https://github.com/seokhyung-lee/color-code-stim/tree/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d), [circuit-level X/Z separation](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/stim_utils.py#L299)

The exploratory Clorco uniform-noise checks used distances 3 and 5, X and Z
memory, `rounds=d` and `p=0.001`. Middle-out met the strict support rule in
all four points. Superdense had incompatible CSS sources in all four points.
The eligible-domain masks for superdense are shown in red, green and blue
order.

| Distance | Memory | Excluded X sources | Excluded Z sources |
|---:|:---:|:---:|:---:|
| 3 | X | 6, 9, 3 | 2, 2, 2 |
| 3 | Z | 2, 3, 1 | 6, 6, 6 |
| 5 | X | 50, 55, 35 | 38, 38, 38 |
| 5 | Z | 30, 33, 21 | 50, 50, 50 |
