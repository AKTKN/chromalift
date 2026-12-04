# ChromaLift

ChromaLift is a native C++ decoder for triangular CSS color codes with a Python interface for color-annotated Stim detector error models. The `css_base` mode runs ordinary three-color concatenated matching with a private sparse-blossom backend. [Implementation status](STATUS.md) · [Phase plan](PLANS.md)

The planned decoder searches concatenated matching candidates with Stage 1 perturbations, cross-color relifting and conditional X/Z decoding. It ranks candidates in the original DEM fault domain.

The catalog supplies the Lee tri-optimal circuit with Chromobius detector basis and color coordinates. The compiler retains raw fault provenance and uses an explicit X or Z label for each observable. [Catalog evidence](docs/evidence/phase-00.md) · [Model support and row maps](docs/decisions/0003-dem-projection.md)

## Decode detector samples

Pass a raw annotated DEM and a two-dimensional boolean or binary integer array in its detector order. Provide the measurement basis for each observable in its original order. This example uses one Z-memory observable.

```python
from chromalift import Decoder

decoder = Decoder.from_dem(dem, observable_bases=("Z",), final_score="css_base")
predictions = decoder.decode_batch(detector_samples)
```

Predictions are boolean rows in original observable order. The baseline selects a CSS correction independently in each basis and verifies the full syndrome before returning its prediction. [Baseline selection and reference comparison](docs/decisions/0004-baseline-selection.md)

Set `ensemble_size=12`, `perturbation_alpha=1.0` and `perturbation_seed=0` on `from_dem` to generate candidates with Stage 1 perturbation. Pass the same per-row `shot_ids` to `decode_batch` when splitting or reordering the data. Stage 2 and `css_base` selection use the original priors. [Perturbation law and replay](docs/decisions/0005-stage1-perturbation.md)

Set `relift_depth=2` and `beam_width=32` to retain and iteratively relift distinct CSS corrections across colors. By default the search can stop when a complete layer leaves the retained supports unchanged. [Relift policy and cache scope](docs/decisions/0006-cross-color-relift.md)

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

See the design and contribution references for decoder development. [Repository instructions](AGENTS.md) · [Requirements](docs/REQUIREMENTS.md) · [Algorithm](docs/ALGORITHM.md) · [Architecture](docs/ARCHITECTURE.md) · [Simulator integration](docs/INTEGRATION.md) · [Validation](docs/VALIDATION.md)

ChromaLift's code uses Apache-2.0. The source distribution includes the pinned sparse-blossom sources, and the wheel includes the native extension and license notices. [License](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
