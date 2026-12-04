# 0006 · Bounded cross-color relift

## Projection and lift

Use `relift_depth=K` to expand a sector's beam for up to `K` layers.
`beam_width=B` is a positive integer and defaults to 32. The default depth
is zero, which keeps the ensemble-only decoding path and its outputs.
`early_stopping=True` enables the support-frontier check after each layer.
Initial candidates come from every effective ensemble member in all three
colors. All lifts use the base Stage 2 CSS priors. Stage 1 perturbation
therefore contributes additional seed supports under the same beam score.
[Stage 1 perturbation](0005-stage1-perturbation.md)

For a valid parent `e` in sector `sigma`, compute the target color `c`'s
projection by toggling its Stage 1 edge once for each selected CSS source
mapped to that edge. The sorted IDs with odd parity form `y=A_c e`.
The native operator rejects a target if the parent selects any source masked
out of that target's Stage 2 graph under `lee_compatible`. This preserves
the parent and the full syndrome and increments the incompatible counter.
`strict` ensures all sources have eligible lift edges in all colors.
[Mask and row-space rules](0003-dem-projection.md)

The restriction check evaluates `H1_c y = R_c s` using the target Stage 1
incidence, including zero rows. Stage 2 then solves for the odd rows in
`[D_c s; y]`, with the selected-color detectors followed by the virtual
rows in Stage 1 edge order. The fixed-incidence identity ensures any
mapped solution belongs to the same fiber and reproduces the full physical
syndrome. The reconstruction checks `H_sigma e_child = s` and computes
the observable parity from the returned original CSS source support.

```text
H1_c A_c = R_c H_sigma
H2_c P_c = [D_c H_sigma; A_c]
R_{sigma,c}(e, w) = lift(s, A_c e, w)
```

Those graph identities hold on the target's compatible source domain.
Each relift evaluates only Stage 2 matching. Stage 1 is read only for
its incidence, and any prior resampling remains in the seed generator.
[Algorithm](../ALGORITHM.md#4-iterative-cross-color-relift)

## Beam, provenance and budget

Each layer expands the retained parent snapshot in red, green and blue
order. All parents and all feasible children enter the next selection.
Candidates with the same sorted CSS source support compete for one
representative. The comparator orders by `css_base`, support, target color,
seed member, and generation depth. Distinct supports with the same score
or observable parity remain eligible for the global top `B`.

The beam minimum under `css_base` is non-increasing because the parents
are eligible at every rank step. The lift itself minimizes the internal
quantized Stage 2 objective. Repeated support determines the same
floating-point score and observable parity in this context.
[Baseline score and quantization](0004-baseline-selection.md)

When enabled, early stopping compares all retained supports after the
current layer has completed. An unchanged support frontier has already
resolved each of its target projections in the same context. A new support
at the same best score can therefore still unlock a later improvement. A
cached child's provenance records the current target color, the parent seed
member, and the layer in which this branch produced the child.

The cache is created for one shot, sector, syndrome and immutable Stage 2
prior context. Within that scope it keys exact sorted projection IDs by
target color, which determines the complete request with the fixed
physical rows. Initial Stage 2 attempts seed successful and infeasible
results. Subsequent misses store either a correction or infeasibility.
A new shot, sector, or Stage 2 context gets its own cache.

With `M` effective ensemble members the initial work is `3M` Stage 1
requests and at most `3M` Stage 2 requests per active sector. Relift visits
at most `3BK` target pairs before caching and mask checks. The total bound
is `6M + 3BK`. Debug traces record actual completed layers, optional beam
minimum history, cache misses resulting in a lift request, exact cache hits,
and masked target attempts. The history covers the initial beam and every
completed layer when tracing is enabled.
[Search policy extension seam](../EXTENSIBILITY.md)

## Historical reference

The adaptive Python relift landed in the AKTKN fork of `color-code-stim`
at `0b24677a1e1293e9f7a0fcc3c7203faf515f3e05`. Its `cross_color_relifting.py`
has the same SHA-256 at `7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7`,
`127f80d32caa3bd0feb93758fa50ad49116f0ad3a1e40bc88dc99b9f1dd07092`.
It projects the three original baseline supports once. Its additional
all-color hypothesis XORs both pairwise projections with the target's
baseline hypothesis. The decoder caches each exact Stage 2 syndrome by
target color within the current shot and logical class. Its projection
audit uses nonempty Stage 1 rows. Full-decomposition mode requires
graphlike stages and one-to-one lift source mapping.
[Introducing commit](https://github.com/AKTKN/color-code-stim/commit/0b24677a1e1293e9f7a0fcc3c7203faf515f3e05), [pinned projection and candidate slots](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/cross_color_relifting.py#L31-L62), [pinned orchestration](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/concat_matching_decoder.py#L1240-L1323).

The fork maps a lift correction into the original X/Z DEM source order.
For temporary reweighted graphs it checks a one-to-one row mapping and
equal source sets, then indexes the mapped correction in the base Stage 2
source order. Its evaluator can score the base Stage 2 log odds or the
common original X/Z DEM log odds. At the pinned revision the real validity
test uses distance 3, three rounds, tri-optimal uniform circuit noise
`p=0.3`, seed 3 and 30 shots. Both score modes are exercised.
[Alignment and score reference](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/src/color_code_stim/decoders/color_correlated_decoding.py#L107-L173), [pinned validity test](https://github.com/AKTKN/color-code-stim/blob/7eef18bcef15aeb8e766a5a7c6a462fddfae2bf7/tests/test_cross_color_relifting.py#L28-L106).

The cited historical `d=5` `4 → 4 → 3` sequence was unavailable. The
search read the fork's 19 local branch and remote-tracking refs, the host
`color_code_softoutput` at `1e88fc4633beb8e2741e8a16cd3554ed5a106732`,
the six fork and three host GitHub heads from `git ls-remote --heads
origin`, and the host notebooks, near-optimal relift pipeline logs,
prompts and saved notes. Searches used literal arrow variants and combined
terms for iterative relift, beam and alignment. The host's distance-5
archive at `notes/support/cross_color_swim_d5_20260930` uses rounds one,
uniform independent X noise and physical supports for SWIM path and face
scoring. Its published parameters and checks describe that experiment.
[Historical relift prompt](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/prompts/02_cross_color_relifting.md), [distance-5 SWIM provenance](https://github.com/AKTKN/color_code_softoutput/blob/1e88fc4633beb8e2741e8a16cd3554ed5a106732/notes/support/cross_color_swim_d5_20260930/provenance.json).

## New synthetic regression

An independent bounded search generated a seven-detector X-sector model
with 12 CSS sources at probability `1/16`. The first witness in a search
of up to 1,600 graphs was trial 284 using seed 52913. The frozen model uses
detector colors `(0, 1, 2, 0, 1, 2, 0)` and the fired rows `{1, 2, 4, 5, 6}`.
The independent oracle enumerates all `2^12` CSS supports and checks each
visited fiber against fresh solves. [Python fixture and oracle](../../tests/python/test_relift.py), [native fixture](../../tests/cpp/test_relift.cc).

With one ensemble member and beam width eight, the seed supports are
`{1, 2, 9, 10}` and `{5, 7, 8, 9}`. The first layer reaches
`{2, 6, 8, 9}` by lifting the latter seed in green. The second layer
reaches `{0, 6, 9}` by lifting that new support in red and blue. Its
observable parity is one. The beam minima are `4 log(15)`, `4 log(15)`,
and `3 log(15)`, with every parent retained across the two layers. The
first layer adds four Stage 2 requests and two cache hits. After both
layers the totals are six requests and nine hits. [Oracle assertions](../../tests/python/test_relift.py#L171).

The installed-package targeted suite exited zero with 11 passing tests.
Run from outside the source tree with the Phase 05 wheel installed.

```sh
env -u PYTHONPATH "$chromalift_python" -I -B -m pytest -q -rs \
  "$chromalift_checkout/tests/python/test_relift.py"
```
