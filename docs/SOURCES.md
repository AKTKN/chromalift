# Source inventory and licensing

ChromaLift records source revisions independently of the package version.
Source, binary and recipe pins serve distinct purposes in the reproducible
build and benchmark. [Third-party notices](../THIRD_PARTY_NOTICES.md), [Phase 00 evidence](evidence/phase-00.md).

## Embedded solver and build inputs

- **PyMatching Sparse Blossom** uses the official `v2.4.0` release at
  `6f63b2b9474ba0fa7e511fe52bffdce858a06984`. The private C++20 build uses a
  pinned Apache-2.0 core subset with a ChromaLift patch to widen wrapped
  radii. The source manifests identify the exact upstream and bundled bytes.
  [Pinned upstream source](https://github.com/oscarhiggott/PyMatching/tree/6f63b2b9474ba0fa7e511fe52bffdce858a06984), [embedded source manifests](../third_party/pymatching/README.md), [Sparse Blossom paper](https://doi.org/10.22331/q-2025-01-20-1600).
- **pybind11** binds the Python extension using `v3.1.0`, commit
  `97bf890db679505a14dfe547a5e77bb2bd05dc90`. The header library is a build
  dependency. The distributed binary carries its BSD-3-Clause notice and
  the Apache-2.0 with LLVM exception terms for its `function_ref` template.
  [Pinned upstream source](https://github.com/pybind/pybind11/tree/97bf890db679505a14dfe547a5e77bb2bd05dc90), [third-party notices](../THIRD_PARTY_NOTICES.md).

## Circuit and simulator integration

- **Lee color-code-stim** at `0eb35935c1e5ff30ba3db9def30a9d35bca2f16d` is
  the MIT-licensed source of the tri-optimal circuit. The catalog uses the
  Tanner graph, circuit and uniform-noise builders from this revision.
  [Pinned facade](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/color_code.py), [upstream license](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/LICENSE), [concatenated matching and circuit paper](https://doi.org/10.22331/q-2025-01-27-1609).
- **Lee's color decomposition** supplies the restriction and lift reference
  for Phase 02. Its circuit-level X/Z separation and ChromaLift's raw-DEM
  projection yielded equal canonical supports in the six documented
  tri-optimal points. [Decomposition source](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/dem_utils/dem_decomp.py), [reference probability aggregation](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/stim_symbolic.py), [projection decision](decisions/0003-dem-projection.md).
- **Lee's ordinary concatenated decoder** at the same `0eb3593` pin runs
  Stage 1 and Stage 2 on the full-shot CSS graph for each color. Its selector
  returns a single winning color for both sectors at the weight reported by
  stock PyMatching. The independent reproduction runner uses the official
  PyPI `color-code-stim==1.1.1` and stock `pymatching==2.4.0`. The
  upstream `v1.1.1` tag points to `0eb3593`. All 22 Python source files in
  the tested release wheel matched the archived tag's Python files byte
  for byte. [Official Lee distribution](https://pypi.org/project/color-code-stim/1.1.1/) · [Pinned concatenated decoder](https://github.com/seokhyung-lee/color-code-stim/blob/0eb35935c1e5ff30ba3db9def30a9d35bca2f16d/src/color_code_stim/decoders/concat_matching_decoder.py) · [Baseline selection decision](decisions/0004-baseline-selection.md)
- **qec-benchmark-catalog** `21c784829d33a489a3ee350652865293ab7d5b14`
  provides `color/666/color-code-stim-tri-optimal` with canonical detector
  annotations and strict raw DEM validation. [Catalog change](https://github.com/AKTKN/qec-benchmark-catalog/commit/21c784829d33a489a3ee350652865293ab7d5b14).
- **qec-decoder-sim** `49453a4720eb311b76c665827cdf42bbd76dac6d` recognizes
  the pinned catalog recipe and its detector-coordinate convention in a full
  detector view. [Simulator change](https://github.com/AKTKN/qec-decoder-sim/commit/49453a4720eb311b76c665827cdf42bbd76dac6d), [protocol 2 context](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/src/qec_decoder_sim/decoder_api/_context.py), [platform contracts](https://github.com/AKTKN/qec-decoder-sim/blob/49453a4720eb311b76c665827cdf42bbd76dac6d/docs/development/platform_integration/contracts.md).
- **Chromobius** defines the fourth detector coordinate as red, green or
  blue X for `0..2`, red, green or blue Z for `3..5`, and ignored for `-1`.
  Decoder applicability also depends on the DEM's error supports and
  excitation structure. [Chromobius API reference](https://github.com/quantumlib/chromobius/blob/main/doc/chromobius_api_reference.md).
- **Stim 1.16.0** supplies circuit and DEM semantics for the Phase 00 paired
  validation. [Stim source](https://github.com/quantumlib/Stim), [Phase 00 evidence](evidence/phase-00.md).

## Read-only research references

- **color_code_softoutput** at `1e88fc4633beb8e2741e8a16cd3554ed5a106732`
  documents independent per-edge, color, shot and member Stage 1
  perturbations, fixed Stage 2 weights, and topology reuse. The older
  common-CSS-DEM perturbation prompt describes a separate sampling law.
  [Native perturbation report](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/notes/support/native_stage1_perturbation_20260929/report.md), [reference configuration](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/configs/native_stage1_perturbation_comparison.yaml), [older perturbation prompt](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/prompts/03_xz_dem_perturbation_ensemble.md), [cross-color relift prompt](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/prompts/02_cross_color_relifting.md).
- **The AKTKN color-code-stim reference fork** at
  `7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7` contains `GlobalDemProjection`,
  which groups each sector's support and retains global source IDs. It
  provides reference behavior for raw-to-CSS mapping. Its optional BP
  negative-log transform belongs to that research workflow. [Pinned projection source](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/dem_utils/global_dem.py).
- **Historical adaptive relift** in the same MIT-licensed fork was
  introduced at `0b24677a1e1293e9f7a0fcc3c7203faf515f3e05`. It supplies
  the GF(2) projection, Stage 2 source alignment and shot-local cache
  reference for relifting from the original three baseline supports.
  ChromaLift uses those identities with iterative native beam expansion.
  [Pinned relift source](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/cross_color_relifting.py), [Stage 2 alignment source](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/color_correlated_decoding.py#L107-L173), [license](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/LICENSE), [cross-color relift decision](decisions/0006-cross-color-relift.md).
- **Historical prior reweighting** in that fork includes single-guide
  source conditioning at `57a61556c3f555a045eeadf4bcc200e36219abb7`,
  conditioning the selected X/Z DEM sources at `7a1eff063eaf39196399ce5e9a79824b43bd29b8`,
  and the Stage 1 power-guide rule at `7eef18bc`. ChromaLift derives its
  parity marginals from the raw incidence groups and the complete opposite
  CSS support. [Historical guide rules and conditional derivation](decisions/0007-conditional-priors.md).
- **AKTKN/PyMatching** at `ed05dab890fd498fb3461dbde037edac9b130efa` is
  the Apache-2.0 research fork checkout. ChromaLift adapts the Stage 1
  seed and weight law from `40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5`
  in its own search code. `0f143d6f9bb2683de5e8872fd6586f56065d0d22`
  defines the fork's optional BP probability-clipping scheme. The optional
  historical probe records the actual import and module digest separately
  from the embedded solver pin. [Reference perturbation](https://github.com/AKTKN/PyMatching/commit/40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5), [BP clipping](https://github.com/AKTKN/PyMatching/commit/0f143d6f9bb2683de5e8872fd6586f56065d0d22), [fork license](https://github.com/AKTKN/PyMatching/blob/40ef9296f1d73aa4d629460bdc80bcf57bb1f7b5/LICENSE), [perturbation decision](decisions/0005-stage1-perturbation.md).

## Recording a source update

Record the exact upstream commit, license, input paths, file hashes and build
flags. Retain applicable upstream copyright headers, attribution and notices
in source and binary distributions. Mark modified Apache-2.0 files and
record the corresponding patch origin and digest. Rebuild from pinned local
inputs and verify installed-wheel coexistence with standard PyMatching and
Chromobius. [Agent workflow](AGENT_WORKFLOW.md).
