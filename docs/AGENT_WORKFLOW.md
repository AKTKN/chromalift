# Parent-led Codex multi-agent execution

## Authority and workspace

The main Codex session runs from the common parent of the repositories. At preflight, discover the exact local paths by inspecting Git roots and remotes. Record actual submodules and forks, base SHAs, branch, status and license. Resolve GitHub identity and push targets using existing tooling. Read applicable AGENTS.md and contribution files, including nested instructions for touched files. The parent owns external writes and phase changes. Follow the user's publication authorization for the standalone repository and use dedicated branches for changes in existing repositories.

Before Phase 00, ensure actual subagents can run and can read relevant local sources. The role templates are instructions to pass to subagents, not automatically registered profiles. Use the installed Codex version's real spawn/message/wait facilities; do not invent tool names/config keys or misuse Responses API settings in the IDE. Recommended maximum active children is 4, with parent as sole coordinator; use fewer if environment limits. Do not spawn nested agents without need. If actual subagents are unavailable or cannot access the workspace, stop and report how to enable them using the installed version's official documentation; do not fabricate delegation.

## Per-phase lifecycle

1. **Preflight** (parent): identify earliest incomplete phase, verify prior remote refs and receipts, all touched working trees, available time/CPU/memory, actual dependency versions, and applicable instructions. If pre-existing changes in relevant files conflict, preserve them and stop or isolate a clean authorized worktree/branch without touching the original. Do not assume a dirty repo belongs to this task. Establish a baseline of existing test failures and required checks. Save base SHA(s) and phase scope. For a new directory, the scaffold is expected untracked; do not initialize or commit it as a decoder project before Phase 00 gate.
2. **Research** (read-only child): identify source code, reference algorithms and exact behavior, license and dependency implications, compatible APIs, relevant tests, risks. Return a concise report with file paths, lines/commits, equations and a proposed interface. Parent may run multiple non-overlapping research agents. The report distinguishes observed source from inference. Read docs/SOURCES.md and update pins after verification, not by guess.
3. **Freeze the interface** (parent): resolve research findings against current contract, select bounded work packages, assign file ownership and tests, record necessary design decisions under docs/decisions/. The parent decides; no child changes the accepted parameter set or scope. If a local fact requires a design correction that preserves user intent, document reason and impact. If it materially changes scientific objective, allowed external write or support claim, stop for explicit decision. Design choices already proposed in the documents may be implemented and validated without further routine approval.
4. **Implementation and test design** (parallel where independent): implementation child writes only assigned production files. Independent tester writes only assigned test/fixture files, deriving expected results from contract, brute-force oracle or pinned upstream, not calling the code under test to generate its own expected outputs. It may inspect public interfaces but should not read the production implementation before constructing oracle cases when practical. Both may run their own builds in separate build/venv directories. No shared editing of CMake/config, test index or documentation. A documentation child can collect provenance and prepare phase report, README/API/STATUS edits in designated files; it may not assert passed tests from plans. Parent assigns integration files explicitly. If native test fixtures are generated, retain generator, seed and source version; do not commit large research datasets or external copyrighted files without permission.
5. **Integration** (parent): collect child results, reconcile conflicts, check ownership scope and diff. If using worktrees, integrate patches/commits using non-destructive methods; children do not commit or push. Prefer a single shared workspace with exclusive file ownership where workable; for parallel edits with shared generated/build files use isolated build dirs or temporary worktrees under parent control. Do not rely on child reports without inspecting evidence. No child starts a later phase. If an interface changes, update the contract and notify tester before evaluating results.
6. **Independent verification**: tester runs the integrated changes with real tests, reports exact commands, exit codes, count/pass/fail/skip, oracle method and failing cases; review child or separate tester may inspect final diff for invariants/license/scope. Parent runs required commands itself against integrated final tree. Include existing regression suites, targeted tests, native sanitizers where supported and appropriate, clean-build/import test when applicable. Compare baseline test failures with unchanged base; new failures, skipped required tests or unverified scientific claims block the gate. Fix defects with scoped tasks, rerun affected and required checks. Do not reduce assertion coverage or loosen tolerance to force passing. A genuine unavailable platform/compiler test is a declared limitation; do not mark a required gate as passed if evidence is missing.
7. **Documentation** (docs child + parent): update actual API/build/test instructions, assumptions, dependency pins/notices, design decision records, STATUS.md, and evidence file `docs/evidence/phase-NN.md`. Write pass/fail evidence only after observed tests. Record exact commands/exit codes, tests and timings, model/recipe hashes, sample seeds, affected source commits, known limitations, agent responsibilities. Include enough details for reproducibility without committing confidential data or large logs. Update AGENTS.md when stable implementation conventions emerge, not as a dumping ground for session logs.
8. **Publication** (parent only): review all changed paths and `git diff --check`; inspect staged diff and check license/provenance and secret risk. Stage exact phase-owned files, not arbitrary `git add -A` across the workspace. Commit with phase-specific message and push a normal fast-forward update to the verified authorized branch. Verify remote ref with `git ls-remote` or equivalent real provider query (record command, branch, exact SHA). All repos affected must pass their own gates. Do not force push, automatically merge a sibling branch into main, rewrite history, or change credentials. If push/auth fails, record `COMMITTED_PUSH_PENDING` and stop phase advancement. Never substitute a fake remote receipt. Once verified, automatically proceed to next phase. At phase end report short status and real SHA(s); no routine user approval is required under initial prompt.

## Git bootstrap and phase receipt protocol

Phase 00 changes catalog, and only if essential a minimal simulator metadata integration prerequisite. Use verified branches `codex/chromalift-bootstrap` or a documented equivalent if a conflicting name already exists; do not overwrite any existing branch. Base branches and exact source commits recorded. Read-only reference repo is never edited, checked out to a different branch, staged, committed or pushed. Do not modify shared installed packages in place. Use isolated project venvs and builds; test old forks using a separate environment if necessary. `git status --porcelain` and `git diff` must account for any pre-existing changes. If a safe separate worktree is needed, parent creates it after recording scope. Check repository boundaries before file writes.

After Phase 00, verify the standalone path and authenticated GitHub owner. Create the public `AKTKN/chromalift` repository as authorized for this bootstrap. The first push to `main` contains the scaffold and verified Phase 00 receipts. Verify the remote ref and visibility before starting Phase 01. Use the installed authenticated tooling for ordinary pushes and record any publication blocker in the local handoff.

A commit cannot include its own hash or evidence of its own future push. Before committing phase N, write evidence and set `TESTED_COMMIT_READY`; the committed STATUS.md includes all preceding verified receipts. After commit/push, verify remote; write receipt in ignored `chromalift/.chromalift-local/phase-NN-receipt.md` immediately (including Phase 00 before the new repo exists). Parent incorporates previous receipt as `VERIFIED_PUSHED` in the next phase's tracked status/evidence. At final phase, optionally publish a small terminal status-only receipt commit after tests/review, referencing the preceding phase implementation SHA and verify that final receipt commit remotely; do not recursively amend to add its own hash. Record final receipt SHA in local ignored ledger and final user report. On resume, reconstruct proof from actual Git history/ref if local receipt is absent. Never interpret `TESTED_COMMIT_READY` in a pushed commit as untested merely because receipt is one commit behind; verify the associated commit and remote ancestry/ref explicitly. Local-only receipt files must not contain credentials or absolute private paths unless necessary and safe.

If a remote branch has advanced, do not overwrite; inspect ancestry/diff and reconcile with any collaborator changes. If a phase has multiple repos, publish prerequisite first, then dependent code with pinned provenance; record all SHAs and any partial publication. If integration relies on a not-yet-merged catalog branch, use explicit local/pinned commit install; do not silently use old main. Never promise an unattended background agent continues after the session actually stops; the ledger supports user-initiated resume.

## Role assignment template (parent copies for each child)

```
Role: researcher | implementer | independent tester | documentation/review
Phase: NN and prompt path
Repository and exact working directory:
Applicable AGENTS.md paths:
Read-only inputs / pinned references:
Allowed write paths (or NONE):
Forbidden paths / external writes:
Interface, invariants and required outputs:
Independent test/oracle or review standard:
Allowed commands / isolated build dir:
Report format: observed findings, changed files, commands + results,
               unresolved blockers, assumptions, exact source references.
No Git commit/push, no work beyond assigned phase. Notify parent before
editing any unassigned file or changing a shared interface.
```

## Evidence template

For each phase `docs/evidence/phase-NN.md` include:

- objective, scope, timestamp, base repository SHAs / local branches and working-tree state;
- role assignments, source links and decisions, changed modules;
- acceptance gate table (requirement, command/fixture, expected, observed, exit code, status), exact test counts and skips;
- reference fixture/source hashes, seeds, dimensions, platform/compiler and dependencies; score/tie/quantization convention;
- for performance: setup, warmup, shot count, batch and concurrency, timings and error counts; no extrapolation presented as measured;
- known limitations, blockers, follow-on dependencies, reviewed staged file scope and intended branch;
- previous phase receipts if needed. Parent records actual post-push SHA separately per protocol.

A documentation-only phase or agent cannot fabricate test results. If interruption occurs, report last proven gate and actual local/remote state.
