# Requirements and design authority

## Confirmed requirements

The user selected the name **chromalift** and approved the current decoder parameters. Implement an independent decoder package whose entire production decoding algorithm is native C++, integrated directly with PyMatching internals. Retain licenses and source provenance. Use Chromobius detector basis/color annotations, aligned with the catalog and `qec-decoder-sim`. Before decoder implementation, add Lee's `tri_optimal` circuit to `qec-benchmark-catalog` with that convention. Use `color_code_softoutput` as a read-only reference; do not make it a runtime dependency. Keep the decoder modular for a later logical-class weight-gap-driven time/budget optimization; do not implement gaps now.

Use the common parent workspace in VS Code/Codex. Parent coordinates actual child agents for investigation, implementation, independent unit/regression tests and documentation; after tests, parent commits and pushes each phase, then autonomously advances. Preserve each repository's existing responsibilities.

## Approved initial scientific parameters

| Parameter | Type / bounds | Default | Semantics |
|---|---|---:|---|
| `ensemble_size` | integer >= 1 | 12 | M members **including member 0**, per sector and color |
| `perturbation_alpha` | finite float in [0,1] | 1.0 | strength of native Stage 1 probability perturbation |
| `perturbation_seed` | uint64 | 0 | requested RNG seed |
| `beam_width` | integer >= 1 | 32 | max retained distinct corrections per sector, or paired candidates in the joint beam |
| `relift_depth` | integer >= 0 | 2 | K cross-color expansion layers per initial sector |
| `correlation_rounds` | integer >= 0 | 1 | R complete directional sweeps Z given X, then X given Z |
| `correlation_beam_width` | integer >= 1 | 4 | B_c maximum distinct opposite-sector conditioning hypotheses per direction; use at most available contexts |
| `conditional_relift_depth` | integer >= 0 | 2 | K_c relift layers within a fixed conditional weight context |
| `final_score` | enum | `global_fault_mwe` | rank by reconstructed original raw-fault log-odds; not a posterior-class mass |
| `early_stopping` | bool | true | stop a relift expansion at unchanged beam/no new expandable state; stop a full correlation sweep only at unchanged joint beam with no new context/state |

Validate inputs; reject Boolean-as-integer, nonfinite strength, unknown enum, overflow and conflicting options. No hidden scientific parameter changes. The default values other than M and alpha are proposed initial values, not claimed optimized. Resolve `B_c > B` by taking at most B retained distinct contexts, not rejecting valid ablations. Set M=1, K=0, R=0 for baseline candidate generation. `alpha=0` must yield equivalent candidates to the unperturbed member, irrespective of M. `R=0` ignores K_c and B_c. Record actual resolved configuration.

Ablations can use the same implementation: baseline (1,0,0,0), perturbation (12,0,0,0), relift (1,2,0,0), ensemble relift (12,2,0,0), correlation (1,0,1,0), full (12,2,1,2), with tuples (M,K,R,K_c). During full-policy comparisons, distinguish legacy CSS-weight selection from global-score selection: global reconstruction can change predictions even with M=1,K=R=0. Keep a named, explicitly identified reference/ablation mode for original CSS scoring and Lee baseline reproduction. Do not mislabel a globally rescored baseline as the upstream decoder. Bounded submode selection is permitted for reproducibility; no unsupported public flags.

## Design decisions supplied by this handoff (subject to local verification)

- C++17 or newer per pinned dependencies, CMake, pybind11, scikit-build-core. Own extension `_chromalift`, Python is input/configuration/bindings/integration only. Exact version pins are established during phases, not guessed now.
- Native perturbation is on decomposed Stage 1 edge priors independently per color, sector, shot and member; member 0 unperturbed; Stage 2 fixed to the current original or conditional context. See existing native implementation versus older common-DEM perturbation in `docs/SOURCES.md`.
- Initial support: triangular CSS 6.6.6 memory circuits with validated metadata and graph-structured projection; begin with tri-optimal, then catalog superdense/middle-out when supported. General arbitrary QLDPC, Y-basis annotations, unverified hyperedges, or arbitrary observable-only ambiguities are not automatically supported. Reject or explicitly characterize unsupported models.
- Strict raw-fault provenance (`merge_policy=none` for the simulator). Any Lee-reference removal/filtering compatibility mode is explicit and audited, not default hidden loss.
- Use dedicated branches in the existing repositories. Publish the standalone scaffold and Phase 00 receipts on the public ChromaLift repository before Phase 01. Apply the authorized Apache-2.0 license to new code and retain all upstream licenses.

## Non-goals

No soft-output, logical gap, comparative/forced decoding, swim distance, post-selection, adaptive gap-based budget selection, BP/OSD/Tesseract in the production algorithm, circuit generation inside ChromaLift, large-scale campaign execution, or claims of optimal LER. No real benchmark has been run by this scaffold. Future algorithm choices must be assessed using the controlled comparison infrastructure, not inferred from this specification.
