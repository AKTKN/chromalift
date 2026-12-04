// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <array>
#include <compare>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "correlation/conditional_prior.h"
#include "dem/model.h"
#include "scoring/joint_scorer.h"
#include "search/beam.h"

namespace chromalift {

struct JointPolicy {
    std::size_t correlation_rounds = 0;
    std::size_t correlation_beam_width = 4;
    std::size_t conditional_relift_depth = 2;
};

struct PairSupports {
    std::array<std::vector<std::size_t>, 2> sectors;
    auto operator<=>(const PairSupports&) const = default;
};

struct JointCandidate {
    PairSupports supports;
    JointScore score;
};

struct JointStats {
    std::size_t initial_pairs = 0;
    std::size_t score_calls = 0;
    std::size_t cache_hits = 0;
    std::size_t infeasible_pairs = 0;
    std::size_t correlation_sweeps = 0;
    std::size_t contexts = 0;
    std::size_t infeasible_contexts = 0;
    std::size_t conditional_stage1_calls = 0;
    std::size_t conditional_stage2_calls = 0;
    std::size_t conditional_relift_iterations = 0;
    std::size_t conditional_relift_calls = 0;
    std::size_t conditional_relift_cache_hits = 0;
    bool early_stopped = false;
};

struct JointExpansionTrace {
    std::vector<std::size_t> conditioning_support;
    std::vector<std::vector<std::size_t>> target_supports;
};

struct JointDirectionTrace {
    Basis conditioned_basis;
    std::vector<JointExpansionTrace> expansions;
    std::vector<PairSupports> beam;
};

struct JointSearchResult {
    std::vector<JointCandidate> beam;
    JointStats stats;
    std::vector<PairSupports> initial_beam;
    std::vector<JointDirectionTrace> directions;
};

JointSearchResult search_joint(const CompiledModel& model, JointScorer& scorer, const ConditionalPriorEngine* priors,
                               const std::array<std::vector<Candidate>, 2>& initial,
                               const std::array<std::vector<std::uint8_t>, 2>& sector_syndromes,
                               std::span<const std::uint8_t> raw_syndrome, const ReliftPolicy& relift_policy,
                               const JointPolicy& joint_policy, bool trace);

}  // namespace chromalift
