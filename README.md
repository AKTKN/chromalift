# ChromaLift

ChromaLift is a native C++ decoder for triangular CSS color codes with a Python interface for color-annotated Stim detector error models. It searches concatenated matching candidates with Stage 1 perturbations, cross-color relift and conditional X/Z decoding. The default policy ranks paired corrections in the original DEM fault domain using a private sparse-blossom backend. [Implementation status](STATUS.md) · [Phase plan](PLANS.md)

The catalog supplies the Lee tri-optimal circuit with Chromobius detector basis and color coordinates. The compiler retains raw fault provenance and uses an explicit X or Z label for each observable. [Catalog evidence](docs/evidence/phase-00.md) · [Model support and row maps](docs/decisions/0003-dem-projection.md)

## Decode detector samples

Pass a raw annotated DEM and a two-dimensional boolean or binary integer array in its detector order. Provide the measurement basis for each observable in its original order. This example uses one Z-memory observable.

```python
from chromalift import Decoder

decoder = Decoder.from_dem(dem, observable_bases=("Z",))
predictions = decoder.decode_batch(detector_samples, shot_ids=global_shot_ids)
```

`decode_batch` returns a boolean array in original observable order. Keep the same nonnegative `shot_ids` for rows when splitting, reordering or resuming a batch. Omitted IDs start at zero in each call. The original detector and observable dimensions are preserved, including an empty batch. [Perturbation law and replay](docs/decisions/0005-stage1-perturbation.md)

The default `global_fault_mwe` mode uses 12 ensemble members, `perturbation_alpha=1.0`, `perturbation_seed=0`, `beam_width=32`, and `relift_depth=2`. It runs one correlation sweep with `correlation_beam_width=4` and `conditional_relift_depth=2`, with `early_stopping=True`. The solver minimizes a quantized raw log-odds objective for each retained CSS pair and ranks the returned corrections by their recomputed raw log-odds score. [Joint search, scoring and diagnostics](docs/decisions/0008-joint-search.md)

If the initial beam contains no pair with a valid raw fault reconstruction, `decode_batch` raises `NoFeasiblePairError`, a subclass of `ValueError`. Its message includes the batch row and shot ID.

## CSS baseline selection

The ordinary CSS baseline uses `color_selection="independent"` by default. It selects X and Z corrections independently under the original CSS priors.

```python
baseline = Decoder.from_dem(
    dem,
    observable_bases=("Z",),
    final_score="css_base",
    ensemble_size=1,
    relift_depth=0,
    correlation_rounds=0,
)
```

An omitted `correlation_rounds` resolves to zero for `css_base`. Positive rounds require `global_fault_mwe`. The ensemble and initial relift defaults are shared between the modes. Use `global_fault_mwe` with `ensemble_size=1`, `relift_depth=0` and `correlation_rounds=0` to isolate global rescoring of the baseline candidates. [Baseline selection and reference comparison](docs/decisions/0004-baseline-selection.md)

The independent mode reports `chromalift-joint/1` or `chromalift-css/1` as its `search_policy`, and `pm24-log-odds/fixed-zero/1` as its `weight_convention`. Record the model hash, resolved configuration, and shot IDs for reproducible runs. [Relift cache scope](docs/decisions/0006-cross-color-relift.md) · [Conditional prior domain](docs/decisions/0007-conditional-priors.md)

For the Lee reproduction, set `color_selection="lee_shared"` on the baseline above. It requires one ensemble member, zero relift depth, zero correlation rounds and representable CSS priors between zero and one half. It chooses a common color for X and Z using each color's full-graph, rescaled Stage 2 matching weight. Exact score ties use red, green, blue order. The reported `css_base` correction cost sums original-prior log odds. The shared mode reports `chromalift-lee-shared/1` as its `search_policy` and `pymatching-2.4.0-full-color-stage2-log-odds/1` as its `selection_weight_convention`. The detailed trace records the chosen color and per-color selection weights. [Stage 2 convention, matched-input oracle and tie audit](docs/decisions/0004-baseline-selection.md)

## Lee reference reproduction

Install the optional tools from this checkout. The reference command runs Lee's official cMWPM on independently generated circuits. Generate the YAML and run the A0 dataset using the catalog and simulator setup in the reproduction guide before comparing counts.

```sh
python -m pip install '.[reproduction]'
chromalift-lee-reference --config lee_reference.yaml --output lee_counts.csv
qec-benchmark summarize a0_dataset --decoder chromalift_a0_lee_shared --output a0_counts.csv
chromalift-compare-reference --reference lee_counts.csv --simulator a0_counts.csv --output comparison.csv
```

The reproduction guide includes the pinned campaign setup, generator, PBS templates and X/Z per-round aggregate. It also describes the scope of the local Monte Carlo pilot. [Reproduction guide](reproduction/lee_cmwpm/README.md)

## Simulator and verification

The optional protocol 2 adapter runs the same native decoder in `qec-decoder-sim`. The integration guide covers offline preparation, raw and CSS score artifacts, paired runs, local resume, and PBS script generation. [Simulator guide](docs/INTEGRATION.md)

The release check records the supported Lee and Clorco circuit cases, exact before-and-after output checks, and timing on the tested Linux build. The paired rows and commands are reproducible from the installed catalog and simulator revisions. [Release and profiling evidence](docs/evidence/phase-09.md)

## Development

Build with Python 3.11 or newer, CMake 3.18 or newer, and a C++20 compiler.

```sh
python -m pip install .
python -c 'import chromalift; print(chromalift.__version__)'
```

Run the native oracle tests with CMake and the Python binding tests against the installed wheel. The coexistence tests use PyMatching 2.4.0, Chromobius 1.1.1 and Stim 1.16.0.

```sh
cmake -S . -B build/native -DCHROMALIFT_BUILD_PYTHON=OFF -DCHROMALIFT_BUILD_TESTS=ON
cmake --build build/native --parallel 4
ctest --test-dir build/native --output-on-failure
python -m pytest tests/python
```

Build a local source distribution or wheel with `python -m build`. To
exercise the installed extension, install the resulting wheel into a
separate environment and run pytest from outside the checkout. Catalog
and simulator integration tests use the versions in the source inventory.
[Source inventory](docs/SOURCES.md)

See the design and contribution references for decoder development. [Repository instructions](AGENTS.md) · [Requirements](docs/REQUIREMENTS.md) · [Algorithm](docs/ALGORITHM.md) · [Architecture](docs/ARCHITECTURE.md) · [Simulator integration](docs/INTEGRATION.md) · [Validation](docs/VALIDATION.md)

ChromaLift's code uses Apache-2.0. The source distribution includes the pinned sparse-blossom sources, and the wheel includes the native extension and license notices. [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
