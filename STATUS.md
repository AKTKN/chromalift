# Implementation status

The catalog prerequisite passed and both sibling feature branches were verified on GitHub. The standalone matching foundation has passed its native and installed-wheel tests.

Status values: `NOT_STARTED`, `IN_PROGRESS`, `TEST_FAILED`, `TESTED_COMMIT_READY`, `COMMITTED_PUSH_PENDING`, `BLOCKED`, `VERIFIED_PUSHED` (use `VERIFIED_PUSHED` only after remote verification, which is recorded in the next durable receipt; see workflow).

| Phase | Deliverable | State | Evidence |
|---|---|---|---|
| 00 | Catalog tri-optimal / Chromobius notation | VERIFIED_PUSHED | [Phase 00 evidence](docs/evidence/phase-00.md) |
| 01 | Standalone build and native matching backend | TESTED_COMMIT_READY | [Phase 01 evidence](docs/evidence/phase-01.md) |
| 02 | Native DEM, CSS projection and color decomposition | NOT_STARTED | - |
| 03 | Native baseline concatenated matching | NOT_STARTED | - |
| 04 | Native Stage 1 perturbation | NOT_STARTED | - |
| 05 | Cross-color relift and beam search | NOT_STARTED | - |
| 06 | Conditional prior and correlated candidates | NOT_STARTED | - |
| 07 | Global fault scorer and full search policy | NOT_STARTED | - |
| 08 | Simulator adapter and paired integration | NOT_STARTED | - |
| 09 | Profiling, regression, release readiness | NOT_STARTED | - |

## Workspace / dependency inventory

The standalone workspace is `chromalift/` alongside `qec-benchmark-catalog/`, `qec-decoder-sim/` and the reference `color_code_softoutput/`. Tests use an isolated environment based on Conda `qec-decoder-sim`. The Phase 00 evidence records base revisions, original worktree status, the pinned Lee source and MIT license, dependency versions, and build and test commands.

## Phase receipts

On 2026-12-04 at 18:28 JST, `git ls-remote --exit-code origin refs/heads/codex/chromalift-bootstrap` returned these verified commits.

| Repository | Branch | Remote commit |
|---|---|---|
| qec-benchmark-catalog | `codex/chromalift-bootstrap` | [`21c784829d33a489a3ee350652865293ab7d5b14`](https://github.com/AKTKN/qec-benchmark-catalog/commit/21c784829d33a489a3ee350652865293ab7d5b14) |
| qec-decoder-sim | `codex/chromalift-bootstrap` | [`49453a4720eb311b76c665827cdf42bbd76dac6d`](https://github.com/AKTKN/qec-decoder-sim/commit/49453a4720eb311b76c665827cdf42bbd76dac6d) |

The initial ChromaLift scaffold was verified on public `main` at 18:29 JST. [Public bootstrap commit](https://github.com/AKTKN/chromalift/commit/84dd7132a2f251e11707c22db85fa1039a8c820a)

## Blockers / deviations

The simulator authority rule was required to make the Lee recipe usable in the full color-coordinate view. The public bootstrap push precedes Phase 01 per the user's publication order. [Catalog decision](docs/decisions/0001-catalog-color-authority.md)
