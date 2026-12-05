# Implementation status

All ten phases are verified on GitHub. The native decoder, simulator adapter, paired benchmark results and release verification are available from this repository.

Status values: `NOT_STARTED`, `IN_PROGRESS`, `TEST_FAILED`, `TESTED_COMMIT_READY`, `COMMITTED_PUSH_PENDING`, `BLOCKED`, `VERIFIED_PUSHED` (use `VERIFIED_PUSHED` only after remote verification, which is recorded in the next durable receipt; see workflow).

| Phase | Deliverable | State | Evidence |
|---|---|---|---|
| 00 | Catalog tri-optimal / Chromobius notation | VERIFIED_PUSHED | [Phase 00 evidence](docs/evidence/phase-00.md) |
| 01 | Standalone build and native matching backend | VERIFIED_PUSHED | [Phase 01 evidence](docs/evidence/phase-01.md) |
| 02 | Native DEM, CSS projection and color decomposition | VERIFIED_PUSHED | [Phase 02 evidence](docs/evidence/phase-02.md) |
| 03 | Native baseline concatenated matching | VERIFIED_PUSHED | [Phase 03 evidence](docs/evidence/phase-03.md) |
| 04 | Native Stage 1 perturbation | VERIFIED_PUSHED | [Phase 04 evidence](docs/evidence/phase-04.md) |
| 05 | Cross-color relift and beam search | VERIFIED_PUSHED | [Phase 05 evidence](docs/evidence/phase-05.md) |
| 06 | Conditional prior and correlated candidates | VERIFIED_PUSHED | [Phase 06 evidence](docs/evidence/phase-06.md) |
| 07 | Global fault scorer and full search policy | VERIFIED_PUSHED | [Phase 07 evidence](docs/evidence/phase-07.md) |
| 08 | Simulator adapter and paired integration | VERIFIED_PUSHED | [Phase 08 evidence](docs/evidence/phase-08.md) |
| 09 | Profiling, regression, release readiness | VERIFIED_PUSHED | [Phase 09 evidence](docs/evidence/phase-09.md) |

## Lee shared-color reproduction

The native Lee baseline, independent reference command, offline comparison
and editable PBS templates passed the matched-input oracle and local
fixed-shot pilots. Production grid execution is pending on the user's
cluster. [Verification evidence](docs/evidence/lee-reproduction.md) · [Reproduction guide](reproduction/lee_cmwpm/README.md)

## ChromaLift subthreshold campaigns

Four parameter sweeps and four ablations cover 2,190 unique decoder cases
under the Lee tri-optimal circuit recipe. Local validation covers the full
case grid, native decoder smoke tests, checkpoint continuation and resource
planning. Compute-node preflight and production execution are pending.
[Campaign guide](benchmarks/README.md) · [Validation](benchmarks/VALIDATION.md)

## Workspace / dependency inventory

The standalone workspace is `chromalift/` alongside `qec-benchmark-catalog/`, `qec-decoder-sim/` and the reference `color_code_softoutput/`. Tests use an isolated environment based on Conda `qec-decoder-sim`. The Phase 00 evidence records base revisions, original worktree status, the pinned Lee source and MIT license, dependency versions, and build and test commands.

## Phase receipts

On 2026-12-04 at 18:28 JST, `git ls-remote --exit-code origin refs/heads/codex/chromalift-bootstrap` returned these verified commits.

| Repository | Branch | Remote commit |
|---|---|---|
| qec-benchmark-catalog | `codex/chromalift-bootstrap` | [`21c784829d33a489a3ee350652865293ab7d5b14`](https://github.com/AKTKN/qec-benchmark-catalog/commit/21c784829d33a489a3ee350652865293ab7d5b14) |
| qec-decoder-sim | `codex/chromalift-bootstrap` | [`49453a4720eb311b76c665827cdf42bbd76dac6d`](https://github.com/AKTKN/qec-decoder-sim/commit/49453a4720eb311b76c665827cdf42bbd76dac6d) |

The initial ChromaLift scaffold was verified on public `main` at 18:29 JST. [Public bootstrap commit](https://github.com/AKTKN/chromalift/commit/84dd7132a2f251e11707c22db85fa1039a8c820a)

Phase 01 was verified on public `main` at 18:40 JST on 2026-12-04. [Native matching foundation commit](https://github.com/AKTKN/chromalift/commit/51f5307922a4b443831d75315276912abbe0d6b9)

Phase 02 was verified on public `main` at 18:48 JST on 2026-12-04. [Native DEM compiler commit](https://github.com/AKTKN/chromalift/commit/26164df92ee0c9eea8c6554c233ed4f7ee0cbf93)

Phase 03 was verified on public `main` at 18:55 JST on 2026-12-04. [Native baseline commit](https://github.com/AKTKN/chromalift/commit/da29d6580bd81389284d8a6797754a1f7603a14d)

Phase 04 was verified on public `main` at 19:03 JST on 2026-12-04. [Stage 1 perturbation commit](https://github.com/AKTKN/chromalift/commit/e8657318a33d2f4580935a89a75bc8be0487196f)

Phase 05 was verified on public `main` at 19:09 JST on 2026-12-04. [Cross-color relift commit](https://github.com/AKTKN/chromalift/commit/d7db97a5410dfe12d9a786b6feabed05e5c7956d)

Phase 06 was verified on public `main` at 19:16 JST on 2026-12-04. [Conditional prior commit](https://github.com/AKTKN/chromalift/commit/d5898f41d24ed8749722152e5c8c16209bcdc001)

Phase 07 was verified on public `main` at 19:24 JST on 2026-12-04. [Joint raw score commit](https://github.com/AKTKN/chromalift/commit/209cc1599e5f2d9a733a37b734981a652bfd5d1f)

Phase 08 was verified on public `main` at 19:34 JST on 2026-12-04. [Simulator adapter commit](https://github.com/AKTKN/chromalift/commit/d1857dc4b71829d75aa277f52c16f9e7b9c7498f)

Phase 09 was verified on public `main` at 19:44 JST on 2026-12-04. [Optimized implementation and release evidence commit](https://github.com/AKTKN/chromalift/commit/45688c7af964aea7e00a51ae29d9605624d5671a)

## Blockers / deviations

The simulator authority rule was required to make the Lee recipe usable in the full color-coordinate view. The public bootstrap push precedes Phase 01 per the user's publication order. [Catalog decision](docs/decisions/0001-catalog-color-authority.md)

## Direct PBS Apptainer migration

The sweep, ablation, Tesseract and Lee reproduction templates use the shared
Apptainer environment and explicit allocation-matched runtime profiles. The
scientific settings, prepared identities and durable results are preserved.

The isolated wheel built from the integration staged tree passed 177 local
Python and Lee integration tests. Six optional pinned-checkout checks
skipped because the source checkout was not supplied to that test run.
The deployed cluster files matched the migration manifest. The active Conda
job retains its historical script and runtime. See the
[campaign guide](benchmarks/README.md) and
[Lee reproduction guide](reproduction/lee_cmwpm/README.md).
