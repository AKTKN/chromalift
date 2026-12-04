# ChromaLift repository instructions

## Scope and authority

- Build the independent package `chromalift`, with native C++ decoder logic integrated directly with private PyMatching sparse-blossom sources, not a loop of Python `pymatching.Matching` calls.
- First complete Phase 00 in `qec-benchmark-catalog`: Lee tri-optimal circuit with Chromobius detector annotations. No decoder implementation before that gate.
- Use `docs/REQUIREMENTS.md`, `docs/ALGORITHM.md`, `docs/ARCHITECTURE.md`, and `docs/INTEGRATION.md` as the design contract. `PLANS.md`, `prompts/phase-*.md`, and `STATUS.md` define sequencing and state. If a verified upstream fact conflicts with a design proposal, record the conflict and a scoped resolution in `docs/decisions/` before implementing. Do not change accepted research objectives or parameters silently.
- `color_code_softoutput` and its old forks are read-only references. Do not migrate soft-output, comparative decoding, post-selection, circuit builders, Monte Carlo, or PBS execution into this package.
- Follow sibling repository instructions and ownership boundaries when working outside this directory.

## Multi-agent execution

The parent delegates actual subagents: researcher, implementer(s), independent tester, documentation/provenance agent. Follow `docs/AGENT_WORKFLOW.md`; use `agents/*.md` as role templates. Each agent receives bounded files, task, source references and acceptance tests. Parallel writers never share files or Git index operations. Only the parent integrates, commits, pushes, verifies remote SHAs, advances phases. A green independent test is required; an implementer's report alone is insufficient.

## Implementation principles

- Preserve original fault IDs, probabilities, detector/observable order and GF(2) projection identities. Explicitly distinguish raw DEM faults, CSS variables, and graph edges. Do not silently discard fault mechanisms, merge unlike observables, or approximate unsupported models.
- Keep static model, mutable matching workspace, candidate generation, search policy, scoring, stopping/budget policy, and observable classification separate. Use typed C++ interfaces, explicit ownership and checked dimensions. One native call per batch, release GIL during native work; no Python per-shot search path. Prefer small cohesive modules and deterministic behavior.
- Default to native Stage 1 edge perturbation with unperturbed Stage 2; preserve seed and global shot identity. Confirm exact reference law before freezing RNG version. Reuse graph topology and safely reset mutable solver state.
- No future logical-gap feature now; keep the extension seams in `docs/EXTENSIBILITY.md` without a fake or expensive gap implementation.
- Record provenance and licenses for all reused code, including pinned fork changes. Never overwrite the installed `pymatching` distribution. Keep the private C++ backend isolated from other extensions.

## Verification and publication

- Write independent tests against mathematical oracles and pinned upstream fixtures; run existing regression suites and native tests before each commit. Test syndrome/observable validity, exact score where claimed, deterministic ties, batch invariance, and failure paths.
- Never conceal unsupported inputs, failing cases, test skips, score approximations or timing conditions. Use bounded experiments and local CPU resources; no full-scale PBS submission without user authorization.
- Update `STATUS.md`, relevant docs and phase evidence before committing. Parent reviews full diff, `git diff --check`, tests, dependency/license changes, then commits and pushes only phase-owned files to an authorized branch. No force pushes, destructive resets or credential changes. Verify the actual remote SHA before advancing.
- Treat an unverified remote push as incomplete; on interruption use `prompts/RESUME.md`. Do not put self-referential current commit hashes inside the commit that they identify.
