// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

#include "correlation/conditional_prior.h"
#include "dem/model.h"
#include "search/beam.h"

namespace chromalift {

struct ConditionalCandidates {
    ConditionalContext context;
    std::vector<Candidate> beam;
    std::vector<ColorAttempt> attempts;
    std::size_t stage1_calls = 0;
    std::size_t stage2_calls = 0;
    std::size_t relift_iterations = 0;
    ReliftStats relift;
};

ConditionalCandidates generate_conditional(const CompiledModel& model, ConditionalContext context,
                                           std::span<const std::uint8_t> target_syndrome,
                                           std::span<const Candidate> seeds, const ReliftPolicy& policy,
                                           bool capture_attempts = false);

}  // namespace chromalift
