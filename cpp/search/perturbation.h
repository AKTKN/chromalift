// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <cstddef>
#include <cstdint>
#include <random>
#include <span>
#include <vector>

#include "dem/projection.h"

namespace chromalift {

struct PerturbationConfig {
    std::size_t ensemble_size = 1;
    double alpha = 1.0;
    std::uint64_t seed = 0;

    std::size_t effective_members() const;
};

void validate_stage1_perturbation(std::span<const ParityPrior> priors, double alpha);

std::mt19937_64 stage1_generator(std::uint64_t seed, std::uint64_t shot_id, std::uint64_t stream_id);

// Draw a stochastic member from a validated context in full Stage 1 edge order.
// Return weights only for the stochastic edges.
void sample_stage1_weights(std::span<const ParityPrior> priors, double alpha,
                           std::mt19937_64& generator, std::vector<double>& active_weights);

}  // namespace chromalift
