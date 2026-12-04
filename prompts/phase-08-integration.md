# Phase 08 — qec-decoder-sim integration and paired execution

**Parent:** Require Phase 07 gate and actual catalog commit from Phase 00. Read docs/INTEGRATION.md, docs/CATALOG.md, docs/VALIDATION.md and local simulator instructions. Integrate via current external decoder protocol; avoid sibling code changes when possible.

## Delegate

- Researcher: inspect current `PreparedView`, raw `DemMatrixModel`, detector metadata/labels, external factory registration, `DecoderDescriptorV2`, `DecodeContext`, resolver, resource estimates, RNG identity, correction weight artifacts, metadata roles, campaign/paired/worker/resume and PBS-generation APIs. Confirm full-view literal (observed `full`), actual factory signatures and test fixtures. If integration requires simulator change, report minimal contract gap before writing.
- Implementer: optional `chromalift.integrations.qec_decoder_sim:create_decoder` adapter, exact parameter/descriptor/model validation, raw full view, observable metadata, native batch dispatch with explicit IDs, typed diagnostics and failures, resource/fingerprint identity. Keep base package independent. Optional Sinter integration only if actual protocol and reproducibility constraints fit without delaying core. If a necessary minimal sibling patch is approved by parent, assign separate owner and test, branch and receipt.
- Independent tester: instantiate actual external factory using normalized catalog recipe and raw unmerged full view, same detector rows/shot IDs as standalone. Test predictions/counters equality, split/reorder/worker/resume invariance, seed identities, empty and malformed input, resource caps, unsupported view/metadata, output dimensions and typed artifacts. Run paired small campaigns across ablations with actual evaluator truth isolated, standard comparator import coexistence, PBS script-generation or local dry run only. Run existing simulator tests if touched.
- Docs/review: actual install and integration examples/config, pinned catalog/simulator SHA, metadata schema/roles, RNG policy, benchmark output paths, unsupported cases and exact observed tests. No guessed CLI syntax or unverified claims.

## Gate

Actual simulator protocol compiles and evaluates native decoder from normalized tri-optimal catalog with correct raw model and both detector sectors. Adapter matches standalone for identical inputs and IDs; paired sample identity and resume behavior verified, provenance, metadata and resource checks valid. Existing evaluators/standard packages unaffected. Parent commits/pushes ChromaLift; if minimal simulator branch changes are essential publish them in dependency order, verify all remote SHAs. No PBS jobs, no data upload, no soft-output.
