# Search extension boundary

The current release uses fixed-budget candidate generation and ranks
complete correction supports. It provides feasible corrections and
evaluated scores for the states the search visits. The configured
global beam can prune a logical class, and equal-score candidates with
the same observable parity can lead to different future lifts. A later
class-aware budget would need an explicit objective and a stated
guarantee for the candidates or classes it considers.

## Current policy and diagnostics

`decode_sector_beam` collects the candidates from the bounded ensemble
in `SectorDecoder::generate_ensemble`. `search_relift` expands a fixed
support frontier through `ReliftOperator` and stops at the depth cap or a
completed, unchanged support frontier. `search_joint` processes a
bounded number of opposite-sector hypotheses per direction and sweeps
over the retained pair frontier. Its rank uses `JointScorer` results.
Pair feasibility and score come from the scorer, and deterministic
support and origin ordering govern the current beams.
[Relift policy](decisions/0006-cross-color-relift.md) · [Joint policy](decisions/0008-joint-search.md)

The controller loops read configured budgets, completed expansions and
retained support identity. Optional diagnostics collect stage counts,
scores and retained states along the same loops. The prediction-only,
fixed-width metrics and detailed trace paths have the same scientific
settings and RNG inputs. Replays of the installed Phase 08 and Phase 09
wheels compared all three paths on the same 24 distance-3 rows per
memory basis in all seven ablations. Within each wheel the 336 case
rows had identical predictions, and detailed and compact results agreed
exactly on ranking scores and both matching call counts.
[Installed protocol tests](../tests/integration/test_simulator_adapter.py)

## Interfaces for a later policy

- Initial generation in `cpp/decoder/decoder.cc` and
  `cpp/decoder/baseline.cc` is the control point for a policy that may
  stop between ensemble members. Such a policy would preserve the base
  member and the shot, stream, draw order and member position of every
  stochastic attempt it uses.
- `search_relift` in `cpp/search/beam.cc` is the control point for
  selecting the next relift layer or retaining a different frontier.
  `ReliftOperator` remains a fixed-context lift and cache. The lift
  receives physical syndrome and the canonical projected restriction
  support.
- `search_joint` in `cpp/search/joint_search.cc` owns the directional
  schedule, context selection, raw pair cache, ranking and sweep stop.
  A future policy can put its decision at those expansion boundaries.
  A resumable policy would need explicit cursors and a retained frontier
  and context. The current fixed search keeps its state within the shot
  call.
- Observable parities are already part of `Candidate` and `JointScore`.
  A later classifier can read those values separately from matching.
  Any later class-constrained generator would belong at the candidate
  generation boundary. `MatchingEngine` operates on parity syndromes
  and stable edge IDs, and `JointScorer` evaluates the given pair under
  the original raw objective.

A stopping criterion based on class scores would need to specify how
scores in distinct classes are found, whether its target is minimum
weight or posterior mass, and what can be concluded about classes that
the beam prunes. The score and weight context stay attached to each
candidate, so a policy operating across conditional contexts can use
the common raw-domain scorer for comparisons.
[Native architecture](ARCHITECTURE.md)
